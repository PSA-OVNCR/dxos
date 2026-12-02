// SPDX-FileCopyrightText: 2026 PSA_OVNCR
// SPDX-License-Identifier: Apache-2.0
// Đối chiếu khóa niêm phong với tệp công bố khóa trên tên miền tổ chức khai (docs/cong-bo-khoa.md). Trang này do chính
// máy chủ niêm phong phục vụ, nên kết quả chỉ nối khóa với tên miền MÁY CHỦ KHAI; câu chữ luôn nói rõ điều đó và chỉ
// cách kiểm độc lập. Không đổi nhãn cuối cùng của niêm phong.
import { checkIssuer, fetchIssuer, normalizeDomain, type Json } from 'dxos-sdk-js'
import { field, isObj } from './state'

export type IssuerState = 'ok' | 'not-listed' | 'unreachable' | 'not-checked' | 'none'
export interface IssuerView { state: IssuerState; domain: string | null; name: string | null }
export interface IssuerLine { text: string; tone: 'ok' | 'warn' | 'bad' | 'muted' }

/**
 * Kết quả đối chiếu cho gói đã tự kiểm đạt. `view` là phản hồi GET /verify/v1/seals/{id} (có `issuer_domain` tự
 * khai), `bundle` là gói đã kiểm (lấy phiên bản và khóa seal-key từ đó). `allowedOrigin` là origin cổng được dựng
 * để đọc (VITE_ISSUER_ORIGIN, cùng giá trị với DXOS_ISSUER_ORIGIN trong CSP của Caddy): khác `https://<tên miền>` thì
 * không gọi mạng (`not-checked`), để trình duyệt không bao giờ phải chặn vì CSP. Lỗi mạng hay HTTP → `unreachable`.
 */
export async function checkIssuerDomain(view: Json | null, bundle: Json | null, allowedOrigin: string,
  fetchFn?: typeof fetch): Promise<IssuerView> {
  const domain = normalizeDomain(field(view, 'issuer_domain'))
  if (domain === null) return { state: 'none', domain: null, name: null }
  if (allowedOrigin.trim().replace(/\/+$/, '').toLowerCase() !== `https://${domain}`) {
    return { state: 'not-checked', domain, name: null }
  }
  const sk = field(bundle, 'seal_key')
  const version = isObj(sk) ? sk.version : undefined
  const key = isObj(sk) ? sk.public_key : undefined
  let doc: unknown
  try {
    doc = await fetchIssuer(domain, fetchFn)
  } catch {
    return { state: 'unreachable', domain, name: null }
  }
  const r = checkIssuer(doc, { domain, sealKeyVersion: version, sealPublicKey: key })
  return { state: r.ok ? 'ok' : 'not-listed', domain, name: r.name }
}

export const INDEPENDENT_HINT = 'Muốn kiểm không qua máy chủ này: dxos-witness verify-bundle --issuer-domain '
  + '<tên miền bạn biết là của tổ chức> <gói>.json'

export function issuerLine(v: IssuerView): IssuerLine {
  switch (v.state) {
    case 'ok':
      return { tone: 'ok', text: `Tên miền ${v.domain} công bố khóa niêm phong này`
        + `${v.name ? ` (tổ chức: ${v.name})` : ''}. Hãy chắc ${v.domain} đúng là tên miền của tổ chức bạn biết.` }
    case 'not-listed':
      return { tone: 'bad', text: `Tên miền ${v.domain} KHÔNG công bố khóa niêm phong này: đừng coi đây là văn bản của `
        + `tổ chức có tên miền ${v.domain}.` }
    case 'unreachable':
      return { tone: 'warn', text: `Chưa đối chiếu được với tên miền ${v.domain} (không đọc được tệp công bố khóa).` }
    case 'not-checked':
      return { tone: 'muted', text: `Máy chủ khai tên miền của tổ chức là ${v.domain}; cổng này chưa được cấu hình để `
        + 'tự đọc tệp công bố khóa ở đó.' }
    case 'none':
      return { tone: 'muted', text: 'Máy chủ không khai tên miền của tổ chức: tên đơn vị ở trên do máy chủ tự khai.' }
  }
}
