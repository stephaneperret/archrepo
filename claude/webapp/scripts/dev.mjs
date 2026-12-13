// `npm start`: copies the diagrams, keeps them in sync with the diagrams folder, and serves the app.
// Reloading the page in the browser then shows the latest diagrams, without restarting.
import { spawn } from 'node:child_process';
import { existsSync } from 'node:fs';
import { resolve } from 'node:path';
import { sync, watchDiagrams } from './copy-diagrams.mjs';

const source = resolve(process.env.ARCHDSL_DIAGRAMS ?? '../diagrams');
if (!existsSync(source)) {
  console.error(`Diagrams folder not found: ${source} (set ARCHDSL_DIAGRAMS)`);
  process.exit(1);
}
sync();
watchDiagrams();

const ng = spawn('npx', ['ng', 'serve', ...process.argv.slice(2)], { stdio: 'inherit', shell: true });
ng.on('exit', (code) => process.exit(code ?? 0));
