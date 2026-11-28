// SPDX-FileCopyrightText: 2026 PSA_OVNCR
// SPDX-License-Identifier: Apache-2.0
// Nhãn tiếng Việt cho dòng đời bản ghi (LineagePanel). Loại sự kiện lạ thì hiện nguyên mã, không đoán.
import type { LineageItem } from '../types'

const LABELS: Record<string, string> = {
  'record.created': 'Tạo bản ghi',
  'record.updated': 'Sửa nội dung',
  'field.revealed': 'Xem bản rõ dữ liệu cá nhân',
  'upload.staged': 'Tải tệp lên (chờ kiểm dịch)',
  'object.clean': 'Tệp qua kiểm dịch: sạch',
  'object.infected': 'Tệp nhiễm mã độc: đã cách ly',
  'object.rejected': 'Tệp bị từ chối',
  'pii.detected': 'Phát hiện dữ liệu cá nhân trong tệp',
  'pii.reviewed': 'Đã rà dữ liệu cá nhân',
  'pii.erased': 'Xóa dữ liệu cá nhân',
  'workflow.started': 'Trình duyệt',
  'task.completed': 'Hoàn thành một bước duyệt',
  'workflow.completed': 'Kết thúc quy trình duyệt',
  'record.sealed': 'Niêm phong',
  'record.revoked': 'Thu hồi niêm phong',
}

export function lineageLabel(type: string): string {
  return LABELS[type] ?? type
}

/** Mức bằng chứng của một mục: neo công khai mạnh hơn đã ký, đã ký mạnh hơn mới ghi sổ. */
export function proofLabel(item: Pick<LineageItem, 'signed' | 'anchored'>): string {
  if (item.anchored) return 'Đã neo công khai'
  if (item.signed) return 'Đã ký vào đầu cây, chưa neo'
  return 'Đã ghi sổ, chờ ký'
}
