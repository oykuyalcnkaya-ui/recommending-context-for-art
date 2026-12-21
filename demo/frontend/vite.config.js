import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

// In `npm run dev` the app calls /api/..., which Vite forwards to the FastAPI backend.
// Same origin for the browser, so no CORS or localhost/IPv6 problems. Change the target with BAGLAM_API.
const API_TARGET = process.env.BAGLAM_API ?? 'http://127.0.0.1:8000'

export default defineConfig({
  base: './',
  plugins: [react(), tailwindcss()],
  server: {
    proxy: { '/api': { target: API_TARGET, changeOrigin: true, rewrite: (p) => p.replace(/^\/api/, '') } },
  },
})
