// Serve Vite's development middleware and real proxy table on a private fixture port.
import { writeFileSync } from 'node:fs';
import { createServer as createHttpServer } from 'node:http';
import { dirname, join } from 'node:path';
import { createServer as createViteServer } from 'vite';

const [port, readyFile] = process.argv.slice(2);
const http = createHttpServer();
const vite = await createViteServer({
  cacheDir: join(dirname(readyFile), 'vite-cache'),
  server: { middlewareMode: { server: http }, hmr: { server: http } },
  plugins: [{
    name: 'fixture-backend',
    config(config) {
      for (const route of Object.values(config.server.proxy)) {
        route.target = 'http://127.0.0.1:' + Number(port);
      }
    },
  }],
});
http.on('request', vite.middlewares);
http.listen(0, '127.0.0.1', () => {
  writeFileSync(readyFile, String(http.address().port));
});
process.stdin.resume();
process.stdin.on('end', async () => {
  http.close();
  await vite.close();
  http.closeAllConnections();
});
