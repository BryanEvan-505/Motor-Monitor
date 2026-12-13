import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  // Some CommonJS chart dependencies (e.g. has-hover used by plotly.js)
  // read `global.matchMedia` directly instead of `globalThis`.
  define: {
    global: 'globalThis',
  },
  // Vite 8's Rolldown dep optimizer does not automatically inherit top-level `define`,
  // so apply the same replacement to pre-bundled dependencies used in `vite dev`.
  optimizeDeps: {
    rolldownOptions: {
      transform: {
        define: {
          global: 'globalThis',
        },
      },
    },
  },
})
