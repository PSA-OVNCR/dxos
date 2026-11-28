// SPDX-FileCopyrightText: 2026 PSA_OVNCR
// SPDX-License-Identifier: Apache-2.0
// Trạng thái hiển thị và sổ đăng ký văn bản đến (hàm thuần, dùng chung cho danh sách và sổ).
import { formatVnDate, sealLabel, type DxRecord } from 'dxos-sdk-js'
import { AI_NOTE } from './session'

const WORKFLOW: Record<string, string> = { running: 'Chờ lãnh đạo chỉ đạo', 'ended:rejected': 'Bị trả lại' }

export const statusOf = (r: DxRecord): string => r.seal_state !== 'NONE' ? sealLabel(r.seal_state)
  : r.wf_state ? WORKFLOW[r.wf_state] ?? 'Đã dừng' : 'Nháp'

/** Hồ sơ còn đề xuất của trợ lý AI chưa được người xác nhận. */
export const fromAi = (r: DxRecord): boolean => typeof r.data[AI_NOTE] === 'string' && r.data[AI_NOTE] !== '' && !r.wf_state

/** Các trường của hồ sơ lên sổ, theo thứ tự cột (sau "Số đến" và "Ngày đến"). */
export const REGISTER_FIELDS = ['co_quan_ban_hanh', 'so_ky_hieu', 'ngay_van_ban', 'trich_yeu', 'don_vi_nhan', 'han_giai_quyet'] as const
const DATE_FIELDS = new Set(['ngay_van_ban', 'han_giai_quyet'])

export interface RegisterRow {
  so_den: string
  /** Năm đến theo giờ Việt Nam (số đến đặt lại hằng năm, Nghị định 30/2020 Điều 22 khoản 2). */
  nam: number | null
  ngay_den: string
  cells: string[]
  trang_thai: string
}

function text(r: DxRecord, name: string): string {
  const v = r.data[name]
  if (v === undefined || v === null || v === '') return '—'
  return DATE_FIELDS.has(name) ? formatVnDate(String(v)) ?? String(v) : String(v)
}

const ordinal = (soDen: string): number => {
  const n = Number.parseInt(soDen.split('/')[0] ?? '', 10)
  return Number.isNaN(n) ? Number.POSITIVE_INFINITY : n
}

/**
 * Sổ đăng ký văn bản đến: mọi hồ sơ đã có số đến (lõi cấp số khi tạo hồ sơ, nên cả nháp do trợ lý AI tạo cũng có
 * dòng, ghi rõ trạng thái). Năm giảm dần rồi số tăng dần.
 */
export function registerRows(records: DxRecord[]): RegisterRow[] {
  return records
    .filter((r) => typeof r.data.so_den === 'string' && r.data.so_den !== '')
    .map((r): RegisterRow => {
      const ngay = formatVnDate(r.created_at)
      const ai = fromAi(r) ? ' (trợ lý AI tạo, chưa xác nhận)' : ''
      return {
        so_den: String(r.data.so_den), nam: ngay ? Number(ngay.slice(-4)) : null, ngay_den: ngay ?? '—',
        cells: REGISTER_FIELDS.map((f) => text(r, f)), trang_thai: statusOf(r) + ai,
      }
    })
    .sort((a, b) => {
      if (a.nam !== b.nam) return a.nam === null ? 1 : b.nam === null ? -1 : b.nam - a.nam
      const d = ordinal(a.so_den) - ordinal(b.so_den)
      return d !== 0 && !Number.isNaN(d) ? d : a.so_den.localeCompare(b.so_den, 'vi')
    })
}
