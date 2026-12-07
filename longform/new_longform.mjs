// Scaffold a new 16:9 Lex India Long-Form video project from the verified engine template.
// Usage: node longform/new_longform.mjs <slug>
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const slug = process.argv[2];
if (!slug) {
  console.error('Usage: node longform/new_longform.mjs <slug>');
  process.exit(1);
}

const ROOT = path.dirname(fileURLToPath(import.meta.url));
const TEMPLATE = path.join(ROOT, 'fundamental-rights-part-3');
const DEST = path.join(ROOT, slug);

if (fs.existsSync(DEST)) {
  console.error(`Destination already exists: ${DEST}`);
  process.exit(1);
}

for (const sub of ['src', 'tools', 'fonts', 'data', 'renders', 'review']) {
  fs.mkdirSync(path.join(DEST, sub), { recursive: true });
}

for (const file of ['index.html']) {
  fs.copyFileSync(path.join(TEMPLATE, file), path.join(DEST, file));
}
for (const f of fs.readdirSync(path.join(TEMPLATE, 'fonts'))) {
  fs.copyFileSync(path.join(TEMPLATE, 'fonts', f), path.join(DEST, 'fonts', f));
}
for (const f of fs.readdirSync(path.join(TEMPLATE, 'tools'))) {
  fs.copyFileSync(path.join(TEMPLATE, 'tools', f), path.join(DEST, 'tools', f));
}
for (const f of fs.readdirSync(path.join(TEMPLATE, 'src'))) {
  if (f === 'shots.js') continue;
  fs.copyFileSync(path.join(TEMPLATE, 'src', f), path.join(DEST, 'src', f));
}

console.log(`Created longform project at ${DEST}`);
