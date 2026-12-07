# Miyano Buying Selling (chỉnh sửa trên chứng từ mua/bán) — lưu ý khi triển khai

## Module gồm những gì

Phần chỉnh sửa của Miyano trên Quotation, Sales Order, Delivery Note, Sales Invoice, Material
Request, Request for Quotation, Supplier Quotation, Purchase Order, Purchase Receipt, Purchase
Invoice mà **chưa module nào khác nhận**:

| Nội dung | Nguồn trên site gốc | Nay ở đâu |
|---|---|---|
| Thành tiền về đồng nguyên: `precision = 0` trên 530 trường tiền của 136 DocType | sửa thẳng DocType JSON trong bản erpnext đã sửa | `du_lieu/lam_tron.json` → Property Setter |
| Tên hàng dài 500 ký tự trên 58 DocType | sửa thẳng DocType JSON | `du_lieu/lam_tron.json` → Property Setter + nới cột |
| Đơn giá 4 số lẻ, tiền chiết khấu dòng về đồng nguyên (86 trường) | Property Setter trong database | `du_lieu/form.json` |
| Cột trên lưới, thứ tự sắp xếp danh sách theo ngày chứng từ, mẫu in mặc định | Property Setter trong database | `du_lieu/form.json` |
| 4 trường tuỳ biến: Loại phiếu (PR), Actual Delivery Date (DN), 2 ô phụ lục (Quotation) | Custom Field trong database | `du_lieu/form.json` |
| 12 mẫu in | Print Format trong database | `du_lieu/print_format.json` (gieo một lần) |
| Email "hóa đơn mua đến hạn" (gửi ngay khi duyệt, báo cáo 7:00 thứ Hai–thứ Bảy) | 2 Server Script | `hoa_don_mua_den_han.py` |
| Địa chỉ giao Kho Himedic, chế độ đồ dùng văn phòng, dải tổng giá trị và bố cục danh sách | 9 Client Script | `public/js/miyano_buying_selling/` |
| Làm tròn nửa lên, thuế làm tròn theo dòng | patch `set_vnd_rounding_settings` của bản erpnext đã sửa | `setup.gieo_cau_hinh_lam_tron` (một lần) |

Làm tròn và độ dài tên hàng áp cho cả bộ DocType (kế toán, kho, sản xuất…), không riêng
chứng từ mua/bán: tiền và tên hàng chảy từ đơn sang phiếu, hóa đơn, sổ cái.

## KHÔNG nằm trong module này

- Trường `custom_*` của cổng khách hàng, `workflow_state`, hai mẫu in "Miyano - Xác nhận đơn
  hàng" và "Miyano - Yêu cầu báo giá" (gọi hàm Jinja `la_dong_giu_cho`): của `miyano_portal`.
  Vì thế trên site không có `miyano_portal`, đơn bán chưa có mẫu in mặc định.
- `mvl_*`, `permlevel` trên Customer/Supplier, kiểm giá: nhánh RBAC.
- NCC mặc định, quy tắc mã vật tư: nhánh `feat/material-code`.
- Trường `contract` và mọi kiểm tra hợp đồng: module Contract Management.
- Chế độ đồ dùng văn phòng trên Stock Entry, Stock Reconciliation, Item và dải tổng trên
  danh sách Payment Entry: thuộc kho / kế toán, chưa tách.
- Server Script "Supplier Auto Ma NCC": đọc trường `ma_ncc` không còn trên form Supplier của
  site gốc (chỉ còn cột mồ côi trong bảng). Chưa chuyển; cần xác nhận còn dùng hay không.

## Điều cần biết trước khi lên site gốc

- **Cấu hình làm tròn trên `erptest.local` đang là "Banker's Rounding"**, trong khi patch của
  bản erpnext đã sửa đặt "Commercial Rounding". Module chỉ đặt cấu hình này trên site CHƯA có
  các tuỳ biến mua/bán; site gốc được giữ nguyên. Cần quyết định giá trị đúng cho production.
- **Người nhận email đến hạn viết cứng** trong script gốc (hai địa chỉ kế toán) và được giữ
  nguyên trong `hoa_don_mua_den_han.NGUOI_NHAN`.
- Mẫu in chỉ được gieo khi chưa có; mẫu trên site (kể cả đã sửa) không bị ghi đè.
- Migrate trên site gốc tắt (không xoá) 2 Server Script và 9 Client Script đã chuyển.

## Kiểm chứng

- `tests/test_doi_chieu_site_goc.py`: email đến hạn so từng ký tự với email của hai Server
  Script gốc chạy trên site đối chứng (`tests/site_doi_chung.py`, `tests/goc/`).
- `tests/test_cau_truc.py`: thuộc tính mọi trường chung của 28 DocType mua/bán so với
  metadata chụp từ site gốc; đủ 530 trường tiền và 58 cột tên hàng đã nới.
- `tests/test_mau_in_va_noi_day.py`: nội dung 12 mẫu in như site gốc và in được trên ERPNext
  gốc; hook; patch tắt script cũ.

Chưa kiểm: JS trên form mới ở mức được nạp, chưa bấm thử trên trình duyệt; mẫu in mới kiểm
"in ra được và có tên hàng", chưa so hình ảnh với bản in của site gốc.

## Đối chiếu với site chính (cấu hình xuất ngày 04/12/2026)

- Script "Hóa đơn mua đến hạn - gửi ngay khi Submit" đang **tắt** trên site chính (từ
  03/12/2026): `hoa_don_mua_den_han.gui_ngay_khi_duyet` còn trong code nhưng không được nối
  hook. Báo cáo đầu ngày 7:00 vẫn chạy.
- Client Script "PO List - Can phai ten NCC" lấy theo bản của site chính.
- Site chính có thêm nhiều Client Script danh sách và Server Script mua hàng chưa được chuyển
  (tô màu theo trạng thái, hiển thị đủ tên, giá gồm VAT trên PO, chặn trùng PO từ yêu cầu vật
  tư, nhắc NCC phản hồi PO…). Form, mẫu in và Property Setter cũng chưa đối chiếu với site chính.
