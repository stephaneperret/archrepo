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
//   ARCHDSL_LANDSCAPE landscape.yml entry file, used for the title and the interface list
//                     (default in this project: ../arch/landscape.yml, if present)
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
  const projectLandscape = join(root, '../arch/landscape.yml');
  const landscape =
    process.env.ARCHDSL_LANDSCAPE ?? (existsSync(projectLandscape) ? projectLandscape : undefined);
  return landscape && existsSync(resolve(landscape)) ? resolve(landscape) : undefined;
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
    for (const entry of landscape.systems ?? []) {
      const system = readImport(dir, entry)?.system;
      for (const include of system?.includes ?? []) {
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

/** Copies the SVG files and writes landscape.json. Never throws, so a watcher survives. */
export function sync() {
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
    console.log(
      `[diagrams] ${files.length} file(s) copied, modules: ${modules.join(', ') || '(none)'}` +
        `, title: ${title || '(none)'}, interfaces: ${interfaces.length}`,
    );
  } catch (e) {
    console.error(`[diagrams] ${e.message}`);
  }
}

export function watchDiagrams() {
  let timer;
  watch(source, () => {
    clearTimeout(timer);
    timer = setTimeout(sync, 200);
  });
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
