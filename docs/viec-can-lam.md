<!--
SPDX-FileCopyrightText: 2026 PSA_OVNCR
SPDX-License-Identifier: Apache-2.0
-->
# Việc đang mở

Danh sách này gom các việc còn mở từ `docs/progress/2026-10-21-tong-ket-tien-do.md` (mã V..) thành dạng đọc được với người ngoài đội.
**Nơi theo dõi chính thức là [Issues của kho](https://github.com/PSA-OVNCR/dxos/issues)**; cuối trang có lệnh tạo sẵn các issue này.

## Dễ bắt đầu (người ngoài đội làm được, không cần quyền gì)

| Việc | Mã | Bạn cần | Kết quả mong đợi |
|---|---|---|---|
| Dựng từ nguồn trên máy Ubuntu 24.04 sạch theo `BUILD.md` và ghi lại mọi chỗ vướng | V45 (AT-23) | Máy hoặc máy ảo 8 GB RAM, khoảng 1 giờ | Một issue kèm đầu ra `ops/doctor.sh` và danh sách chỗ vướng |
| Viết một ứng dụng mới theo `docs/tutorial-app-30-phut.md` mà không sửa `core/` | V46 (AT-26) | Stack đang chạy, khoảng 30–60 phút | Biên bản theo `docs/at26-checklist.md` |
| Chạy một witness độc lập trên tài khoản GitHub hoặc máy của bạn | runbook-anchor mục 5 | Python ≥ 3.12 hoặc GitHub Actions | Link repo witness của bạn, ghi vào `docs/evidence/README.md` |
| Dùng thử cổng đối soát với một tệp đã nhận và báo chỗ khó hiểu | — | Trình duyệt | Issue loại "feature" hoặc "bug" |

## Cần máy chủ hoặc quyền của đội

| Việc | Mã |
|---|---|
| Triển khai lên VPS bằng `ops/deploy.sh` theo tag đã ký; đo RAM (AT-22); AT-13 trên image đã phát hành | V29, V20, V13 |
| Tạo khóa ký tag cho các bản sau 1.0.0, đưa khóa công khai vào `deploy/allowed_signers` | V42 |
| Chạy thật: Playwright App A sau khi có dò dữ liệu cá nhân; Viewer trong container; trang quản trị với Keycloak thật; `make demo-seed` | V39, V40, V41, V44 |
| Diễn tập sao lưu và khôi phục AT-21 | V43 |
| Nối repo neo thật, đặt `VITE_ANCHOR_RAW_BASE`; ảnh AT-18 (force-push bị từ chối); OpenTimestamps trên VPS | V34, V13, V32 |
| Bật GitHub Pages cho `docs/`, đặt chủ đề repo | V38 |
| Chạy khối "Dòng đời của bản ghi" (`docs/pha-he.md`) trên trình duyệt thật và thêm vào bộ Playwright live | mới |
| Tạo vai trò `dxos-agent` và client `dxos-agent-tiep-nhan` trong Keycloak, cài ứng dụng C, chạy `dxos-tro-ly` với một văn bản đến thật (`docs/tac-tu-ai.md`, mục Cài đặt) | mới |
| Chạy giao diện web của ứng dụng C trên trình duyệt thật (`/apps/van-ban-den/`), thêm vào bộ Playwright live | mới |
| Dựng lại image `trust-core` (có Tesseract), tải một bản scan thật nhiều trang, đo thời gian OCR (`docs/ocr.md`) | mới |
| Quay video dự phòng, tập demo | V47, V48 |
| Gắn tag `v1.0.0`, gửi bài (mã đã đóng băng 05/12/2026) | V50 |

## Hướng phát triển (chưa lên kế hoạch)

- Tìm kiếm toàn văn trên chữ của văn bản, kể cả chữ nhận dạng từ bản scan (OCR hiện chỉ phục vụ dò dữ liệu cá nhân).
- Gói bằng chứng cho các bước sau niêm phong (thu hồi, xóa dữ liệu cá nhân); các bước trước niêm phong đã có ở chứng nhận quy trình (`docs/pha-he.md`).
- Chứng kiến chéo giữa các máy chủ DX-OS (thiết kế: `docs/superpowers/specs/2026-11-30-chung-kien-cheo-design.md`).
- Đa thuê bao trên một bản cài; hiện mỗi tổ chức một bản cài.
- Phát hành `dxos-proof` lên PyPI và `dxos-sdk-js` lên npm.

## Tạo các issue này bằng `gh`

Chạy một lần trên máy đã `gh auth login` với tài khoản có quyền ghi vào kho:

```bash
R=PSA-OVNCR/dxos
gh label create "good first issue" -R $R --color 7057ff 2>/dev/null || true
gh label create "can-may-that" -R $R --color d93f0b --description "Cần chạy trên máy thật hoặc VPS" 2>/dev/null || true
gh issue create -R $R -l "good first issue" -t "AT-23: dựng từ nguồn trên Ubuntu 24.04 sạch (V45)" -b "Làm theo BUILD.md, mục 'Máy Ubuntu 24.04 sạch, từng lệnh'. Dán đầu ra ops/doctor.sh và mọi chỗ vướng vào đây."
gh issue create -R $R -l "good first issue" -t "AT-26: người ngoài đội viết app mới trong 30 phút (V46)" -b "Làm theo docs/tutorial-app-30-phut.md và docs/at26-checklist.md."
gh issue create -R $R -l "good first issue" -t "Mời witness độc lập chạy dxos-witness" -b "Xem witness/template/README.md và docs/runbook-anchor.md mục 5."
gh issue create -R $R -l "can-may-that" -t "Triển khai lên VPS theo tag đã ký (V29, V42)" -b "docs/runbook-deploy.md. Kèm AT-13 trên image đã phát hành (V20) và đo RAM AT-22."
gh issue create -R $R -l "can-may-that" -t "Chạy thật S1–S3 và demo-seed (V39, V40, V41, V44)" -b "Xem docs/progress/2026-10-21-tong-ket-tien-do.md mục 14.3."
gh issue create -R $R -l "can-may-that" -t "Diễn tập sao lưu và khôi phục AT-21 (V43)" -b "docs/runbook-backup.md, ops/at21_drill.sh."
gh issue create -R $R -l "can-may-that" -t "Nối repo neo thật và chụp AT-18 (V34, V13)" -b "docs/runbook-anchor.md mục 2–4."
gh issue create -R $R -l "can-may-that" -t "Dòng đời bản ghi: chạy trên trình duyệt thật, thêm vào Playwright live" -b "docs/pha-he.md. Mới có integration test và Vitest."
gh issue create -R $R -t "Bật GitHub Pages cho docs/ và đặt chủ đề repo (V38)" -b "Settings > Pages; Settings > About > Topics."
gh issue create -R $R -t "Gắn tag v1.0.0, gửi bài trước 17:00 06/12/2026 (V50)" -b "docs/nop-bai.md mục 5."
gh issue create -R $R -l "can-may-that" -t "OCR: chạy trên stack đầy đủ với bản scan thật" -b "docs/ocr.md. Đã có test với Tesseract thật trên tệp mẫu; cần đo trên bản scan nhiều trang."
```
