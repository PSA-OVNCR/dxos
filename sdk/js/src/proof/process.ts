// SPDX-FileCopyrightText: 2026 PSA_OVNCR
// SPDX-License-Identifier: Apache-2.0
// Kiểm chứng nhận quy trình `dxos-process/1` trong gói niêm phong, dịch từng bước từ
// `witness/src/dxos_witness/process.py` (CÙNG thứ tự, CÙNG mã lỗi, CÙNG kết luận; vector dùng chung ở
// `test/vectors/process/`). Chỉ gọi sau khi `verifyBundle` cho `ok`: mục này dựa vào `sth` và `payload` đã kiểm
// của chính gói. Mọi lỗi bất ngờ → PROCESS_MALFORMED, không bao giờ ném ra ngoài.
import { canonicalBytes, JsonFloat, parseJson, type Json } from './canonical'
import { hex32, sha256With, toHex } from './hash'
import { inclusionOk, leafHashWith } from './merkle'

export type ProcessFailCode = 'PROCESS_FORMAT' | 'PROCESS_TREE' | 'PROCESS_MALFORMED' | 'PROCESS_TYPE'
  | 'PROCESS_ORDER' | 'PROCESS_LINK' | 'PROCESS_INCLUSION' | 'PROCESS_BODY' | 'PROCESS_RECORD'

export type ClaimKey = 'quarantine' | 'four_eyes' | 'pii' | 'ai'
export type ClaimStatus = 'pass' | 'warn' | 'unproven' | 'none'

export interface ProcessClaim {
  key: ClaimKey
  status: ClaimStatus
  /** quarantine: số tệp trong niêm phong, số tệp có lá `object.clean`. */
  files: number
  proven: number
  /** four_eyes: số người khác nhau hoàn thành bước duyệt. */
  approvers: number
  /** pii: số phát hiện theo loại, cộng trên các lần dò của bản ghi (khóa đã sắp xếp). */
  counts: Record<string, number>
  /** ai: nhãn các tác tử AI có bước trong bản ghi, do máy chủ khai (đã sắp xếp). */
  agents: string[]
}

export interface ProcessStep {
  idx: number | bigint
  ts: string
  type: string
  actorRef: string | null
  /** Nhãn tác tử AI do máy chủ khai, hoặc null. */
  agent: string | null
}

export interface ProcessResult {
  ok: boolean
  code: ProcessFailCode | null
  message: string
  steps: ProcessStep[]
  claims: ProcessClaim[]
}

const FORMAT = 'dxos-process/1'
const ENTRY_FIELDS = ['idx', 'ts', 'type', 'app_id', 'subject', 'actor_ref', 'body_sha256']
const RECORD_TYPES = new Set(['record.created', 'record.updated', 'workflow.started', 'task.completed',
  'workflow.completed', 'pii.reviewed'])
const STEP_TYPES = new Set([...RECORD_TYPES, 'object.clean', 'pii.detected'])
const DECISION_TYPES = new Set(['workflow.started', 'task.completed', 'workflow.completed', 'pii.reviewed'])
const WRITE_TYPES = new Set(['record.created', 'record.updated'])
const HEX64 = /^[0-9a-f]{64}$/

type Obj = Record<string, unknown>
type Entry = { idx: number | bigint; ts: string; type: string; app_id: string | null; subject: string
  actor_ref: string | null; body_sha256: string }
type Step = [Entry, Obj | null]

class Fail extends Error {
  constructor(readonly code: ProcessFailCode, detail: string) { super(`${code}: ${detail}`) }
}
const fail = (code: ProcessFailCode, detail: string): never => { throw new Fail(code, detail) }

const isObj = (v: unknown): v is Obj =>
  v !== null && typeof v === 'object' && !Array.isArray(v) && !(v instanceof JsonFloat)
const isInt = (v: unknown): v is number | bigint => typeof v === 'number' || typeof v === 'bigint'
const get = (o: unknown, k: string): unknown => (isObj(o) && Object.hasOwn(o, k) ? o[k] : undefined)
const repr = (v: unknown): string => (typeof v === 'bigint' ? v.toString() : JSON.stringify(v) ?? 'None')
const isHex64 = (v: unknown): v is string => typeof v === 'string' && HEX64.test(v)
const sameKeys = (o: Obj, keys: string[]): boolean =>
  Object.keys(o).length === keys.length && keys.every((k) => Object.hasOwn(o, k))

function hexList(v: unknown, name: string): Uint8Array[] {
  if (!Array.isArray(v) || !v.every(isHex64)) fail('PROCESS_MALFORMED', `${name} phải là mảng các chuỗi 64 hex thường`)
  return (v as string[]).map((x) => hex32(x)!)
}

function entryOf(v: unknown, i: number): Entry {
  const name = `steps[${i}].entry`
  if (!isObj(v) || !sameKeys(v, ENTRY_FIELDS)) fail('PROCESS_MALFORMED', `${name} phải có đúng các trường ${ENTRY_FIELDS.join(', ')}`)
  const e = v as Obj
  const ok = isInt(e.idx) && e.idx >= 0 && typeof e.ts === 'string' && typeof e.type === 'string'
    && (e.app_id === null || typeof e.app_id === 'string') && typeof e.subject === 'string'
    && (e.actor_ref === null || typeof e.actor_ref === 'string') && isHex64(e.body_sha256)
  if (!ok) fail('PROCESS_MALFORMED', `${name} sai kiểu trường`)
  return e as unknown as Entry
}

const cb = (v: unknown): Uint8Array => canonicalBytes(v as Json)

async function verify(subtle: SubtleCrypto, b: Obj): Promise<ProcessResult> {
  const proc = b.process
  if (!isObj(proc) || get(proc, 'format') !== FORMAT) fail('PROCESS_FORMAT', `process.format phải là ${FORMAT}`)
  const sth = get(b, 'sth'), payload = get(b, 'payload'), inclusion = get(b, 'inclusion')
  if (!isObj(sth) || !isObj(payload) || !isObj(inclusion)) fail('PROCESS_MALFORMED', 'gói thiếu sth, payload hoặc inclusion')
  const size = get(sth, 'tree_size')
  const procSize = get(proc, 'tree_size')
  if (!isInt(procSize) || procSize !== size) {
    fail('PROCESS_TREE', `process.tree_size ${repr(procSize)} khác sth.tree_size ${repr(size)}`)
  }
  const root = hex32(get(sth, 'root_hash')) ?? fail('PROCESS_MALFORMED', 'sth.root_hash sai dạng')
  const sealLeaf = get(inclusion, 'leaf_index')
  const recordId = get(payload, 'record_id')
  const appId = get(payload, 'app_id')
  const attachments = get(payload, 'attachments')
  if (!isInt(sealLeaf) || typeof recordId !== 'string' || !Array.isArray(attachments)) {
    fail('PROCESS_MALFORMED', 'gói thiếu inclusion.leaf_index, payload.record_id hoặc payload.attachments')
  }
  const stepsRaw = get(proc, 'steps')
  const agentsRaw = get(proc, 'agents')
  if (!Array.isArray(stepsRaw)) fail('PROCESS_MALFORMED', 'process.steps phải là mảng')
  if (!isObj(agentsRaw) || !Object.entries(agentsRaw).every(([k, v]) => HEX64.test(k) && typeof v === 'string')) {
    fail('PROCESS_MALFORMED', 'process.agents phải là object {actor_ref: nhãn}')
  }
  const agents = new Map(Object.entries(agentsRaw as Obj) as [string, string][])

  const steps: Step[] = []
  let prev: number | bigint = -1
  const ownClean = new Map<string, number | bigint>()
  for (const [i, s] of (stepsRaw as unknown[]).entries()) {
    if (!isObj(s) || !sameKeys(s, ['entry', 'body', 'proof'])) fail('PROCESS_MALFORMED', `steps[${i}] phải có đúng entry, body, proof`)
    const st = s as Obj
    const e = entryOf(st.entry, i)
    const body = st.body
    if (body !== null && !isObj(body)) fail('PROCESS_MALFORMED', `steps[${i}].body phải là object hoặc null`)
    if (!STEP_TYPES.has(e.type)) fail('PROCESS_TYPE', `steps[${i}] có loại ${repr(e.type)} không thuộc chứng nhận quy trình`)
    if (!(prev < e.idx && e.idx < (sealLeaf as number | bigint))) {
      fail('PROCESS_ORDER', `steps[${i}].idx ${repr(e.idx)} phải tăng dần và nhỏ hơn lá niêm phong ${repr(sealLeaf)}`)
    }
    prev = e.idx
    // Lá pii.detected không gắn app (kết quả dò dùng chung giữa các app): app_id là null hoặc app của niêm phong.
    if (e.app_id !== appId && !(e.type === 'pii.detected' && e.app_id === null)) {
      fail('PROCESS_LINK', `steps[${i}] thuộc app ${repr(e.app_id)}, không phải app của niêm phong`)
    }
    const proof = hexList(st.proof, `steps[${i}].proof`)
    if (!(await inclusionOk(subtle, await leafHashWith(subtle, cb(e)), BigInt(e.idx), BigInt(size as number | bigint),
      proof, root))) {
      fail('PROCESS_INCLUSION', `inclusion proof của lá ${repr(e.idx)} trong cây ${repr(size)} không hợp lệ`)
    }
    if (body !== null && toHex(await sha256With(subtle, cb(body))) !== e.body_sha256) {
      fail('PROCESS_BODY', `body của lá ${repr(e.idx)} không khớp body_sha256`)
    }
    const b2 = body as Obj | null
    if (RECORD_TYPES.has(e.type) && e.subject !== recordId) {
      fail('PROCESS_LINK', `lá ${repr(e.idx)} (${e.type}) không thuộc bản ghi của niêm phong`)
    }
    if (e.type === 'object.clean') {
      if (b2 === null || get(b2, 'upload_id') !== e.subject || get(b2, 'record_id') !== recordId
        || typeof get(b2, 'sha256') !== 'string') {
        fail('PROCESS_LINK', `lá ${repr(e.idx)} (object.clean) không nối được với tệp của bản ghi`)
      }
      const sha = get(b2, 'sha256') as string
      if (!ownClean.has(sha)) ownClean.set(sha, e.idx)
    }
    if (e.type === 'pii.detected') {
      const counts = b2 === null ? undefined : get(b2, 'counts')
      const countsOk = isObj(counts) && Object.values(counts).every((v) => isInt(v) && v >= 0)
      if (b2 === null || get(b2, 'sha256') !== e.subject || !(attachments as unknown[]).includes(e.subject)
        || !ownClean.has(e.subject) || !countsOk) {
        fail('PROCESS_LINK', `lá ${repr(e.idx)} (pii.detected) không phải lần dò tệp của bản ghi này`)
      }
    }
    steps.push([e, b2])
  }
  const created = steps.filter(([e]) => e.type === 'record.created')
  if (created.length !== 1 || steps[0]![0].type !== 'record.created') {
    fail('PROCESS_RECORD', 'chứng nhận phải có đúng một lá record.created, đứng đầu')
  }
  const claims = [quarantine(steps, attachments as unknown[]), fourEyes(steps, agents), pii(steps, agents), ai(steps, agents)]
  return {
    ok: true, code: null, message: `OK: ${steps.length} bước trong cây ${repr(size)}`, claims,
    steps: steps.map(([e]) => ({ idx: e.idx, ts: e.ts, type: e.type, actorRef: e.actor_ref,
      agent: e.actor_ref !== null ? agents.get(e.actor_ref) ?? null : null })),
  }
}

// ---------------------------------------------------------------- kết luận
const claim = (key: ClaimKey, status: ClaimStatus, o: Partial<ProcessClaim> = {}): ProcessClaim =>
  ({ key, status, files: 0, proven: 0, approvers: 0, counts: {}, agents: [], ...o })

function quarantine(steps: Step[], attachments: unknown[]): ProcessClaim {
  if (attachments.length === 0) return claim('quarantine', 'none')
  const clean = new Set(steps.filter(([e, b]) => e.type === 'object.clean' && b !== null).map(([, b]) => get(b, 'sha256')))
  const proven = attachments.filter((a) => clean.has(a)).length
  return claim('quarantine', proven === attachments.length ? 'pass' : 'unproven', { files: attachments.length, proven })
}

function fourEyes(steps: Step[], agents: Map<string, string>): ProcessClaim {
  const tasks = steps.filter(([e]) => e.type === 'task.completed').map(([e]) => e)
  if (tasks.length === 0) return claim('four_eyes', 'unproven')
  const approvers = new Set(tasks.map((e) => e.actor_ref).filter((r) => r))
  const creator = steps[0]![0].actor_ref
  const submitters = new Set(steps.filter(([e]) => e.type === 'workflow.started').map(([e]) => e.actor_ref))
  const final = tasks[tasks.length - 1]!.actor_ref
  const bad = final === null || final === creator || submitters.has(final) || agents.has(final)
  return claim('four_eyes', bad ? 'warn' : 'pass', { approvers: approvers.size })
}

function pii(steps: Step[], agents: Map<string, string>): ProcessClaim {
  const counts: Record<string, number> = {}
  let detected = false
  for (const [e, b] of steps) {
    if (e.type === 'pii.detected' && b !== null) {
      detected = true
      for (const [k, v] of Object.entries(get(b, 'counts') as Obj)) counts[k] = (counts[k] ?? 0) + Number(v)
    }
  }
  const reviewed = steps.some(([e]) => e.type === 'pii.reviewed' && !!e.actor_ref && !agents.has(e.actor_ref))
  const found = Object.values(counts).reduce((x, y) => x + y, 0) > 0
  const status: ClaimStatus = reviewed ? 'pass' : found ? 'warn' : detected ? 'pass' : 'none'
  const sorted = Object.fromEntries(Object.keys(counts).sort().map((k) => [k, counts[k]!]))
  return claim('pii', status, { counts: sorted })
}

function ai(steps: Step[], agents: Map<string, string>): ProcessClaim {
  const mine = steps.map(([e]) => e).filter((e) => e.actor_ref !== null && agents.has(e.actor_ref))
  const labels = [...new Set(mine.map((e) => agents.get(e.actor_ref!)!))].sort()
  if (mine.length === 0) return claim('ai', 'none')
  if (mine.some((e) => DECISION_TYPES.has(e.type))) return claim('ai', 'warn', { agents: labels })
  const writes = mine.filter((e) => WRITE_TYPES.has(e.type)).map((e) => e.idx)
  if (writes.length === 0) return claim('ai', 'pass', { agents: labels })
  const lastWrite = writes.reduce((x, y) => (y > x ? y : x))
  const starts = steps.filter(([e]) => e.type === 'workflow.started').map(([e]) => e.idx)
  const lastStart = starts.length === 0 ? -1 : starts.reduce((x, y) => (y > x ? y : x))
  const confirmed = steps.some(([e]) => e.type === 'record.updated' && !!e.actor_ref && !agents.has(e.actor_ref)
    && lastWrite < e.idx && e.idx < lastStart)
  return claim('ai', confirmed ? 'pass' : 'warn', { agents: labels })
}

/** Nội bộ (cho test): như `verifyProcess` nhưng dùng `subtle` được truyền vào. */
export async function verifyProcessWith(subtle: SubtleCrypto, text: string): Promise<ProcessResult | null> {
  const bad = (code: ProcessFailCode, message: string): ProcessResult => ({ ok: false, code, message, steps: [], claims: [] })
  let b: unknown
  try {
    b = parseJson(text, { floats: 'keep', duplicates: 'reject' })
  } catch (e) {
    return bad('PROCESS_MALFORMED', `PROCESS_MALFORMED: không đọc được gói: ${(e as Error).message}`)
  }
  if (!isObj(b) || b.process === null || b.process === undefined) return null
  try {
    return await verify(subtle, b)
  } catch (e) {
    if (e instanceof Fail) return bad(e.code, e.message)
    const err = e instanceof Error ? e : new Error(String(e))
    return bad('PROCESS_MALFORMED', `PROCESS_MALFORMED: ${err.name}: ${err.message}`)
  }
}

/**
 * Kiểm mục `process` của gói (văn bản JSON nguyên vẹn, như `verifyBundle`). `null` khi gói không có mục này (gói
 * cũ). Chỉ có nghĩa khi `verifyBundle` trên cùng văn bản đã cho `ok`. Nhãn tác tử AI là lời khai của máy chủ.
 */
export function verifyProcess(text: string): Promise<ProcessResult | null> {
  return verifyProcessWith(globalThis.crypto?.subtle, text)
}
