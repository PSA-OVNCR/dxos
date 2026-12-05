// SPDX-FileCopyrightText: 2026 PSA_OVNCR
// SPDX-License-Identifier: Apache-2.0
// @vitest-environment jsdom
// Ứng dụng C "Tiếp nhận văn bản đến" (docs/tac-tu-ai.md): đề xuất của trợ lý AI hiện rõ là chưa được người xác nhận,
// văn thư phải lưu (xác nhận) trước khi trình, lưu thì xóa ghi chú của trợ lý, lãnh đạo chỉ đạo từ hộp việc.
import { flushPromises, mount } from '@vue/test-utils'
import type { AttachmentPii, DxosAuth, DxRecord, ManifestView } from 'dxos-sdk-js'
import { att, fakeClient, problem, rec, task, type FakeClient } from 'dxos-sdk-js/testing'
import { createLoginGuard, createSession, SESSION_KEY } from 'dxos-sdk-js/vue'
import { afterEach, describe, expect, test, vi } from 'vitest'
import { createMemoryHistory } from 'vue-router'
import App from '../src/App.vue'
import { makeRouter } from '../src/router'
import { AI_NOTE, APP, COL } from '../src/session'
import manifestView from './fixtures/manifest-view.json'

const VIEW = manifestView as unknown as ManifestView
const NOTE = 'Đề xuất tự động của trợ lý AI (gemma4:e4b, 27/11/2026 12:00) từ chữ đã che dữ liệu cá nhân; chưa được người xác nhận.'

class Memory {
  private readonly m = new Map<string, string>()
  getItem(k: string): string | null { return this.m.get(k) ?? null }
  setItem(k: string, v: string): void { this.m.set(k, v) }
  removeItem(k: string): void { this.m.delete(k) }
}

async function mountApp(roles: string[], client: FakeClient, route = '/') {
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

const draft = rec({ id: 'r1', app_id: APP, collection: COL, data: {
  so_den: '1/VBĐ', co_quan_ban_hanh: 'UBND phường Hòa Bình', so_ky_hieu: '125/UBND-VP', trich_yeu: 'Đề nghị cung cấp hồ sơ',
  [AI_NOTE]: NOTE } })

describe('van-ban-den web', () => {
  test('the list marks drafts made by the AI assistant and never shows the note as a column', async () => {
    const human = rec({ id: 'r2', app_id: APP, collection: COL, data: { so_den: '2/VBĐ' }, wf_state: 'running' })
    const w = await mountApp(['van_thu'], fakeClient({ manifest: VIEW, listAll: [draft, human] }))
    const rows = w.findAll('tbody tr')
    expect(rows).toHaveLength(2)
    expect(rows[0]!.attributes('data-ai')).toBe('')
    expect(rows[0]!.text()).toContain('Đề xuất của trợ lý AI')
    expect(rows[1]!.attributes('data-ai')).toBeUndefined()
    expect(rows[1]!.text()).toContain('Chờ lãnh đạo chỉ đạo')
    expect(w.findAll('th').map((th) => th.text())).not.toContain(VIEW.collections[COL]!.fields[AI_NOTE]!.label)
  })

  test('an AI draft warns, cannot be submitted before a person saves it, and saving clears the AI note', async () => {
    const confirmed = { ...draft, version: 2, data: { ...draft.data, [AI_NOTE]: '', don_vi_nhan: 'Phòng Kế toán' } }
    const client = fakeClient({ manifest: VIEW, get: [draft, confirmed, confirmed], attachments: [att()],
      patch: confirmed, start: { ...confirmed, wf_state: 'running' } })
    const w = await mountApp(['van_thu'], client, '/ho-so/r1')
    expect(w.find('.dx-ai-note').text()).toContain('chưa được người xác nhận')
    const submit = w.findAll('button').find((b) => b.text() === 'Trình lãnh đạo')!
    expect(submit.attributes('disabled')).toBeDefined()
    expect(w.find(`input[name="${AI_NOTE}"]`).exists()).toBe(false)
    await w.find('form').trigger('submit')
    await flushPromises()
    expect(client.patch).toHaveBeenCalledTimes(1)
    expect(client.patch.mock.calls[0]![3]).toMatchObject({ [AI_NOTE]: '' })
    expect(w.find('.dx-ai-note').exists()).toBe(false)
    const enabled = w.findAll('button').find((b) => b.text() === 'Trình lãnh đạo')!
    expect(enabled.attributes('disabled')).toBeUndefined()
    await enabled.trigger('click')
    await flushPromises()
    expect(client.start).toHaveBeenCalledWith(APP, COL, 'r1')
  })

  test('the leader sees the task with the summary and decides from the manifest decisions', async () => {
    const running = { ...draft, wf_state: 'running', data: { ...draft.data, [AI_NOTE]: '' } }
    const t = task({ task_key: 'chi_dao', record_id: 'r1', collection: COL })
    const client = fakeClient({ manifest: VIEW, tasks: [[t], []], get: running, complete: undefined as never })
    const w = await mountApp(['lanh_dao'], client, '/chi-dao')
    expect(w.text()).toContain('Đề nghị cung cấp hồ sơ')
    const buttons = w.findAll('.dx-tasks button').map((b) => b.text())
    expect(buttons).toEqual(['Đồng ý vào sổ', 'Trả lại'])
    await w.findAll('.dx-tasks button')[0]!.trigger('click')
    await flushPromises()
    expect(client.complete).toHaveBeenCalledWith(APP, t, 'approve')
  })
})

describe('document files', () => {
  const SHA = 'd'.repeat(64)
  const found: AttachmentPii = { status: 'DONE', findings: 1, counts: { CCCD: 1 }, redacted: true }
  const confirmed = { ...draft, data: { ...draft.data, [AI_NOTE]: '' } }
  const buttons = (w: Awaited<ReturnType<typeof mountApp>>) => w.findAll('.dx-pii-file button').map((b) => b.text())
  const press = async (w: Awaited<ReturnType<typeof mountApp>>, name: string) => {
    await w.findAll('.dx-pii-file button').find((b) => b.text() === name)!.trigger('click')
    await flushPromises()
  }
  /** Các tệp trình duyệt được yêu cầu lưu (tên tệp), lấy từ chính lần bấm liên kết tải. */
  function savedFiles(): string[] {
    const names: string[] = []
    Object.assign(URL, { createObjectURL: () => 'blob:dxos-1', revokeObjectURL: () => {} })
    vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function (this: HTMLAnchorElement) { names.push(this.download) })
    return names
  }
  afterEach(() => { vi.restoreAllMocks() })

  test('"Tải bản che" saves the redacted copy under the incoming number', async () => {
    const saved = savedFiles()
    const client = fakeClient({ manifest: VIEW, get: confirmed, attachments: [att({ sha256: SHA, pii: found })],
      downloadObject: new Blob(['%PDF-che']) })
    const w = await mountApp(['van_thu'], client, '/ho-so/r1')
    await press(w, 'Tải bản che')
    expect(client.downloadObject.mock.calls).toEqual([[SHA, 'redacted']])
    expect(saved).toEqual(['1-VBĐ-che.pdf'])
  })

  test('a refused download is explained next to the files', async () => {
    const saved = savedFiles()
    const client = fakeClient({ manifest: VIEW, get: confirmed, attachments: [att({ sha256: SHA, pii: found })],
      downloadObject: problem('not-found') })
    const w = await mountApp(['van_thu'], client, '/ho-so/r1')
    await press(w, 'Tải bản che')
    expect(w.find('section[aria-labelledby="vbd-files-h"] [role=alert]').text()).toBe('Không tìm thấy dữ liệu hoặc bạn không có quyền xem')
    expect(saved).toEqual([])
  })

  test('only roles allowed to reveal personal data are offered the original of a file that has some', async () => {
    const client = () => fakeClient({ manifest: VIEW, get: confirmed, attachments: [att({ sha256: SHA, pii: found })] })
    expect(buttons(await mountApp(['van_thu'], client(), '/ho-so/r1'))).toEqual(['Tải bản che', 'Tải bản gốc'])
    expect(buttons(await mountApp(['tro_ly_ai'], client(), '/ho-so/r1'))).toEqual(['Tải bản che'])
  })
})

describe('what can be done with a record in each state', () => {
  const submitButton = (w: Awaited<ReturnType<typeof mountApp>>) => w.findAll('button').find((b) => b.text() === 'Trình lãnh đạo')
  const clean = { ...draft.data, [AI_NOTE]: '', ngay_van_ban: '2026-11-20', don_vi_nhan: 'Phòng Kế toán' }
  const open = (record: DxRecord, roles = ['van_thu'], over = {}) =>
    mountApp(roles, fakeClient({ manifest: VIEW, get: record, attachments: [att()], ...over }), '/ho-so/r1')

  test('a record missing a field the leader step requires cannot be submitted, and says which field', async () => {
    const missing = { ...draft, data: { ...draft.data, [AI_NOTE]: '' } }
    const filled = { ...missing, version: 2, data: { ...missing.data, don_vi_nhan: 'Phòng Kế toán' } }
    const client = fakeClient({ manifest: VIEW, get: [missing, filled], attachments: [att()], patch: filled, start: filled })
    const w = await mountApp(['van_thu'], client, '/ho-so/r1')
    expect(submitButton(w)!.attributes('disabled')).toBeDefined()
    expect(w.find('[data-missing]').text()).toBe('Điền Đơn vị hoặc người nhận trước khi trình.')
    await submitButton(w)!.trigger('click')
    expect(client.start).not.toHaveBeenCalled()
    await w.find('form').trigger('submit')
    await flushPromises()
    expect(w.find('[data-missing]').exists()).toBe(false)
    await submitButton(w)!.trigger('click')
    await flushPromises()
    expect(client.start).toHaveBeenCalledWith(APP, COL, 'r1')
  })

  test('a record the leader returned can be corrected and submitted again', async () => {
    const returned = { ...draft, is_owner: false, wf_state: 'ended:rejected', data: clean }
    const client = fakeClient({ manifest: VIEW, get: returned, attachments: [att()], patch: returned, start: returned })
    const w = await mountApp(['van_thu'], client, '/ho-so/r1')
    await w.find('form').trigger('submit')
    await flushPromises()
    expect(client.patch).toHaveBeenCalledTimes(1)
    expect(w.find('[role=status]').text()).toBe('Đã lưu.')
    await submitButton(w)!.trigger('click')
    await flushPromises()
    expect(client.start).toHaveBeenCalledWith(APP, COL, 'r1')
  })

  test.each([
    ['waiting for the leader', { wf_state: 'running' }],
    ['entered in the register', { wf_state: 'ended:approved', seal_state: 'SEALED' as const }],
  ])('a record %s is read-only and still shows its fields, in the form order', async (_name, state) => {
    const w = await open({ ...draft, data: clean, ...state })
    expect(w.find('form').exists()).toBe(false)
    expect(submitButton(w)).toBeUndefined()
    const shown = w.findAll('dl.dx-fields dt').map((dt, i) => [dt.text(), w.findAll('dl.dx-fields dd')[i]!.text()])
    expect(shown).toEqual([
      ['Số đến', '1/VBĐ'], ['Cơ quan ban hành', 'UBND phường Hòa Bình'], ['Số, ký hiệu văn bản', '125/UBND-VP'],
      ['Ngày văn bản', '20/11/2026'], ['Trích yếu nội dung', 'Đề nghị cung cấp hồ sơ'], ['Liên kết đối soát của nơi gửi', '—'],
      ['Đơn vị hoặc người nhận', 'Phòng Kế toán'], ['Hạn giải quyết', '—'],
    ])
  })

  test('the leader reads a returned record but is not offered changes only the clerk may make', async () => {
    const w = await open({ ...draft, is_owner: false, wf_state: 'ended:rejected', data: clean }, ['lanh_dao'])
    expect(w.find('form').exists()).toBe(false)
    expect(submitButton(w)).toBeUndefined()
    expect(w.find('dl.dx-fields').text()).toContain('Đề nghị cung cấp hồ sơ')
  })
})

test('the header names roles in Vietnamese', async () => {
  const w = await mountApp(['van_thu', 'lanh_dao', 'tro_ly_ai'], fakeClient({ manifest: VIEW, listAll: [] }))
  expect(w.find('.dx-who').text()).toContain('Văn thư, Lãnh đạo, Trợ lý AI')
})
