// SPDX-FileCopyrightText: 2026 PSA_OVNCR
// SPDX-License-Identifier: Apache-2.0
// @vitest-environment jsdom
// Ứng dụng C 1.1.0: xác thực văn bản điện tử đến bằng cổng đối soát (Nghị định 30/2020, Điều 21 khoản 2 điểm a), sổ
// đăng ký văn bản đến (Điều 22), và lãnh đạo thấy phân phối văn thư đề xuất (Điều 23 khoản 4).
import { flushPromises, mount } from '@vue/test-utils'
import type { DxosAuth, ManifestView } from 'dxos-sdk-js'
import { att, fakeClient, rec, task, type FakeClient } from 'dxos-sdk-js/testing'
import { createLoginGuard, createSession, SESSION_KEY } from 'dxos-sdk-js/vue'
import { describe, expect, test, vi } from 'vitest'
import { createMemoryHistory } from 'vue-router'
import App from '../src/App.vue'
import { LINK_FIELD, parseSealRef } from '../src/doiSoat'
import { makeRouter } from '../src/router'
import { AI_NOTE, APP, COL } from '../src/session'
import { registerRows } from '../src/status'
import manifestView from './fixtures/manifest-view.json'

const VIEW = manifestView as unknown as ManifestView
const SEAL = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'
const SHA = 'b'.repeat(64)

class Memory {
  private readonly m = new Map<string, string>()
  getItem(k: string): string | null { return this.m.get(k) ?? null }
  setItem(k: string, v: string): void { this.m.set(k, v) }
  removeItem(k: string): void { this.m.delete(k) }
}

async function mountApp(roles: string[], client: FakeClient, route: string) {
  const auth = {
    init: vi.fn(async () => true), login: vi.fn(async () => {}), logout: vi.fn(async () => {}),
    token: async () => 'tok', profile: () => ({ username: 'u', name: 'Trần Thị Bình' }),
    roles: () => roles.map((r) => `app:${APP}:${r}`),
  } as unknown as DxosAuth
  const guard = createLoginGuard(auth, { marker: 'test', storage: new Memory() })
  const session = createSession({ app: APP, auth, client, guard })
  const router = makeRouter(createMemoryHistory())
  await router.push(route)
  const w = mount(App, { global: { plugins: [router], provide: { [SESSION_KEY as symbol]: session } } })
  await flushPromises()
  return w
}

const sealView = (over: Record<string, unknown> = {}) => JSON.stringify({
  seal_id: SEAL, status: 'VALID', app_id: 'phong-ho-so', issued_at: '2026-11-27T03:00:00Z',
  public_fields: { so_hieu: '01/QĐ-SM', trich_yeu: 'Ban hành quy chế chi tiêu' }, require_file: true, attachments_count: 1,
  signature_valid: true, inclusion: { leaf_index: 3, tree_size: 9, verified: true, anchored: null },
  issuer: { name: 'Công ty TNHH Sao Mai', id: 'sao-mai' }, public_labels: { so_hieu: 'Số, ký hiệu', trich_yeu: 'Trích yếu' },
  ...over,
})

const withLink = (link: string) => rec({ id: 'r1', app_id: APP, collection: COL, data: {
  so_den: '4/VBĐ', co_quan_ban_hanh: 'Công ty TNHH Sao Mai', so_ky_hieu: '01/QĐ-SM', [LINK_FIELD]: link } })

describe('parseSealRef', () => {
  const here = 'https://dxos.example.vn'
  test('accepts a bare seal id or a verify link, local or https elsewhere', () => {
    expect(parseSealRef(` ${SEAL} `, here)).toEqual({ sealId: SEAL, url: `${here}/apps/verify/#${SEAL}`, host: 'dxos.example.vn', local: true })
    expect(parseSealRef(`${here}/apps/verify/#${SEAL}`, here)?.local).toBe(true)
    expect(parseSealRef(`https://dxos.khac.vn/apps/verify/#${SEAL}`, here)).toMatchObject({ host: 'dxos.khac.vn', local: false })
  })
  test('rejects anything that is not a verify page of a DX-OS server', () => {
    for (const bad of ['abc', `http://dxos.khac.vn/apps/verify/#${SEAL}`, `https://dxos.khac.vn/apps/verify/?x=1#${SEAL}`,
      `https://u:p@dxos.khac.vn/apps/verify/#${SEAL}`, `https://dxos.khac.vn/evil/#${SEAL}`, `https://dxos.khac.vn/apps/verify/#abc`,
      `javascript:alert(1)//${SEAL}`]) {
      expect(parseSealRef(bad, here), bad).toBeNull()
    }
  })
})

describe('xác thực văn bản đến', () => {
  test('a file that is in the sender seal shows "Khớp" with the issuer and public fields', async () => {
    const client = fakeClient({ manifest: VIEW, get: withLink(`${location.origin}/apps/verify/#${SEAL}`),
      attachments: [att({ sha256: SHA })], publicSeal: { status: 200, text: sealView() }, checkHash: { match: true } })
    const w = await mountApp(['van_thu'], client, '/ho-so/r1')
    expect(client.checkHash).toHaveBeenCalledWith(SEAL, SHA)
    const box = w.find('.dx-incoming')
    expect(box.attributes('data-tone')).toBe('ok')
    expect(box.text()).toContain('Khớp')
    expect(box.text()).toContain('Công ty TNHH Sao Mai')
    expect(box.text()).toContain('01/QĐ-SM')
  })

  test('a different file is "Không khớp" and says not to submit', async () => {
    const client = fakeClient({ manifest: VIEW, get: withLink(SEAL), attachments: [att({ sha256: SHA })],
      publicSeal: { status: 200, text: sealView() }, checkHash: { match: false } })
    const w = await mountApp(['van_thu'], client, '/ho-so/r1')
    const box = w.find('.dx-incoming')
    expect(box.attributes('data-tone')).toBe('bad')
    expect(box.text()).toContain('Không khớp')
    expect(box.text()).toContain('Điều 21 khoản 2 điểm b')
  })

  test('a revoked seal or a failed server check is never shown as a match', async () => {
    for (const [view, word] of [[sealView({ status: 'REVOKED' }), 'thu hồi'], [sealView({ signature_valid: 'true' }), 'không đạt']] as const) {
      const client = fakeClient({ manifest: VIEW, get: withLink(SEAL), attachments: [att({ sha256: SHA })],
        publicSeal: { status: 200, text: view }, checkHash: { match: true } })
      const w = await mountApp(['van_thu'], client, '/ho-so/r1')
      expect(w.find('.dx-incoming').attributes('data-tone')).toBe('bad')
      expect(w.find('.dx-incoming').text()).toContain(word)
      expect(client.checkHash).not.toHaveBeenCalled()
    }
  })

  test('a seal of another server is not fetched: the clerk gets a link to that verify page', async () => {
    const client = fakeClient({ manifest: VIEW, get: withLink(`https://dxos.khac.vn/apps/verify/#${SEAL}`), attachments: [att()] })
    const w = await mountApp(['van_thu'], client, '/ho-so/r1')
    expect(client.publicSeal).not.toHaveBeenCalled()
    const a = w.find('.dx-incoming a')
    expect(a.attributes('href')).toBe(`https://dxos.khac.vn/apps/verify/#${SEAL}`)
    expect(a.attributes('rel')).toBe('noopener noreferrer')
    expect(w.find('.dx-incoming').text()).toContain('dxos.khac.vn')
  })
})

describe('sổ đăng ký văn bản đến', () => {
  test('rows are newest year first then by number, AI drafts say so, dates are Vietnamese', () => {
    const rows = registerRows([
      rec({ id: 'a', data: { so_den: '2/VBĐ', han_giai_quyet: '2026-12-05' }, created_at: '2026-11-27T02:00:00Z' }),
      rec({ id: 'b', data: { so_den: '10/VBĐ' }, created_at: '2026-11-28T02:00:00Z' }),
      rec({ id: 'c', data: { so_den: '1/VBĐ', [AI_NOTE]: 'đề xuất' }, created_at: '2026-11-27T01:00:00Z' }),
      rec({ id: 'd', data: { so_den: '1/VBĐ' }, created_at: '2027-01-02T01:00:00Z' }),
      rec({ id: 'e', data: {} }),
    ])
    expect(rows.map((r) => `${r.nam}:${r.so_den}`)).toEqual(['2027:1/VBĐ', '2026:1/VBĐ', '2026:2/VBĐ', '2026:10/VBĐ'])
    expect(rows[1]!.trang_thai).toBe('Nháp (trợ lý AI tạo, chưa xác nhận)')
    expect(rows[2]!.ngay_den).toBe('27/11/2026')
    expect(rows[2]!.cells.at(-1)).toBe('05/12/2026')
  })

  test('the register page lists every received document with the manifest labels', async () => {
    const client = fakeClient({ manifest: VIEW, listAll: [withLink(SEAL)] })
    const w = await mountApp(['van_thu'], client, '/so-den')
    const heads = w.findAll('th').map((th) => th.text())
    expect(heads).toEqual(['Số đến', 'Ngày đến', 'Cơ quan ban hành', 'Số, ký hiệu văn bản', 'Ngày văn bản', 'Trích yếu nội dung',
      'Đơn vị hoặc người nhận', 'Hạn giải quyết', 'Trạng thái'])
    expect(w.find('tbody tr').text()).toContain('4/VBĐ')
  })
})

test('the leader sees the proposed recipient and deadline and can open the record', async () => {
  const running = rec({ id: 'r1', app_id: APP, collection: COL, wf_state: 'running', data: {
    so_den: '4/VBĐ', trich_yeu: 'Ban hành quy chế', co_quan_ban_hanh: 'Công ty TNHH Sao Mai', don_vi_nhan: 'Phòng Hành chính',
    han_giai_quyet: '2026-12-05' } })
  const t = task({ task_key: 'chi_dao', record_id: 'r1', collection: COL })
  const w = await mountApp(['lanh_dao'], fakeClient({ manifest: VIEW, tasks: [[t]], get: running }), '/chi-dao')
  const item = w.find('.dx-tasks li')
  expect(item.text()).toContain('Giao: Phòng Hành chính')
  expect(item.text()).toContain('Hạn: 05/12/2026')
  expect(item.find('a').attributes('href')).toBe('/ho-so/r1')
})

test('the form follows the manifest order even though the core serves keys sorted by length (JSONB)', async () => {
  const fields = VIEW.collections[COL]!.fields
  const byLength = Object.fromEntries(Object.entries(fields).sort(([a], [b]) => a.length - b.length || a.localeCompare(b)))
  const view = { ...VIEW, collections: { [COL]: { ...VIEW.collections[COL]!, fields: byLength } } } as ManifestView
  const w = await mountApp(['van_thu'], fakeClient({ manifest: view, get: withLink(SEAL), attachments: [] }), '/ho-so/r1')
  const names = w.findAll('form input').map((i) => i.attributes('name')).filter((n) => n && n in fields)
  expect(names).toEqual(['co_quan_ban_hanh', 'so_ky_hieu', 'ngay_van_ban', 'trich_yeu', LINK_FIELD, 'don_vi_nhan', 'han_giai_quyet'])
})
