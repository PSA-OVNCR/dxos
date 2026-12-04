// SPDX-FileCopyrightText: 2026 PSA_OVNCR
// SPDX-License-Identifier: Apache-2.0
// "Thoát ứng dụng": sau khi đăng xuất, máy chủ danh tính đưa trình duyệt về lại đúng ứng dụng (post_logout_redirect_uri
// chỉ được là địa chỉ của ứng dụng). Để người dùng về trang chủ chọn ứng dụng khác, khung ghi nhớ đích trước khi đăng
// xuất và `boot` chuyển tới đó ở lần nạp kế tiếp. Chỉ nhận đường dẫn cùng origin (bắt đầu bằng một dấu "/").

export const EXIT_KEY = 'dxos:exit-to'

function safePath(v: unknown): string | null {
  return typeof v === 'string' && /^\/(?!\/)[^\\]*$/.test(v) ? v : null
}

/** Ghi nhớ nơi sẽ tới sau khi đăng xuất. Không ghi được (kho phiên bị chặn) thì thôi: người dùng ở lại trang đăng nhập. */
export function rememberExit(path: string): void {
  if (safePath(path) === null) return
  try {
    sessionStorage.setItem(EXIT_KEY, path)
  } catch {
    // bỏ qua
  }
}

/** Lấy (và xóa) đích đã ghi nhớ; giá trị lạ hoặc không đọc được thì null. */
export function takeExit(): string | null {
  try {
    const v = sessionStorage.getItem(EXIT_KEY)
    sessionStorage.removeItem(EXIT_KEY)
    return safePath(v)
  } catch {
    return null
  }
}
