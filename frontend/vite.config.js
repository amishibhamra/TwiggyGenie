import { defineConfig } from 'vite';

const proxy = {
  '/api/chat': { target: 'http://127.0.0.1:8082', changeOrigin: true },
  '/api': { target: 'http://127.0.0.1:8080', changeOrigin: true }
};

export default defineConfig({
  server: { proxy, strictPort: true },
  preview: { proxy, strictPort: true },
  esbuild: { jsx: 'automatic' }
});
