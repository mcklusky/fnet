import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

const apiTarget = process.env.VITE_API_PROXY_TARGET ?? 'http://127.0.0.1:8000'

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/api': { target: apiTarget },
      '/admin': { target: apiTarget },
      '/login': { target: apiTarget },
      '/logout': { target: apiTarget },
      '/field': { target: apiTarget },
      '/teller/receipt': { target: apiTarget },
      '/cashup': { target: apiTarget },
      '/dashboard': { target: apiTarget },
      '/static': { target: apiTarget },
    },
  },
})
