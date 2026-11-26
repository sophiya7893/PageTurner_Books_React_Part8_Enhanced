import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
const projectRoot = fileURLToPath(new URL('..', import.meta.url));
export default defineConfig(({ mode }) => ({
  plugins: [react()],
  base: mode === 'production' ? '/static/react-store/' : '/',
  build: {
    outDir: resolve(projectRoot, 'static/react-store'),
    emptyOutDir: true,
    rollupOptions: { output: {
      entryFileNames: 'assets/index.js',
      chunkFileNames: 'assets/[name].js',
      assetFileNames: 'assets/index[extname]'
    } }
  },
  server: { port: 5173, proxy: { '/api': 'http://127.0.0.1:5000', '/login': 'http://127.0.0.1:5000', '/logout': 'http://127.0.0.1:5000', '/checkout': 'http://127.0.0.1:5000', '/admin': 'http://127.0.0.1:5000', '/profile': 'http://127.0.0.1:5000', '/addresses': 'http://127.0.0.1:5000', '/faq': 'http://127.0.0.1:5000', '/about': 'http://127.0.0.1:5000', '/contact': 'http://127.0.0.1:5000' } }
}));
