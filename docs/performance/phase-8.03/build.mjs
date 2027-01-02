// Build disjoint, directly servable Vite outputs so an A/B run never swaps live assets.
import { createHash } from 'node:crypto';
import { execFileSync } from 'node:child_process';
import { readFileSync, writeFileSync } from 'node:fs';
import { resolve, basename } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { gzipSync } from 'node:zlib';

const here = fileURLToPath(new URL('.', import.meta.url));
const root = resolve(here, '../../..');
const front = resolve(root, 'os_frontend');
const arm = process.argv[2];
if (!['baseline', 'candidate'].includes(arm)) throw Error('Expected baseline or candidate');
const outDir = resolve(root, '.dist/phase-8.03', arm);
const { build } = await import(pathToFileURL(resolve(front, 'node_modules/vite/dist/node/index.js')));
// Read the two pre-experiment modules from Git without changing the user's checkout.
const checkpoint = '352747780fe7b05505c665f729536e5b795ddc22';
const original = new Map(['AppShell.tsx', 'Window.tsx'].map(name => {
  const path = 'os_frontend/src/components/' + name;
  return [resolve(root, path).replaceAll('\\', '/'), path];
}));
const baselineSources = {name:'phase-803-checkpoint', enforce:'pre', load(id) {
  const path = original.get(id.replaceAll('\\', '/'));
  if (path) return execFileSync('git',['show',checkpoint+':'+path],{cwd:root,encoding:'utf8'});
}};
const result = await build({root:front, logLevel:'warn', plugins:arm==='baseline'?[baselineSources]:[],
  build:{outDir, emptyOutDir:false}});
const chunks = [];
for (const asset of result.output) {
  if (!/\.(css|js)$/.test(asset.fileName)) continue;
  const bytes = readFileSync(resolve(outDir, asset.fileName));
  const groups = {};
  const modules = [];
  for (const [id, m] of Object.entries(asset.modules ?? {})) {
    const path = id.replaceAll('\\','/');
    const group = path.split('/node_modules/')[1]?.split('/')[0] ?? 'application/Vite';
    groups[group] = (groups[group] ?? 0) + m.renderedLength;
    modules.push({name:basename(path), rendered:m.renderedLength});
  }
  chunks.push({file:asset.fileName, entry:!!asset.isEntry, bytes:bytes.length,
    gzip9:gzipSync(bytes,{level:9}).length, sha256:createHash('sha256').update(bytes).digest('hex'),
    imports:asset.imports ?? [], dynamic:asset.dynamicImports ?? [], groups, modules});
}
writeFileSync(resolve(here, arm+'-bundle.json'), JSON.stringify({revision:execFileSync('git',['rev-parse','HEAD'],{cwd:root,encoding:'utf8'}).trim(),node:process.version,utc:new Date().toISOString(),chunks},null,2)+'\n');
