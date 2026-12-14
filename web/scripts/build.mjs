// Prepares everything the web app needs that is not hand-written:
//   public/rules.json          the tax rules, validated, as JSON
//   public/filing.json         filing rules and filing flows, validated, as JSON
//   public/engine/taxengine.whl the Python engine, packaged as a wheel
//   public/vendor/pyodide/     Python-in-the-browser, copied from node_modules
//   public/js/documents.js     a copy of firebase/src/documents.mjs (tested there)
// Run it with: npm run build   (needs uv, and `npm install` done once)
import { execFileSync } from 'node:child_process';
import { cpSync, mkdirSync, readdirSync, renameSync, rmSync, existsSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const web = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const root = resolve(web, '..');
const engineDir = join(root, 'engine');
const publicDir = join(web, 'public');

function run(command, args, cwd) {
  console.log(`> ${command} ${args.join(' ')}`);
  execFileSync(command, args, { cwd, stdio: 'inherit' });
}

// 1. Rules: every year in the rules folder, validated like the engine tests do, as one JSON file.
run('uv', ['run', 'python', '-m', 'taxengine.export_rules',
  join(root, 'rules'), join(publicDir, 'rules.json')], engineDir);

// 1b. Filing rules (which return form, rounding) and the filing flows, validated, as one JSON file.
run('uv', ['run', 'python', '-m', 'taxengine.export_rules', '--filing',
  join(root, 'rules', 'filing-rules.yaml'), join(root, 'docs', 'filing-flow'),
  join(publicDir, 'filing.json')], engineDir);

// 2. Engine wheel.
const wheelDir = join(publicDir, 'engine');
rmSync(wheelDir, { recursive: true, force: true });
mkdirSync(wheelDir, { recursive: true });
run('uv', ['build', '--wheel', '--out-dir', wheelDir], engineDir);
const wheel = readdirSync(wheelDir).find((name) => name.endsWith('.whl'));
renameSync(join(wheelDir, wheel), join(wheelDir, 'taxengine.whl'));

// 3. Pyodide runtime files.
const source = join(web, 'node_modules', 'pyodide');
if (!existsSync(source)) throw new Error('Run "npm install" in the web folder first.');
const target = join(publicDir, 'vendor', 'pyodide');
rmSync(target, { recursive: true, force: true });
mkdirSync(target, { recursive: true });
for (const name of ['pyodide.mjs', 'pyodide.asm.mjs', 'pyodide.asm.wasm',
  'python_stdlib.zip', 'pyodide-lock.json']) {
  cpSync(join(source, name), join(target, name));
}

// 4. The document helpers live in firebase/src (they are tested there); the app uses a copy.
cpSync(join(root, 'firebase', 'src', 'documents.mjs'), join(publicDir, 'js', 'documents.js'));
// 5. Firebase Hosting can only publish a folder inside the firebase project folder,
// so stage a copy of the site there.
const staged = join(root, 'firebase', 'public');
rmSync(staged, { recursive: true, force: true });
cpSync(publicDir, staged, { recursive: true });
console.log('Build finished.');