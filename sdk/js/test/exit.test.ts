// SPDX-FileCopyrightText: 2026 PSA_OVNCR
// SPDX-License-Identifier: Apache-2.0
// @vitest-environment jsdom
import { afterEach, describe, expect, test } from 'vitest'
import { EXIT_KEY, rememberExit, takeExit } from '../src/vue/exit'

afterEach(() => { sessionStorage.clear() })

describe('thoát ứng dụng: đích sau khi đăng xuất', () => {
  test('ghi nhớ rồi lấy ra đúng một lần', () => {
    rememberExit('/')
    expect(sessionStorage.getItem(EXIT_KEY)).toBe('/')
    expect(takeExit()).toBe('/')
    expect(takeExit()).toBeNull()
  })

  test('chỉ nhận đường dẫn cùng origin', () => {
    for (const bad of ['//evil.example/', 'https://evil.example/', 'javascript:alert(1)', '', `/${String.fromCharCode(92)}evil.example`]) {
      rememberExit(bad)
      expect(sessionStorage.getItem(EXIT_KEY)).toBeNull()
      sessionStorage.setItem(EXIT_KEY, bad) // giá trị lạ do nơi khác ghi vào cũng bị bỏ
      expect(takeExit()).toBeNull()
      expect(sessionStorage.getItem(EXIT_KEY)).toBeNull()
    }
  })
})
