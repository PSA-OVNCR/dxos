// SPDX-FileCopyrightText: 2026 PSA_OVNCR
// SPDX-License-Identifier: Apache-2.0
// Định danh của ứng dụng C. Phần dùng chung (đăng nhập, client HTTP, manifest, vai trò) nằm trong dxos-sdk-js.
export const APP = 'van-ban-den'
export const COL = 'van_ban_den'
/** Phải trùng `base` trong vite.config.ts (Caddy phục vụ ở /apps/van-ban-den/). */
export const BASE = '/apps/van-ban-den/'
/** Trường ghi chú do trợ lý AI ghi (docs/tac-tu-ai.md): có giá trị nghĩa là hồ sơ còn chứa đề xuất chưa được người xác nhận. */
export const AI_NOTE = 'ghi_chu_tro_ly'
/**
 * Thứ tự hiển thị các trường. Lõi lưu manifest dạng JSONB nên thứ tự khóa trả về là theo độ dài tên, không theo
 * manifest; trường không có trong danh sách đứng cuối.
 */
export const FIELD_ORDER = ['so_den', 'co_quan_ban_hanh', 'so_ky_hieu', 'ngay_van_ban', 'trich_yeu', 'lien_ket_doi_soat',
  'don_vi_nhan', 'han_giai_quyet']

/** `entries` sắp theo FIELD_ORDER (sắp ổn định, phần còn lại giữ nguyên thứ tự). */
export function ordered<T>(entries: [string, T][]): [string, T][] {
  const rank = (k: string): number => { const i = FIELD_ORDER.indexOf(k); return i < 0 ? FIELD_ORDER.length : i }
  return [...entries].sort((a, b) => rank(a[0]) - rank(b[0]))
}
