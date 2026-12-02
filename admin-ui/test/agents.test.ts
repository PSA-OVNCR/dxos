// SPDX-FileCopyrightText: 2026 PSA_OVNCR
// SPDX-License-Identifier: Apache-2.0
// @vitest-environment jsdom
import { ApiError } from 'dxos-sdk-js'
import { describe, expect, test } from 'vitest'
import AgentsView from '../src/views/AgentsView.vue'
import { agentRow, click, fakeApi, mountView } from './helpers'

describe('AgentsView', () => {
  test('shows counts, correction rates per field and model versions', async () => {
    const api = fakeApi()
    const w = await mountView(AgentsView, api)
    expect(api.agents).toHaveBeenCalledTimes(1)
    const card = w.find('[data-agent]')
    expect(card.find('h2').text()).toContain('dxos-agent-tiep-nhan')
    expect(card.find('[data-k="drafts"]').text()).toBe('12')
    expect(card.find('[data-k="pending"]').text()).toBe('1')
    expect(card.find('[data-k="denied"]').text()).toBe('3')
    expect(card.find('[data-field="co_quan_ban_hanh"]').text()).toContain('2/11 lần (18%)')
    expect(card.find('[data-field="trich_yeu"]').text()).toContain('0/11 lần (0%)')
    const models = card.findAll('[data-model]').map((m) => m.text())
    expect(models[0]).toContain('gemma4:e4b, bản dc35e8d9c606')
    expect(models[1]).toContain('gemma4:e4b, bản c6eb396dbd59')
    expect(card.find('[data-models-changed]').exists()).toBe(true)
  })

  test('a model without a digest and an agent nobody has reviewed yet', async () => {
    const w = await mountView(AgentsView, fakeApi({
      agents: async () => ({ items: [agentRow({ fields: [], models: [{ model: 'gemma4:e4b', drafts: 1, last_used: '2026-11-30T02:00:00+00:00' }] })] }),
    }))
    expect(w.text()).toContain('gemma4:e4b (không rõ bản)')
    expect(w.text()).toContain('Chưa có hồ sơ nào được người nhận lại.')
    expect(w.find('[data-models-changed]').exists()).toBe(false)
  })

  test('no agents, reload, and errors', async () => {
    const api = fakeApi({ agents: async () => ({ items: [] }) })
    const w = await mountView(AgentsView, api)
    expect(w.text()).toContain('Chưa có tác tử AI nào gọi API.')
    await click(w, 'Tải lại')
    expect(api.agents).toHaveBeenCalledTimes(2)
    const e = await mountView(AgentsView, fakeApi({
      agents: async () => { throw new ApiError(403, 'not-admin', 'Tài khoản này không có quyền quản trị', undefined, null) },
    }))
    expect(e.find('.dx-problem').text()).toBe('Tài khoản này không có quyền quản trị')
  })
})
