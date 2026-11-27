// SPDX-FileCopyrightText: 2026 PSA_OVNCR
// SPDX-License-Identifier: Apache-2.0
// Định danh của ứng dụng C. Phần dùng chung (đăng nhập, client HTTP, manifest, vai trò) nằm trong dxos-sdk-js.
export const APP = 'van-ban-den'
export const COL = 'van_ban_den'
/** Phải trùng `base` trong vite.config.ts (Caddy phục vụ ở /apps/van-ban-den/). */
export const BASE = '/apps/van-ban-den/'
/** Trường ghi chú do trợ lý AI ghi (docs/tac-tu-ai.md): có giá trị nghĩa là hồ sơ còn chứa đề xuất chưa được người xác nhận. */
export const AI_NOTE = 'ghi_chu_tro_ly'
