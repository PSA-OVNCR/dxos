<!--
SPDX-FileCopyrightText: 2026 PSA_OVNCR
SPDX-License-Identifier: Apache-2.0
-->
# Dòng đời (phả hệ) của một bản ghi

Đề DX-OS Open-Core, nguyên lý thiết kế (iii), yêu cầu "kiểm soát toàn diện phả hệ, nguồn gốc và chất lượng thông tin". Trong DX-OS
Trust Core, phả hệ của một bản ghi **không phải một bảng nhật ký riêng** mà được dựng thẳng từ sổ cái Merkle của lõi: mỗi bước là một
lá đã nằm trong cây, nên phả hệ thừa hưởng đúng mức bảo đảm của sổ cái (xem `ARCHITECTURE.md`, mục "Niêm phong và sổ cái").

## Người dùng thấy gì

Trên màn hình chi tiết của App A (văn bản) và App B (chứng nhận) có khối **"Dòng đời của bản ghi (từ sổ cái)"**. Mở ra là danh sách
theo thứ tự thời gian, ví dụ:

| Bước | Mức bằng chứng |
|---|---|
| Tạo bản ghi | Đã neo công khai |
| Tải tệp lên (chờ kiểm dịch) | Đã neo công khai |
| Tệp qua kiểm dịch: sạch | Đã neo công khai |
| Phát hiện dữ liệu cá nhân trong tệp | Đã neo công khai |
| Trình duyệt | Đã ký vào đầu cây, chưa neo |
| Đã rà dữ liệu cá nhân | Đã ký vào đầu cây, chưa neo |
| Hoàn thành một bước duyệt | Đã ký vào đầu cây, chưa neo |
| Niêm phong | Đã ghi sổ, chờ ký |

Mỗi dòng kèm thời điểm (giờ Việt Nam), số thứ tự của mục trong sổ cái và mã rút gọn của người thực hiện.

Ba mức bằng chứng, từ yếu tới mạnh:

1. **Đã ghi sổ, chờ ký**: lá đã nằm trong bảng chỉ-thêm của lõi, chưa có đầu cây (STH) nào phủ nó.
2. **Đã ký vào đầu cây, chưa neo**: một STH ký bằng khóa trong OpenBao đã phủ lá này.
3. **Đã neo công khai**: STH phủ lá này đã được đẩy ra repo Git công khai ngoài máy chủ. Từ đây, người vận hành không sửa hay xóa
   được bước này mà witness không phát hiện.

Giao diện chỉ hiện đúng mức máy chủ báo, không suy diễn thêm.

## API

```
GET /api/v1/apps/{app}/collections/{col}/records/{rid}/lineage
```

Quyền như đọc bản ghi (chủ bản ghi hoặc vai trò có quyền `read`); không có quyền thì nhận cùng một 404 như khi bản ghi không tồn tại,
và lần bị từ chối thành một lá `policy.denied`. Phản hồi:

```json
{
  "record_id": "…",
  "items": [
    {"idx": 41, "ts": "2026-10-22T06:39:01Z", "type": "record.created", "about": "record",
     "actor_ref": "9f2c…", "signed": true, "anchored": true}
  ],
  "truncated": false,
  "signed_tree_size": 57,
  "anchored_tree_size": 49
}
```

- `about` là `record`, `file` (tải lên, kiểm dịch, dò dữ liệu cá nhân) hoặc `seal` (niêm phong, thu hồi).
- `actor_ref` là HMAC của định danh người dùng: cùng một người thì cùng mã, nhưng không suy ngược ra danh tính.
- Tối đa 500 mục; nhiều hơn thì `truncated` là `true`.

SDK: `client.lineage(app, col, id)` và thành phần Vue `LineagePanel` (`dxos-sdk-js/vue`). Một ứng dụng Tầng 2 mới có phả hệ chỉ bằng
một dòng `<LineagePanel :app="APP" :col="COL" :record="record" />`, không viết mã phía máy chủ.

## Chứng nhận quy trình: phả hệ cho người nhận văn bản

Khối "Dòng đời" ở trên chỉ người trong tổ chức xem được. Người **nhận** văn bản cầm tệp và mã QR; trước 30/11/2026 cổng đối soát
chỉ cho họ biết "tệp chưa bị sửa kể từ lúc niêm phong". Thứ làm DX-OS khác các hệ "băm rồi ký" là chính sách sàn (kiểm dịch, bốn
mắt, rà dữ liệu cá nhân, AI không quyết) thì người nhận không thấy.

Gói bằng chứng của niêm phong (`dxos-seal-bundle/1`) nay có thêm mục `process` (`dxos-process/1`, `core/src/dxos_core/seal/process.py`):
các bước của bản ghi trong sổ cái trước lúc niêm phong, mỗi bước là đúng 7 trường của lá kèm **inclusion proof trong cùng đầu cây**
với niêm phong. Trình duyệt (`verifyProcess` của SDK) và `dxos-witness verify-bundle` (`dxos_witness.process`) tự kiểm từng bước
rồi rút ra bốn kết luận, không phải lời máy chủ tự khai:

| Kết luận | Đạt khi | Dựa trên |
|---|---|---|
| Quét mã độc | Mọi tệp trong niêm phong có lá `object.clean`; thân lá (dựng lại từ CSDL, khớp `body_sha256`) nối mã băm tệp người nhận đang cầm với bản ghi | `object.clean` |
| Duyệt bốn mắt | Có bước duyệt, người hoàn thành bước duyệt cuối khác người tạo, khác người trình và không phải tác tử AI; đếm số người duyệt khác nhau theo `actor_ref` | `record.created`, `workflow.started`, `task.completed` |
| Dữ liệu cá nhân | Có bước người rà; hoặc đã dò mà không phát hiện. Có phát hiện mà không rà thì cảnh báo | `pii.detected` (của chính bản ghi), `pii.reviewed` |
| Trợ lý AI | Sau lần ghi cuối của tác tử có một người lưu lại trước lần trình cuối (F10), và tác tử không làm bước quyết định nào (F9) | `record.created`, `record.updated`, nhãn tác tử |

Mỗi kết luận là `pass` (đạt), `warn` (có điều làm giảm tin cậy), `unproven` (chứng nhận thiếu dữ liệu để kết luận) hoặc `none`
(không áp dụng). Bước nào sai proof, sai thân, đứng sau niêm phong hay thuộc bản ghi khác thì cả mục `process` không đạt (mã
`PROCESS_*`), và cổng nói rõ không dùng phần này làm căn cứ; nhãn của niêm phong không đổi. Hai bộ kiểm cho đúng cùng kết quả trên
26 vector dùng chung (`sdk/js/test/vectors/process/`).

Ai thấy gì: mục này đi theo gói, nên được cấp như gói (niêm phong `require_file` thì phải gửi đúng mã băm một tệp đã niêm phong).
Người có gói thấy `record_id` (vốn đã nằm trong payload đã ký), id các lần tải tệp, thời điểm từng bước và `actor_ref` của người
làm. `actor_ref` là HMAC cố định: người cầm hai văn bản biết chúng do cùng một người duyệt, nhưng không biết người đó là ai. Thân
lá tạo/sửa bản ghi (có `data_digest` kèm salt) và thân lá duyệt không bao giờ được trả.

## Cố ý không trả gì

- **`policy.denied`**: ai bị từ chối là việc của quản trị (`GET /admin/v1/ledger/entries`), không phải của người đọc bản ghi.
- **`object.read`** (ai đã mở tệp): lá này định danh theo SHA-256 của tệp, mà cùng một tệp có thể gắn với bản ghi khác; trả ra sẽ lộ
  việc đọc ở bản ghi mà người gọi không có quyền.
- **Băm thân lá và băm lá**, giống API quản trị. Muốn chứng minh một niêm phong thuộc sổ cái thì dùng gói bằng chứng của cổng đối soát.
- **Nội dung thay đổi**: sổ cái không lưu nội dung, chỉ lưu băm (bất biến I5: dữ liệu cá nhân không vào sổ cái).

## Giới hạn

- Khối "Dòng đời" cho biết **bước nào đã xảy ra và đã được bảo vệ tới mức nào**; bản thân nó không kèm bằng chứng mật mã cho từng
  dòng. Bằng chứng độc lập cho từng bước có ở chứng nhận quy trình trong gói bằng chứng (mục trên), nhưng chỉ cho các bước trước
  lúc niêm phong; bước sau đó (thu hồi, xóa dữ liệu cá nhân) chưa có.
- Nhãn "tác tử AI" (`agents`) là lời khai của máy chủ (bảng `agent_actors`), không phải bằng chứng mật mã: máy chủ gian có thể không
  gắn nhãn cho một tác tử. Bốn mắt thì kiểm được thật, vì `actor_ref` nằm trong lá đã neo.
- Khi chưa cấu hình repo neo, mọi dòng dừng ở mức "Đã ký vào đầu cây, chưa neo".
- Kết quả dò dữ liệu cá nhân khóa theo SHA-256 của tệp và dùng chung giữa các bản ghi và các app (`core/src/dxos_core/pii/job.py`):
  mỗi tệp chỉ có một lá `pii.detected`, và lá này không gắn app. Dòng đời và chứng nhận quy trình chỉ lấy lá đó khi nó đứng
  **sau** lá `object.clean` của chính bản ghi cho tệp ấy. Nếu một tệp giống hệt đã được tải lên ở hồ sơ khác trước đó, dòng
  "Phát hiện dữ liệu cá nhân trong tệp" không hiện (kết quả dò vẫn hiện ở khối dữ liệu cá nhân của tệp). Trước 30/11/2026 dòng đó
  hiện ra, có khi đứng trước "Tạo bản ghi", và cho người đọc biết một tệp giống hệt đã qua hệ thống: gặp khi chạy bộ kiểm trình
  duyệt lần thứ hai trên cùng stack, sửa cùng ngày (`core/tests/integration/test_process_attestation.py`).
- Đây là phả hệ của **một bản ghi nghiệp vụ**. Phả hệ dữ liệu trên báo cáo tổng hợp (kho dữ liệu, bảng phân tích) nằm ngoài phạm vi bản này.

## Kiểm thử

`core/tests/integration/test_lineage.py` (đúng thứ tự, chỉ lá của bản ghi này, không lộ băm hay danh tính, cần quyền đọc, bản ghi đã
niêm phong có đủ bước tệp, duyệt và niêm phong trên Flowable thật) và `sdk/js/test/lineage.test.ts`.
