# DX-OS Trust Core

**Giấy tờ tổ chức cấp ra, ai cũng tự kiểm được: có đúng do tổ chức ban hành không, có bị sửa không, kể cả khi không tin người vận hành máy chủ.**

DX-OS Trust Core là một **lõi nền tảng nguồn mở, chạy ngầm (headless, Tầng 1)** theo mô hình DX-OS Open-Core. Ứng dụng cắm vào lõi
được cấp sẵn đăng nhập một lần, lưu trữ và luồng duyệt, đồng thời **bị bắt buộc tuân thủ** các chính sách tin cậy: không ứng dụng nào
bỏ qua được kiểm dịch tệp, phân quyền hay quy tắc bốn mắt. Mọi kết quả quan trọng đều **kiểm chứng được độc lập**.

Dự án dự thi **Olympic Tin học Sinh viên Việt Nam – Phần mềm nguồn mở 2026**, chủ đề *DX-OS Open-Core*. Giấy phép Apache-2.0.

> English version: [README_EN.md](README_EN.md) · Kiến trúc: [ARCHITECTURE.md](ARCHITECTURE.md) · Dựng từ nguồn: [BUILD.md](BUILD.md) ·
> Trạng thái từng phần (đã chạy thật hay chưa): [cuối trang](#trạng-thái-v100)

## Vấn đề

Một câu lạc bộ cấp 300 giấy chứng nhận, một công ty gửi quyết định cho đối tác: người nhận cầm tệp PDF và **không có cách nào tự kiểm**
tệp đó là bản gốc hay bản đã sửa. Bên trong tổ chức, mỗi phần mềm mới lại tự làm lại đăng nhập, lưu tệp, phân quyền, luồng duyệt,
và phần "tin cậy" (quét mã độc, che dữ liệu cá nhân, nhật ký không sửa được) thường bị bỏ qua vì không ai bắt buộc.

DX-OS Trust Core tách phần dùng chung đó thành một lõi, và biến "tin cậy" từ lời hứa thành thứ **máy kiểm được**:

| Người dùng | Việc họ làm được |
|---|---|
| **Người nhận giấy tờ** (không cần tài khoản) | Quét mã QR, chọn tệp đã nhận: trình duyệt tự băm tệp và báo **Hợp lệ** hay **Không khớp**, rồi tự kiểm **quy trình** văn bản đã qua (quét mã độc, bốn mắt, rà dữ liệu cá nhân, phần việc của AI). Tệp không rời khỏi máy |
| **Tổ chức ban hành** | Soạn, trình duyệt, ban hành văn bản hoặc cấp chứng nhận theo lô; người tạo không tự duyệt được; dữ liệu cá nhân được dò và che |
| **Trợ lý AI** (tác tử) | Tạo hồ sơ nháp văn bản đến, đọc chữ đã che, đề xuất trích yếu; không trình, không duyệt, không xem bản rõ; hồ sơ nó soạn chỉ trình được sau khi một người lưu lại |
| **Lập trình viên** | Viết một ứng dụng mới bằng một tệp `manifest.yaml` + BPMN, **không sửa dòng nào của lõi** ([hướng dẫn 30 phút](docs/tutorial-app-30-phut.md)) |
| **Bên giám sát độc lập (witness)** | Chạy `dxos-witness` trên máy riêng: phát hiện được cả khi quản trị viên viết lại toàn bộ nhật ký |

Dùng thử trên [bản demo công khai](https://dxos.v1.ovncr.vn/), từng bước theo vai trò: [hướng dẫn sử dụng](docs/huong-dan-su-dung.md).

## Xem nhanh

| Ban hành văn bản, có niêm phong và mã QR | Người nhận tự đối chiếu: tệp đã sửa bị báo "Không khớp" |
|---|---|
| ![App A: văn bản đã ban hành kèm mã QR](docs/evidence/web-live-2026-10-22/app-a-3-ban-hanh-qr.png) | ![Cổng đối soát: tệp đã sửa không khớp](docs/evidence/verify-page-3-file-mismatch.png) |

| Cấp chứng nhận theo lô từ CSV | Dò và rà dữ liệu cá nhân trước khi ban hành |
|---|---|
| ![App B: duyệt theo lô](docs/evidence/web-live-2026-10-22/app-b-2-duyet-lo.png) | ![App A: rà dữ liệu cá nhân](docs/evidence/web-live-2026-10-22/app-a-2-ra-pii.png) |

Ảnh chụp từ lần chạy trên trình duyệt thật với dịch vụ thật ngày 22/10/2026 ([biên bản](docs/progress/2026-10-22-web-live.md)); dữ liệu trong ảnh là hư cấu.

## Điểm khác biệt

1. **Chính sách sàn không nới được.** Ứng dụng khai báo bằng manifest; manifest nào đòi tắt kiểm dịch, mượn vai trò của ứng dụng khác
   hay dùng guard ngoài danh mục đều bị từ chối. Bảng thử vượt rào (`make vuot-rao`) chạy 10 kịch bản tấn công thật trên stack đang chạy.
2. **Nhật ký minh bạch kiểu Certificate Transparency.** Mọi sự kiện an ninh là một lá của cây Merkle (RFC 6962); đầu cây được ký và
   **neo ra một repo Git công khai ngoài máy chủ**. Witness kiểm *consistency proof* nên việc viết lại lịch sử đã neo bị phát hiện.
3. **Kiểm chứng ngoại tuyến, kể cả quy trình.** Mỗi niêm phong có gói bằng chứng; `dxos-witness verify-bundle` kiểm bằng khóa công khai,
   không cần gọi máy chủ. Gói mang luôn các bước trước lúc niêm phong kèm chứng minh thuộc sổ cái, nên người nhận tự kiểm được tệp đã qua
   quét mã độc, người duyệt khác người tạo, dữ liệu cá nhân đã được rà, chứ không chỉ "tệp chưa bị sửa" ([docs/pha-he.md](docs/pha-he.md)).
4. **Bản scan cũng được dò dữ liệu cá nhân.** Trang không có lớp chữ được nhận dạng bằng OCR (Tesseract, chạy trong máy chủ,
   không gửi ra ngoài) rồi dò và che như PDF thường; OCR lỗi thì bản gốc giữ khóa chờ người rà ([docs/ocr.md](docs/ocr.md)).
5. **AI làm thư ký, lõi giữ quyền quyết.** Trợ lý AI tạo hồ sơ nháp và điền thông tin văn bản đến từ chữ đã che dữ liệu cá nhân;
   lõi chặn mọi lần nó định trình, duyệt hay xem bản rõ, kể cả khi bị một dòng *prompt injection* trong văn bản lừa (F9), và không cho
   trình hồ sơ AI soạn khi chưa có người lưu lại (F10). Màn hình giám sát đếm văn thư phải sửa trường nào, bao nhiêu lần, và ghi đúng
   bản mô hình (digest) đã dùng ([docs/tac-tu-ai.md](docs/tac-tu-ai.md)).
6. **Xóa dữ liệu cá nhân mà niêm phong vẫn hợp lệ.** Cam kết trong sổ cái có salt riêng từng bản ghi; xóa salt là cắt liên kết (`:erase-pii`).
7. **Khóa gắn với tên miền của tổ chức.** Tổ chức công bố khóa niêm phong trên tên miền chính thức của mình (như DKIM);
   `dxos-witness verify-bundle --issuer-domain` bắt được một DX-OS giả mạo tên tổ chức ([docs/cong-bo-khoa.md](docs/cong-bo-khoa.md)).
8. **Nói rõ giới hạn.** Root máy chủ, quản trị repo neo, watermark chỉ để răn đe, giá trị pháp lý của niêm phong: xem
   [ARCHITECTURE.md](ARCHITECTURE.md) và [docs/legal-mapping.md](docs/legal-mapping.md).

## Đối chiếu với đề DX-OS Open-Core

| Đề yêu cầu / gợi ý | Trong kho này |
|---|---|
| Tầng 1 headless: Identity/SSO, API Gateway | Keycloak, Apache APISIX (JWT kiểm ở cổng **và** ở lõi) |
| Dữ liệu có cấu trúc và phi cấu trúc | PostgreSQL + Records API sinh từ manifest; SeaweedFS, định danh tệp theo SHA-256 |
| Động cơ luồng công việc | Flowable BPMN, lõi làm trung gian (guard, bốn mắt) |
| Két sắt mật mã, trạm kiểm dịch, che PII, kiểm toán bất biến | OpenBao (khóa không xuất được), ClamAV trước khi lưu, PDP che PII mặc định, sổ cái Merkle |
| Tầng 2, không gian [P] | App A "Phòng hồ sơ số", App B "Chứng nhận số", App C "Tiếp nhận văn bản đến" |
| Tầng 2, không gian [D]: "Cổng đối soát sổ cái mật mã bất biến", "Phòng đọc ảo bảo mật" | Cổng đối soát `/apps/verify/`; Secure Viewer (ảnh từng trang, chỉ RAM) |
| Tầng 2, không gian [I]: "Động cơ nhận dạng và bóc tách văn bản (OCR)" | Bản scan được nhận dạng chữ bằng Tesseract rồi dò và che dữ liệu cá nhân; người rà vẫn quyết ([docs/ocr.md](docs/ocr.md)) |
| Tầng 2, không gian [I]: "Cổng quản trị và giám sát các tác tử trí tuệ nhân tạo" | Quản trị: tác tử AI là danh tính bị lõi giới hạn cứng (F9: chỉ tạo nháp và đọc chữ đã che, không quyết; F10: người phải lưu lại trước khi trình). Giám sát: màn hình "Tác tử AI" ở `/ui/` (hồ sơ đã soạn, trường văn thư phải sửa, bản mô hình, số lần bị từ chối). Ứng dụng C và trợ lý `dxos-tro-ly` dùng Gemma 4 chạy cục bộ ([docs/tac-tu-ai.md](docs/tac-tu-ai.md)) |
| Nguyên lý (iii): phả hệ, nguồn gốc | Dòng đời từng bản ghi dựng từ sổ cái; người nhận văn bản tự kiểm phả hệ đó qua chứng nhận quy trình trong gói bằng chứng ([docs/pha-he.md](docs/pha-he.md)) |
| Nguyên lý (iv): Zero-Trust + vận hành bằng mã | 9 mạng Docker phân vùng kiểm bằng `make netcheck`; triển khai chỉ nhận tag đã ký, tự quay lui; sao lưu mã hóa |

Những gì **chưa** làm: hồ dữ liệu nóng/lạnh cho phân tích (nguyên lý i) và dữ liệu cảm biến IT/OT (nguyên lý ii) nằm ngoài phạm vi bản này.

## Tự dựng và dùng thử

Cần Docker (Compose v2), Git, GNU Make, Python ≥ 3.12; máy 8 GB RAM trở lên. Mọi cấu hình qua `.env`, không sửa mã.

```bash
git clone https://github.com/PSA-OVNCR/dxos.git && cd dxos
cp .env.example .env                 # giá trị mẫu chạy được trên localhost
make up PROFILE=dev-lite             # hồ sơ laptop: có sẵn người dùng mẫu; dùng trình quét giả nên không dùng để nghiệm thu
make ps                              # chờ các container "healthy"
make web-build                       # dựng giao diện trong container Node dùng một lần
```

Các bước còn lại (khởi tạo và mở khóa OpenBao, cài hai ứng dụng bằng hai quản trị viên, nạp dữ liệu demo bằng `make demo-seed`), hồ sơ
`p8`/`p16` dùng ClamAV thật, và hướng dẫn từng lệnh cho máy Ubuntu 24.04 sạch: [BUILD.md](BUILD.md). Sau khi cài xong, mở
`https://localhost/apps/phong-ho-so/`.

Làm theo mà vướng ở đâu, hãy mở một [issue](https://github.com/PSA-OVNCR/dxos/issues/new/choose): lúc này đó là đóng góp có giá trị nhất.

## Kiến trúc tóm tắt
- **Tầng 1, DX-OS Trust Core:**
  - Dịch vụ nguồn mở chạy độc lập: Keycloak (SSO), Apache APISIX (gateway), PostgreSQL, SeaweedFS, Flowable, ClamAV, OpenBao.
  - Phần đội tự viết: `trust-core` (Records API, kiểm dịch tệp, PDP, ledger Merkle, niêm phong) và thư viện `dxos-proof`.
- **Tầng 2:** App A "Phòng hồ sơ số" và App B "Chứng nhận số". Cả hai được cài bằng manifest, **không sửa mã lõi**. Viewer (xem trang PDF
  có watermark chỉ để răn đe) là dịch vụ riêng ở hồ sơ p16, chỉ đi vào lõi qua APISIX.
- **Kiến trúc trong vài phút đọc:** [ARCHITECTURE.md](ARCHITECTURE.md). Mục lục tài liệu trên trang GitHub Pages: <https://psa-ovncr.github.io/dxos/> (**chưa bật**, việc V38; nguồn trang là `docs/index.md`).
- **Thiết kế chi tiết:** [`docs/superpowers/specs/2026-10-20-dxos-trust-core-design.md`](docs/superpowers/specs/2026-10-20-dxos-trust-core-design.md).

## Tầng 2: SDK, ứng dụng và cổng đối soát
Giao diện là SPA Vue 3 tĩnh, dựng bằng Vite và Caddy phục vụ từ volume `apps-static`; mọi quyết định bảo mật vẫn nằm ở lõi
(SPA chỉ là client của API).

| Đường dẫn | Là gì | Mã nguồn |
|---|---|---|
| `/apps/phong-ho-so/` | App A "Phòng hồ sơ số": văn bản, tệp kèm có trạng thái kiểm dịch, hộp việc, rà soát và xóa PII, niêm phong có mã QR, thu hồi, Sổ đăng ký văn bản đi | `apps/phong-ho-so/web` |
| `/apps/chung-nhan/` | App B "Chứng nhận số": nhập CSV (kể cả CSV Excel UTF-8 BOM, CP1258, UTF-16), duyệt theo lô, giấy chứng nhận và trang in | `apps/chung-nhan/web` |
| `/apps/verify/` | Cổng đối soát: băm tệp và tự kiểm gói bằng chứng ngay trên trình duyệt (tệp không rời máy); đối chiếu repo neo khi build có `VITE_ANCHOR_RAW_BASE` | `verify-portal/app` |
| `/apps/verify-lite/` | Trang đối soát tối giản (HTML tĩnh, không cần build), giữ làm dự phòng | `verify-portal/minimal` |
| `/apps/van-ban-den/` | App C "Tiếp nhận văn bản đến": hồ sơ nháp do trợ lý AI tạo (gắn nhãn, phải được văn thư lưu xác nhận mới trình được), kiểm văn bản đến bằng liên kết đối soát của nơi gửi, đơn vị nhận và hạn giải quyết, rà dữ liệu cá nhân, lãnh đạo chỉ đạo, sổ đăng ký văn bản đến in được, dòng đời ghi rõ bước của AI ([docs/tac-tu-ai.md](docs/tac-tu-ai.md); chất lượng trợ lý đo ở mục "Đo chất lượng") | `apps/van-ban-den/web` |
| `/apps/so-muon-sach/` | Ví dụ của hướng dẫn 30 phút | `examples/so-muon-sach` |

Dựng và kiểm:
```bash
npm ci && make web-check     # cần Node 22 và npm 11.6.2 (BUILD.md)
make web-build               # dựng bằng container Node dùng một lần, ghi vào volume apps-static
```
`make web-build` cần Docker và image Node ghim digest; digest đã ghim ngày 22/10/2026 bằng `make pin-images` trên máy trưởng nhóm (V35); lệnh dựng đã chạy trên máy đó 22/10 (V27).
Cổng đối soát chỉ đối chiếu repo neo khi build có `VITE_ANCHOR_RAW_BASE` và `.env` có `DXOS_ANCHOR_RAW_ORIGIN` khớp
(cần repo neo thật, V34); không thì cổng nói rõ là chưa đối chiếu. Triển khai lên VPS theo tag: [docs/runbook-deploy.md](docs/runbook-deploy.md).
SDK cho lập trình viên Tầng 2: [sdk/js/README.md](sdk/js/README.md). Ma trận nghiệm thu AT-01..AT-28: [docs/acceptance.md](docs/acceptance.md).

## Thành phần
| Thành phần | Trạng thái |
|---|---|
| `libs/dxos-proof`: JSON chuẩn hóa + cây Merkle RFC 6962 | Có, kèm test vector |
| `deploy/`: Docker Compose 9 mạng phân vùng, Caddy, APISIX, Keycloak, Flowable, OpenBao, SeaweedFS, ClamAV; overlay `compose.release.yaml` chạy image phát hành theo digest | Có; stack đã chạy trên Docker Desktop (M1) |
| `core/`: identity, manifest + validator, PDP + che PII, Records API, kiểm dịch → CAS, ledger Merkle, STH, neo git, API xác minh và quản trị | Có, kèm unit + integration test |
| `core/`: cầu nối Flowable (guard, bốn mắt, khóa lạc quan), niêm phong theo ảnh chụp, thu hồi, `:erase-pii`, tuyên bố khóa, cổng đối soát công khai và gói bằng chứng, installer bốn mắt | Có, kèm unit + integration test (Plan 02) |
| `witness/`: CLI `dxos-witness` (`sync`, `verify-bundle`) + mẫu repo neo | Có |
| `cli/`: CLI quản trị `dxos` | Có, kèm test |
| `verify-portal/minimal`: trang đối soát tối giản (hash tính tại trình duyệt) | Có; đã kiểm trên Caddy + API thật, chưa qua Docker |
| `apps/phong-ho-so`, `apps/chung-nhan` (Tầng 2) | Manifest 1.1.0 + BPMN, kèm giao diện Vue (Plan 03); đã chạy trên Chromium thật với stack dev 22/10 (V27) |
| E2E mốc M2 (`tests/e2e`), `ops/at13_reuse.sh` | E2E đã chạy trên Docker Desktop 22/10: 13 passed, 1 skipped (AT-20 cần khóa OpenBao do trưởng nhóm nhập), [docs/progress/2026-10-22-e2e-m2-docker-desktop.md](docs/progress/2026-10-22-e2e-m2-docker-desktop.md); chưa chạy trên VPS. `ops/at13_reuse.sh` chưa chạy (cần tag `v0.2.0`) |
| `sdk/js`: SDK TypeScript (client, OIDC PKCE, tự kiểm gói bằng chứng, thành phần Vue) | Có, kèm test (Plan 03); [sdk/js/README.md](sdk/js/README.md) |
| `verify-portal/app`: cổng đối soát Vue `/apps/verify/` (trang tối giản cũ ở `/apps/verify-lite/`) | Có, kèm Playwright với API giả trong CI; đã kiểm trên stack dev 22/10 (V27) |
| `ops/`: `deploy.sh` (triển khai theo tag đã ký, tự quay lui), `vuot_rao.py` (bảng thử vượt rào), `build_web.sh` | Có; `vuot_rao.py` đã chạy trên stack dev 22/10 (V28: 10/10); `deploy.sh` chưa chạy trên VPS (V29, V42) |
| `viewer/`: Secure Viewer (S2), ảnh PNG từng trang có watermark chỉ để răn đe, chỉ p16; image phát hành theo digest | Có, kèm test; chưa chạy trong container (V40), [viewer/README.md](viewer/README.md) |
| `admin-ui/`: trang quản trị web `/ui/` (S3) trên host quản trị | Có, kèm Vitest và Caddy thật không Keycloak; chưa chạy với Keycloak thật (V41) |
| `ops/`: `backup.sh`, `restore.sh`, `at21_drill.sh` (S4), `demo_seed.py`, `license_scan.py`, `pin_actions.py` | Có, kiểm bằng lệnh giả; chưa chạy thật (V43, V44, V37) |
| `examples/so-muon-sach` + hướng dẫn 30 phút | Có; AT-26 (người ngoài đội làm thử) chưa tổ chức (V31) |

## Bản chất pháp lý của niêm phong
> Niêm phong số là chữ ký điện tử chuyên dùng do tổ chức vận hành tạo lập (Điều 22 khoản 1 điểm a Luật Giao dịch điện tử 2023). Trong nội bộ tổ chức, niêm phong dùng để xác nhận văn bản đã được duyệt và chưa bị sửa. Niêm phong **chưa** được chứng nhận "bảo đảm an toàn", nên **không** tương đương chữ ký tay (Điều 23 khoản 2) và **không phải** chữ ký số. Muốn dùng niêm phong để giao dịch với tổ chức, cá nhân bên ngoài với giá trị pháp lý, tổ chức phải đăng ký chứng nhận (Điều 25 khoản 3). Với người ngoài, cổng đối soát là công cụ **kiểm tra toàn vẹn về kỹ thuật**.

Ánh xạ cơ chế ↔ điều khoản, những gì **không** đạt và giới hạn về dữ liệu cá nhân: [docs/legal-mapping.md](docs/legal-mapping.md)
(diễn giải kỹ thuật của đội, không phải tư vấn pháp lý). Phạm vi của App B (spec mục 14):

> Chứng nhận số là hệ thống **quản lý và xác minh giấy chứng nhận điện tử** (chứng nhận tham gia sự kiện). Đây **không phải** hệ thống cấp chứng thư số PKI, **không phải** chữ ký số hay dịch vụ chứng thực chữ ký số, và **không** cấp văn bằng, chứng chỉ thuộc hệ thống giáo dục quốc dân. "Niêm phong số" là chữ ký điện tử chuyên dùng của tổ chức vận hành, **chưa** được chứng nhận bảo đảm an toàn (mục 25.1); với người ngoài, đối soát là kiểm tra toàn vẹn về kỹ thuật.

## Bắt đầu nhanh (phát triển)
```bash
make dev-install   # cài công cụ và gói Python ở chế độ editable
make check         # lint + kiểm tra giấy phép REUSE + test đơn vị
```
Hướng dẫn build đầy đủ: [BUILD.md](BUILD.md).

**Viết một app mới trong 30 phút, không sửa `core/`:** [docs/tutorial-app-30-phut.md](docs/tutorial-app-30-phut.md) (ví dụ chạy được: [examples/so-muon-sach/](examples/so-muon-sach/); checklist cho người thử ngoài đội: [docs/at26-checklist.md](docs/at26-checklist.md)).

## Cộng đồng
- **Dùng thử và phản hồi:** mở [issue](https://github.com/PSA-OVNCR/dxos/issues/new/choose) (mẫu "bug" và "feature" có sẵn).
- **Chạy một witness độc lập:** [witness/template/README.md](witness/template/README.md) (chạy trên máy hoặc tài khoản GitHub của chính bạn, không cần quyền gì trên máy chủ của đội).
- **Viết ứng dụng trên lõi:** [docs/tutorial-app-30-phut.md](docs/tutorial-app-30-phut.md); việc dễ bắt đầu: [docs/viec-can-lam.md](docs/viec-can-lam.md).
- **Cách dự án được làm ra, kể cả phần dùng trợ lý AI:** [docs/cach-lam-va-ai.md](docs/cach-lam-va-ai.md).

## Giấy phép
Mã nguồn của dự án phát hành theo **Giấy phép Apache 2.0** (xem [LICENSE](LICENSE)). Bạn được tự do sử dụng, sửa đổi và phân phối lại, kể cả cho mục đích thương mại, với điều kiện giữ nguyên thông báo bản quyền và giấy phép.

Mỗi tệp mã đều có header `SPDX-License-Identifier`; kiểm tra bằng `reuse lint`.

Các thành phần bên ngoài (Keycloak, APISIX, Flowable, PostgreSQL, SeaweedFS, ClamAV, OpenBao, Caddy…) chạy như dịch vụ độc lập, **không** được phân phối kèm trong kho mã này, và tuân theo giấy phép riêng của từng dự án. Danh sách: [LICENSES-THIRD-PARTY.md](LICENSES-THIRD-PARTY.md).

Image `trust-core` cài thư viện pypdfium2 lúc build; thư viện này nhúng PDFium và các thành phần bên thứ ba, trong đó có
phần mềm của **The FreeType Project** (www.freetype.org) và phần mềm dựa một phần trên công trình của
**Independent JPEG Group**. Chi tiết: [docs/evidence/pypdfium2-giay-phep.md](docs/evidence/pypdfium2-giay-phep.md).

## Đóng góp và báo lỗi
- Báo lỗi và đề xuất tính năng: mục **Issues** của kho mã.
- Cách đóng góp: [CONTRIBUTING.md](CONTRIBUTING.md).
- Báo lỗ hổng bảo mật: [SECURITY.md](SECURITY.md).

---

## Trạng thái v1.0.0
**Mã đóng băng ngày 05/12/2026 để nộp bài (mốc M5); sau bản này chỉ sửa lỗi.** Bản nộp là tag `v1.0.0` (có chú thích,
không ký, nên `ops/deploy.sh` chỉ nhận khi có `--allow-unsigned`; V42). So với 0.9.0 có thêm: ứng dụng C "Tiếp nhận văn bản đến" và trợ lý
AI bị lõi giới hạn (F9, F10), nhận dạng chữ cho bản scan, dòng đời bản ghi và chứng nhận quy trình trong gói bằng chứng, công bố khóa trên
tên miền, trang chủ và giao diện mới. Danh sách đầy đủ và cách nâng cấp: [CHANGELOG.md](CHANGELOG.md).

**Đã chạy thật** trên stack dev-lite, máy Ubuntu 24.04 sạch, 29 và 30/11/2026 ([biên bản](docs/progress/2026-11-29-dung-sach-va-do-giu-lai.md)):
dựng từ mã nguồn, E2E M1/M2 14/14, `make netcheck` 31/31, bộ trình duyệt thật cho App A (gồm dò dữ liệu cá nhân, V39), App B, App C và
cổng đối soát. Ứng dụng C cũng đã chạy trên [bản demo công khai](https://dxos.v1.ovncr.vn/) ngày 28/11
([biên bản](docs/progress/2026-11-28-app-c-1-1-va-do-tro-ly.md)).

**Chưa có lần chạy thật nào được ghi lại**: triển khai lên VPS bằng `ops/deploy.sh` và tag ký (V29, V42), Viewer trong container (V40), trang quản
trị với Keycloak thật (V41), diễn tập khôi phục (V43), `make demo-seed` (V44), người ngoài đội dựng trên máy sạch (V45) và viết ứng dụng
mới trong 30 phút (V46). Chi tiết: `docs/progress/2026-10-21-tong-ket-tien-do.md` mục 14.3.

## Trạng thái v0.9.0
Bản này không gắn tag riêng mà phát hành cùng v1.0.0. Mốc M4 gồm bốn việc SHOULD, đã qua test đơn vị, integration và Vitest/jsdom; việc
chạy thật của từng phần ghi theo mã V:
- **S1, dò dữ liệu cá nhân trong PDF**: bộ dò CCCD, số điện thoại, số tài khoản trên lớp chữ (heuristic; từ 27/11 có OCR cho bản scan, [docs/ocr.md](docs/ocr.md)), bản che chỉ chứa
  ảnh, bản gốc chỉ cho người có quyền `reveal_pii`; App A hiện số phát hiện và nút tải bản che. Chạy thật: V39 (Chromium, đã đạt 30/11), V44 (dữ liệu demo).
- **S2, Viewer**: dịch vụ xem từng trang PDF thành ảnh có watermark, chỉ RAM, chỉ ở hồ sơ p16. Watermark **chỉ để răn đe**, không ngăn
  được chụp màn hình. Chạy thật trong container: V40.
- **S3, trang quản trị web** `/ui/` trên host quản trị: sức khỏe, sổ cái, duyệt app bằng hai quản trị viên, tệp bị cách ly. Chạy thật với Keycloak: V41.
- **S4, vận hành**: `ops/deploy.sh` chỉ triển khai tag đã ký và tự quay lui khi health hỏng, trừ khi bản mới thêm migration (khi đó dừng và
  hướng dẫn khôi phục từ bản sao lưu hoặc sửa tiếp; V42), sao lưu mã hóa và diễn tập khôi phục
  AT-21 (V43). Viewer cũng được phát hành thành image theo digest như `trust-core`.
- Chỗ trống PoF: ghim phụ thuộc và quét giấy phép (V37), kiến trúc và trang tài liệu (V38, chưa bật), `make demo-seed` (V44).

**Thay đổi phá vỡ của SDK**: `client.download` đổi thành `client.downloadObject(sha256, variant)`; xem [CHANGELOG.md](CHANGELOG.md).
Mọi việc cần máy thật hay trưởng nhóm (V37 đến V44) và các quyết định (các ruling R trong mục 14.6): `docs/progress/2026-10-21-tong-ket-tien-do.md` mục 14.
Từ v0.3.0 vẫn còn: `ops/deploy.sh` trên VPS (V29), biên nhận OpenTimestamps (V32), AT-26 (V31).

## Trạng thái v0.3.0
**Đã chạy trên stack dev (Docker Desktop, máy trưởng nhóm, 22/10/2026)**: `make web-build`, bộ Playwright trên trình duyệt thật 10/10 (V27),
bảng thử vượt rào 10/10 (V28), AT-20 (V36); xem `docs/progress/2026-10-22-web-live.md`. SDK, giao diện App A và App B, cổng đối soát Vue,
triển khai theo tag và hướng dẫn 30 phút nằm trong bản này. **Chưa chạy**: `ops/deploy.sh` trên VPS (V29), biên nhận OpenTimestamps (V32).
Danh sách việc: `docs/progress/2026-10-21-tong-ket-tien-do.md` mục 13.

## Trạng thái v0.2.0
v0.2.0 (mốc M2: workflow, niêm phong, đối soát, installer) và v0.1.0 **đã gắn tag** (V18, 23/10; workflow `release` đã dựng Release và
image `trust-core`). E2E M2 đã đạt 13/13 trên Docker Desktop (22/10, AT-20 bỏ qua); phần chạy trên VPS (AT-13, AT-18, AT-19, AT-20)
chưa có. Tiến độ: `docs/progress/`.
