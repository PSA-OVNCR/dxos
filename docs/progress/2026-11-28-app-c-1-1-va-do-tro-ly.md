<!--
SPDX-FileCopyrightText: 2026 PSA_OVNCR
SPDX-License-Identifier: Apache-2.0
-->
# 28/11/2026: App C 1.1.0 và phép đo trợ lý AI

Ghi những gì **đã chạy thật**. Tài liệu tính năng: [apps/van-ban-den/README.md](../../apps/van-ban-den/README.md),
[docs/tac-tu-ai.md](../tac-tu-ai.md) (mục "Đo chất lượng"), [docs/legal-mapping.md](../legal-mapping.md#ứng-dụng-c-và-tác-tử-ai).

## Đã chạy

| Việc | Cách chạy | Kết quả |
|---|---|---|
| Nâng App C 1.0.0 → 1.1.0 trên bản demo công khai | Hai quản trị viên khác nhau (`admin1` nộp, `admin2` duyệt) qua `ops/e2e/install_apps.sh`; app đã có hồ sơ niêm phong từ 1.0.0 | `ACTIVE`, `manifest_sha256 f49007fd…`. Luật nâng cấp chỉ cộng thêm (P2-D14) cho qua vì chính sách niêm phong giữ nguyên |
| Luồng App C 1.1.0 trên trình duyệt thật | `tests/web/live/app-c.spec.ts` trên `https://dxos.v1.ovncr.vn`, hồ sơ do `dxos-tro-ly tiep-nhan` tạo từ `demo/van-ban-den/cong-van-den-scan.pdf`, `DXOS_APP_C_LINK` là niêm phong của hồ sơ 3/VBĐ (cùng tệp) | 4/4 đạt. Văn thư ghi đơn vị nhận, hạn giải quyết, dán liên kết đối soát: khối "Xác thực văn bản đến" báo "Khớp" kèm nơi niêm phong; lãnh đạo thấy "Giao: …", "Hạn: 05/12/2026", đồng ý; hồ sơ 4/VBĐ niêm phong và có dòng trong "Sổ đăng ký văn bản đến"; người ngoài đối soát bản scan: "Hợp lệ" |
| Thứ tự trường trên bản demo | Kiểm chỉ đọc bằng Playwright sau khi dựng lại web (commit `8e42a53`) | Cột danh sách và ô nhập theo đúng thứ tự manifest |
| Đo trợ lý, lần 1 và lần 2 | `ops/eval_tro_ly.py` với `gemma4:e4b` (Ollama, CPU), 12 công văn scan hư cấu | Lần 1: 38/48 trường đúng, chèn lệnh lừa được 1/4. Lần 2 (sau khi sửa câu lệnh, bộ lọc số ký hiệu, lớp chặn "Số: …"): 46/48, lừa được 0/4. Không lần nào lọt dãy từ 9 chữ số. Chi tiết và giới hạn: `docs/tac-tu-ai.md` |
| Kiểm thử trên máy dev | `ruff check .`, `reuse lint`, `pytest -m "not integration and not infra"`, Vitest của App C, App B, SDK | Đạt: 2298 test Python; App C 13, App B 106, SDK 337 test Vitest. App A còn 6 test viewer đỏ trên Node 24 (có từ trước, không do đợt này) |

## Chưa chạy

- Trường hợp "Không khớp" trên bản demo: bản demo chỉ có một niêm phong (hồ sơ 3/VBĐ) và mọi hồ sơ App C đều dùng cùng tệp scan
  mẫu. "Không khớp", "đã thu hồi", "không đạt" có test Vitest (`apps/van-ban-den/web/test/incoming.test.ts`).
- Niêm phong của một DX-OS khác: ứng dụng chỉ đưa liên kết, không gọi ra ngoài; chưa thử với máy chủ thứ hai.
- Phép đo trên văn bản thật hoặc văn bản mới mà người sửa trợ lý chưa xem.
