<!--
SPDX-FileCopyrightText: 2026 PSA_OVNCR
SPDX-License-Identifier: Apache-2.0
-->
# Chứng kiến chéo giữa các máy chủ DX-OS (thiết kế, chưa làm)

Ngày 30/11/2026. Trạng thái: **thiết kế**, chưa có dòng mã nào. Không làm trước hạn nộp 06/12/2026, vì cần sửa ma trận mạng
và thêm một khóa trong OpenBao, mà không còn đủ thời gian kiểm trên máy thật. Trình bày ở chung kết như hướng phát triển.

## Vấn đề

- **Mức X4** (ARCHITECTURE.md, "Khi bị xâm phạm"): kẻ chiếm cả máy chủ lẫn tài khoản quản trị repo neo viết lại được lịch sử.
  Chỉ một witness độc lập đã lưu đầu cây cũ mới phát hiện được, mà hiện chưa có witness độc lập nào.
- **App C chỉ tự kiểm niêm phong của chính máy chủ mình.** Với niêm phong của một DX-OS khác, ứng dụng đưa liên kết sang trang
  đối soát của nơi gửi (CSP chỉ cho gọi cùng máy chủ). Trang đó do nơi gửi phục vụ, nên nơi nhận vẫn phải tin nơi gửi.

## Ý tưởng

Mỗi tổ chức **nhận** văn bản từ một DX-OS khác trở thành witness của tổ chức **gửi**. Worker của nơi nhận theo dõi sổ cái nơi
gửi, kiểm consistency proof, lưu đầu cây đã thấy và ký xác nhận (cosignature). Văn bản đi lại giữa các tổ chức càng nhiều thì
mỗi sổ cái càng có nhiều nhân chứng nằm ngoài tầm tay của người vận hành nó. Đây là cách Certificate Transparency có được nhiều
nhân chứng, áp cho giấy tờ giữa các tổ chức.

## Thành phần

1. **Danh sách đối tác** `DXOS_WITNESS_PEERS`: các origin `https://…` mà tổ chức chủ động theo dõi. Mỗi đối tác kèm tên miền
   chính thức; khóa `sth-key` và repo neo của đối tác lấy từ tệp công bố khóa trên tên miền đó (`docs/cong-bo-khoa.md`,
   mở rộng `dxos-issuer/1` thêm `sth_keys`). Không theo dõi máy chủ nào ngoài danh sách.
2. **Việc `peer_witness` của worker** (worker đã có mạng ra `net-egress`, API thì không): mỗi 10 phút, với từng đối tác, lấy
   `GET /verify/v1/sth/latest`, kiểm chữ ký bằng khóa đã ghim, kiểm consistency từ đầu cây đã lưu (`/verify/v1/sth/consistency`).
   Lưu vào bảng chỉ-thêm `peer_sths(peer, tree_size, root_hash, sth_sig, observed_at)`. Không nhất quán thì giữ cả hai đầu cây
   làm bằng chứng và báo đỏ ở `GET /admin/v1/health` (`peers: "down: <origin> inconsistent"`). Đây chính là `dxos-witness sync`,
   chạy trong lõi.
3. **Chữ ký xác nhận**: khóa mới `witness-key` trong OpenBao ký `{peer, tree_size, root_hash, observed_at}`. Nơi nhận đẩy chữ ký
   sang nơi gửi qua `POST /verify/v1/cosignatures` (chỉ nhận chữ ký kiểm được bằng khóa của một đối tác mà nơi gửi đã khai, có giới
   hạn tốc độ). Nơi gửi đưa các chữ ký phủ STH của gói vào gói bằng chứng (`cosignatures`, bên kiểm cũ bỏ qua).
4. **Cổng đối soát** hiện "Đầu cây này đã được 2 máy chủ khác chứng kiến: UBND xã A (ubnd-xa-a.vn), Trường B (truong-b.edu.vn)",
   mỗi tên lấy từ tệp công bố khóa của chính bên chứng kiến, chữ ký do trình duyệt tự kiểm.
5. **App C kiểm niêm phong ngoài ở phía máy chủ**: văn thư dán liên kết đối soát của nơi gửi; lõi xếp việc `foreign_check` cho worker
   (chỉ origin trong danh sách đối tác), worker tải gói, kiểm như `dxos-witness verify-bundle` (dùng lại thư viện `dxos_witness`),
   kiểm tên miền, so STH của gói với `peer_sths` đã lưu, rồi ghi kết quả gắn với bản ghi. App C hiện "Khớp, do máy chủ của mình
   kiểm" thay vì chỉ đưa liên kết.

## An toàn

- **SSRF**: worker chỉ gọi origin trong `DXOS_WITNESS_PEERS`, chỉ `https`, phân giải tên rồi từ chối địa chỉ nội bộ và loopback,
  không theo chuyển hướng, giới hạn cỡ phản hồi và thời gian.
- **Khóa đối tác**: ghim lần đầu từ tệp công bố khóa, đối chiếu với repo neo của đối tác; khóa đổi mà không có tuyên bố mới đã neo
  thì dừng theo dõi và báo quản trị.
- **Dữ liệu cá nhân**: chỉ trao đổi đầu cây, proof và chữ ký, đều là dữ liệu công khai sẵn. Việc `foreign_check` chỉ gửi mã băm
  tệp, như cổng đối soát.
- **Ma trận mạng**: không thêm mạng mới; `make netcheck` thêm probe "API không ra được Internet", "worker chỉ ra 443".

## Kiểm thử dự kiến

Hai stack trên cùng máy (hai `COMPOSE_PROJECT_NAME`), mỗi bên là đối tác của bên kia: niêm phong ở A, App C ở B kiểm phía máy chủ
được "Khớp"; viết lại sổ cái A (như AT-16) thì health của B báo không nhất quán và gói của A mất chữ ký xác nhận của B. Ngoài ra
chạy với hai máy thật như lần đối soát chéo ngày 30/11/2026 (máy 3060 ↔ bản demo).

## Công sức

Khoảng 3–4 ngày: bảng và việc worker (1 ngày), khóa `witness-key` và chữ ký xác nhận (1 ngày), `foreign_check` cho App C (1 ngày),
cổng đối soát, ma trận mạng và test hai stack (1 ngày).
