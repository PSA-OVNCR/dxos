<!--
SPDX-FileCopyrightText: 2026 PSA_OVNCR
SPDX-License-Identifier: Apache-2.0
-->
# Công bố khóa niêm phong trên tên miền của tổ chức

Tên tổ chức trong tuyên bố khóa (`DXOS_ORG_NAME`) là do máy chủ **tự khai**. Ai dựng một DX-OS khác, ở một tên miền na ná, cũng
khai được "Công ty TNHH Sao Mai" và tạo ra niêm phong "Hợp lệ". Cổng đối soát chứng minh được tệp chưa bị sửa kể từ lúc *máy
chủ đó* niêm phong, nhưng không tự biết máy chủ đó có phải của Sao Mai không.

Cách DX-OS nối khóa với tổ chức giống DKIM của thư điện tử: tổ chức đặt một tệp nhỏ trên **tên miền chính thức của mình**,
liệt kê các khóa niêm phong mà nó dùng. Người nhận chọn tên miền mà họ đã biết là của tổ chức (in trên giấy tờ, trang web
chính thức) rồi kiểm khóa của văn bản có nằm trong tệp đó không. Kẻ dựng máy chủ giả không đặt được tệp lên tên miền thật.

## Tệp `dxos-issuer/1`

Đặt ở `https://<tên miền>/.well-known/dxos-issuer.json`, phục vụ trực tiếp (không chuyển hướng), tối đa 64 KiB:

```json
{
  "format": "dxos-issuer/1",
  "name": "Công ty TNHH Sao Mai",
  "domain": "saomai.vn",
  "servers": ["https://dxos.saomai.vn"],
  "anchor_repo": "https://github.com/saomai/dxos-transparency-log",
  "seal_keys": [{"version": 1, "public_key": "<base64 khóa ed25519 thô, như /verify/v1/keys>"}]
}
```

Dựng tệp từ chính máy chủ của tổ chức (chỉ đọc khóa công khai, không cần đăng nhập):

```bash
dxos-witness issuer-file --server https://dxos.saomai.vn --domain saomai.vn --name "Công ty TNHH Sao Mai" \
  --anchor-repo https://github.com/saomai/dxos-transparency-log > dxos-issuer.json
```

Khi xoay khóa (`seal-key` phiên bản mới), **thêm** mục mới vào `seal_keys`, không xóa mục cũ: văn bản đã niêm phong bằng
khóa cũ vẫn phải kiểm được. Muốn cổng đối soát trên trình duyệt đọc được tệp, tên miền phải trả header
`Access-Control-Allow-Origin: *` cho đúng đường dẫn này.

## Cấu hình máy chủ DX-OS

| Biến (`.env`) | Ví dụ | Tác dụng |
|---|---|---|
| `DXOS_ORG_DOMAIN` | `saomai.vn` | Lõi báo tên miền này ở `GET /verify/v1/seals/{id}` và `/verify/v1/keys` (trường `issuer_domain`, tự khai, không được ký) |
| `DXOS_ISSUER_ORIGIN` | `https://saomai.vn` | Caddy thêm origin này vào `connect-src` của cổng đối soát, và `make web-build` dựng cổng với cùng giá trị (`VITE_ISSUER_ORIGIN`): cổng chỉ đọc tệp công bố khóa khi origin này đúng là `https://<DXOS_ORG_DOMAIN>`, nên trình duyệt không bao giờ phải chặn vì CSP. Đổi giá trị thì dựng lại web |

Để trống cả hai thì cổng đối soát ghi "Máy chủ không khai tên miền của tổ chức: tên đơn vị ở trên do máy chủ tự khai". Chỉ
đặt `DXOS_ORG_DOMAIN` thì cổng ghi tên miền đã khai và rằng nó chưa được cấu hình để tự đọc tệp, kèm lệnh kiểm độc lập.

## Người nhận kiểm thế nào

- **Độc lập với máy chủ niêm phong** (nên dùng khi cần chắc): tải gói bằng chứng ở cổng đối soát rồi chạy
  `dxos-witness verify-bundle --issuer-domain saomai.vn dxos-seal-<mã>.json`. Tên miền là do **người kiểm gõ**, không lấy
  từ máy chủ. Đạt thì in "Tên miền: OK: saomai.vn công bố seal-key v1"; không đạt thì mã thoát 2. Có
  `--issuer-file dxos-issuer.json` để kiểm với một bản đã lưu, không gọi mạng.
- **Trên cổng đối soát**: cổng đọc tệp ở tên miền mà máy chủ khai và báo "Tên miền saomai.vn công bố khóa niêm phong này",
  "KHÔNG công bố", hoặc "chưa đối chiếu được". Vì trang này do chính máy chủ niêm phong phục vụ, kết quả chỉ có ích khi người
  xem nhận ra tên miền được nêu đúng là của tổ chức; trang luôn in kèm lệnh `dxos-witness` ở trên. Dòng này không đổi nhãn
  "Hợp lệ" hay "Không hợp lệ" của niêm phong.

Mã lỗi (giống nhau ở `dxos_witness.issuer` và `checkIssuer` của SDK): `ISSUER_FORMAT` (không phải `dxos-issuer/1`),
`ISSUER_DOMAIN` (tệp ghi tên miền khác tên miền đang kiểm), `ISSUER_KEY_NOT_LISTED` (khóa của gói không có trong
`seal_keys`).

## Giới hạn

- Tệp chứng minh **quyền kiểm soát tên miền** tại lúc kiểm, không phải danh tính pháp lý. Nó không phải chứng thư chữ ký điện
  tử và không làm niêm phong thành chữ ký số ([legal-mapping.md](legal-mapping.md)).
- Tên miền bị chiếm thì tệp cũng bị thay. Lịch sử khóa vẫn nằm ở repo neo (`keys/seal-key/v<n>.json`), nên witness so được
  khóa mới với khóa đã neo.
- Người nhận không biết tên miền thật của tổ chức thì không có cách kỹ thuật nào thay được hiểu biết đó.
- Hướng tiếp: tệp công bố khóa ký bằng chữ ký số của tổ chức (USB token của tổ chức cung cấp dịch vụ chứng thực được cấp
  phép): ký số một lần cho khóa, niêm phong hàng nghìn văn bản. Chưa làm vì cần chứng thư thật của tổ chức.

## Đã kiểm

`witness/tests/test_issuer.py` (kiểm tệp, không theo chuyển hướng, giới hạn cỡ, lệnh `issuer-file` với máy chủ giả),
`sdk/js/test/issuer.test.ts`, `verify-portal/app/test/issuer.test.ts`. Chưa đặt tệp lên tên miền thật nào: bản demo
`dxos.v1.ovncr.vn` chưa khai `DXOS_ORG_DOMAIN`.
