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

## Cố ý không trả gì

- **`policy.denied`**: ai bị từ chối là việc của quản trị (`GET /admin/v1/ledger/entries`), không phải của người đọc bản ghi.
- **`object.read`** (ai đã mở tệp): lá này định danh theo SHA-256 của tệp, mà cùng một tệp có thể gắn với bản ghi khác; trả ra sẽ lộ
  việc đọc ở bản ghi mà người gọi không có quyền.
- **Băm thân lá và băm lá**, giống API quản trị. Muốn chứng minh một niêm phong thuộc sổ cái thì dùng gói bằng chứng của cổng đối soát.
- **Nội dung thay đổi**: sổ cái không lưu nội dung, chỉ lưu băm (bất biến I5: dữ liệu cá nhân không vào sổ cái).

## Giới hạn

- Phả hệ cho biết **bước nào đã xảy ra và đã được bảo vệ tới mức nào**; nó không phải bằng chứng mật mã độc lập cho từng dòng. Bằng
  chứng độc lập (inclusion proof, consistency proof tới STH đã neo) hiện chỉ đóng gói cho lá `record.sealed`, qua gói bằng chứng.
- Khi chưa cấu hình repo neo, mọi dòng dừng ở mức "Đã ký vào đầu cây, chưa neo".
- Kết quả dò dữ liệu cá nhân khóa theo SHA-256 của tệp và dùng chung giữa các bản ghi và các app (`core/src/dxos_core/pii/job.py`):
  mỗi tệp chỉ có một lá `pii.detected`. Nếu một tệp giống hệt đã được tải lên ở bản ghi khác trước đó, dòng "Phát hiện dữ liệu
  cá nhân trong tệp" là lần dò đó và có thể đứng **trước** "Tạo bản ghi". Như vậy người đọc bản ghi biết được rằng một tệp giống
  hệt đã qua hệ thống trước thời điểm ghi ở dòng đó (không biết ở bản ghi nào, của ai). Gặp lần đầu khi chạy bộ kiểm trình
  duyệt lần thứ hai trên cùng stack, 30/11/2026; chưa quyết định có ẩn hay đổi cách hiện dòng này không.
- Đây là phả hệ của **một bản ghi nghiệp vụ**. Phả hệ dữ liệu trên báo cáo tổng hợp (kho dữ liệu, bảng phân tích) nằm ngoài phạm vi bản này.

## Kiểm thử

`core/tests/integration/test_lineage.py` (đúng thứ tự, chỉ lá của bản ghi này, không lộ băm hay danh tính, cần quyền đọc, bản ghi đã
niêm phong có đủ bước tệp, duyệt và niêm phong trên Flowable thật) và `sdk/js/test/lineage.test.ts`.
