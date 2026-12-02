<!--
SPDX-FileCopyrightText: 2026 PSA_OVNCR
SPDX-License-Identifier: Apache-2.0
-->
# 30/11/2026: chứng nhận quy trình, F10 và giám sát tác tử AI, công bố khóa trên tên miền

Ba thay đổi cùng nhắm một câu: người nhận văn bản tự kiểm được không chỉ "tệp chưa bị sửa" mà cả "tệp đi đúng quy trình, do
đúng tổ chức cấp". Trạng thái lúc ghi: nằm trong cây làm việc của nhánh `improve/olp-submission`, **chưa commit**, chưa
triển khai lên bản demo.

| Phần | Làm gì | Tài liệu |
|---|---|---|
| Chứng nhận quy trình | Gói bằng chứng có mục `process` (`dxos-process/1`): các bước của bản ghi trước lúc niêm phong, mỗi bước kèm inclusion proof trong cùng STH. Bốn kết luận tự kiểm: quét mã độc, bốn mắt, dữ liệu cá nhân, trợ lý AI. Cổng đối soát có mục "Quy trình đã qua"; `dxos-witness verify-bundle` in bốn kết luận | `docs/pha-he.md` |
| Lỗi lộ lần dò của tệp trùng | Dòng đời và chứng nhận chỉ lấy lá `pii.detected` đứng sau lá `object.clean` của chính bản ghi | `docs/pha-he.md`, mục "Giới hạn" |
| F10 và giám sát tác tử | Bản ghi tác tử AI vừa ghi chỉ trình được sau khi một người lưu lại (trước đây chỉ giao diện App C ép). Migration 011 `agent_drafts`. Màn hình "Tác tử AI" ở `/ui/` và `GET /admin/v1/agents`. `dxos-tro-ly` ghi digest của mô hình | `docs/tac-tu-ai.md` |
| Công bố khóa trên tên miền | Tệp `/.well-known/dxos-issuer.json` (`dxos-issuer/1`); `dxos-witness issuer-file` và `verify-bundle --issuer-domain`; `DXOS_ORG_DOMAIN`, `DXOS_ISSUER_ORIGIN`; dòng tên miền trên cổng | `docs/cong-bo-khoa.md` |
| Chứng kiến chéo | Chỉ thiết kế, chưa có mã | `docs/superpowers/specs/2026-11-30-chung-kien-cheo-design.md` |

## Đã chạy (máy làm việc)

| Bộ | Kết quả |
|---|---|
| Lint, REUSE | `ruff check .` sạch; `reuse lint` 806/806 tệp |
| Test đơn vị Python | **2340 đạt**, 24 bỏ qua (cần công cụ ngoài: `ots`, binary caddy, …), 0 lỗi |
| Integration (`deploy/compose.test.yaml`: PostgreSQL, Flowable, OpenBao, SeaweedFS thật) | **527 đạt**, 1 bỏ qua (test trình duyệt tùy chọn), 0 lỗi; trong đó 12 test mới: `test_process_attestation.py` (5), `test_agent_drafts.py` (7) |
| Vector dùng chung Python ↔ trình duyệt | 26 vector `sdk/js/test/vectors/process/`: `dxos_witness.process` và `verifyProcess` ra cùng mã và cùng kết luận; gói của mọi vector kiểm đạt cả khi có ghim repo neo |
| Vitest | SDK 381, cổng đối soát 61, trang quản trị 50, App B 106, App C 13, ví dụ 10 đạt. App A: 155 đạt, 6 test `viewer.test.ts` đỏ trên Node 24 (lỗi cũ, repo yêu cầu Node 22; App A không bị sửa) |
| Typecheck và build | `vue-tsc` mọi workspace sạch; `vite build` 7 workspace đạt |
| Playwright của cổng đối soát (Chromium thật, CSP thật, API giả) | **21/21** trong image Playwright đã ghim (`ops/web_live.sh`), gồm 5 test mới ở `verify-portal/app/e2e/process.spec.ts`: bốn kết luận đạt, cảnh báo AI, gói bị sửa một bước, tên miền không khai, tên miền khai mà bản dựng không được đọc (không gọi mạng, không vi phạm CSP) |
| Caddyfile | `caddy adapt` bằng image đã ghim; test Caddy sống 9/9 với binary của image đó (`CADDY_BIN`), gồm test mới cho `DXOS_ISSUER_ORIGIN` |

Lỗi tìm ra khi test tích hợp và đã sửa: lá `pii.detected` không gắn app (kết quả dò dùng chung giữa các app), nên bộ kiểm phải
cho `app_id` null ở riêng loại lá này. Khi viết test Playwright: nếu máy chủ khai tên miền mà Caddy chưa mở CSP, trình duyệt sẽ
báo vi phạm CSP mỗi lần mở trang; cổng giờ chỉ đọc tệp công bố khóa khi được dựng với đúng origin đó (`VITE_ISSUER_ORIGIN`, lấy từ
`DXOS_ISSUER_ORIGIN` của `.env`).

## Chưa chạy

- `ops/web_live.sh` với stack đầy đủ và Keycloak thật cho mục "Quy trình đã qua" và màn hình "Tác tử AI".
- Bản demo `dxos.v1.ovncr.vn`: chưa cập nhật; chưa đặt `DXOS_ORG_DOMAIN`, chưa có tệp công bố khóa trên tên miền thật nào.
- Chứng kiến chéo giữa các máy chủ: mới là thiết kế.
