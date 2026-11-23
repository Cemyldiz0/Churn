import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// /api/* istekleri FastAPI'ye (8000) yönlendirilir; CORS derdi olmaz.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: { '/api': { target: 'http://127.0.0.1:8000', changeOrigin: true } },
  },
})
