// SPDX-FileCopyrightText: 2026 PSA_OVNCR
// SPDX-License-Identifier: Apache-2.0
// Định dạng giờ Việt Nam và nhãn hiển thị dùng chung. Chỉ để HIỂN THỊ: quyết định thật luôn do lõi.
import type { ManifestView } from './types'

const VN_TIME = new Intl.DateTimeFormat('vi-VN', {
  timeZone: 'Asia/Ho_Chi_Minh', day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit',
  hourCycle: 'h23',
})

/** Thời điểm ISO-8601 -> giờ Việt Nam (UTC+7); chuỗi không đọc được thì giữ nguyên. */
export function formatVn(iso: string): string {
  const d = new Date(iso)
  return Number.isNaN(d.getTime()) ? iso : VN_TIME.format(d)
}

const VN_DATE = new Intl.DateTimeFormat('vi-VN', { timeZone: 'Asia/Ho_Chi_Minh', day: '2-digit', month: '2-digit', year: 'numeric' })

/** Ngày theo giờ Việt Nam (dd/mm/yyyy); không đọc được thì null. */
export function formatVnDate(iso: string | null): string | null {
  if (!iso) return null
  const d = new Date(iso)
  return Number.isNaN(d.getTime()) ? null : VN_DATE.format(d)
}

/** Nhãn trạng thái niêm phong (SealInfo.seal_state). */
export function sealLabel(state: string): string {
  switch (state) {
    case 'SEALED': return 'Đã niêm phong'
    case 'REVOKED': return 'Đã thu hồi'
    case 'SEAL_PENDING': return 'Chờ niêm phong'
    default: return state
  }
}

/**
 * Sắc thái của trạng thái bản ghi cho nhãn `.dx-status[data-tone]`: `ok` đã niêm phong, `bad` đã thu hồi, bị trả lại
 * hoặc dừng, `wait` đang trong quy trình hay chờ niêm phong, `draft` còn lại. Chỉ là màu phụ trợ: nhãn luôn có chữ.
 */
export function statusTone(r: { seal_state: string; wf_state: string | null }): 'draft' | 'wait' | 'ok' | 'bad' {
  if (r.seal_state === 'SEALED') return 'ok'
  if (r.seal_state === 'REVOKED') return 'bad'
  if (r.seal_state === 'SEAL_PENDING' || r.wf_state === 'running') return 'wait'
  if (r.wf_state && r.wf_state.startsWith('ended:') && r.wf_state !== 'ended:approved') return 'bad'
  return 'draft'
}

/** Người dùng có ít nhất một vai trò trong danh sách (chỉ để ẩn/hiện nút, lõi mới quyết định). */
export function hasRole(mine: readonly string[], allowed: readonly string[] | undefined): boolean {
  return !!allowed && allowed.some((r) => mine.includes(r))
}

/**
 * Trường của `collection` mà guard `field_required:<f>` của một bước bất kỳ đòi và đang trống (`undefined`, `null`, `''`),
 * theo thứ tự khai báo, không lặp. Bản ghi bị khóa khi đang trong quy trình và lõi kiểm guard ở mọi quyết định, kể cả trả
 * lại, nên hồ sơ trình thiếu trường sẽ không đi tiếp được: giao diện kiểm trước khi trình. Lõi vẫn là nơi quyết định.
 */
export function missingRequired(view: ManifestView, collection: string, data: Record<string, unknown>): string[] {
  const fields = view.collections[collection]?.fields
  if (!fields || !view.workflow) return []
  const out: string[] = []
  for (const task of Object.values(view.workflow.tasks)) {
    for (const g of task.guards) {
      if (!g.startsWith('field_required:')) continue
      const f = g.slice('field_required:'.length)
      const v = data[f]
      if (f in fields && !out.includes(f) && (v === undefined || v === null || v === '')) out.push(f)
    }
  }
  return out
}
