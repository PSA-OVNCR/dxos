// SPDX-FileCopyrightText: 2026 PSA_OVNCR
// SPDX-License-Identifier: Apache-2.0
// Dòng "tên miền tổ chức" trên cổng đối soát: chỉ thông tin thêm, nói rõ là tên miền do máy chủ khai.
import { describe, expect, test } from 'vitest'
import { checkIssuerDomain, issuerLine } from '../src/issuer'

const KEY = 'B'.repeat(43) + '='
const bundle = { seal_key: { version: 1, public_key: KEY } }
const file = (keys: unknown[]) => JSON.stringify({ format: 'dxos-issuer/1', name: 'Công ty TNHH Sao Mai', domain: 'saomai.vn', seal_keys: keys })
const serve = (body: string, status = 200) => (async () => new Response(body, { status })) as unknown as typeof fetch
const never = (() => { throw new Error('không được gọi mạng') }) as unknown as typeof fetch
const ORIGIN = 'https://saomai.vn'

describe('checkIssuerDomain', () => {
  test('máy chủ không khai tên miền → none, không gọi mạng', async () => {
    const v = await checkIssuerDomain({ issuer_domain: null }, bundle, ORIGIN, never)
    expect(v.state).toBe('none')
    expect(issuerLine(v).text).toContain('do máy chủ tự khai')
  })
  test('tên miền công bố đúng khóa → ok', async () => {
    const v = await checkIssuerDomain({ issuer_domain: 'saomai.vn' }, bundle, ORIGIN, serve(file([{ version: 1, public_key: KEY }])))
    expect(v).toEqual({ state: 'ok', domain: 'saomai.vn', name: 'Công ty TNHH Sao Mai' })
    expect(issuerLine(v)).toMatchObject({ tone: 'ok' })
  })
  test('tên miền không công bố khóa này → not-listed, câu cảnh báo', async () => {
    const v = await checkIssuerDomain({ issuer_domain: 'saomai.vn' }, bundle, ORIGIN, serve(file([{ version: 1, public_key: 'A'.repeat(43) + '=' }])))
    expect(v.state).toBe('not-listed')
    expect(issuerLine(v)).toMatchObject({ tone: 'bad' })
    expect(issuerLine(v).text).toContain('KHÔNG công bố')
  })
  test('không đọc được tệp (mạng, CSP, 404) → unreachable, không kết luận', async () => {
    expect((await checkIssuerDomain({ issuer_domain: 'saomai.vn' }, bundle, ORIGIN, serve('', 404))).state).toBe('unreachable')
    const csp = (async () => { throw new TypeError('Failed to fetch') }) as unknown as typeof fetch
    const v = await checkIssuerDomain({ issuer_domain: 'saomai.vn' }, bundle, ORIGIN, csp)
    expect(v.state).toBe('unreachable')
    expect(issuerLine(v).tone).toBe('warn')
  })
  test('tên miền sai dạng do máy chủ khai → coi như không khai', async () => {
    expect((await checkIssuerDomain({ issuer_domain: 'https://saomai.vn' }, bundle, ORIGIN, never)).state).toBe('none')
  })
  test('bản dựng không được phép đọc tên miền đó (CSP) → not-checked, không gọi mạng', async () => {
    for (const allowed of ['', 'https://khac.vn', 'http://saomai.vn']) {
      const v = await checkIssuerDomain({ issuer_domain: 'saomai.vn' }, bundle, allowed, never)
      expect(v.state).toBe('not-checked')
      expect(issuerLine(v).text).toContain('chưa được cấu hình')
    }
    expect((await checkIssuerDomain({ issuer_domain: 'saomai.vn' }, bundle, 'https://SaoMai.vn/',
      serve(file([{ version: 1, public_key: KEY }])))).state).toBe('ok')
  })
})
