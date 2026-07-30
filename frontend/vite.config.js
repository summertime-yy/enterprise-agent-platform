import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    port: 3000,
    proxy: {
      '/api': {
        target: 'http://localhost:8080',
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
