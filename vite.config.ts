import { defineConfig } from 'vite'
import { svelte } from '@sveltejs/vite-plugin-svelte'
import tailwindcss from '@tailwindcss/vite'

export default defineConfig({
  plugins: [tailwindcss(), svelte()],
  clearScreen: false,
  worker: {
    format: 'es',
  },
  server: {
    port: 5173,
    strictPort: true,
  },
})
