// SPDX-FileCopyrightText: 2026 PSA_OVNCR
// SPDX-License-Identifier: Apache-2.0
// Tệp công bố khóa dxos-issuer/1: cùng các trường hợp với witness/tests/test_issuer.py.
import { describe, expect, it, vi } from 'vitest'
import { checkIssuer, fetchIssuer, issuerUrl, normalizeDomain } from '../src/proof/issuer'

const KEY = 'B'.repeat(43) + '='
const doc = (over: Record<string, unknown> = {}) => ({
  format: 'dxos-issuer/1', name: 'Công ty TNHH Sao Mai', domain: 'saomai.vn', servers: ['https://dxos.saomai.vn'],
  anchor_repo: null, seal_keys: [{ version: 1, public_key: KEY }], ...over,
})
const check = (d: unknown, domain = 'saomai.vn', key = KEY) => checkIssuer(d, { domain, sealKeyVersion: 1, sealPublicKey: key })

describe('checkIssuer', () => {
  it('khóa có trong tệp của đúng tên miền → đạt, kèm tên tổ chức', () => {
    expect(check(doc())).toEqual({ ok: true, code: null, name: 'Công ty TNHH Sao Mai' })
    expect(check(doc({ domain: 'SaoMai.VN.' }), ' saomai.vn ').ok).toBe(true)
  })
  it.each([
    [{ format: 'dxos-issuer/2' }, 'ISSUER_FORMAT'],
    [{ domain: 'saomai-vn.com' }, 'ISSUER_DOMAIN'],
    [{ seal_keys: [] }, 'ISSUER_KEY_NOT_LISTED'],
    [{ seal_keys: [{ version: 2, public_key: KEY }] }, 'ISSUER_KEY_NOT_LISTED'],
    [{ seal_keys: [{ version: true, public_key: KEY }] }, 'ISSUER_KEY_NOT_LISTED'],
    [{ seal_keys: 'x' }, 'ISSUER_KEY_NOT_LISTED'],
  ])('%j → %s', (over, code) => {
    expect(check(doc(over)).code).toBe(code)
  })
  it('máy chủ giả có khóa riêng: tên miền thật không công bố khóa đó', () => {
    expect(check(doc(), 'saomai.vn', 'A'.repeat(43) + '=').code).toBe('ISSUER_KEY_NOT_LISTED')
  })
})

describe('tên miền và tải tệp', () => {
  it('chỉ nhận tên miền trần', () => {
    expect(normalizeDomain(' SaoMai.VN. ')).toBe('saomai.vn')
    expect(issuerUrl('saomai.vn')).toBe('https://saomai.vn/.well-known/dxos-issuer.json')
    for (const bad of ['https://saomai.vn', 'saomai', 'saomai.vn/x', '-a.vn', 'a..vn', '', 1]) expect(normalizeDomain(bad)).toBeNull()
  })
  it('không theo chuyển hướng, chặn tệp lớn và khóa trùng', async () => {
    const f = vi.fn(async (_u: RequestInfo | URL, init?: RequestInit) => {
      expect(init?.redirect).toBe('error')
      return new Response(JSON.stringify(doc()), { status: 200 })
    })
    expect(check(await fetchIssuer('saomai.vn', f as unknown as typeof fetch)).ok).toBe(true)
    expect(f.mock.calls[0]![0]).toBe('https://saomai.vn/.well-known/dxos-issuer.json')
    const big = async () => new Response('{' + ' '.repeat(70000) + '}')
    await expect(fetchIssuer('saomai.vn', big as unknown as typeof fetch)).rejects.toThrow()
    const dup = async () => new Response('{"format":"a","format":"b"}')
    await expect(fetchIssuer('saomai.vn', dup as unknown as typeof fetch)).rejects.toThrow()
    const nf = async () => new Response('', { status: 404 })
    await expect(fetchIssuer('saomai.vn', nf as unknown as typeof fetch)).rejects.toThrow('HTTP 404')
    await expect(fetchIssuer('https://x.vn')).rejects.toThrow()
  })
})
