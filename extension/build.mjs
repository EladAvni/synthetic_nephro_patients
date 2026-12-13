// Builds extension/dist (load it as an unpacked extension). usage: node extension/build.mjs [--test]
// --test adds host access to 127.0.0.1 and exposes the result in the page DOM so Playwright can read it. The production build has neither.
import { cpSync, mkdirSync, rmSync, writeFileSync, readFileSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..'), ext = join(root, 'extension');
const TEST = process.argv.includes('--test');
const tmp = join(ext, '.build'), dist = join(ext, TEST ? 'dist-test' : 'dist');
rmSync(tmp, { recursive: true, force: true }); rmSync(dist, { recursive: true, force: true });
mkdirSync(tmp, { recursive: true }); mkdirSync(dist, { recursive: true });

cpSync(join(root, 'extractor'), join(tmp, 'extractor'), { recursive: true, filter: (p) => !/__pycache__|serve\.py/.test(p) });
// the lexicons are inlined: a bundled file has no data/ folder to fetch from
const cl = join(tmp, 'extractor/clinical.mjs');
let src = readFileSync(cl, 'utf8');
const a = src.indexOf('// the lexicons are plain JSON'), b = src.indexOf("const DX = await load('dx.json');");
if (a < 0 || b < 0) throw new Error('clinical.mjs: lexicon loading block not found');
src = src.slice(0, a) + "import DRUGS_JSON from './data/drugs.json';\nimport DX_JSON from './data/dx.json';\nexport const DRUGS = DRUGS_JSON;\nconst DX = DX_JSON;" + src.slice(b + "const DX = await load('dx.json');".length);
writeFileSync(cl, src);
cpSync(join(ext, 'src/content.mjs'), join(tmp, 'content.mjs'));

execFileSync(process.env.BUN || 'bun', ['build', join(tmp, 'content.mjs'), '--outfile', join(dist, 'content.js'), '--format', 'iife', '--target', 'browser'], { stdio: 'inherit' });
// the flags must be set before the bundle's modules run
const body = readFileSync(join(dist, 'content.js'), 'utf8');
writeFileSync(join(dist, 'content.js'), `globalThis.__LIBRARIAN_EXT = true;${TEST ? 'globalThis.__LIBRARIAN_TEST = true;' : ''}\n${body}`);
cpSync(join(ext, 'src/background.js'), join(dist, 'background.js'));
const manifest = {
  manifest_version: 3, name: 'ספרן (Librarian)', version: '0.1.0',
  description: 'סיכום מטופל בתוך הדפדפן. כלי עזר לניווט בלבד. אין שליחת מידע החוצה ואין שמירת נתוני מטופל.',
  action: { default_title: 'ספרן: סכם את המטופל הפתוח' },
  background: { service_worker: 'background.js' },
  permissions: ['activeTab', 'scripting', 'storage'],
  ...(TEST ? { host_permissions: ['http://127.0.0.1/*'] } : { optional_host_permissions: ['https://*/*', 'http://*/*'] }),
};
writeFileSync(join(dist, 'manifest.json'), JSON.stringify(manifest, null, 2));
rmSync(tmp, { recursive: true, force: true });
console.log(`built ${dist}${TEST ? ' (TEST build)' : ''}`);
