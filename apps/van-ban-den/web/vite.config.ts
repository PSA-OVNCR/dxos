// SPDX-FileCopyrightText: 2026 PSA_OVNCR
// SPDX-License-Identifier: Apache-2.0
import vue from '@vitejs/plugin-vue'
import { defineConfig } from 'vitest/config'

// Caddy phục vụ ứng dụng ở /apps/van-ban-den/ (cùng origin với API nên không cần CORS).
export default defineConfig({
  base: '/apps/van-ban-den/',
  plugins: [vue()],
  test: { include: ['test/**/*.test.ts'] },
})
