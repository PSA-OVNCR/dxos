<!--
SPDX-FileCopyrightText: 2026 PSA_OVNCR
SPDX-License-Identifier: Apache-2.0
-->
# Ứng dụng C: Tiếp nhận văn bản đến

Văn bản đến (thường là bản scan) được **trợ lý AI** tạo hồ sơ nháp và điền sẵn cơ quan ban hành, số ký hiệu, ngày, trích yếu từ chữ
**đã che dữ liệu cá nhân**; văn thư sửa và trình; lãnh đạo cho ý kiến chỉ đạo; hồ sơ được niêm phong làm biên nhận "đã vào sổ".

Lõi bảo đảm trợ lý không trình, không duyệt, không xem bản rõ (chính sách sàn F9), dù manifest này có cấp vai trò gì: xem
[docs/tac-tu-ai.md](../../docs/tac-tu-ai.md). Cài bằng manifest, không sửa `core/`:

```bash
dxos --server https://admin.<miền> app install apps/van-ban-den          # quản trị viên A
dxos --server https://admin.<miền> app approve van-ban-den 1.0.0         # quản trị viên B
```

Trợ lý: lệnh `dxos-tro-ly` của gói `dxos-cli` (mục "Cài đặt" của tài liệu trên). Chưa có giao diện web riêng cho ứng dụng này.
