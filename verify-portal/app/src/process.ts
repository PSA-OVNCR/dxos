// SPDX-FileCopyrightText: 2026 PSA_OVNCR
// SPDX-License-Identifier: Apache-2.0
// Câu tiếng Việt cho chứng nhận quy trình (`verifyProcess` của dxos-sdk-js) trên cổng đối soát. Hàm thuần: kết luận
// do bộ kiểm quyết định, ở đây chỉ chọn chữ. Nhãn tác tử AI luôn được nói rõ là do máy chủ khai.
import type { ClaimStatus, ProcessClaim, ProcessResult, ProcessStep } from 'dxos-sdk-js'
import { countsText, lineageLabel } from 'dxos-sdk-js/vue'
import { formatVn } from './state'

export type ClaimTone = 'ok' | 'warn' | 'none'
export interface ClaimRow { key: string; tone: ClaimTone; mark: string; text: string }
export interface StepRow { when: string; label: string; who: string }

const MARK: Record<ClaimStatus, { tone: ClaimTone; mark: string }> = {
  pass: { tone: 'ok', mark: '✓' },
  warn: { tone: 'warn', mark: '!' },
  unproven: { tone: 'warn', mark: '?' },
  none: { tone: 'none', mark: '–' },
}

function text(c: ProcessClaim, steps: ProcessStep[]): string {
  const found = countsText(c.counts)
  const names = c.agents.join(', ')
  switch (c.key) {
    case 'quarantine':
      if (c.status === 'none') return 'Niêm phong không kèm tệp nên không có bước quét mã độc.'
      if (c.status === 'pass') return `Quét mã độc: cả ${c.files} tệp đã qua kiểm dịch trước khi được dùng.`
      return `Chưa chứng minh được việc quét mã độc cho ${c.files - c.proven}/${c.files} tệp.`
    case 'four_eyes':
      if (c.status === 'pass') {
        return `Duyệt bốn mắt: ${c.approvers} người khác nhau hoàn thành các bước duyệt; người duyệt cuối không phải `
          + 'người tạo hay người trình văn bản.'
      }
      if (c.status === 'warn') return 'Người duyệt cuối cũng là người tạo hoặc người trình văn bản.'
      return 'Chứng nhận không có bước duyệt nào.'
    case 'pii': {
      const reviewed = steps.some((s) => s.type === 'pii.reviewed')
      if (c.status === 'warn') return `Phát hiện dữ liệu cá nhân (${found}) nhưng không có bước người rà.`
      if (c.status === 'none') return 'Không có kết quả dò hay bước rà dữ liệu cá nhân trong chứng nhận.'
      if (reviewed) {
        return found === '' ? 'Dữ liệu cá nhân đã được người rà trước khi niêm phong.'
          : `Phát hiện dữ liệu cá nhân (${found}); đã được người rà trước khi niêm phong.`
      }
      return 'Đã dò dữ liệu cá nhân trong tệp: không phát hiện.'
    }
    case 'ai':
      if (c.status === 'none') return 'Không có bước nào do trợ lý AI làm (theo nhãn của máy chủ).'
      if (c.status === 'pass') {
        return `Trợ lý AI (${names}, nhãn do máy chủ ghi) có tham gia soạn; một người đã lưu lại nội dung trước khi `
          + 'trình, và AI không làm bước quyết định nào.'
      }
      return `Trợ lý AI (${names}, nhãn do máy chủ ghi) có nội dung chưa được người lưu lại trước khi trình, hoặc đã `
        + 'làm một bước quyết định.'
  }
}

export function claimRows(r: ProcessResult): ClaimRow[] {
  return r.claims.map((c) => ({ key: c.key, ...MARK[c.status], text: text(c, r.steps) }))
}

/** Dòng thời gian: giờ Việt Nam, nhãn bước, người làm (mã rút gọn, hoặc nhãn trợ lý AI). */
export function stepRows(r: ProcessResult): StepRow[] {
  return r.steps.map((s) => ({
    when: formatVn(s.ts),
    label: lineageLabel(s.type),
    who: s.agent !== null ? `trợ lý AI "${s.agent}"` : s.actorRef === null ? 'hệ thống' : `người ${s.actorRef.slice(0, 8)}`,
  }))
}

/** Câu tổng khi bộ kiểm báo hỏng: phần quy trình không được dùng, niêm phong vẫn theo kết quả riêng của nó. */
export function failureText(r: ProcessResult): string {
  return `Chứng nhận quy trình không đạt (${r.code ?? 'lỗi'}): không dùng phần này làm căn cứ.`
}
