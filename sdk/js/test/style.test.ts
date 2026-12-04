// SPDX-FileCopyrightText: 2026 PSA_OVNCR
// SPDX-License-Identifier: Apache-2.0
// @vitest-environment jsdom
// Quy tắc của style.css mà giao diện dựa vào, đo bằng getComputedStyle trên chính tệp được phát hành.
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { afterEach, expect, test } from 'vitest'

afterEach(() => { document.head.innerHTML = ''; document.body.innerHTML = '' })

// Nhãn đậm 600 làm <strong> bên trong thành 900: Windows đổi sang Arial Black, phông không có đủ chữ tiếng Việt, nên tên
// người ở "Duyệt theo lô" bị lẫn hai phông.
test('a checkbox row in the main area has normal weight, so bold text inside it stays in the interface font', () => {
  const style = document.createElement('style')
  style.textContent = readFileSync(resolve(import.meta.dirname, '../src/style.css'), 'utf8')
  document.head.append(style)
  document.body.innerHTML = '<main class="dx-main"><label id="field">Họ tên</label><label id="row" class="dx-check"><strong>Nguyễn</strong></label></main>'
  const weight = (id: string) => getComputedStyle(document.getElementById(id)!).fontWeight
  expect(weight('field')).toBe('600')
  expect(weight('row')).toBe('400')
})
