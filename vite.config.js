import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  build: {
    chunkSizeWarningLimit: 700,
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (!id.includes('node_modules')) return undefined
          if (id.includes('/echarts/') || id.includes('\\echarts\\')) return 'charts'
          if (id.includes('/three/') || id.includes('\\three\\')) return 'three'
          if (id.includes('/vue/') || id.includes('\\vue\\') || id.includes('/@vue/') || id.includes('\\@vue\\')) {
            return 'vue'
          }
          return 'vendor'
        },
      },
    },
  },
  server: {
    proxy: {
      '/api': 'http://localhost:8000',
      '/ws': {
        target: 'ws://localhost:8000',
        ws: true,
      },
    },
  },
})
