// SPDX-FileCopyrightText: 2026 PSA_OVNCR
// SPDX-License-Identifier: Apache-2.0
// Giao diện màu (Văn phòng mặc định, Hồng, Trắng đen, Tối): đặt thuộc tính data-theme trên <html>; style.css đổi bộ màu theo nó.
// Lựa chọn chỉ lưu trong sessionStorage (khóa "dxos-theme"), như mọi trạng thái web của dự án
// (tests/repo/test_web_hygiene.py cấm lưu lâu dài trên máy người dùng): giữ khi đi từ trang chủ "/" sang các ứng dụng
// trong cùng tab (cùng origin, deploy/landing/landing.js dùng cùng khóa), tab mới trở về mặc định. Không đọc/ghi được
// sessionStorage (chính sách trình duyệt) thì vẫn đổi được trên trang đang mở.

export type ThemeId = 'hong' | 'xanh' | 'den' | 'toi'

export const THEMES: ReadonlyArray<{ id: ThemeId; label: string }> = [
  { id: 'xanh', label: 'Văn phòng' },
  { id: 'hong', label: 'Hồng' },
  { id: 'den', label: 'Trắng đen' },
  { id: 'toi', label: 'Tối' },
]

export const THEME_KEY = 'dxos-theme'
export const DEFAULT_THEME: ThemeId = 'xanh'

function isTheme(v: unknown): v is ThemeId {
  return typeof v === 'string' && THEMES.some((t) => t.id === v)
}

/** Giao diện đã chọn trong phiên, hoặc giao diện mặc định nếu chưa chọn, giá trị lạ hay không đọc được. */
export function readTheme(): ThemeId {
  try {
    const v = sessionStorage.getItem(THEME_KEY)
    if (isTheme(v)) return v
  } catch {
    // sessionStorage bị chặn: dùng mặc định
  }
  return DEFAULT_THEME
}

/** Áp giao diện lên trang; `remember` thì nhớ trong phiên. Giá trị lạ bị bỏ qua (dùng mặc định). */
export function applyTheme(id: ThemeId, remember = false): ThemeId {
  const theme = isTheme(id) ? id : DEFAULT_THEME
  document.documentElement.dataset.theme = theme
  if (remember) {
    try {
      sessionStorage.setItem(THEME_KEY, theme)
    } catch {
      // không lưu được: chỉ đổi trên trang đang mở
    }
  }
  return theme
}
