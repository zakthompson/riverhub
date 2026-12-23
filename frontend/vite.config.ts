import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// The backend refuses requests from other websites, so it has to see the original host.
// Vite hides that when given just the address.
const backend = { target: 'http://localhost:8765', changeOrigin: false }

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  build: {
    // dev.html is left out on purpose: it never runs on the hub
    rollupOptions: { input: ['index.html', 'remote.html'] },
  },
  server: {
    // Lets a phone on the same network open the pages
    host: true,
    allowedHosts: ['.local'],
    // The backend serves the pages on the hub, so here it has to look as if it does.
    // "/dev/" needs its slash, or it would also catch /dev.html.
    proxy: {
      '/api': backend,
      '/dev/': backend,
      '/health': backend,
      '/ws': { ...backend, ws: true },
    },
  },
})
