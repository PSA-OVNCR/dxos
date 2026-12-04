<!--
SPDX-FileCopyrightText: 2026 PSA_OVNCR
SPDX-License-Identifier: Apache-2.0
-->
# Ứng dụng C: Tiếp nhận văn bản đến

Văn bản đến (thường là bản scan) được **trợ lý AI** tạo hồ sơ nháp và điền sẵn cơ quan ban hành, số ký hiệu, ngày, trích yếu từ chữ
**đã che dữ liệu cá nhân**; văn thư kiểm tra xác thực, sửa, ghi đơn vị nhận và hạn giải quyết rồi trình; lãnh đạo đồng ý hoặc trả
lại; hồ sơ được niêm phong làm biên nhận "đã vào sổ". Ứng dụng chỉ **vận dụng** Nghị định 30/2020/NĐ-CP (Điều 21–23), xem
[docs/legal-mapping.md](../../docs/legal-mapping.md#ứng-dụng-c-và-tác-tử-ai).

Lõi bảo đảm trợ lý không trình, không duyệt, không xem bản rõ (chính sách sàn F9), dù manifest này có cấp vai trò gì: xem
[docs/tac-tu-ai.md](../../docs/tac-tu-ai.md). Cài bằng manifest, không sửa `core/`:

```bash
dxos --server https://admin.<miền> app install apps/van-ban-den          # quản trị viên A
dxos --server https://admin.<miền> app approve van-ban-den 1.1.0         # quản trị viên B
```

Đã cài 1.0.0 thì nâng lên 1.1.0 cũng bằng hai lệnh trên. 1.1.0 chỉ cộng thêm (P2-D14): ba trường không bắt buộc (liên kết đối soát,
đơn vị hoặc người nhận, hạn giải quyết) và guard `field_required:don_vi_nhan` ở bước chỉ đạo; chính sách niêm phong giữ nguyên nên
nâng được cả khi đã có hồ sơ niêm phong. Hồ sơ đang chờ chỉ đạo lúc nâng cấp mà chưa có đơn vị nhận sẽ bị guard chặn khi lãnh đạo
đồng ý: lãnh đạo trả lại để văn thư bổ sung.

Giao diện web: `/apps/van-ban-den/` (mã ở `web/`, dựng cùng các SPA khác bằng `make web-build`). Hồ sơ do trợ lý tạo có nhãn
"Đề xuất của trợ lý AI"; văn thư phải lưu (xác nhận) các trường thì nút "Trình lãnh đạo" mới mở, và khi lưu thì ghi chú của trợ lý
được xóa. Hồ sơ bị lãnh đạo trả lại mở ra vẫn sửa và trình lại được; hồ sơ đang chờ chỉ đạo hoặc đã vào sổ thì hiện các trường ở
dạng chỉ đọc. Trợ lý: lệnh `dxos-tro-ly` của gói `dxos-cli` (mục "Cài đặt" của tài liệu trên).

Từ 1.1.0:

- **Xác thực văn bản đến** (Điều 21 khoản 2): văn thư dán liên kết đối soát (`https://<máy chủ>/apps/verify/#<mã>`) hoặc mã niêm
  phong của văn bản vào ô "Liên kết đối soát của nơi gửi" rồi lưu. Niêm phong do chính máy chủ này cấp được kiểm ngay: sha256 của tệp
  nhận được phải nằm trong niêm phong ("Khớp"); khác thì "Không khớp", đã thu hồi hay cổng báo không đạt đều hiện đỏ. Niêm phong
  của máy chủ khác: ứng dụng không gọi ra ngoài (CSP chỉ cho kết nối cùng máy chủ), chỉ đưa liên kết để mở trang đối soát của nơi
  gửi và chọn tệp ở đó. App C **không** kiểm chữ ký số.
- **Sổ đăng ký văn bản đến** (Điều 22): mọi hồ sơ có số đến, năm mới nhất trước, nút "In sổ".
- **Phân phối** (Điều 23 khoản 4): văn thư ghi đơn vị hoặc người nhận và hạn giải quyết trước khi trình (bản ghi khóa khi đang trong
  quy trình, lõi không lưu lời bình của lãnh đạo); hộp việc của lãnh đạo hiện cả hai và liên kết tới hồ sơ.
