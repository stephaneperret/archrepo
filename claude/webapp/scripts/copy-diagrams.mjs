// Copies the diagrams to public/diagrams (served by the app) and describes them in
// public/diagrams/landscape.json: { title, summary, modules, interfaces }.
//
//   node scripts/copy-diagrams.mjs          copy once (used before `build`)
//   node scripts/copy-diagrams.mjs --watch  copy, then copy again on every change of the folder
//
// Interfaces come from diagrams/interfaces.json (output of the archdsl `list_interfaces` tool)
// when present, otherwise they are read from the landscape files.
//
// Environment variables (both optional):
//   ARCHDSL_DIAGRAMS  folder holding the SVG files (default: ../diagrams)
//   ARCHDSL_LANDSCAPE landscape.yml entry file: title, interfaces and modules/<module>/openapi.yml
//                     (default: ../landscape.yml next to the diagrams folder, else ../arch/landscape.yml)
import { copyFileSync, existsSync, mkdirSync, readFileSync, readdirSync, watch, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { parse } from 'yaml';
import { fileURLToPath } from 'node:url';

const SUMMARY = 'landscape.svg';
const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const source = resolve(root, process.env.ARCHDSL_DIAGRAMS ?? '../diagrams');
const target = join(root, 'public', 'diagrams');

/** Landscape entry file (ARCHDSL_LANDSCAPE), or undefined. */
function landscapeFile() {
  // Default: the landscape.yml next to the diagrams folder, else this project's ../arch/landscape.yml.
  const sibling = join(source, '..', 'landscape.yml');
  const landscape =
    process.env.ARCHDSL_LANDSCAPE ?? (existsSync(sibling) ? sibling : join(root, '../arch/landscape.yml'));
  return existsSync(resolve(landscape)) ? resolve(landscape) : undefined;
}

/** Landscape title: the `title` field under `landscape:` in landscape.yml. */
function readTitle() {
  const file = landscapeFile();
  if (!file) {
    return '';
  }
  const text = readFileSync(file, 'utf8');
  return /^\s*title:\s*["']?(.+?)["']?\s*$/m.exec(text)?.[1] ?? '';
}

/** Reads <dir>/<prefix>/<name>.yml; imports are relative to the folder of landscape.yml. */
function readImport(dir, entry) {
  const prefix = [entry.prefix ?? []].flat().join('/');
  const file = join(dir, prefix, `${entry.import}.yml`);
  return existsSync(file) ? parse(readFileSync(file, 'utf8')) : undefined;
}

/**
 * Interfaces from `interfaces.json` in the diagrams folder, written from the output of the
 * archdsl `list_interfaces` tool: [{ id: "api:Connectivity.trucks/install", ref: "trucks/install", consumers }].
 */
function readInterfacesFile() {
  const file = join(source, 'interfaces.json');
  if (!existsSync(file)) {
    return undefined;
  }
  try {
    return JSON.parse(readFileSync(file, 'utf8')).flatMap((i) => {
      const type = /^(ui|api|msg):/.exec(i.id)?.[1];
      const [module, ...name] = String(i.ref ?? '').split('/');
      return type && module && name.length
        ? [{ type, module, name: name.join('/'), consumers: i.consumers }]
        : [];
    });
  } catch (e) {
    console.error(`[diagrams] interfaces.json: ${e.message}`);
    return undefined;
  }
}

/** Interfaces provided by the modules of the landscape: [{ type, module, name, consumers? }]. */
function readInterfaces() {
  const fromTool = readInterfacesFile();
  if (fromTool) {
    return fromTool;
  }
  const file = landscapeFile();
  if (!file) {
    return [];
  }
  try {
    const dir = dirname(file);
    const landscape = parse(readFileSync(file, 'utf8'))?.landscape ?? {};
    const result = [];
    for (const entry of landscape.domains ?? []) {
      const domain = readImport(dir, entry)?.domain;
      for (const include of domain?.includes ?? []) {
        const module = include.module;
        for (const provided of module?.provides ?? []) {
          const [type, name] = Object.entries(provided)[0] ?? [];
          if (['ui', 'api', 'msg'].includes(type) && name) {
            result.push({ type, module: module.name, name: String(name) });
          }
        }
      }
    }
    return result;
  } catch (e) {
    console.error(`[diagrams] interfaces: ${e.message}`);
    return [];
  }
}

/** YAML documents read for references to other files (`../module/asyncapi.yml#/...`). */
const documents = new Map();
function loadDocument(file) {
  if (!documents.has(file)) {
    documents.set(file, existsSync(file) ? parse(readFileSync(file, 'utf8')) : undefined);
  }
  return documents.get(file);
}

/**
 * Replaces the `$ref`s of an OpenAPI/AsyncAPI value by their target: local (`#/...`) or in another
 * file next to the spec (`file.yml#/...`). Cycles are cut.
 */
function deref(node, root, seen = [], dir = undefined) {
  if (Array.isArray(node)) {
    return node.map((n) => deref(n, root, seen, dir));
  }
  if (node && typeof node === 'object') {
    if (typeof node.$ref === 'string') {
      const [path, pointer = ''] = node.$ref.split('#');
      const key = `${dir ?? ''}|${node.$ref}`;
      if (seen.includes(key)) {
        return { circular: node.$ref.split('/').pop() };
      }
      let doc = root;
      let docDir = dir;
      if (path) {
        const file = resolve(dir ?? '.', path);
        doc = loadDocument(file);
        docDir = dirname(file);
      }
      if (doc) {
        const target = pointer.split('/').filter(Boolean).reduce((v, k) => v?.[k], doc);
        return deref(target, doc, [...seen, key], docDir);
      }
    }
    return Object.fromEntries(Object.entries(node).map(([k, v]) => [k, deref(v, root, seen, dir)]));
  }
  return node;
}

const METHODS = ['get', 'put', 'post', 'delete', 'options', 'head', 'patch', 'trace'];

/**
 * REST operations described by modules/<module>/openapi.yml (next to landscape.yml), keyed by
 * `module/operationId` (the id of the api interface): { module, operationId, method, path, ... }.
 */
function readOperations(modules) {
  const file = landscapeFile();
  const operations = {};
  if (!file) {
    return operations;
  }
  for (const module of modules) {
    const spec = join(dirname(file), 'modules', module, 'openapi.yml');
    if (!existsSync(spec)) {
      continue;
    }
    try {
      const doc = parse(readFileSync(spec, 'utf8'));
      const server = doc.servers?.[0]?.url ?? '';
      for (const [path, item] of Object.entries(doc.paths ?? {})) {
        for (const method of METHODS.filter((m) => item[m])) {
          const op = deref(item[method], doc, [], dirname(spec));
          if (!op.operationId) {
            continue;
          }
          const contents = (c) =>
            Object.entries(c ?? {}).map(([mediaType, v]) => ({ mediaType, schema: v.schema }));
          operations[`${module}/${op.operationId}`] = {
            module,
            kind: 'api',
            interface: op.operationId,
            operationId: op.operationId,
            method: method.toUpperCase(),
            path,
            server,
            summary: op.summary,
            description: op.description,
            tags: op.tags ?? [],
            security: (op.security ?? doc.security ?? []).flatMap((s) => Object.keys(s)),
            parameters: [...(item.parameters ?? []), ...(op.parameters ?? [])].map((p) => deref(p, doc, [], dirname(spec))),
            requestBody: op.requestBody
              ? { required: !!op.requestBody.required, contents: contents(op.requestBody.content) }
              : undefined,
            responses: Object.entries(op.responses ?? {}).map(([status, r]) => ({
              status,
              description: r.description,
              contents: contents(r.content),
            })),
          };
        }
      }
    } catch (e) {
      console.error(`[diagrams] ${spec}: ${e.message}`);
    }
  }
  return operations;
}

/**
 * Messages described by modules/<module>/asyncapi.yml (AsyncAPI 2), keyed by `module/<message id>`
 * (the id of the msg interface is the `messageId` / name of the operation's `message`).
 */
function readMessages(modules) {
  const file = landscapeFile();
  const messages = {};
  if (!file) {
    return messages;
  }
  for (const module of modules) {
    const spec = join(dirname(file), 'modules', module, 'asyncapi.yml');
    if (!existsSync(spec)) {
      continue;
    }
    try {
      const doc = parse(readFileSync(spec, 'utf8'));
      for (const [channel, item] of Object.entries(doc.channels ?? {})) {
        for (const action of ['publish', 'subscribe'].filter((a) => item[a])) {
          const op = deref(item[action], doc, [], dirname(spec));
          const messageList = op.message?.oneOf ?? (op.message ? [op.message] : []);
          for (const message of messageList) {
            const id = message.messageId ?? message.name;
            if (!id) {
              continue;
            }
            // `module/id` is what a diagram pill opens: the module's own message wins. The same
            // message received from other providers is kept under `module/provider/id`.
            const provider = channel.split('/')[1] ?? module;
            const plain = `${module}/${id}`;
            const taken = messages[plain];
            if (taken && provider === module) {
              messages[`${module}/${taken.channel.split('/')[1]}/${id}`] = taken;
            }
            const key = taken && provider !== module ? `${module}/${provider}/${id}` : plain;
            messages[key] = {
              module,
              kind: 'msg',
              interface: id,
              operationId: op.operationId,
              action,
              channel,
              summary: op.summary ?? message.title,
              description: op.description ?? item.description,
              tags: (op.tags ?? []).map((t) => t.name),
              message: {
                name: message.name,
                title: message.title,
                contentType: message.contentType ?? doc.defaultContentType,
                payload: message.payload,
                headers: message.headers,
              },
            };
          }
        }
      }
    } catch (e) {
      console.error(`[diagrams] ${spec}: ${e.message}`);
    }
  }
  return messages;
}

/** Copies the SVG files and writes landscape.json. Never throws, so a watcher survives. */
export function sync() {
  documents.clear(); // files referenced by `$ref` are read again at each sync
  try {
    mkdirSync(target, { recursive: true });
    const files = readdirSync(source).filter((f) => f.endsWith('.svg'));
    for (const f of files) {
      copyFileSync(join(source, f), join(target, f));
    }
    // Modules: one module-<name>.svg file per module, in alphabetical order.
    const modules = files
      .map((f) => /^module-(.+)\.svg$/.exec(f)?.[1])
      .filter((m) => m !== undefined)
      .sort();
    const title = readTitle();
    const interfaces = readInterfaces();
    writeFileSync(
      join(target, 'landscape.json'),
      JSON.stringify({ title, summary: SUMMARY, modules, interfaces }, null, 2) + '\n',
    );
    const operations = { ...readOperations(modules), ...readMessages(modules) };
    writeFileSync(join(target, 'openapi.json'), JSON.stringify({ operations }, null, 2) + '\n');
    console.log(
      `[diagrams] ${Object.keys(operations).length} operation(s), ${files.length} file(s) copied, modules: ${modules.join(', ') || '(none)'}` +
        `, title: ${title || '(none)'}, interfaces: ${interfaces.length}`,
    );
  } catch (e) {
    console.error(`[diagrams] ${e.message}`);
  }
}

export function watchDiagrams() {
  let timer;
  const onChange = () => {
    clearTimeout(timer);
    timer = setTimeout(sync, 200);
  };
  watch(source, onChange);
  // The OpenAPI descriptions (modules/<module>/openapi.yml) are read at each sync too.
  const modules = join(dirname(landscapeFile() ?? source), 'modules');
  if (existsSync(modules)) {
    watch(modules, { recursive: true }, onChange);
  }
  console.log(`[diagrams] watching ${source}: reload the page to see changes`);
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  if (!existsSync(source)) {
    console.error(`Diagrams folder not found: ${source} (set ARCHDSL_DIAGRAMS)`);
    process.exit(1);
  }
  sync();
  if (process.argv.includes('--watch')) {
    watchDiagrams();
  }
}
