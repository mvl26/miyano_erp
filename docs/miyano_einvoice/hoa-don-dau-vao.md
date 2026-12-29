# Hóa đơn điện tử đầu vào

Đọc file XML đính kèm thư của hộp hóa đơn (kể cả XML nằm trong file ZIP), kiểm tra mã số thuế, tên, địa chỉ và số tiền, lưu vào **Incoming EInvoice** (Hóa đơn điện tử đầu vào), gửi email khi hóa đơn có lỗi. Chỉ kiểm tra và lưu: không ghi sổ, không tạo hay sửa hóa đơn mua.

Code: `miyano_erp/miyano_einvoice/dau_vao/`.

| File | Việc |
|---|---|
| `doc_xml.py` | Đọc XML (gốc `HDon` hoặc thông điệp `TDiep`). Không phân giải entity, từ chối DOCTYPE |
| `tep_nen.py` | Lấy XML, PDF trong file ZIP. Chỉ đọc vào bộ nhớ, có hạn số file và dung lượng |
| `kiem_tra.py` | Các kiểm tra, trả trạng thái Hợp lệ / Cần xem / Sai |
| `tra_cuu.py` | Lấy XML bằng mã tra cứu MISA trong thư |
| `nhan.py` | Hook `File.after_insert`, việc nền, việc 07:30, đọc thư cũ, cảnh báo |

## Bật chức năng

1. **Email Account** của hộp hóa đơn: Enable Incoming bật, Enable Outgoing tắt, Email Sync Option `ALL`, Create Contacts tắt.
2. **IMAP Folder phải là thư mục "Tất cả thư"**, không phải `INBOX`. Bộ lọc Gmail của hộp này chuyển thư nhà cung cấp vào nhãn và bỏ qua INBOX: ngày 28/12/2026 cả hộp có 574 thư kèm XML, INBOX chỉ có 128. Với tài khoản Gmail tiếng Việt, tên thư mục là `[Gmail]/T&HqU-t c&HqM- th&AbA-`. Đổi ngôn ngữ Gmail thì tên này đổi theo. Không khai nhiều thư mục nhãn trong một Email Account: Frappe dùng chung một mã thư lớn nhất cho mọi thư mục nên sẽ sót thư.
3. Khai mã số thuế ở **Company**.
4. **Fast EInvoice Settings**, mục Hóa đơn đầu vào: chọn hộp thư, điền tên và địa chỉ pháp lý (để trống ô nào thì không kiểm tra ô đó), thêm người vào "Người nhận cảnh báo lỗi", bật "Đọc hóa đơn từ email nhận được". Không cần bật tích hợp Fast.
5. Bấm "Đọc hóa đơn từ thư cũ". Nút này chỉ đọc thư **đã có trên ERP**, và kiểm tra lại mọi hóa đơn chưa xử lý: bấm lại sau khi đổi tên, địa chỉ trong Cài đặt hoặc sau khi cập nhật quy tắc kiểm tra. Frappe lấy 100 thư mỗi lượt, nên đợi hộp thư lấy hết rồi mới bấm.

Khi bật phải có ít nhất một người nhận cảnh báo, nếu không thì hóa đơn sai không ai biết.

## Thư chỉ có mã tra cứu (MISA meInvoice)

Bật "Tải XML bằng mã tra cứu trong email" trong Fast EInvoice Settings. Mỗi 10 phút ERP tìm thư trong 120 ngày gần đây có link `meinvoice.vn/tra-cuu` mà chưa có XML, tra tối đa 5 mã, đính XML vào thư; từ đó đi tiếp như thư có sẵn XML. Thư mới được tra trước.

- Chỉ gửi mã tra cứu tới địa chỉ cố định của MISA, không mở link trong thư, không báo "đã xem" cho người bán.
- MISA chặn khi tra dồn (đo ngày 29/12/2026: 45 lượt trong khoảng hai phút là HTTP 429): ERP nghỉ 1 giờ. MISA đòi captcha sau vài lần sai mã: ERP nghỉ 24 giờ trước khi tới mức đó, không vượt captcha.
- Mã sai thì bỏ. Hóa đơn chưa tra được (ví dụ đang chờ cơ quan thuế cấp mã) được thử lại sau 1, 4, 12, 24, 48 giờ. Vẫn không được thì thư nằm trong email 07:30 để kế toán tải tay.
- Đây là địa chỉ mà trang tra cứu của MISA dùng, không phải API có cam kết. MISA đổi trang thì phần này ngừng chạy, các phần khác không ảnh hưởng.
- Một số người bán vẫn dùng XML dạng cũ (`inv:invoice`), không ghi mã cơ quan thuế: không báo thiếu mã.

## Quy tắc kiểm tra

Cột "Email": có gửi email cho người nhận cảnh báo hay không (`MA_CAN_BAO` trong `kiem_tra.py`). Mức Sai luôn gửi.

| Mã | Mức | Khi nào | Email |
|---|---|---|---|
| `BUYER_TAX_ID` | Sai | Mã số thuế người mua thiếu, hoặc không phải của công ty nào trên ERP. (Cần xem nếu chưa công ty nào khai mã) | Có |
| `SELLER_TAX_ID` | Sai | Mã số thuế người bán thiếu, sai độ dài, sai số kiểm tra | Có |
| `SUPPLIER_TAX_ID` | Sai | Có nhà cung cấp cùng tên nhưng khác mã số thuế | Có |
| `DUPLICATE` | Sai | Trùng mẫu số, ký hiệu, số với bản đã nhận của cùng người bán nhưng khác mã số thuế hoặc tổng tiền | Có |
| `SUPPLIER` | Cần xem | Nhà cung cấp chưa có trên ERP, hoặc chưa có mã số thuế | Không |
| `BUYER_NAME` | Cần xem | Tên người mua khác tên pháp lý trong Cài đặt | Có |
| `BUYER_ADDRESS` | Cần xem | Địa chỉ người mua trống, hoặc khác địa chỉ pháp lý trong Cài đặt | Có |
| `SELLER_NAME`, `SELLER_ADDRESS` | Cần xem | Mã số thuế đã khớp nhà cung cấp nhưng tên, hoặc số nhà, khác hồ sơ trên ERP | Không |
| `TOTAL`, `LINES`, `TAX` | Cần xem | Tính lại tổng tiền, cộng dòng, tiền thuế không khớp | Có |
| `TAX_ROUNDING` | Cần xem | Tiền thuế của từng nhóm thuế suất và của cả hóa đơn đều lệch không quá 1.000 đ | Không |
| `TAX_AUTHORITY_CODE`, `SIGNATURE` | Cần xem | Không có mã cơ quan thuế, chữ ký số người bán | Không |
| `RELATED` | Cần xem | Hóa đơn thay thế hoặc điều chỉnh | Không |
| `REPLACED` | Cần xem | Đã có hóa đơn khác thay thế hóa đơn này | Có |
| `ADJUSTED` | Cần xem | Đã có hóa đơn khác điều chỉnh hóa đơn này | Không |
| `PURCHASE_INVOICE` | Cần xem | Hóa đơn mua cùng số nhưng khác tiền; hoặc cùng nhà cung cấp, cùng tiền mà chưa điền số hóa đơn | Không |

Những chỗ cố ý chọn, vì kế hoạch không nói rõ:

- **Hóa đơn máy tính tiền** (chữ thứ tư của ký hiệu là `M`, như `C26MHD` của hãng taxi) không báo thiếu chữ ký số người bán: loại này không bắt buộc có. Trong 132 hóa đơn thật có 74 hóa đơn như vậy.
- **Ký hiệu bắt đầu bằng `K`** (hóa đơn không có mã) không báo thiếu mã cơ quan thuế.
- **Hai người bán khác nhau trùng ký hiệu và số** là bình thường, không báo trùng.
- **Chi nhánh** (cùng 10 số đầu) được coi là nhà cung cấp mẹ.
- **Mã 12 số** của hộ, cá nhân kinh doanh được chấp nhận.
- **Chưa có hóa đơn mua** thì không báo.
- **Địa chỉ người mua** so sau khi bỏ dấu, dấu câu và các chữ "số", "đường", "phường", "TP", "Việt Nam". 141 hóa đơn thật ngày 29/12/2026 có hơn 10 cách ghi cùng một địa chỉ.
- **Địa chỉ người bán** chỉ so các cụm có chữ số (số nhà, lô, ngõ), vì tên phường, quận đã đổi sau sáp nhập 2025. Tên, địa chỉ người bán khác nhau có thể do hồ sơ trên ERP đã cũ nên không gửi email.
- **Dòng "Thanh toán bằng…", "Giảm giá…"** ghi số dương nhưng là tiền được trừ (hãng taxi) thì được trừ khi cộng dòng.
- **Hóa đơn bị thay thế**: khi hóa đơn thay thế về, bản gốc được kiểm tra lại ngay; nếu đã tick "Đã xử lý" thì được mở lại, vì kế toán có thể đã nhập sổ. Hóa đơn bị *điều chỉnh* cũng được kiểm tra lại nhưng không mở lại.
- Hóa đơn mà người bán là chính công ty (hóa đơn bán gửi vào hộp thư) thì bỏ qua.

## Hằng ngày

- **07:30**: kiểm tra lại hóa đơn chưa tick "Đã xử lý"; gửi email liệt kê thư nhận hôm qua mà không có XML đọc được. Thử ngay cho một ngày:

  ```bash
  bench --site <site> execute miyano_erp.miyano_einvoice.dau_vao.nhan.bao_thu_khong_co_xml --kwargs "{'ngay': '2026-12-28'}"
  ```

- Mỗi hóa đơn có lỗi chỉ báo email một lần, trừ khi lần kiểm tra sau thấy thêm loại lỗi mới. Gửi không được thì lần kiểm tra sau báo lại.
- Kế toán lọc Sai và Cần xem, ghi chú, tick "Đã xử lý".

## Chưa làm

Tra trạng thái trên cổng thuế, xác thực chứng thư số, đọc file RAR, 7z, ZIP có mật khẩu và ZIP nén kiểu lạ (LZMA, BZIP2), đọc hóa đơn chỉ có PDF, tra cứu ngoài MISA (VNPT, Bkav, Viettel, EasyInvoice, Fast…).

## Phân quyền

RBAC tắt: Accounts User, Accounts Manager đọc và ghi. RBAC bật: theo ma trận (`doctypes_erpnext_finance.json`), thêm hai vai trò kế toán HĐĐT.
