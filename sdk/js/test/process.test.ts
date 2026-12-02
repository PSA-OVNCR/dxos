// SPDX-FileCopyrightText: 2026 PSA_OVNCR
// SPDX-License-Identifier: Apache-2.0
// Chứng nhận quy trình (`dxos-process/1`): cùng vector với witness/tests/test_process.py, phải ra cùng mã và
// cùng kết luận như `dxos_witness.process.verify_process`.
import { describe, expect, it } from 'vitest'
import { verifyBundle } from '../src/proof/bundle'
import { verifyProcess, verifyProcessWith } from '../src/proof/process'

interface Vector { bundle_text: string; expected: { ok: boolean; code: string | null; claims: unknown[] } | null }

const VECTORS = import.meta.glob<Vector>('./vectors/process/*.json', { eager: true, import: 'default' })
const files = Object.keys(VECTORS).sort()

describe('process vectors (Python ↔ trình duyệt)', () => {
  it('có đủ vector', () => {
    expect(files.length).toBeGreaterThanOrEqual(20)
  })
  for (const f of files) {
    it(f.replace('./vectors/process/', ''), async () => {
      const v = VECTORS[f]!
      expect((await verifyBundle(v.bundle_text)).ok).toBe(true)
      const r = await verifyProcess(v.bundle_text)
      expect(r === null ? null : { ok: r.ok, code: r.code, claims: r.claims }).toEqual(v.expected)
    })
  }
})

describe('verifyProcess', () => {
  const okText = VECTORS['./vectors/process/ok-app-c.json']!.bundle_text

  it('trả các bước đã kiểm kèm nhãn tác tử AI do máy chủ khai', async () => {
    const r = (await verifyProcess(okText))!
    expect(r.ok).toBe(true)
    expect(r.steps.map((s) => s.type)).toEqual(['record.created', 'object.clean', 'pii.detected', 'record.updated',
      'record.updated', 'workflow.started', 'pii.reviewed', 'task.completed', 'workflow.completed'])
    expect(r.steps[0]!.agent).toBe('dxos-agent-tiep-nhan')
    expect(r.steps[4]!.agent).toBeNull()
  })

  it('không bao giờ ném ra ngoài', async () => {
    for (const t of ['', '{', '{"process":1}', '{"process":{"format":"dxos-process/1"}}', '{"a":1,"a":1}']) {
      const r = await verifyProcess(t)
      if (r !== null) expect(r.ok).toBe(false)
    }
    const broken = { subtle: undefined } as unknown as { subtle: SubtleCrypto }
    const r = await verifyProcessWith(broken.subtle, okText)
    expect(r?.ok).toBe(false)
    expect(r?.code).toBe('PROCESS_MALFORMED')
  })

  it('gói không có mục process (gói cũ) → null', async () => {
    expect(await verifyProcess('{"format":"dxos-seal-bundle/1"}')).toBeNull()
  })
})
