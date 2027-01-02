// Analyze the locked build in memory. Keep the production Vite configuration intact.
import { execFileSync } from 'node:child_process';
import { readFileSync, writeFileSync } from 'node:fs';
import { basename, relative, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { gzipSync } from 'node:zlib';

const dir = fileURLToPath(new URL('.', import.meta.url));
const root = resolve(dir, '../../..');
const front = resolve(root, 'os_frontend');
const viteEntry = resolve(front, 'node_modules/vite/dist/node/index.js');
const { build } = await import(pathToFileURL(viteEntry).href);
const result = await build({ root: front, logLevel: 'error', build: { write: false } });
const chunks = [];

for (const item of result.output) {
  if (!/\.(js|css)$/.test(item.fileName)) continue;

  const content = Buffer.from(item.type === 'chunk' ? item.code : item.source);
  if (!content.equals(readFileSync(resolve(front, 'dist', item.fileName)))) {
    throw new Error('Production bytes differ. Rebuild the frontend first.');
  }

  const groups = {};
  const modules = [];
  for (const [moduleId, data] of Object.entries(item.modules ?? {})) {
    const path = moduleId.replaceAll('\\', '/');
    const dependency = path.split('/node_modules/')[1];
    const group = dependency ? dependency.split('/')[0] : 'application / Vite';
    groups[group] = (groups[group] ?? 0) + data.renderedLength;
    modules.push({ name: basename(path), rendered_chars: data.renderedLength });
  }

  modules.sort((a, b) => b.rendered_chars - a.rendered_chars);
  chunks.push({
    file: item.fileName,
    bytes: content.length,
    gzip: gzipSync(content).length,
    entry: item.isEntry ?? false,
    dynamic_imports: item.dynamicImports ?? [],
    rendered_chars: groups,
    largest_modules: modules.slice(0, 5),
  });
}

function git(...args) {
  return execFileSync('git', ['-C', root, ...args], { encoding: 'utf8' }).trim();
}

const cssSources = git('ls-files', 'os_frontend/*.css').split('\n').filter(Boolean).map(path => {
  const file = resolve(root, path);
  return { source: relative(front, file).replaceAll('\\', '/'), bytes: readFileSync(file).length };
});

const status = git('status', '--porcelain');
const report = {
  metadata: {
    utc: new Date().toISOString(),
    revision: git('rev-parse', 'HEAD'),
    working_tree: { status_entries: status.split(/\r?\n/).filter(Boolean).length },
    node: process.version,
  },
  chunks,
  css_sources: cssSources,
};
writeFileSync(resolve(dir, 'bundle.json'), JSON.stringify(report, null, 2) + '\n');
