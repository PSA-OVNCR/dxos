// SPDX-FileCopyrightText: 2026 PSA_OVNCR
// SPDX-License-Identifier: Apache-2.0
// Tệp công bố khóa `dxos-issuer/1` ở https://<tên miền>/.well-known/dxos-issuer.json (docs/cong-bo-khoa.md), dịch từ
// `witness/src/dxos_witness/issuer.py` (cùng mã lỗi). Trên cổng đối soát của chính máy chủ niêm phong, kết quả này chỉ
// nối khóa với tên miền mà máy chủ khai; kiểm độc lập thì dùng `dxos-witness verify-bundle --issuer-domain <tên miền>`.
import { parseJson } from './canonical'

export const ISSUER_FORMAT = 'dxos-issuer/1'
export const ISSUER_WELL_KNOWN = '/.well-known/dxos-issuer.json'
const MAX_BYTES = 64 * 1024
const LABEL = '[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?'
const DOMAIN = new RegExp(`^${LABEL}(?:\\.${LABEL})+$`)

export type IssuerCode = 'ISSUER_FORMAT' | 'ISSUER_DOMAIN' | 'ISSUER_KEY_NOT_LISTED'
export interface IssuerResult { ok: boolean; code: IssuerCode | null; name: string | null }

type Obj = Record<string, unknown>
const isObj = (v: unknown): v is Obj => v !== null && typeof v === 'object' && !Array.isArray(v)

/** Tên miền chữ thường, bỏ dấu chấm cuối; không phải tên miền (có https://, đường dẫn…) → null. */
export function normalizeDomain(domain: unknown): string | null {
  if (typeof domain !== 'string') return null
  const d = domain.trim().toLowerCase().replace(/\.$/, '')
  return d.length <= 253 && DOMAIN.test(d) ? d : null
}

export function issuerUrl(domain: string): string | null {
  const d = normalizeDomain(domain)
  return d === null ? null : `https://${d}${ISSUER_WELL_KNOWN}`
}

/** Tệp `doc` của tên miền `domain` có công bố đúng seal-key (phiên bản, khóa base64) của gói không. */
export function checkIssuer(doc: unknown, o: { domain: string; sealKeyVersion: unknown; sealPublicKey: unknown }): IssuerResult {
  const d = normalizeDomain(o.domain)
  if (!isObj(doc) || doc.format !== ISSUER_FORMAT || d === null) return { ok: false, code: 'ISSUER_FORMAT', name: null }
  if (typeof doc.domain !== 'string' || doc.domain.trim().toLowerCase().replace(/\.$/, '') !== d) {
    return { ok: false, code: 'ISSUER_DOMAIN', name: null }
  }
  const name = typeof doc.name === 'string' ? doc.name : null
  const keys = doc.seal_keys
  const listed = Array.isArray(keys) && keys.some((k) => isObj(k)
    && (typeof k.version === 'number' || typeof k.version === 'bigint') && k.version === o.sealKeyVersion
    && typeof k.public_key === 'string' && k.public_key === o.sealPublicKey)
  return listed ? { ok: true, code: null, name } : { ok: false, code: 'ISSUER_KEY_NOT_LISTED', name }
}

/** Tải tệp công bố khóa: không theo chuyển hướng, tối đa 64 KiB, JSON không trùng khóa. Lỗi (mạng, CSP, HTTP) → ném. */
export async function fetchIssuer(domain: string, fetchFn: typeof fetch = (i, init) => fetch(i, init)): Promise<unknown> {
  const url = issuerUrl(domain)
  if (url === null) throw new Error('không phải tên miền')
  const r = await fetchFn(url, { redirect: 'error', credentials: 'omit', cache: 'no-store' })
  if (r.status !== 200) throw new Error(`HTTP ${r.status}`)
  const buf = new Uint8Array(await r.arrayBuffer())
  if (buf.length > MAX_BYTES) throw new Error('tệp công bố khóa quá lớn')
  return parseJson(new TextDecoder('utf-8', { fatal: true }).decode(buf), { floats: 'keep', duplicates: 'reject' })
}
