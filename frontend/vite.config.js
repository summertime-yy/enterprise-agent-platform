import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    port: 3000,
    proxy: {
      '/api': {
        target: process.env.VITE_API_BASE_URL || 'http://127.0.0.1:8090',
        changeOrigin: true,
        // SSE需要这些配置
        ws: false,
        headers: {
          Connection: 'keep-alive',
        },
      }
    }
  }
})
