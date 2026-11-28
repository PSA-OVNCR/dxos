<!--
SPDX-FileCopyrightText: 2026 PSA_OVNCR
SPDX-License-Identifier: Apache-2.0
-->
# Nhận dạng chữ (OCR) cho PDF scan

Công văn đến ở Việt Nam phần lớn là **bản scan**: PDF chỉ có ảnh, không có lớp chữ. Trước bản này, lõi từ chối mọi tệp như vậy ở
bước kiểm PDF (`NO_TEXT_LAYER`), vì bộ dò dữ liệu cá nhân chỉ đọc được lớp chữ. Nay worker nhận dạng chữ của những trang đó bằng
**Tesseract** rồi dò như với PDF thường, nên bản scan có CCCD, số điện thoại, số tài khoản cũng được dò, che và khóa bản gốc.

Thuộc không gian **[I] Trí tuệ số** của đề DX-OS ("Động cơ nhận dạng và bóc tách văn bản (OCR)"), và giữ đúng tinh thần
human-in-the-loop của Quick-guide: máy nhận dạng và đề xuất che, người có thẩm quyền vẫn phải rà (guard `pii_reviewed`).

## Luồng xử lý

1. Tệp qua ClamAV như mọi tệp. Bước kiểm PDF nhận tệp không có lớp chữ **khi OCR đang bật** (`DXOS_OCR_LANGS` khác rỗng).
2. Việc nền `pii_detect` đọc lớp chữ từng trang. Trang nào không có chữ thì dựng thành ảnh 300 dpi bằng PDFium (khổ đang hiển thị,
   đã tính xoay trang) và đưa cho `tesseract` qua stdin; kết quả TSV cho từng từ và hộp bao của nó.
3. Hộp điểm ảnh được đổi sang PDF point, gốc dưới-trái, đúng quy ước của bộ dò, nên bộ dò và bản che dùng lại nguyên vẹn. Bản che
   dựng lại trang thành ảnh và tô đen đúng chỗ trên bản scan.
4. Kết quả ghi vào `pii_scans` với `detector = dxos-pii/1+ocr`. Danh sách tệp đính kèm có thêm `"ocr": true`; giao diện ghi
   "Bản scan: chữ được nhận dạng tự động (OCR) trước khi dò; nhận dạng có thể sót, người rà vẫn cần xem lại."

## Fail-closed

| Tình huống | Kết quả |
|---|---|
| Không có chương trình `tesseract`, hết giờ (mặc định 120 giây một trang), mã thoát khác 0, TSV hỏng | Lần dò là `FAILED`: bản gốc giữ khóa, cần người rà |
| Số trang cần OCR vượt `DXOS_OCR_MAX_PAGES` (mặc định 50) | `FAILED` như trên |
| OCR chạy xong nhưng không đọc ra số nào | `DONE`, 0 phát hiện, có ghi chú "Bản scan" để người rà biết đây là kết quả nhận dạng |
| OCR tắt (`DXOS_OCR_LANGS=`) | Như trước: PDF không có lớp chữ bị từ chối `NO_TEXT_LAYER` |

Không bao giờ coi trang không đọc được là "không có dữ liệu cá nhân". Nội dung nhận dạng được không vào log, thông báo lỗi hay sổ
cái (bất biến I5): sổ cái chỉ có số phát hiện theo loại, như với PDF thường.

## Cấu hình (worker)

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `DXOS_OCR_LANGS` | rỗng trong mã; `vie+eng` trong `deploy/compose.yaml` | Ngôn ngữ Tesseract. Rỗng là tắt |
| `DXOS_OCR_COMMAND` | `tesseract` | Lệnh chạy (không qua shell) |
| `DXOS_OCR_DPI` | `300` | Độ phân giải dựng ảnh trang (100–600) |
| `DXOS_OCR_MAX_PAGES` | `50` | Số trang tối đa cần OCR trong một tệp (1–200) |
| `DXOS_OCR_TIMEOUT_S` | `120` | Thời gian tối đa cho một trang |

Image `trust-core` cài sẵn `tesseract-ocr`, `tesseract-ocr-vie`, `tesseract-ocr-eng` (Debian 13: Tesseract 5.5.0, dữ liệu 4.1.0);
image lớn thêm khoảng 40 MB. Tesseract chạy như chương trình độc lập trong container worker, không cần mạng, một luồng
(`OMP_THREAD_LIMIT=1`) để không chiếm hết CPU của máy chủ.

## Đã kiểm

- `core/tests/test_pii_ocr.py`: đọc TSV, đổi toạ độ, ghép chữ, các đường lỗi, bật và tắt. Một test chạy **Tesseract thật** trên
  `core/tests/fixtures/files/scanned-pii.pdf` (bản "scan" 200 dpi của tệp mẫu hư cấu, có một trang xoay 90°) và so với kết quả dò
  trên lớp chữ của bản gốc: cả ba số (CCCD, SĐT, STK) được nhận, hộp lệch dưới 4 point. Test này tự bỏ qua trên máy không có
  Tesseract; ngày 27/11/2026 đã chạy đạt trong container Debian 13 có `tesseract-ocr-vie` (21/21 test của tệp).
- `core/tests/integration/test_ocr_flow.py`: cả luồng trên PostgreSQL và SeaweedFS thật, với Tesseract giả
  (`core/tests/helpers/fake_tesseract.py`): bản scan được nhận, dò, có bản che, bản gốc khóa; OCR lỗi thì `FAILED`; OCR tắt thì
  `NO_TEXT_LAYER`.
- **Chưa** chạy trên stack đầy đủ với image `trust-core` mới dựng, và chưa đo thời gian trên bản scan thật nhiều trang.

## Giới hạn

- Trang **có** lớp chữ nhưng có thêm ảnh chứa số (ví dụ ảnh chụp CCCD dán vào văn bản đánh máy) không được OCR: chỉ trang không có chữ
  nào mới được nhận dạng.
- Chất lượng phụ thuộc bản scan: ảnh mờ, nghiêng nhiều, chữ viết tay thì nhận dạng có thể sót số. Vì vậy kết quả là **gợi ý che**,
  người rà vẫn phải xem.
- OCR chỉ phục vụ dò dữ liệu cá nhân; chữ nhận dạng được không được lưu, chưa dùng cho tìm kiếm toàn văn.
