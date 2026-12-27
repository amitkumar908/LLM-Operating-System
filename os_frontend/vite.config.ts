import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    host: '127.0.0.1',
    strictPort: true,
    proxy: {
      '/task-history': { target: 'http://127.0.0.1:8000', changeOrigin: true },
      '/settings': { target: 'http://127.0.0.1:8000', changeOrigin: true },
      '/permissions': { target: 'http://127.0.0.1:8000', changeOrigin: true },
      '/conversations': { target: 'http://127.0.0.1:8000', changeOrigin: true },
      '/runs': { target: 'http://127.0.0.1:8000', changeOrigin: true },
      '/library': { target: 'http://127.0.0.1:8000', changeOrigin: true },
      '/session': { target: 'http://127.0.0.1:8000', changeOrigin: true },
      '/actions': { target: 'http://127.0.0.1:8000', changeOrigin: true },
      '/audit': { target: 'http://127.0.0.1:8000', changeOrigin: true },
      '/execute': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/health': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/auth': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/config': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/workspace': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
    },
  },
});
