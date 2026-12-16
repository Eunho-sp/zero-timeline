import path from 'path'

import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

// 원본 vitest 설정과 같다 (e2e·커버리지 항목만 제외)
export default defineConfig({
  plugins: [react()],
  test: {
    environment: 'jsdom',
    globals: true,
    setupFiles: ['./vitest.setup.ts'],
    include: ['app/**/*.test.ts', 'app/**/*.test.tsx'],
  },
  resolve: { alias: { '@': path.resolve(__dirname, './app') } },
})
