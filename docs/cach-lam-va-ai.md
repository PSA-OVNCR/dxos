<!--
SPDX-FileCopyrightText: 2026 PSA_OVNCR
SPDX-License-Identifier: Apache-2.0
-->
# Cách dự án được làm ra, và phần dùng trợ lý AI

Trang này nói thẳng dự án được làm thế nào, để người đọc mã (và ban giám khảo) không phải đoán. Lịch sử Git của kho đã cho thấy điều
đó: phần lớn commit mang tên tác giả `Claude` (trợ lý AI của Anthropic, chạy qua Claude Code). Theo giải đáp G6 của BTC, đội được dùng
dịch vụ AI của bên thứ ba; đội chọn công khai cách dùng thay vì để người đọc tự suy.

## Ai làm gì

| Việc | Người quyết định và chịu trách nhiệm | Trợ lý AI làm |
|---|---|---|
| Chọn bài toán, phạm vi, ba mệnh đề phải chứng minh (P1–P3), tiêu chí E1–E3 | Đội (trưởng nhóm duyệt từng bản spec) | Soạn bản nháp, nêu phương án và cái giá của từng phương án |
| Thiết kế: năm bất biến I1–I5, chính sách sàn F1–F8, mô hình đe dọa X1–X4 | Đội duyệt; các quyết định ghi thành ADR và "ruling" có lý do | Viết spec, phản biện chéo giữa các phiên |
| Viết mã, test, tài liệu | Đội giao việc theo kế hoạch từng task, đọc và nhận kết quả | Viết phần lớn mã và test theo quy trình viết test trước |
| Chạy thật trên máy (Docker, Keycloak, Flowable, OpenBao, trình duyệt) | Đội, trên máy của đội; kết quả ghi ở `docs/progress/` | Không có máy thật: chỉ chạy được test đơn vị và integration |
| Giấy phép phụ thuộc, ngoại lệ, nội dung pháp lý | Trưởng nhóm duyệt từng ngoại lệ (`LICENSES-THIRD-PARTY.md`) | Kê khai, quét tự động |
| Gắn tag, phát hành, cấu hình repo, khóa, mật khẩu | Chỉ đội | Không được làm |

Quy ước bắt buộc với trợ lý, áp dụng từ đầu (`docs/handoff/HANDOFF.md`, mục 1):

- **Không nói "đã kiểm thử" nếu chưa chạy.** Vì vậy README và `docs/acceptance.md` tách rõ "có mã, có test" với "đã chạy thật", kèm mã
  việc (V..) cho từng thứ chưa chạy.
- Mỗi quyết định trợ lý tự đưa ra phải ghi thành *ruling*: quyết định, lý do, cái giá nếu sai, để đội xem lại và bác được.
- Trợ lý không nhập mật khẩu, không chấp nhận điều khoản, không đưa bí mật vào kho.

## Dấu vết kiểm chứng được

- Bản thiết kế và nhật ký thay đổi của nó: `docs/superpowers/specs/`. Kế hoạch từng mốc: `docs/superpowers/plans/`.
- Sổ quyết định và các vòng rà soát: `docs/handoff/`.
- Biên bản những lần chạy thật, kèm ảnh và tệp JUnit: `docs/progress/`, `docs/evidence/`.
- Ma trận nghiệm thu AT-01..AT-28, mỗi dòng trỏ tới test có thật và nói rõ đã chạy ở đâu: `docs/acceptance.md`.

## Giới hạn của cách làm này

- Mã do AI viết vẫn có thể sai theo cách mà test của chính nó không bắt được. Biện pháp của đội: bảng thử vượt rào chạy trên stack thật
  (`make vuot-rao`), kiểm thử trên trình duyệt thật, và mời người ngoài đội dựng lại từ nguồn (AT-23) và viết ứng dụng mới (AT-26).
- Lịch sử commit không phản ánh công sức đọc, duyệt, chạy thử và quyết định của từng thành viên. Phần đó nằm ở các ruling và biên bản.

## Thành viên phụ trách từng phần

> **Đội điền trước khi nộp bài** (không để trợ lý điền thay): mỗi thành viên nhận phần mình trả lời được trước ban giám khảo.

| Phần | Thành viên phụ trách |
|---|---|
| Sổ cái Merkle, STH, neo, witness, gói bằng chứng (`libs/dxos-proof`, `core/.../ledger`, `witness/`) | *(chưa điền)* |
| PDP, guard, manifest và installer, cầu nối Flowable (`core/.../policy`, `registry`, `workflow`) | *(chưa điền)* |
| Kiểm dịch tệp, dữ liệu cá nhân, Viewer, SDK và giao diện (`core/.../objects`, `pii`, `viewer/`, `sdk/js`, `apps/`) | *(chưa điền)* |
