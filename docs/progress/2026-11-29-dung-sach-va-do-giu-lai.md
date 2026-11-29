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

## Chưa chạy

Máy dựng sạch mất kết nối khoảng 23:16 và được tạm dừng, nên các việc sau chưa có kết quả:

- E2E M1/M2 (`ops/e2e/run_e2e.sh` trong container `python:3.12-slim`): bị ngắt giữa chừng.
- `ops/web_live.sh` trên Linux, gồm App A, App B, cổng đối soát và App C.
- App C báo "Không khớp" với niêm phong thật của App A, và đối soát chéo hai máy chủ: `tests/web/live/app-c.spec.ts` đã có bước
  `DXOS_APP_C_EXTERNAL_LINK` (mở trang đối soát của máy chủ kia, chọn bản scan, phải thấy "Khớp"), đã kiểm kiểu, chưa chạy thật.
