// SPDX-FileCopyrightText: 2026 PSA_OVNCR
// SPDX-License-Identifier: Apache-2.0
// @vitest-environment jsdom
// Ứng dụng C "Tiếp nhận văn bản đến" (docs/tac-tu-ai.md): đề xuất của trợ lý AI hiện rõ là chưa được người xác nhận,
// văn thư phải lưu (xác nhận) trước khi trình, lưu thì xóa ghi chú của trợ lý, lãnh đạo chỉ đạo từ hộp việc.
import { flushPromises, mount } from '@vue/test-utils'
import type { DxosAuth, ManifestView } from 'dxos-sdk-js'
import { att, fakeClient, rec, task, type FakeClient } from 'dxos-sdk-js/testing'
import { createLoginGuard, createSession, SESSION_KEY } from 'dxos-sdk-js/vue'
import { describe, expect, test, vi } from 'vitest'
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
    const confirmed = { ...draft, version: 2, data: { ...draft.data, [AI_NOTE]: '' } }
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
