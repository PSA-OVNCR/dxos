// SPDX-FileCopyrightText: 2026 PSA_OVNCR
// SPDX-License-Identifier: Apache-2.0
// @vitest-environment jsdom
// Dòng đời bản ghi (docs/pha-he.md): client.lineage, nhãn tiếng Việt, LineagePanel.
import { flushPromises, mount } from '@vue/test-utils'
import { describe, expect, test } from 'vitest'
import { ref } from 'vue'
import { DxosClient } from '../src/client'
import { apiErr, fakeClient } from '../src/testing'
import type { Lineage, LineageItem } from '../src/types'
import LineagePanel from '../src/vue/LineagePanel.vue'
import { lineageLabel, proofLabel } from '../src/vue/lineageText'
import { SESSION_KEY } from '../src/vue/session'

function item(over: Partial<LineageItem> = {}): LineageItem {
  return { idx: 3, ts: '2026-10-22T06:39:00Z', type: 'record.created', about: 'record',
    actor_ref: 'abcdef0123456789', agent: null, signed: true, anchored: false, ...over }
}

function lineage(items: LineageItem[], over: Partial<Lineage> = {}): Lineage {
  return { record_id: 'r', items, truncated: false, signed_tree_size: 10, anchored_tree_size: 5, ...over }
}

const RECORD = { id: 'r', app_id: 'a', collection: 'c', data: {}, is_owner: true, version: 1, seal_state: 'NONE',
  wf_state: null, created_at: 'z', updated_at: 'z' }

function mountPanel(client: ReturnType<typeof fakeClient>, record: unknown = RECORD) {
  const session = { client, roles: ref([]), view: ref(null) }
  return mount(LineagePanel, {
    props: { app: 'a', col: 'c', record: record as never },
    global: { provide: { [SESSION_KEY as symbol]: session } },
  })
}

/** Mở khối <details>. jsdom tự phát `toggle` (không đồng bộ) khi đổi `open`; môi trường không phát thì tự kích. */
async function openPanel(w: ReturnType<typeof mountPanel>, client: ReturnType<typeof fakeClient>): Promise<void> {
  const before = client.lineage.mock.calls.length
  const d = w.find('details').element as HTMLDetailsElement
  d.open = true
  await new Promise((r) => setTimeout(r, 0))
  await flushPromises()
  if (client.lineage.mock.calls.length === before) {
    await w.find('details').trigger('toggle')
    await flushPromises()
  }
}

describe('client.lineage', () => {
  test('GETs the lineage path of the record', async () => {
    const calls: string[] = []
    const fetchImpl = (async (url: string, init?: RequestInit) => {
      calls.push(`${init?.method ?? 'GET'} ${url}`)
      return new Response(JSON.stringify(lineage([item()])), { status: 200, headers: { 'content-type': 'application/json' } })
    }) as unknown as typeof fetch
    const c = new DxosClient({ baseUrl: '', getToken: async () => 't', fetch: fetchImpl })
    const out = await c.lineage('a', 'c', 'r/1')
    expect(out.items).toHaveLength(1)
    expect(calls).toEqual(['GET /api/v1/apps/a/collections/c/records/r%2F1/lineage'])
  })
})

describe('lineage text', () => {
  test('known types have Vietnamese labels, unknown types show their code', () => {
    expect(lineageLabel('object.clean')).toBe('Tệp qua kiểm dịch: sạch')
    expect(lineageLabel('record.sealed')).toBe('Niêm phong')
    expect(lineageLabel('something.new')).toBe('something.new')
  })

  test('proof label never claims more than the server reports', () => {
    expect(proofLabel({ signed: false, anchored: false })).toBe('Đã ghi sổ, chờ ký')
    expect(proofLabel({ signed: true, anchored: false })).toBe('Đã ký vào đầu cây, chưa neo')
    expect(proofLabel({ signed: true, anchored: true })).toBe('Đã neo công khai')
  })
})

describe('LineagePanel', () => {
  test('does not call the server until opened', async () => {
    const client = fakeClient({ lineage: lineage([item()]) })
    const w = mountPanel(client)
    await flushPromises()
    expect(client.lineage).not.toHaveBeenCalled()
    await openPanel(w, client)
    expect(client.lineage).toHaveBeenCalledWith('a', 'c', 'r')
  })

  test('lists entries in server order with label, ledger index and proof level; no full actor hash', async () => {
    const client = fakeClient({ lineage: lineage([
      item({ idx: 3, type: 'record.created', anchored: true }),
      item({ idx: 4, type: 'upload.staged', about: 'file' }),
      item({ idx: 5, type: 'object.clean', about: 'file', actor_ref: null, signed: false }),
    ]) })
    const w = mountPanel(client)
    await openPanel(w, client)
    const rows = w.findAll('.dx-lineage-list li')
    expect(rows.map((r) => r.find('strong').text())).toEqual(
      ['Tạo bản ghi', 'Tải tệp lên (chờ kiểm dịch)', 'Tệp qua kiểm dịch: sạch'])
    expect(rows.map((r) => r.find('.dx-status').text())).toEqual(
      ['Đã neo công khai', 'Đã ký vào đầu cây, chưa neo', 'Đã ghi sổ, chờ ký'])
    expect(rows[0]!.text()).toContain('mục sổ cái số 3')
    expect(rows[0]!.text()).toContain('#abcdef01')
    expect(w.text()).not.toContain('abcdef0123456789')
    expect(rows[2]!.text()).toContain('hệ thống')
  })

  test('shows the problem when the server refuses, and reloads when the record version changes', async () => {
    const client = fakeClient({ lineage: [apiErr('not-found'), lineage([item()])] })
    const w = mountPanel(client)
    await openPanel(w, client)
    expect(w.find('.dx-problem').exists()).toBe(true)
    expect(w.find('.dx-lineage-list').exists()).toBe(false)
    await w.setProps({ record: { ...RECORD, version: 2 } as never })
    await flushPromises()
    expect(client.lineage).toHaveBeenCalledTimes(2)
    expect(w.find('.dx-problem').exists()).toBe(false)
    expect(w.findAll('.dx-lineage-list li')).toHaveLength(1)
  })

  test('a step done by an AI agent names the agent instead of a person', async () => {
    const client = fakeClient({ lineage: lineage([item({ agent: 'dxos-agent-tiep-nhan' }), item({ idx: 4 })]) })
    const w = mountPanel(client)
    await openPanel(w, client)
    const rows = w.findAll('.dx-lineage-list li')
    expect(rows[0]!.text()).toContain('trợ lý AI "dxos-agent-tiep-nhan"')
    expect(rows[0]!.attributes('data-agent')).toBe('')
    expect(rows[1]!.text()).toContain('người thực hiện #abcdef01')
    expect(rows[1]!.attributes('data-agent')).toBeUndefined()
  })

  test('says so when empty', async () => {
    const client = fakeClient({ lineage: lineage([], { truncated: false }) })
    const w = mountPanel(client)
    await openPanel(w, client)
    expect(w.text()).toContain('Chưa có mục nào.')
  })
})
