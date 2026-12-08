/// <reference types="vitest/config" />
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import { fileURLToPath, URL } from 'node:url';

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) },
  },
  server: {
    port: 5173,
    // aae-api (FastAPI) — start with `uv run uvicorn aae_api.main:app --port 8100`
    proxy: { '/api': { target: process.env.VITE_API_TARGET ?? 'http://localhost:8100', changeOrigin: true } },
  },
  test: {
    environment: 'jsdom',
    globals: true,
    setupFiles: './src/setupTests.ts',
    css: { modules: { classNameStrategy: 'non-scoped' } },
  },
});
