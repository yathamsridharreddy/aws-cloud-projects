import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// The Flask API runs separately (`python -m backend.app`). In development the
// dev server proxies /api to it so the browser only ever talks to one origin,
// which keeps the session cookie simple.
const apiTarget = process.env.API_TARGET || 'http://127.0.0.1:8000';
const proxy = { '/api': { target: apiTarget, changeOrigin: false } };

export default defineConfig({
  plugins: [react()],
  server: { host: '0.0.0.0', port: 5173, allowedHosts: true, proxy },
  preview: { host: '0.0.0.0', port: 4173, allowedHosts: true, proxy },
});
