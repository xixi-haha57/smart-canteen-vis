import vue from '@vitejs/plugin-vue'
import { fileURLToPath } from 'node:url'
import { defineConfig, loadEnv } from 'vite'

export default defineConfig(({ mode }) => ({
  base: loadEnv(mode, process.cwd(), '').CANTEEN_BASE || (mode === 'production' ? '/smart-canteen-vis/' : '/'),
  plugins: [vue()],
  server: {
    fs: {
      allow: [
        process.cwd(),
        fileURLToPath(new URL('../data/contract.schema.json', import.meta.url)),
        fileURLToPath(new URL('../data/zigzag.schema.json', import.meta.url)),
        fileURLToPath(new URL('../data/experiments.schema.json', import.meta.url)),
        fileURLToPath(new URL('../data/survey.schema.json', import.meta.url)),
        fileURLToPath(new URL('../tests/data/fixtures/minimal/', import.meta.url)),
      ],
    },
  },
}))
