import tailwindcss from '@tailwindcss/vite'
import vue from '@vitejs/plugin-vue'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [vue(), tailwindcss()],
  server: {
    proxy: {
      '/api/catalog': {
        target: 'http://localhost:8001',
        rewrite: (path) => path.replace(/^\/api\/catalog/, ''),
      },
      '/api/waitlist': {
        target: 'http://localhost:8003',
        rewrite: (path) => path.replace(/^\/api\/waitlist/, ''),
      },
      '/api/analytics': {
        target: 'http://localhost:8004',
        rewrite: (path) => path.replace(/^\/api\/analytics/, ''),
      },
      '/api/webhooks': {
        target: 'http://localhost:8008',
        rewrite: (path) => path.replace(/^\/api\/webhooks/, ''),
      },
      '/api/audit': {
        target: 'http://localhost:8007',
        rewrite: (path) => path.replace(/^\/api\/audit/, ''),
      },
      '/api/assistant': {
        target: 'http://localhost:8006',
        rewrite: (path) => path.replace(/^\/api\/assistant/, ''),
      },
      '/api/billing': {
        target: 'http://localhost:8009',
        rewrite: (path) => path.replace(/^\/api\/billing/, ''),
      },
      '/api/booking': {
        target: 'http://localhost:8002',
        rewrite: (path) => path.replace(/^\/api\/booking/, ''),
      },
    },
  },
})
