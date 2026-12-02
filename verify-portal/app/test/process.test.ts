// SPDX-FileCopyrightText: 2026 PSA_OVNCR
// SPDX-License-Identifier: Apache-2.0
// Chữ của mục "Quy trình đã qua" trên cổng đối soát, chạy trên vector dùng chung của SDK.
import { verifyProcess } from 'dxos-sdk-js'
import { describe, expect, test } from 'vitest'
import { claimRows, failureText, stepRows } from '../src/process'

interface Vector { bundle_text: string }
const VECTORS = import.meta.glob<Vector>('../../../sdk/js/test/vectors/process/*.json', { eager: true, import: 'default' })
const run = async (name: string) => (await verifyProcess(VECTORS[`../../../sdk/js/test/vectors/process/${name}.json`]!.bundle_text))!

describe('claimRows', () => {
  test('văn bản đến do AI soạn, người lưu lại, lãnh đạo duyệt: bốn dòng đạt', async () => {
    const rows = claimRows(await run('ok-app-c'))
    expect(rows.map((r) => [r.key, r.mark])).toEqual([['quarantine', '✓'], ['four_eyes', '✓'], ['pii', '✓'], ['ai', '✓']])
    expect(rows[0]!.text).toBe('Quét mã độc: cả 1 tệp đã qua kiểm dịch trước khi được dùng.')
    expect(rows[2]!.text).toBe('Phát hiện dữ liệu cá nhân (CCCD 1, SĐT 1); đã được người rà trước khi niêm phong.')
    expect(rows[3]!.text).toContain('dxos-agent-tiep-nhan, nhãn do máy chủ ghi')
  })

  test('không có AI, không phát hiện dữ liệu cá nhân, hai người duyệt', async () => {
    const rows = claimRows(await run('ok-app-a'))
    expect(rows[1]!.text).toContain('2 người khác nhau')
    expect(rows[2]!.text).toBe('Đã dò dữ liệu cá nhân trong tệp: không phát hiện.')
    expect(rows[3]).toMatchObject({ mark: '–', tone: 'none' })
  })

  test('AI chưa được người nhận lại, người tự duyệt, có phát hiện mà không rà: dấu "!"', async () => {
    expect(claimRows(await run('ai-not-confirmed'))[3]).toMatchObject({ mark: '!', tone: 'warn' })
    expect(claimRows(await run('self-approval'))[1]!.text).toBe('Người duyệt cuối cũng là người tạo hoặc người trình văn bản.')
    expect(claimRows(await run('pii-found-not-reviewed'))[2]!.text).toBe(
      'Phát hiện dữ liệu cá nhân (CCCD 1, SĐT 1) nhưng không có bước người rà.')
    expect(claimRows(await run('quarantine-unproven'))[0]).toMatchObject({ mark: '?', tone: 'warn' })
  })
})

describe('stepRows và failureText', () => {
  test('người làm: nhãn trợ lý AI, mã người rút gọn, hệ thống', async () => {
    const rows = stepRows(await run('ok-app-c'))
    expect(rows[0]).toMatchObject({ label: 'Tạo bản ghi', who: 'trợ lý AI "dxos-agent-tiep-nhan"' })
    expect(rows[1]).toMatchObject({ label: 'Tệp qua kiểm dịch: sạch', who: 'hệ thống' })
    expect(rows[4]!.who).toBe('người cccccccc')
    expect(rows[0]!.when).toContain('giờ Việt Nam')
  })

  test('bộ kiểm báo hỏng → câu nói rõ không dùng làm căn cứ', async () => {
    const r = await run('tampered-body')
    expect(r.ok).toBe(false)
    expect(failureText(r)).toBe('Chứng nhận quy trình không đạt (PROCESS_BODY): không dùng phần này làm căn cứ.')
  })
})
