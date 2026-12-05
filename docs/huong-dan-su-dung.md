<!--
SPDX-FileCopyrightText: 2026 PSA_OVNCR
SPDX-License-Identifier: Apache-2.0
-->
# Hướng dẫn sử dụng

Trang này dành cho người dùng các ứng dụng của DX-OS Trust Core: người soạn và duyệt văn bản, văn thư, lãnh đạo, cán bộ cấp
chứng nhận và người nhận cần kiểm tra giấy tờ. Muốn tự dựng hệ thống thì đọc [BUILD.md](../BUILD.md); muốn viết ứng dụng mới thì
đọc [hướng dẫn 30 phút](tutorial-app-30-phut.md).

Bản có ảnh chụp từng bước, lọc theo vai trò: [hướng dẫn có ảnh](huong-dan/index.html). Đó là trang HTML tĩnh: tải kho về
rồi mở `docs/huong-dan/index.html` bằng trình duyệt, không cần mạng.

Bản demo công khai: <https://dxos.v1.ovncr.vn/> (trang đăng nhập ghi "DEV"). Mọi dữ liệu trên bản demo là hư cấu: **đừng tải giấy tờ
thật hay số CCCD thật lên**. Việc đã làm được ghi vào sổ cái và không xóa được.

## 1. Vai trò và tài khoản demo

| Ứng dụng | Vai trò | Tài khoản demo | Làm gì |
|---|---|---|---|
| Phòng hồ sơ số `/apps/phong-ho-so/` | Chuyên viên | `chuyen_vien1` | Soạn văn bản đi, tải PDF, gửi duyệt |
| | Trưởng phòng | `truong_phong1` | Duyệt nội dung hoặc trả lại |
| | Văn thư | `van_thu1` | Rà dữ liệu cá nhân, xóa dữ liệu cá nhân khi có yêu cầu |
| | Giám đốc | `giam_doc1` | Ban hành, thu hồi |
| | Nhân viên | `nhan_vien1` | Xem và tải văn bản đã ban hành |
| Chứng nhận số `/apps/chung-nhan/` | Cán bộ CLB | `can_bo_clb1` | Nhập danh sách từ tệp CSV, gửi duyệt |
| | Trưởng CLB | `truong_clb1` | Duyệt theo lô, in, thu hồi chứng nhận |
| Tiếp nhận văn bản đến `/apps/van-ban-den/` | Văn thư | `van_thu1` | Kiểm tra hồ sơ trợ lý AI tạo, giao việc, trình lãnh đạo |
| | Lãnh đạo | `giam_doc1` | Cho ý kiến chỉ đạo |
| Cổng đối soát `/apps/verify/` | Bất kỳ ai | không cần | Kiểm tra văn bản, chứng nhận thật hay giả |

Mật khẩu của tài khoản demo **không ghi trong repo công khai**: đội gửi riêng cho người được mời dùng thử. Một người có thể giữ
nhiều vai trò; dưới tên ở góc trên bên phải hiện đủ các vai trò đó.

## 2. Bắt đầu

**Đăng nhập.** Mở trang chủ, kéo tới phần ứng dụng nghiệp vụ và bấm **Mở Phòng hồ sơ số**, **Mở Văn bản đến** hoặc
**Mở Chứng nhận số**. Trang đăng nhập bằng tiếng Việt: nhập **Tên đăng nhập**, **Mật khẩu**, bấm **Đăng nhập**. Một lần đăng nhập dùng
được cho cả ba ứng dụng. Không thao tác 30 phút thì phiên hết hạn, phải đăng nhập lại; hãy lưu phần đang soạn trước khi rời máy.

**Màn hình.** Ba ứng dụng cùng bố cục: thanh trên có tên ứng dụng, khung **Giao diện** (Văn phòng, Hồng, Trắng đen, Tối) và tên bạn;
dưới là các mục của ứng dụng; dưới nữa là danh sách. Mỗi vai trò thấy nút khác nhau, và nút đổi theo trạng thái hồ sơ.

**Thoát.** Bấm **Thoát ứng dụng**. Trong hộp hỏi: **Đăng xuất** thoát khỏi mọi ứng dụng; về trang chủ thì vẫn giữ đăng nhập để mở
ứng dụng khác; bấm nhầm thì chọn **Ở lại**.

## 3. Phòng hồ sơ số (văn bản đi)

Đường đi của một văn bản:

1. **Chuyên viên** soạn, tải PDF, gửi duyệt → trạng thái **Đang duyệt**.
2. **Trưởng phòng** duyệt nội dung (hoặc trả lại).
3. **Văn thư** (hoặc giám đốc) xác nhận đã rà dữ liệu cá nhân; làm lúc nào cũng được trong khi văn bản đang duyệt.
4. **Giám đốc** duyệt lần cuối → văn bản được niêm phong, trạng thái **Đã ban hành**, có mã QR.

Hệ thống chặn những việc sau, kể cả khi một người giữ nhiều vai trò: người tạo không được duyệt văn bản của mình; người đã duyệt nội
dung không được ban hành chính văn bản đó; giám đốc không ban hành được khi chưa có tệp sạch hoặc chưa ai xác nhận đã rà dữ liệu cá nhân.

### 3.1. Soạn và gửi duyệt (chuyên viên)

1. Ở **Danh sách văn bản**, bấm **Văn bản mới**. Điền **Trích yếu nội dung** (bắt buộc), **Tên loại văn bản**, và nếu có thì nơi nhận,
   chức vụ người ký, CCCD người liên hệ. Bấm **Tạo văn bản**. Số, ký hiệu do hệ thống tự cấp.
2. Ở mục tệp đính kèm, chọn tệp PDF. Yêu cầu: PDF, không đặt mật khẩu, tối đa 15 MB. Bản scan được nhận dạng chữ tự động (OCR) khi máy
   chủ bật OCR; bản demo đang bật.
3. Đợi tệp qua kiểm dịch (quét mã độc) và hiện **Sạch**. Dòng bên dưới cho biết tệp có bao nhiêu số CCCD, số điện thoại, số tài khoản;
   **Tải bản che** tải về bản đã bôi đen các số đó.
4. Bấm **Gửi duyệt**. Văn bản khóa lại, không sửa được nữa cho tới khi có người trả lại.

Lưu ý: số CCCD bị che ngay sau khi lưu, kể cả với người nhập; chỉ văn thư và giám đốc thấy đủ. Số, ký hiệu, tên loại, trích yếu và
chức vụ người ký **hiện công khai** trên cổng đối soát: đừng ghi thông tin riêng tư vào các ô này.

**Văn bản bị trả lại:** mở văn bản có trạng thái **Bị trả lại**, bấm **Sửa**, chỉnh rồi **Lưu thay đổi**, sau đó **Gửi duyệt** lại.
Văn bản đi lại từ bước của trưởng phòng. Ghi chú khi trả lại không được lưu, nên người trả lại cần báo lý do trực tiếp.

### 3.2. Duyệt nội dung (trưởng phòng)

Mở **Hộp việc**. Mỗi dòng là một văn bản đang chờ bạn: **Mở văn bản** để đọc và tải bản che, rồi quay lại bấm **Duyệt** (duyệt ngay,
không hỏi lại) hoặc **Trả lại** (ô ghi chú không bắt buộc), **Xác nhận trả lại**.

### 3.3. Rà dữ liệu cá nhân (văn thư, giám đốc)

Văn thư không có hộp việc: mở các văn bản **Đang duyệt** trong danh sách. Ở mục dữ liệu cá nhân, máy đã đếm sẵn số CCCD, số điện thoại,
số tài khoản trong từng tệp. Tải bản gốc để đọc (máy có thể bỏ sót, nhất là với bản scan), tải bản che để xem các số đã được bôi đúng
chưa, rồi bấm **Xác nhận đã rà dữ liệu cá nhân**. Nếu máy còn đang dò thì đợi dò xong rồi mới xác nhận. Tệp trên 200 trang không được
dò tự động: người rà phải đọc hết.

### 3.4. Ban hành (giám đốc)

Mở **Hộp việc**, **Mở văn bản** để đọc, rồi bấm **Duyệt**. Văn bản được niêm phong ngay. **Không hoàn tác được**: văn bản đã niêm phong
không sửa được; nếu sai, chỉ còn cách thu hồi và ban hành bản mới.

### 3.5. Sau khi ban hành (mọi vai trò)

- Mở văn bản **Đã ban hành**: mục niêm phong có mã QR, liên kết tới trang đối soát và nút **Tải bản PDF đã ban hành**. Khi gửi ra
  ngoài, gửi kèm tệp PDF đã ban hành và liên kết đối soát (hoặc mã QR): người nhận cần cả hai.
- Người không được xem bản gốc chỉ thấy **Tải bản che**. Bản che đọc được bình thường, nhưng đem đối soát sẽ báo **Không khớp** vì
  niêm phong tính trên bản gốc.
- **Dòng đời của bản ghi (từ sổ cái)** ở cuối trang ghi từng việc đã làm: tạo, tải tệp, gửi duyệt, duyệt, xem dữ liệu cá nhân, niêm
  phong. Tên người được thay bằng mã ẩn.
- **Sổ đăng ký văn bản đi**: văn bản tự vào sổ khi được ban hành; chọn năm rồi bấm **In**.

### 3.6. Thu hồi và xóa dữ liệu cá nhân

- **Thu hồi** (giám đốc): mở văn bản đã ban hành, bấm **Thu hồi niêm phong**, chọn lý do, xác nhận. Cổng đối soát sẽ báo **Đã thu hồi**
  với mọi người tra mã này. Không hoàn tác được.
- **Xóa dữ liệu cá nhân** (văn thư): dùng khi một người yêu cầu xóa thông tin của họ hoặc hết thời hạn lưu. Mở văn bản, bấm **Xóa dữ liệu
  cá nhân**, chọn thông tin cần xóa và lý do, xác nhận. Làm được cả với văn bản đã niêm phong, nhưng không làm được khi văn bản đang
  duyệt. Không hoàn tác được. Chi tiết: [runbook xóa dữ liệu cá nhân](runbook-pii-erasure.md).

## 4. Chứng nhận số

Đường đi: **cán bộ CLB** nhập danh sách và gửi duyệt → **trưởng CLB** duyệt theo lô → mỗi chứng nhận được niêm phong riêng, có mã QR
riêng. Người đã nhập danh sách không được tự duyệt.

### 4.1. Chuẩn bị tệp CSV (cán bộ CLB)

Dòng đầu là tên cột, ghi đúng như sau; **Email** có thể để trống; ngày viết dạng ngày/tháng/năm. Không thêm cột số chứng nhận (hệ thống
tự cấp) hay cột nào khác.

```csv
Họ và tên,Sự kiện,Ngày cấp,Email
Đỗ Minh Khôi,Ngày hội Phần mềm nguồn mở,04/12/2026,khoi@example.com
Vũ Ngọc Lan,Ngày hội Phần mềm nguồn mở,04/12/2026,
```

Trong Excel: **Tệp → Lưu như**, chọn kiểu **CSV UTF-8**.

### 4.2. Nhập và gửi duyệt (cán bộ CLB)

Vào **Nhập từ CSV**, chọn tệp. Xem lại bảng xem trước, nhất là dấu tiếng Việt và ngày; tệp có dòng lỗi thì màn hình ghi rõ dòng nào sai,
sửa tệp rồi chọn lại (chưa có gì được gửi đi). Không còn lỗi thì bấm **Tạo chứng nhận**, rồi **Gửi duyệt**; đừng đóng trang khi thanh tiến
độ đang chạy. Lỡ đóng trang trước khi gửi duyệt thì mở từng chứng nhận ở trạng thái chưa gửi duyệt và gửi duyệt; đừng nhập lại tệp vì sẽ
tạo trùng.

### 4.3. Duyệt, in, thu hồi (trưởng CLB)

- Mở **Duyệt theo lô**, tích từng dòng hoặc **Chọn tất cả**, bấm **Duyệt các mục đã chọn**. Màn hình báo số mục đã duyệt và mục lỗi kèm
  lý do; các mục khác vẫn được cấp. Màn này chỉ có nút duyệt: chứng nhận sai thì đừng tích và báo lại cán bộ.
- Mở một chứng nhận **Đã cấp**, bấm **Trang in chứng nhận** rồi **In chứng nhận** (muốn có tệp PDF thì chọn "Lưu thành PDF" trong hộp in
  của trình duyệt). Trang này có mã QR để gửi người nhận.
- **Thu hồi niêm phong** và **Xóa dữ liệu cá nhân** (email người nhận) làm như ở mục 3.6. Họ tên, sự kiện, ngày cấp là thông tin công khai
  đã niêm phong nên không xóa được.

## 5. Tiếp nhận văn bản đến

Đường đi:

1. **Trợ lý AI** đọc tệp PDF nhận được (chữ đã che dữ liệu cá nhân) và tạo hồ sơ **Nháp** có đề xuất điền sẵn. Ứng dụng không có nút tạo
   hồ sơ: người vận hành đưa tệp vào bằng lệnh `dxos-tro-ly tiep-nhan` ([chi tiết](tac-tu-ai.md)). Trợ lý chỉ được điền sẵn, không được
   trình, duyệt hay rà dữ liệu cá nhân.
2. **Văn thư** kiểm tra, lưu, giao việc, **Trình lãnh đạo** → trạng thái **Chờ lãnh đạo chỉ đạo**, rồi xác nhận đã rà dữ liệu cá nhân.
3. **Lãnh đạo** bấm **Đồng ý vào sổ** → hồ sơ **Đã niêm phong**, mã QR dùng làm biên nhận gửi lại nơi gửi.

### 5.1. Kiểm tra và trình (văn thư)

1. Ở **Văn bản đến**, hồ sơ chưa ai kiểm có nhãn **Đề xuất của trợ lý AI**. Bấm số đến để mở.
2. Đối chiếu từng ô với văn bản nhận được (cơ quan ban hành, số ký hiệu, ngày, trích yếu); trợ lý bỏ trống hoặc ghi sai thì điền lại.
3. Điền **Đơn vị hoặc người nhận** và **Hạn giải quyết**. Nếu nơi gửi có kèm liên kết đối soát hoặc mã niêm phong, dán vào **Liên kết đối
   soát của nơi gửi**; sau khi lưu, mục xác thực văn bản đến cho biết tệp nhận được có đúng là tệp nơi gửi đã niêm phong. Báo không khớp
   hoặc đã bị nơi gửi thu hồi thì đừng trình, hãy hỏi lại nơi gửi.
4. Bấm **Lưu**. Từ lúc này nội dung được tính là do bạn xác nhận.
5. Bấm **Trình lãnh đạo**. Nút chỉ bấm được khi đã lưu đề xuất của trợ lý và đã có đủ trích yếu, cơ quan ban hành, đơn vị hoặc người
   nhận; thiếu ô nào, bên cạnh nút ghi rõ "Điền … trước khi trình".
6. Vẫn ở trang đó, đọc kết quả dò trong tệp rồi bấm **Xác nhận đã rà dữ liệu cá nhân** (nút này chỉ hiện sau khi đã trình).

Đã trình thì hồ sơ khóa lại và **không có nút rút lại**: chỉ lãnh đạo trả lại thì mới sửa được.

### 5.2. Cho ý kiến chỉ đạo (lãnh đạo)

Mở **Chỉ đạo**. Mỗi việc hiện cơ quan gửi, số ký hiệu, nơi được giao và hạn; bấm trích yếu để đọc hồ sơ. Đúng thì bấm **Đồng ý vào sổ**.
Cần sửa thì bấm **Trả lại**: hồ sơ mở lại để văn thư sửa rồi trình lại.

### 5.3. Sổ văn bản đến

Mở **Sổ văn bản đến**, chọn năm, bấm **In sổ**. Số đến được cấp liên tiếp trong năm, ngay khi hồ sơ được tạo.

## 6. Cổng đối soát (không cần tài khoản)

Cần có mã niêm phong (26 ký tự, chỉ gồm chữ A đến Z và số 2 đến 7) hoặc mã QR, và với văn bản thì cần tệp PDF đã nhận.

1. Quét mã QR bằng điện thoại, hoặc nhập mã vào ô **Tra cứu** ở trang chủ.
2. Trang đối soát hiện thông tin công khai của văn bản. Ở mục **Đối chiếu tệp**, chọn đúng tệp PDF bạn nhận. Tệp được băm ngay trên máy
   bạn, không gửi đi đâu.
3. Văn bản là thật khi kết quả chung ghi **Hợp lệ** và dòng so tệp ghi khớp. Chứng nhận không có tệp kèm: so họ tên, sự kiện, ngày cấp
   trên trang với tờ chứng nhận bạn cầm.
4. Sau khi chọn đúng tệp, mục **Quy trình đã qua** cho biết văn bản đã được quét mã độc chưa, mấy người duyệt, có rà dữ liệu cá nhân
   không, trợ lý AI có tham gia không. **Tải gói bằng chứng** (.json) dành cho người muốn tự kiểm lại bằng công cụ `dxos-witness` mà
   không cần tin trang này.

| Kết quả | Nghĩa là | Nên làm |
|---|---|---|
| Hợp lệ — đã đối chiếu repo neo | Văn bản thật, dấu vết khớp với bản lưu công khai | Dùng được |
| Hợp lệ — chưa đối chiếu repo neo | Chữ ký và dấu vết đạt; cổng chưa được cài để so với bản lưu công khai (bản demo hiện cho kết quả này) | Dùng được |
| Hợp lệ — chưa neo công khai | Văn bản vừa ban hành, dấu vết chưa ra kho công khai | Dùng được; muốn chắc hơn thì xem lại sau |
| Chờ niêm phong | Văn bản vừa duyệt, hệ thống đang ký | Thử lại sau ít phút |
| Không khớp | Tệp khác tệp đã niêm phong: bị sửa, nhầm tệp, hoặc là bản che | Xin nơi gửi tệp gốc; vẫn không khớp thì đừng dùng |
| Đã thu hồi | Nơi ban hành đã rút văn bản | Đừng dùng; hỏi bản thay thế |
| Không hợp lệ | Chữ ký hoặc dấu vết không đạt | Đừng dùng; báo nơi ban hành |
| Không tìm thấy | Không có mã này | Nhập lại mã |

Mở PDF rồi lưu lại thường làm tệp thay đổi dù nội dung nhìn vẫn thế, nên có thể bị báo **Không khớp**: hãy giữ nguyên tệp đã tải về.

## 7. Tra cứu nhanh

| Trạng thái | Ở đâu | Ai làm tiếp |
|---|---|---|
| Nháp | Văn bản đi, văn bản đến | Người soạn hoặc văn thư |
| Đang duyệt | Văn bản đi | Trưởng phòng, văn thư, rồi giám đốc |
| Chờ lãnh đạo chỉ đạo | Văn bản đến | Văn thư rà dữ liệu cá nhân, rồi lãnh đạo |
| Chờ niêm phong | Tất cả | Đợi ít phút rồi tải lại trang |
| Đã ban hành, Đã cấp, Đã niêm phong | Văn bản đi, chứng nhận, văn bản đến | Xong, có mã QR |
| Bị trả lại | Văn bản đi, văn bản đến | Người soạn hoặc văn thư sửa rồi gửi lại |
| Đã thu hồi | Tất cả | Không còn hiệu lực, không khôi phục được |

| Màn hình báo | Cách xử lý |
|---|---|
| Dữ liệu đã thay đổi, hãy tải lại | Người khác vừa thao tác trên hồ sơ này: bấm **Tải lại**, xem bản mới rồi làm tiếp |
| Chưa đủ tệp đính kèm đã kiểm dịch sạch | Tải ít nhất một PDF và đợi hiện **Sạch** |
| Người tạo hoặc người đã duyệt bước trước không được duyệt bước này | Nhờ người khác có cùng vai trò duyệt |
| Hồ sơ chưa được xác nhận đã rà dữ liệu cá nhân | Nhờ văn thư rà (văn bản đi: giám đốc cũng tự xác nhận được) |
| Hồ sơ đang trong quy trình xử lý | Đợi duyệt xong hoặc nhờ người đang giữ bước duyệt trả lại |
| Bạn chưa đăng nhập hoặc phiên đăng nhập đã hết hạn | Đăng nhập lại |

Không có nút xóa văn bản: bản nháp bỏ dở thì để đó, văn bản đã ban hành thì thu hồi. Quên mật khẩu thì liên hệ quản trị viên. Gặp lỗi
hoặc muốn góp ý: mở [issue](https://github.com/PSA-OVNCR/dxos/issues/new/choose) trên GitHub.

## 8. Niêm phong có giá trị đến đâu

Niêm phong số là chữ ký điện tử chuyên dùng do tổ chức vận hành tạo lập (Điều 22 khoản 1 điểm a Luật Giao dịch điện tử 2023). Trong nội bộ tổ chức, niêm phong dùng để xác nhận văn bản đã được duyệt và chưa bị sửa. Niêm phong **chưa** được chứng nhận "bảo đảm an toàn", nên **không** tương đương chữ ký tay (Điều 23 khoản 2) và **không phải** chữ ký số. Muốn dùng niêm phong để giao dịch với tổ chức, cá nhân bên ngoài với giá trị pháp lý, tổ chức phải đăng ký chứng nhận (Điều 25 khoản 3). Với người ngoài, cổng đối soát là công cụ **kiểm tra toàn vẹn về kỹ thuật**.

Quản trị viên (cài, duyệt hay tắt ứng dụng, theo dõi sổ cái) xem [triển khai](runbook-deploy.md) và các runbook khác trong
[trang tài liệu](index.md).
