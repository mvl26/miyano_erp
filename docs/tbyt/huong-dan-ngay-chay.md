# Hướng dẫn Ngày chạy: kiểm soát số lưu hành TBYT

Dành cho người vận hành production. Từ Ngày chạy, chỉ mặt hàng "Đủ điều kiện", "Không phải TBYT" hoặc có cờ tay còn hạn mới mua, bán được.

> **KHÔNG đặt Ngày chạy trước khi xong cả 4 đợt**, và các việc còn "Chưa thử" trong
> [bảng nghiệm thu](nghiem-thu-kiem-soat-so-luu-hanh.md) đã làm xong. Đặt sớm là dừng mua bán hàng loạt mặt hàng.

Chưa đặt Ngày chạy thì cài xong không đơn nào bị chặn, không cờ mua bán nào đổi. Vì vậy có thể cài trước, chuẩn bị dữ liệu dần, rồi mới chạy.
Các lưu ý kỹ thuật nằm ở [LUU_Y_QUAN_TRONG.md](LUU_Y_QUAN_TRONG.md).

## Thứ tự việc

1. Diễn tập trên bản sao production.
2. Cài lên production.
3. Đặt người duyệt, người nhận mặc định, người phụ trách nhóm hàng.
4. Nhập hồ sơ NCC và số lưu hành.
5. Nhập quyết định phân loại (Master list).
6. Bật tra VIMDA, người duyệt xử lý Hàng chờ duyệt.
7. Bật email.
8. Đọc báo cáo sẵn sàng tới khi nhóm (a) và (b) đạt 100%.
9. Đặt Ngày chạy, rồi kiểm.

## 1. Diễn tập trên bản sao

Người vận hành làm bước này, không bỏ qua. Cách làm ở mục "Diễn tập trên bản sao production" của
[quy tắc cài đặt](../QUY_TAC_CAI_DAT_VA_MIGRATE.md). Tóm tắt:

1. Khôi phục bản sao lưu production mới nhất lên một site riêng. Tắt gửi thư ra ngoài trên site đó, để không gửi nhầm cho NCC, khách hàng.
2. Chạy `bao_cao`, lưu kết quả "trước".
3. Chạy đúng các lệnh ở mục 2.
4. Chạy lại `bao_cao`, lưu kết quả "sau". Không được có mục mới ở `thieu`, `sai_app`, `trung`, `doctype_mat_file`, `report_mat_file`, `page_mat_file`.
5. Trên bản sao, đặt Ngày chạy là hôm nay, kiểm theo mục 9, rồi xóa trống Ngày chạy và kiểm cờ mua bán đã trở về.

## 2. Cài lên production

Chọn lúc ít người dùng. **Sao lưu trước**, gồm cả tệp đính kèm:

```bash
cd ~/frappe-bench
bench --site miyano backup --with-files
bench --site miyano execute miyano_erp.module_defs.bao_cao    # lưu kết quả "trước"

cd apps/miyano_erp && git pull && cd ../..
bench --site miyano migrate
bench build --app miyano_erp
bench --site miyano clear-cache
sudo supervisorctl restart all

bench --site miyano execute miyano_erp.module_defs.bao_cao    # so với "trước"
```

- Phải theo đúng thứ tự: migrate, build, rồi khởi động lại. Thiếu bước khởi động lại thì form báo không tìm thấy hàm.
- Migrate lỗi thì dừng lại, không làm các bước sau.
- Cài xong, người tạo mặt hàng trên form thấy ngay ô bắt buộc **Là thiết bị y tế?**. Báo trước cho họ.

## 3. Người duyệt và người nhận thư

Mở **Cài đặt TBYT**. Chỉ System Manager sửa được.

**Người duyệt** (ô "Người duyệt"):

- Mỗi người phải có tên ở ô này **và** có vai trò Item Manager. Thiếu một trong hai thì không duyệt được, kể cả Administrator.
- Một người là đủ: người nhập số lưu hành cũng duyệt được kết quả tra của số đó. Nên có thêm một người để thay khi vắng.
- Người duyệt không được có User Permission loại Supplier, Account, Price List hoặc Customer. Có thì họ thấy việc trong Hàng chờ duyệt mà
  không mở được chi tiết. Kiểm ở danh sách User Permission, lọc theo từng người.

**Người nhận mặc định:** nhận thư của nhóm hàng chưa có người phụ trách, và thư báo khi tới Ngày chạy mà không kích hoạt được.
Phải là tài khoản đang bật.

**Người phụ trách nhóm hàng** (danh sách "Người phụ trách nhóm hàng TBYT"; người duyệt lập và sửa): mỗi dòng gồm nhóm hàng,
"Người phụ trách chính", "Người dự phòng".

- Nhóm hàng không có dòng riêng thì dùng dòng của nhóm cha gần nhất. Không có nữa thì thư gửi người nhận mặc định.
- Người phụ trách cần đọc được Supplier và Customer thì thư mới có tên NCC, khách hàng. Không đọc được thì vẫn nhận thư, nhưng không có tên đối tác.
- Thư chỉ xét quyền đọc cả loại Supplier, Customer, không xét User Permission. Người chỉ được xem vài NCC vẫn thấy tên mọi NCC trong thư của mình.

**Lịch nghỉ:** kiểm công ty mặc định đã có Holiday List của năm. Hệ thống dựa vào đó để tính ngày làm việc và hạn phản hồi của NCC.

**Múi giờ:** kiểm System Settings, ô "Time Zone" là `Asia/Ho_Chi_Minh`. Khung giờ tra VIMDA, giờ gửi thư và Ngày chạy đều tính theo ô này.
Để `Asia/Kolkata` thì mọi lượt chạy chậm 1 giờ 30 phút so với giờ Việt Nam, và hệ thống không báo lỗi.

## 4. Hồ sơ NCC và số lưu hành

- Trên từng **Nhà cung cấp**, tab Hồ sơ TBYT: "Bản cam kết đã ký", "Số CBMB", người liên hệ và email. Thiếu cam kết thì từ Ngày chạy mọi dòng TBYT
  trên đơn mua của NCC đó hiện cảnh báo (không chặn).
- Trên **Công ty**, mục Hồ sơ TBYT: "Số CBMB" và "Tệp CBMB" của Miyano, dùng khi xuất hồ sơ theo đơn bán.
- Xem báo cáo **Hồ sơ NCC**, lọc "Chưa cam kết" và "CBMB không đạt", để biết còn thiếu ai.
- **Gắn số lưu hành cho mặt hàng trước khi nhập quyết định**, nếu đã có số. Mặt hàng TBYT có số thì sang "TBYT, chờ tra VIMDA"; chưa có số thì
  sang "TBYT, chờ NCC bổ sung" và có sẵn một nháp yêu cầu gửi NCC.
- NCC gửi danh mục bằng Excel thì tạo "Phụ lục danh mục TBYT của NCC", đính tệp, lưu, bấm **Ghép mặt hàng**.

## 5. Nhập quyết định phân loại (Master list)

Người duyệt điền quyết định vào Master list rồi nhập một lần, không phải bấm từng mặt hàng. Người chạy phải là người duyệt.

Tệp Excel có đúng một trang tính mang đủ 9 cột sau:

| Cột | Ghi gì |
|---|---|
| Mã hàng | Mã trên ERP. Mỗi mã chỉ một dòng |
| Kết luận | `TBYT` hoặc `Không phải TBYT` |
| Nhóm | `TBYT thường`, `IVD`, `Phụ kiện theo máy chủ`, `RUO`. Bắt buộc khi kết luận TBYT. `RUO` chỉ đi với Không phải TBYT |
| Loại | A, B, C hoặc D |
| Máy chủ | Mã mặt hàng máy chủ. Bắt buộc khi nhóm là Phụ kiện theo máy chủ |
| Nhóm kiểm tra nhập hàng | `Thiết bị` hoặc `Vật tư tiêu hao` |
| Lý do | Bắt buộc |
| Người duyệt (email) | Người đã quyết định. Phải có tên trong ô "Người duyệt" và có vai trò Item Manager |
| Ngày duyệt | dd/mm/yyyy, không ở tương lai, không trước năm 2020 |

Mặt hàng cần hỏi thêm NCC ("Cần thêm thông tin") thì không nhập bằng tệp được, làm ở trang Hàng chờ duyệt.

Các bước:

1. Tạo bản ghi **Nhập quyết định phân loại TBYT**, đính tệp, Lưu.
2. Bấm **Kiểm tra tệp**. Bước này chưa ghi gì. Đọc kỹ các dòng lỗi, bỏ qua và cảnh báo.
3. Còn lỗi thì sửa tệp. Tệp đã nhập dở mà cần sửa thì tạo bản ghi nhập mới.
4. Đúng rồi thì bấm **Nhập quyết định** trong hộp kết quả. Hệ thống nhập 100 dòng một mẻ. Đứt giữa chừng thì làm lại từ bước 2, dòng đã nhập được bỏ qua.

Mặt hàng đã phân loại từ trước thì bị bỏ qua. Muốn đổi thì mở mặt hàng, chọn **TBYT > Mở lại phân loại**, rồi phân loại lại.

## 6. Bật tra VIMDA và duyệt

Trong Cài đặt TBYT, tích **Tự động tra VIMDA**, Lưu. Từ lúc đó hệ thống bắt đầu gọi cổng VIMDA:

- **08:00–17:30 ngày làm việc, mỗi giờ một lượt:** tra số của các mặt hàng "TBYT, chờ tra VIMDA". Tối đa 1 yêu cầu mỗi 2 giây, nên nhiều số thì
  mất nhiều giờ.
- **22:00–06:00 mỗi đêm:** tra lại số của mặt hàng Đủ điều kiện đã đủ số ngày ở ô **Số ngày tra lại VIMDA** (mặc định 30, tối thiểu 7) chưa tra, và số CBMB của NCC. Đêm đầu tiên tra mọi NCC có số CBMB.
- Số bị thu hồi hoặc mất hiệu lực thì mặt hàng đang Đủ điều kiện chuyển sang **Tạm ngưng**.

Hệ thống không tự duyệt. Người duyệt mở trang **Hàng chờ duyệt TBYT** (`/app/hang-cho-duyet-tbyt`), xem đối chiếu, rồi bấm Đồng ý hoặc Không đồng ý.
Mặt hàng "TBYT, chờ NCC bổ sung" thì mở yêu cầu nháp, kiểm nội dung và email, bấm **Gửi NCC**. Thư này đi ra ngoài công ty và **không phụ thuộc** công tắc
"Gửi email thông báo".

Nên bật vào đầu giờ sáng một ngày làm việc, xem vài kết quả đầu có đúng với trên cổng không. Thấy sai hàng loạt thì bỏ tích ngay.

## 7. Bật email

Làm xong mục 3 rồi mới tích **Gửi email thông báo**. Từ lúc đó thư được gửi ngay, **không chờ tới Ngày chạy**:

- 08:00 ngày làm việc: người duyệt nhận danh sách việc đang chờ; người phụ trách yêu cầu nhận nhắc khi NCC quá hạn phản hồi.
- Mặt hàng bị tạm ngưng, hoặc về chờ NCC sau khi tra lại: gửi ngay, mỗi mặt hàng một thư.
- Cuối lượt tra đêm: một thư gộp cho mỗi nhóm hàng.
- Số sắp hết hạn: lần đầu bật sẽ báo mọi số còn từ 1 tới 30 ngày.

**Phải bật trước Ngày chạy.** Lúc kích hoạt, hệ thống gửi một lần danh sách đơn đang mở có mặt hàng bị chặn cho người phụ trách. Lúc đó email đang tắt
thì thư này không được gửi, và bật sau cũng không gửi bù.

## 8. Đọc báo cáo sẵn sàng

Mở báo cáo **Sẵn sàng cho Ngày chạy**. Các ô ở đầu báo cáo cho biết đã xong bao nhiêu:

| Ô | Nghĩa | Cần đạt trước Ngày chạy |
|---|---|---|
| (a) Có đơn đang mở | Mặt hàng có trong đơn mua, đơn bán nháp hoặc chưa giao nhận xong | 100% |
| (b) Phát sinh trong 6 tháng gần nhất | Mặt hàng có mua, bán hoặc xuất nhập kho | 100% |
| (c) Mặt hàng còn lại | Hàng ít dùng | Không bắt buộc. Chưa duyệt thì chưa mua bán được, duyệt khi cần |
| Chưa bật serial hoặc lô | TBYT đã có giao dịch kho mà chưa bật serial, lô. Phiếu nhập sẽ bị chặn, mà ERPNext không cho bật thêm khi đã có giao dịch | 0, hoặc đã chốt cách xử lý từng mặt hàng (ví dụ tạo mã mới) |

Bảng bên dưới liệt kê từng mặt hàng chưa xong. Lọc theo "Nhóm sẵn sàng" để chia việc. Người bị giới hạn quyền chỉ thấy mặt hàng của mình,
nên xem số tổng bằng tài khoản không bị giới hạn.

Mặt hàng chưa kịp đủ điều kiện mà vẫn phải mua bán thì người duyệt dùng cờ tay, có lý do và ngày hết hạn. Nút **Đặt cờ tay** trên form mặt hàng
**chỉ hiện sau khi kiểm soát đã bật**, nên hãy lập sẵn danh sách để đặt ngay trong Ngày chạy.

## 9. Đặt Ngày chạy

Kiểm lại trước khi đặt:

- [ ] Cả 4 đợt đã lên production; bảng nghiệm thu không còn việc "Chưa thử".
- [ ] Đã diễn tập trên bản sao, `bao_cao` trước và sau không có mục mới.
- [ ] Có ít nhất một người duyệt, đang bật, đủ vai trò.
- [ ] Có người nhận mặc định và người phụ trách nhóm hàng.
- [ ] Hai công tắc "Tự động tra VIMDA", "Gửi email thông báo" đang bật.
- [ ] Nhóm (a) và (b) đạt 100%.
- [ ] Bộ phận mua hàng, bán hàng, kho đã được báo ngày bắt đầu.
- [ ] Có bản sao lưu mới.

Cách đặt: mở Cài đặt TBYT, điền **Ngày chạy**, Lưu. Hộp xác nhận nêu số mặt hàng sẽ không mua bán được, số đơn mua, đơn bán đang mở bị ảnh hưởng, và phần
trăm đã xong của nhóm (a), (b). Dưới 100% hệ thống chỉ cảnh báo, **không cấm lưu**. Con số không như dự tính thì bấm Không.

- Đặt **ngày trong tương lai**: tác vụ hằng ngày bật kiểm soát ngay sau nửa đêm của ngày đó. Trước đó vẫn đổi hoặc xóa ngày được.
- Đặt **hôm nay**: kiểm soát bật ngay khi lưu.
- Không đặt được ngày đã qua.
- Báo lỗi bản vá không khớp ERPNext thì dừng lại, báo người phát triển. Không có cách bỏ qua.

## 10. Kiểm ngay sau khi bật

1. Cài đặt TBYT: ô **Đã kích hoạt** được tích. Chưa tích mà đã tới Ngày chạy thì xem Error Log "TBYT: tác vụ đêm kích hoạt, tính cờ mua bán bị lỗi", xử lý
   nguyên nhân rồi bấm **Kích hoạt ngay**.
2. Mở một mặt hàng Đủ điều kiện: "Là mặt hàng mua", "Là mặt hàng bán" vẫn bật như trước. Mở một mặt hàng chờ NCC: hai cờ này tắt.
3. Tạo đơn mua nháp: chọn được mặt hàng Đủ điều kiện, có chấm xanh hoặc vàng. Gõ mã mặt hàng chờ NCC thì có thông báo vì sao không chọn được. Xóa đơn nháp.
4. Người phụ trách đã nhận thư danh sách đơn đang mở. Chưa có thì xem Email Queue và Error Log.
5. Đặt cờ tay cho các mặt hàng trong danh sách đã lập.
6. Mở một phiếu nhập và một hóa đơn của đơn cũ, xem vẫn lưu được như thường.
7. Ngày làm việc kế tiếp: 08:00 có thư tổng hợp; Error Log không có dòng mới bắt đầu bằng "TBYT"; Scheduled Job Log của các tác vụ TBYT không lỗi.

Đơn nháp tạo trước Ngày chạy vẫn duyệt được, trừ mặt hàng có số bị thu hồi. Không thêm được dòng mới có mặt hàng đang bị chặn.

## 11. Cách lùi

| Sự cố | Làm gì |
|---|---|
| Không mua bán được hàng loạt, cần chạy lại ngay | Mở Cài đặt TBYT, **xóa trống Ngày chạy**, Lưu. Cờ mua, bán của mọi mặt hàng về giá trị đã khai. Trạng thái, lịch sử, cờ tay vẫn còn |
| Chỉ vài mặt hàng bị chặn sai | Không tắt cả kiểm soát. Người duyệt đặt cờ tay cho mặt hàng đó. Cờ tay không có tác dụng khi số đã bị thu hồi |
| Cổng VIMDA trả sai, nhiều mặt hàng bị tạm ngưng sau một đêm | Bỏ tích "Tự động tra VIMDA". Kiểm vài số trên cổng, rồi người duyệt dùng "Tra lại số cũ" cho mặt hàng bị tạm ngưng sai |
| Thư gửi quá nhiều hoặc sai người | Bỏ tích "Gửi email thông báo". Thư đã xếp trong Email Queue thì phải xử lý ở đó |

- Khi kiểm soát đang bật, Ngày chạy chỉ xóa trống được, không đổi sang ngày khác. Muốn chạy lại thì xóa, Lưu, rồi đặt ngày mới.
- **Cần quay về code cũ thì xóa trống Ngày chạy trước**, kiểm cờ mua bán đã trở về, rồi mới đổi code. Đổi code trước thì các cờ đang tắt sẽ nằm nguyên như vậy.
- Khôi phục bản sao lưu là cách cuối cùng: mọi chứng từ phát sinh sau lúc sao lưu sẽ mất.
