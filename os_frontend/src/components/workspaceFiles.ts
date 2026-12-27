const TEXT_EXTS = new Set([
  '.md', '.txt', '.json', '.py', '.yaml', '.yml',
  '.log', '.sh', '.toml', '.html', '.css', '.ts',
  '.js', '.tsx', '.jsx', '.env', '.cfg', '.ini',
]);

export function getExt(name: string) {
  const i = name.lastIndexOf('.');
  return i >= 0 ? name.slice(i).toLowerCase() : '';
}

export function isTextPath(path: string) {
  return TEXT_EXTS.has(getExt(path.split('/').pop() ?? ''));
}
