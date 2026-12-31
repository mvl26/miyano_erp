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

## Đợt 2 — script mua/bán của site chính (bản xuất 04/12/2026)

| Nội dung | Script trên site chính | Nay ở đâu |
|---|---|---|
| Yêu cầu mua sinh từ đơn bán không mang giá bán sang | Giá mua - MR bỏ giá bán từ đơn bán | `gia_mua.mr_bo_gia_ban_tu_don_ban` |
| Đơn mua từ yêu cầu mua lấy giá theo bảng giá mua; đổi bảng giá thì tra lại mọi dòng | Giá mua - PO tra giá theo bảng giá mua | `gia_mua.po_tra_gia_theo_bang_gia` |
| API tra giá cho form đơn mua | Giá mua - API tra giá theo price list | `gia_mua.get_item_buying_rate` |
| Thuế suất, đơn giá và thành tiền gồm VAT trên dòng đơn mua | PO - Tính giá gồm VAT dòng hàng (3 script, 3 sự kiện) | `don_mua.tinh_gia_gom_vat` |
| Chặn tạo trùng đơn mua từ một dòng yêu cầu vật tư | Mua hàng - PO chặn trùng từ Yêu cầu vật tư | `don_mua.chan_trung_tu_yeu_cau_vat_tu` |
| API trạng thái đơn mua theo NCC của yêu cầu vật tư | Mua hàng - API trạng thái PO theo NCC của MR | `don_mua.miyano_mr_po_status` |
| Tích "NCC đã phản hồi": ghi thời gian, đóng việc nhắc | Mua hàng - Ghi nhận NCC phản hồi PO | `don_mua.ghi_nhan_ncc_phan_hoi` |
| Nhắc khi NCC chưa phản hồi email PO sau 2 giờ làm việc | Mua hàng - Nhắc NCC chưa phản hồi PO sau 2 giờ | `don_mua.nhac_ncc_chua_phan_hoi` — **chưa nối lịch**, xem dưới |
| Chặn duyệt hóa đơn mua thiếu số/ngày hóa đơn NCC, tệp hóa đơn, điều khoản thanh toán | Kế toán - Chặn Submit PI thiếu chứng từ | `chung_tu.chan_duyet_hoa_don_mua_thieu_chung_tu` |
| Hủy đơn bán bằng nút Cancel chuẩn thì workflow cũng về "Đã hủy" | Sales Order - Dong bo workflow khi Huy | `chung_tu.dong_bo_workflow_don_ban_khi_huy` |
| 45 Client Script form và danh sách (tô màu theo trạng thái, hiện đủ tên, rút gọn mã số, tên viết tắt khách hàng, bảng tình trạng nhận hàng, địa chỉ Kho Long Biên…) | Client Script | `public/js/miyano_buying_selling/` — 23 file, tổng 54 script |
| 17 trường tuỳ biến (phản hồi NCC, giá gồm VAT, đơn bán liên quan, tên viết tắt khách hàng, người yêu cầu và hạn thanh toán trên Payment Request) và 43 thuộc tính form/danh sách | Custom Field, Property Setter | `du_lieu/form_dot_2.json` |

Hai API vẫn gọi được bằng tên cũ (`/api/method/get_item_buying_rate`,
`/api/method/miyano_mr_po_status`) nhờ `override_whitelisted_methods` trong `hooks.py`.

### Bốn điều phải biết

1. **Script nhắc NCC trên site chính đang lỗi, chưa từng nhắc được ai.** Nó dựng câu nhắc bằng
   `str.format`, thứ Frappe cấm trong Server Script ("format is an unsafe attribute"): job lỗi
   ngay khi gặp đơn mua đầu tiên quá 2 giờ, các đơn sau đó trong vòng lặp cũng không được xử lý.
   Code đã chuyển và đã đối chứng phần logic, nhưng **lịch chạy chưa được nối** trong
   `hooks.py`. Nối vào là bật một việc mới: lần chạy đầu sẽ tạo thông báo và việc cần làm (ưu
   tiên Cao) cho mọi đơn mua đã gửi email từ 09/11/2026 mà NCC chưa trả lời. Cần quyết định:
   bật (có nên dời mốc `AP_DUNG_TU` về ngày lên bản mới không), hay bỏ.
2. **Chặn duyệt hóa đơn mua thiếu chứng từ tắt trong bộ test** (cờ
   `frappe.flags.chan_hoa_don_mua_thieu_chung_tu`), vì test của các module khác duyệt hóa đơn
   mua không đính kèm tệp. Ngoài bộ test quy định luôn bật, đúng như site chính.
3. **Thứ tự Client Script trong một file** theo ngày tạo script. Bản xuất không có ngày tạo;
   script không có trên site thử thì lấy theo ngày sửa cuối. Các script chỉ nối tiếp
   `onload`/`refresh` của nhau nên thứ tự không đổi kết quả, nhưng lần xuất sau nên kèm
   trường `creation`.
4. **`Customer.custom_ten_viet_tat` đứng sau `custom_ma_ngan`** trên site chính; trường đó là
   của cổng khách hàng. Site không có `miyano_portal` thì "Tên viết tắt" nằm cuối form.

### Chưa chuyển trong đợt này

- "Supplier Auto Ma NCC": trường `ma_ncc` không còn trên form Supplier của site chính; script
  vẫn bật nhưng giá trị nó gán không được lưu. Nên tắt trên site chính.
- "Cảnh báo HSD - Lô hàng sắp hết hạn" (lịch gửi email + API thẻ số): đi cùng báo cáo "Lô
  hàng sắp hết hạn" và trường `custom_hsd_toi_thieu_thang` trên Item / Item Group; sẽ chuyển
  cùng nhóm báo cáo kho.
- "Creating barcode (Batch)": gán hai trường `item_bar_code`, `batch_bar_code` không có trên
  form Batch của site chính nên không còn tác dụng. Không chuyển; nên tắt trên site chính.
- Trường của cổng khách hàng, đào tạo, `workflow_state`, `permlevel`, giá trị mặc định
  `tax_category` trên Customer/Supplier: thuộc app hoặc module khác.
- 61 báo cáo, 37 mẫu in, 20 Notification của site chính chưa đối chiếu.

### Kiểm chứng đợt 2

`tests/kich_ban_dot_2.py` thêm 18 bước (GM, PO, NH, PI) vào kịch bản đối chứng: site đối
chứng chạy nguyên văn Server Script của site chính, site cài app chạy code, kết quả phải
giống hệt (giá từng dòng, thông báo lỗi, việc nhắc, kết quả API). Riêng script nhắc NCC, để
chạy được trên site đối chứng phải đổi đúng câu `str.format` sang toán tử `%`.
"Dong bo workflow khi Huy" kiểm bằng test đơn vị vì ERPNext gốc không có `workflow_state` trên
đơn bán. Hai nhánh miễn trừ của "Chặn Submit PI" (phiếu trả hàng, hóa đơn đầu kỳ) cũng kiểm
bằng test đơn vị.

## Đợt 3 — đồ dùng văn phòng trên kho và mã hàng

Ba Client Script còn lại của chế độ đồ dùng văn phòng (bốn script trên yêu cầu mua, đơn mua,
phiếu nhập, hóa đơn mua đã chuyển ở đợt 1):

| Script trên site chính | Nay ở đâu |
|---|---|
| Stock Entry - Che do do dung van phong | `public/js/miyano_buying_selling/stock_entry.js` |
| Stock Reconciliation - Che do do dung van phong | `public/js/miyano_buying_selling/stock_reconciliation.js` |
| Item - Mac dinh do dung van phong | `public/js/miyano_buying_selling/item.js` |

Cả ba chỉ chạy trên trình duyệt và **dựa vào dữ liệu có sẵn của site chính, module không gieo**:
kho "Kho văn phòng - M", bốn nhóm hàng KVP-01..04, NCC `SUP-2026-00001`, thương hiệu "Văn
phòng phẩm (chung)", hai tài khoản 6423 và 6427. Riêng form Item lấy công ty mặc định của site và
viết tắt của nó cho tên kho, tài khoản (`frappe.boot.miyano_cong_ty`); các form khác vẫn dùng "- M". Site thiếu các bản ghi này
thì script không có tác dụng (kho, nhóm hàng) hoặc báo lỗi liên kết khi lưu mã hàng (NCC,
thương hiệu, tài khoản).

Kiểm chứng: cú pháp khi ghép với JS của ERPNext và của các module khác trên cùng form, dây nối
hook, patch tắt script cũ. Chưa bấm thử trên trình duyệt.

## Đợt 4 — báo cáo "Bảng theo dõi chứng từ Mua hàng - Bán hàng"

Script Report cùng tên của site chính (350 dòng script lưu trong database, 22 cột, 6 chế độ xem,
song ngữ Việt/Anh, biểu đồ doanh thu theo khách hàng) nay là báo cáo chuẩn của module:
`report/bảng_theo_dõi_chứng_từ_mua_hàng___bán_hàng/` (`.py` chuyển cơ học từ script gốc, `.js`
là đoạn JS gốc). Patch `chuyen_bao_cao` chuyển bản ghi trên site chính thành báo cáo chuẩn.

- Báo cáo dùng `Purchase Order.custom_so_theo_doi` và `custom_khong_can_so` (đã có trong
  `form_dot_2.json`) và bảng Fast EInvoice Document của module HĐĐT.
- Khác script gốc đúng một chỗ: cột "Nguồn đơn" đọc `Sales Order.custom_nguon_don` (trường của
  cổng khách hàng) khi site có trường đó; site không có thì coi như trống ("Nội bộ").
- Kiểm chứng (`tests/test_bao_cao_theo_doi_chung_tu.py`): cùng dữ liệu, 11 bộ lọc tiếng Việt, 5
  chế độ xem tiếng Anh và chế độ xuất file được chạy qua script gốc trong sandbox của Frappe và
  qua `execute` của module, so cột, dòng, bảng doanh thu, biểu đồ, thẻ tổng. Site thử không có
  trường `custom_nguon_don` nên giá trị "Nguồn đơn" của cổng khách hàng chưa được kiểm.

## Đợt 5 — mẫu in còn thiếu (bản xuất 04/12/2026)

Thêm bốn mẫu in tạo tay của site chính vào `du_lieu/print_format.json` (tổng 17 mẫu, tính cả bản BBBG thứ hai bên dưới):

| Mẫu in | Chứng từ | Ghi chú |
|---|---|---|
| Phiếu mua hàng Miyano | Purchase Order | Mẫu in mặc định của đơn mua trên site chính |
| PHIẾU NHẬP KHO | Stock Entry | Dựng bằng Print Format Builder |
| Biên bản kiểm kê MVL | Stock Reconciliation | Mẫu in mặc định của kiểm kê kho |
| Print barcode | Warehouse | Đọc trường `barcode` của kho; kho không có trường đó thì chỉ in tên |

- "Phiếu mua hàng MVL" nay gieo ở trạng thái **tắt** như site chính (đợt đầu lấy từ site thử nên còn bật).
- Site cài mới: `gieo_du_lieu` tạo cả 17 mẫu và hai mẫu in mặc định mới.
- Site đã cài module từ trước: patch `gieo_mau_in_dot_2` tạo cái còn thiếu, không ghi đè mẫu đã có.
  Nếu chính patch vừa tạo "Phiếu mua hàng Miyano" thì tắt luôn "Phiếu mua hàng MVL".
- Site chính: cả bốn mẫu và mẫu in mặc định đã có sẵn, patch không đổi gì.

**Hai bản phiếu xuất kho kiêm BBBG** (quyết định 08/12/2026: giữ cả hai):

| Tên mẫu in | Nội dung | Nguồn |
|---|---|---|
| Miyano - Phiếu xuất kho kiêm BBBG (V4) | Tiêu đề "PHIẾU GIAO HÀNG" | Site chính 04/12; vẫn là mẫu in mặc định của Delivery Note |
| Miyano - Phiếu xuất kho kiêm BBBG (02-VT) | Tiêu đề "PHIẾU XUẤT KHO KIÊM BIÊN BẢN BÀN GIAO", có dòng mẫu số 02-VT | Site thử (bản app gieo dưới tên V4 ở đợt đầu) |

- Site chính: bản V4 đã có nên giữ nguyên; patch tạo thêm bản 02-VT (một mẫu in mới xuất hiện trong danh sách chọn).
- Site đã được module gieo từ đợt đầu: bản V4 trên site đó đang mang nội dung 02-VT và KHÔNG bị ghi đè.
  Muốn đúng như site chính thì xoá mẫu V4 trên site đó rồi chạy lại `setup.gieo_mau_in()`.

Không chuyển: hai mẫu "BCTC TT99 - …" gắn với hai báo cáo TT99 cũ không có trong app (module Kế
toán VN có báo cáo B01/B02 riêng); tám mẫu của cổng khách hàng (thuộc miyano_portal); "IRS 1099 Form".
