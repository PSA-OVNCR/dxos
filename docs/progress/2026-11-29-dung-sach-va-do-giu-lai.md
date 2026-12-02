<!--
SPDX-FileCopyrightText: 2026 PSA_OVNCR
SPDX-License-Identifier: Apache-2.0
-->
# 29/11/2026: job integration của CI, dựng sạch trên Ubuntu 24.04, bộ đo giữ lại

Ghi những gì **đã chạy thật**. Máy dựng sạch là một máy Ubuntu 24.04.5 của lab (i7-12700F, 31 GB RAM), chưa từng có DX-OS,
dùng chung với dự án khác. Caddy chỉ nghe `127.0.0.1` và cầu `docker0` qua một overlay ngoài repo (xem BUILD.md, mục 6).

## Đã chạy

| Việc | Cách chạy | Kết quả |
|---|---|---|
| Job `integration` của CI (đỏ trên `main` từ 26/11/2026, commit `ae056e3` trở đi) | Đúng các bước của `.github/workflows/ci.yml` trên máy dựng sạch: Python 3.12.3, `make dev-install` (cài pytest 9.2.0), `deploy/compose.test.yaml`, `pytest -m integration` | Trước khi sửa: 515 đạt, 2 lỗi lúc teardown (`'State' object has no attribute 'pool'`), giống CI. Nguyên nhân: `requirements-dev.txt` để `pytest>=8`; từ pytest 9.2, `monkeypatch.setattr` lấy giá trị cũ trong `__dict__`, còn `State` của Starlette giữ dữ liệu ở `_state`, nên lúc hoàn tác pytest xóa `app.state.pool`. Sửa ở test (đổi pool bằng tay). Sau khi sửa: `test_workflow_api.py` 37/37 trên máy đó; cả bộ trên máy làm việc: xem dòng cuối bảng |
| Dựng từ mã nguồn theo BUILD.md | `git clone https://github.com/PSA-OVNCR/dxos.git` (`main`, `cda07a7`), `.env` từ `.env.example` với `DXOS_ORG_NAME` thật, dev-lite và overlay e2e `up -d --build` | 7 phút 24 giây từ lúc chưa có image nào tới lúc mọi container `healthy` |
| OpenBao | `bao operator init` một khóa, `unseal`, `init.sh`, ghi `OPENBAO_CORE_TOKEN`, tạo lại hai container lõi | `/verify/v1/keys` có `seal-key` và `sth-key` |
| Dựng giao diện | `bash ops/web_build_docker.sh` | 1 phút 47 giây, thoát 0, ghi `BUILD-INFO.json` của `cda07a7` |
| Ma trận mạng | `python ops/netcheck.py --matrix deploy/network-matrix.yaml --project dxos` | 31/31 probe đạt |
| Đo trợ lý trên bộ giữ lại | `python ops/eval_tro_ly.py --cases ops/eval_tro_ly_giu_lai.yaml` trên máy làm việc, `gemma4:e4b` (Ollama 0.32.5, CPU) | 33/40 trường đúng, văn thư phải sửa 7; chèn lệnh lừa được 0/4; không lọt dãy từ 9 chữ số; trung vị 147 giây. Cả 7 lỗi đã nằm sẵn trong chữ OCR. Chi tiết: `docs/tac-tu-ai.md`, mục "Đo chất lượng" |
| Cả bộ integration sau khi sửa | Máy làm việc, `deploy/compose.test.yaml`, `pytest -m integration` | 515 đạt, 1 bỏ qua (test trình duyệt tùy chọn), 0 lỗi (Python 3.14, pytest 9.2.0). Hai lỗi teardown từng được ghi là "do Python 3.14" (báo cáo 27/11) thật ra cũng là lỗi này |

## 30/11/2026: chạy nốt trên máy dựng sạch

Máy dựng sạch tắt lúc 23:19 ngày 29/11 bằng lệnh tắt máy bình thường (`systemd-poweroff`, không phải sập), bật lại 00:09 ngày
30/11. Stack tự chạy lại; OpenBao khóa như mọi lần khởi động lại nên phải `unseal`. Mã đã cập nhật lên nhánh
`improve/olp-submission`.

| Việc | Cách chạy | Kết quả |
|---|---|---|
| E2E M1/M2 | `ops/e2e/run_e2e.sh` trong container `python:3.12-slim` (cài App A, App B bằng hai quản trị viên) | 13 đạt, 1 bỏ qua (AT-20, cần chạy trên máy chủ), 42 giây; giống lần chạy trên Docker Desktop 22/10 |
| AT-20 (OpenBao bị khóa trước task cuối) | Trên máy chủ: root token tạm tạo bằng `bao operator generate-root`, `pytest -m e2e … -k openbao_sealed`, rồi thu hồi token (`bao token revoke -self`, kiểm lại thấy token không còn dùng được) | Đạt. Như vậy E2E M1/M2 đạt đủ 14/14 trên Linux |
| App C và tác tử AI | `ops/e2e/install_apps.sh apps/van-ban-den` (hai quản trị viên); cấu hình Keycloak cho tác tử như `docs/tac-tu-ai.md`, mục "Cài đặt"; Ollama 0.32.5 trong container, chỉ CPU | App C 1.1.0 `ACTIVE`, `manifest_sha256` trùng bản demo (`f49007fd…`). `dxos-tro-ly tiep-nhan` chạy hai lần trên bản scan mẫu, mỗi lần khoảng 40 giây (i7-12700F), đúng cả 4 trường. `thu-vuot-quyen`: lõi trả `403 agent-forbidden (agent_floor)`. Lưu ý: `gemma4:e4b` kéo về ngày 30/11 có mã `dc35e8d9c606` (6,6 GB), khác bản dùng cho các lần đo (`c6eb396dbd59`, 9,6 GB): kho Ollama đã đổi bản dưới cùng một tên |
| `ops/web_live.sh`, lượt 1 | Cả bộ, App C với hồ sơ thứ nhất | Hỏng vì **ổ đĩa đầy** (xem dòng dưới), rồi lộ hai chỗ spec cũ: App A còn bấm nút "Tải bản gốc" đã bị ẩn từ R34 (23/10) với người không có quyền xem dữ liệu cá nhân; App C tìm dòng trong sổ đến theo trích yếu, mà hai hồ sơ từ cùng bản scan trùng trích yếu. Đã sửa cả hai spec |
| Ổ đĩa đầy | `docker system df`, `du` | Volume SeaweedFS chiếm 29 GB dù dữ liệu thật chỉ 317 KB: `weed server` 3.80 cấp trước 1 GiB cho mỗi volume, 7 volume mỗi bucket. Kiểm bằng image đã ghim, dữ liệu trong tmpfs: mặc định thì một bucket mới tốn 3,0 GB; có `-master.volumePreallocate=false` thì 136 KB. Đã thêm cờ vào `deploy/compose.yaml` và `deploy/compose.test.yaml`; tạo lại container SeaweedFS trên stack đang có dữ liệu: healthy, dữ liệu cũ còn nguyên. Bản demo đang giữ 22 GB theo cách này |
| `ops/web_live.sh`, lượt 2 | Cả bộ, App C với hồ sơ thứ hai và ba liên kết: niêm phong App C của hồ sơ thứ nhất (cùng tệp), niêm phong thật của App A (tệp khác), niêm phong 3/VBĐ trên bản demo `https://dxos.v1.ovncr.vn` | **App C 4/4**: "Không khớp… Không trình" với niêm phong App A; ứng dụng không gọi sang bản demo mà đưa liên kết, spec mở trang đối soát của bản demo, chọn bản scan, thấy "Khớp"; "Khớp" với niêm phong cùng máy chủ; lãnh đạo thấy phân phối, đồng ý, hồ sơ được niêm phong và vào sổ đến. App B 3/3, cổng đối soát 1/1, App A 3/4 (bước dòng đời, xem dòng dưới) |
| Dòng đời của văn bản App A | Đọc `core/src/dxos_core/records/lineage.py` và sổ cái | Kết quả dò dữ liệu cá nhân khóa theo SHA-256 và dùng chung, nên văn bản ở lượt 2 (cùng tệp mẫu với lượt 1) có dòng "Phát hiện dữ liệu cá nhân trong tệp" của lần dò ở lượt 1, đứng trước "Tạo bản ghi". Spec bỏ giả định "Tạo bản ghi đứng đầu". Cùng ngày đã sửa lõi: dòng đời chỉ lấy lần dò đứng sau lá `object.clean` của chính bản ghi (`docs/pha-he.md`, mục "Giới hạn") |
| `ops/web_live.sh`, lượt 3 | Cả bộ, không đặt hồ sơ App C | App A 6/6, App B 3/3, cổng đối soát 1/1, App C bỏ qua (đã đạt ở lượt 2); thoát 0 |

Ảnh và JUnit: `docs/evidence/web-live-2026-11-30/`. Sau khi chạy, đã gỡ stack khỏi máy dựng sạch để trả lại đĩa (máy dùng chung).

## Chưa chạy

- Bộ kiểm trên bản demo công khai bằng hồ sơ p16 và ClamAV thật; các lần trên đều là dev-lite (trình quét giả).
- Phép đo trên văn bản thật, và trên một bộ giữ lại mới nếu sau này sửa OCR.
