// SPDX-FileCopyrightText: 2026 PSA_OVNCR
// SPDX-License-Identifier: Apache-2.0
// @vitest-environment jsdom
import { mount } from '@vue/test-utils'
import { afterEach, describe, expect, test, vi } from 'vitest'
import ThemeSwitcher from '../src/vue/ThemeSwitcher.vue'
import { applyTheme, DEFAULT_THEME, readTheme, THEME_KEY } from '../src/vue/theme'

afterEach(() => {
  sessionStorage.clear()
  delete document.documentElement.dataset.theme
  vi.restoreAllMocks()
})

describe('theme', () => {
  test('mặc định là Văn phòng khi chưa lưu hoặc giá trị lạ', () => {
    expect(DEFAULT_THEME).toBe('xanh')
    expect(readTheme()).toBe('xanh')
    sessionStorage.setItem(THEME_KEY, 'tim')
    expect(readTheme()).toBe('xanh')
  })

  test('applyTheme đặt data-theme và chỉ lưu khi được yêu cầu', () => {
    applyTheme('toi')
    expect(document.documentElement.dataset.theme).toBe('toi')
    expect(sessionStorage.getItem(THEME_KEY)).toBeNull()
    applyTheme('xanh', true)
    expect(sessionStorage.getItem(THEME_KEY)).toBe('xanh')
    expect(readTheme()).toBe('xanh')
  })

  test('sessionStorage bị chặn thì vẫn đổi được trong phiên', () => {
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => { throw new Error('blocked') })
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw new Error('blocked') })
    expect(readTheme()).toBe('xanh')
    expect(applyTheme('toi', true)).toBe('toi')
    expect(document.documentElement.dataset.theme).toBe('toi')
  })

  test('ThemeSwitcher áp giao diện đã lưu và đổi khi chọn', async () => {
    sessionStorage.setItem(THEME_KEY, 'hong')
    const w = mount(ThemeSwitcher)
    expect(document.documentElement.dataset.theme).toBe('hong')
    expect(w.find('legend').text()).toBe('Giao diện')
    const radios = w.findAll('input[type=radio]')
    expect(radios.map((r) => (r.element as HTMLInputElement).value)).toEqual(['xanh', 'hong', 'den', 'toi'])
    expect((radios[1]!.element as HTMLInputElement).checked).toBe(true)
    await radios[2]!.setValue(true)
    expect(document.documentElement.dataset.theme).toBe('den')
    await radios[3]!.setValue(true)
    expect(document.documentElement.dataset.theme).toBe('toi')
    expect(sessionStorage.getItem(THEME_KEY)).toBe('toi')
  })
})
