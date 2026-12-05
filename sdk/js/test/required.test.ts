// SPDX-FileCopyrightText: 2026 PSA_OVNCR
// SPDX-License-Identifier: Apache-2.0
import { describe, expect, test } from 'vitest'
import { missingRequired } from '../src/format'
import type { ManifestView } from '../src/types'

const view = (guards: string[][]): ManifestView => ({
  app: { id: 'a', version: '1.0.0', name: 'A' }, roles: ['r'],
  collections: { c: { fields: { x: { type: 'string', label: 'Trường X' }, y: { type: 'string' }, z: { type: 'date' } } } },
  workflow: { tasks: Object.fromEntries(guards.map((g, i) => [`t${i}`, { role: 'r', guards: g }])), decisions: {} },
  policies: { pii: { reveal_roles: [], erase_roles: [] }, seal: null },
} as unknown as ManifestView)

describe('missingRequired', () => {
  test('lists, in declaration order and once, the empty fields that a field_required guard of any task asks for', () => {
    const v = view([['attachments_clean', 'field_required:x'], ['field_required:z', 'field_required:x']])
    expect(missingRequired(v, 'c', {})).toEqual(['x', 'z'])
    expect(missingRequired(v, 'c', { x: '', z: null })).toEqual(['x', 'z'])
    expect(missingRequired(v, 'c', { x: 'có', z: '2026-12-05' })).toEqual([])
  })

  test('ignores other guards, fields of other collections and an app without a workflow', () => {
    expect(missingRequired(view([['pii_reviewed', 'field_required:khac']]), 'c', {})).toEqual([])
    expect(missingRequired({ ...view([]), workflow: null }, 'c', {})).toEqual([])
    expect(missingRequired(view([['field_required:x']]), 'khong-co', {})).toEqual([])
  })
})
