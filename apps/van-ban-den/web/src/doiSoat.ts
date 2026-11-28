// SPDX-FileCopyrightText: 2026 PSA_OVNCR
// SPDX-License-Identifier: Apache-2.0
// Kiểm tính xác thực và toàn vẹn của văn bản điện tử đến (Nghị định 30/2020/NĐ-CP, Điều 21 khoản 2 điểm a) bằng
// cổng đối soát công khai của DX-OS: sha256 của tệp văn thư nhận được phải nằm trong niêm phong mà nơi gửi đã cấp.
// Chỉ gọi cổng đối soát của chính máy chủ này (CSP chỉ cho kết nối cùng origin). Niêm phong của hệ thống khác: đưa
// liên kết để văn thư mở trang đối soát của nơi gửi và chọn tệp ở đó (trang đó tự kiểm chữ ký trên trình duyệt).
import type { AttachmentItem, DxosClient } from 'dxos-sdk-js'

export const SEAL_ID = /^[A-Z2-7]{26}$/
/** Trường của ứng dụng C chứa liên kết đối soát (hoặc mã niêm phong) của văn bản đến. */
export const LINK_FIELD = 'lien_ket_doi_soat'

export interface SealRef {
  sealId: string
  /** Trang đối soát để người mở bằng tay. */
  url: string
  host: string
  /** Niêm phong do chính máy chủ này cấp: kiểm được ngay trong ứng dụng. */
  local: boolean
}

/** Nhận mã niêm phong 26 ký tự hoặc liên kết `https://<máy chủ>/apps/verify/#<mã>`; sai dạng thì null. */
export function parseSealRef(input: string, origin: string = location.origin): SealRef | null {
  const s = input.trim()
  if (SEAL_ID.test(s)) return { sealId: s, url: `${origin}/apps/verify/#${s}`, host: new URL(origin).host, local: true }
  let u: URL
  try {
    u = new URL(s)
  } catch {
    return null
  }
  const local = u.origin === origin
  if (u.protocol !== 'https:' && !local) return null
  if (u.username || u.password || u.search || u.pathname !== '/apps/verify/') return null
  const id = u.hash.slice(1)
  if (!SEAL_ID.test(id)) return null
  return { sealId: id, url: `${u.origin}/apps/verify/#${id}`, host: u.host, local }
}

export interface SealFacts {
  issuer: string
  issuedAt: string
  /** Các trường công khai của niêm phong: [nhãn, giá trị]. */
  fields: [string, string][]
  anchored: boolean
}

export type Outcome =
  | ({ kind: 'match' } & SealFacts)
  | ({ kind: 'mismatch' } & SealFacts)
  | ({ kind: 'revoked' } & SealFacts)
  | { kind: 'not-found' | 'pending' | 'invalid' | 'unavailable' | 'no-file' }

type Obj = Record<string, unknown>
const isObj = (v: unknown): v is Obj => v !== null && typeof v === 'object' && !Array.isArray(v)

function facts(view: Obj): SealFacts {
  const issuer = isObj(view.issuer) && typeof view.issuer.name === 'string' ? view.issuer.name : '(không rõ)'
  const labels = isObj(view.public_labels) ? view.public_labels : {}
  const pub = isObj(view.public_fields) ? view.public_fields : {}
  const fields = Object.entries(pub)
    .filter(([, v]) => v !== null && v !== '')
    .map(([k, v]): [string, string] => [typeof labels[k] === 'string' ? labels[k] : k, String(v)])
  const inc = isObj(view.inclusion) ? view.inclusion : {}
  return { issuer, issuedAt: typeof view.issued_at === 'string' ? view.issued_at : '', fields, anchored: isObj(inc.anchored) }
}

/**
 * Kết quả kiểm một niêm phong của máy chủ này với các tệp đã CLEAN của hồ sơ. Kết quả kiểm của máy chủ phải đúng
 * nghĩa đen `true` mới được tin; mã HTTP lạ là "chưa kiểm được", không bao giờ là "không khớp".
 */
export async function checkIncoming(client: DxosClient, ref: SealRef, files: AttachmentItem[]): Promise<Outcome> {
  const shas = files.filter((f) => f.status === 'CLEAN' && f.sha256).map((f) => f.sha256 as string)
  if (shas.length === 0) return { kind: 'no-file' }
  const { status, text } = await client.publicSeal(ref.sealId)
  if (status === 404) return { kind: 'not-found' }
  if (status !== 200) return { kind: 'unavailable' }
  let view: unknown
  try {
    view = JSON.parse(text)
  } catch {
    return { kind: 'unavailable' }
  }
  if (!isObj(view)) return { kind: 'unavailable' }
  if (view.status === 'SEAL_PENDING') return { kind: 'pending' }
  const inc = isObj(view.inclusion) ? view.inclusion : null
  if (view.signature_valid !== true || inc === null || inc.verified !== true) return { kind: 'invalid' }
  if (view.status === 'REVOKED') return { kind: 'revoked', ...facts(view) }
  if (view.status !== 'VALID') return { kind: 'invalid' }
  for (const sha of shas) {
    const r = await client.checkHash(ref.sealId, sha)
    if (r.match === true) return { kind: 'match', ...facts(view) }
  }
  return { kind: 'mismatch', ...facts(view) }
}
