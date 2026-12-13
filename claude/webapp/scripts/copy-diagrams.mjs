// Copies the diagrams to public/diagrams (served by the app) and describes them in
// public/diagrams/landscape.json: { title, summary, modules }.
//
//   node scripts/copy-diagrams.mjs          copy once (used before `build`)
//   node scripts/copy-diagrams.mjs --watch  copy, then copy again on every change of the folder
//
// Environment variables (both optional):
//   ARCHDSL_DIAGRAMS  folder holding the SVG files (default: ../diagrams)
//   ARCHDSL_LANDSCAPE landscape.yml entry file, used for the title
//                     (default in this project: ../arch/target/landscape.yml, if present)
import { copyFileSync, existsSync, mkdirSync, readFileSync, readdirSync, watch, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const SUMMARY = 'summary.svg';
const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const source = resolve(root, process.env.ARCHDSL_DIAGRAMS ?? '../diagrams');
const target = join(root, 'public', 'diagrams');

/** Landscape title: the `title` field under `landscape:` in landscape.yml. */
function readTitle() {
  const projectLandscape = join(root, '../arch/target/landscape.yml');
  const landscape =
    process.env.ARCHDSL_LANDSCAPE ?? (existsSync(projectLandscape) ? projectLandscape : undefined);
  if (!landscape || !existsSync(resolve(landscape))) {
    return '';
  }
  const text = readFileSync(resolve(landscape), 'utf8');
  return /^\s*title:\s*["']?(.+?)["']?\s*$/m.exec(text)?.[1] ?? '';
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
    writeFileSync(
      join(target, 'landscape.json'),
      JSON.stringify({ title, summary: SUMMARY, modules }, null, 2) + '\n',
    );
    console.log(
      `[diagrams] ${files.length} file(s) copied, modules: ${modules.join(', ') || '(none)'}` +
        `, title: ${title || '(none)'}`,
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
