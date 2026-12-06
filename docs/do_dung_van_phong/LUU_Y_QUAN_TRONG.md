# Đồ dùng văn phòng — lưu ý khi triển khai

## Module này gồm gì

Trên site gốc, "đồ dùng văn phòng" không phải DocType riêng: nó là một **chế độ** của các chứng từ
kho / mua sẵn có, bật khi chứng từ dính tới "Kho văn phòng - M" hoặc mặt hàng nhóm KVP-01..04. Chế độ
đó nằm trong 7 Client Script, một workspace và một khối HTML, dựng tay ngày 25/10/2026, chỉ sống
trong database (không có trong bản erpnext đã sửa, nên không có nhánh tương ứng bên erpnext).

| Trên site gốc | Đi đâu |
|---|---|
| Client Script "Item - Mac dinh do dung van phong" | `do_dung_van_phong/js/item.js` |
| Client Script "Stock Entry - Che do do dung van phong" | `do_dung_van_phong/js/stock_entry.js` |
| Client Script "Stock Reconciliation - Che do do dung van phong" | `do_dung_van_phong/js/stock_reconciliation.js` |
| Workspace "Đồ dùng văn phòng" (module Stock) | `do_dung_van_phong/workspace/` (module Do Dung Van Phong) |
| Custom HTML Block "Đồ dùng văn phòng - Bảng điều khiển" | `do_dung_van_phong/du_lieu/custom_html_block.json`, gieo nếu thiếu |
| 4 Client Script Material Request / Purchase Order / Purchase Receipt / Purchase Invoice | **đã** nằm trong module Miyano Buying Selling (`public/js/miyano_buying_selling/`), module đó tự tắt script cũ |

Định nghĩa lấy bằng KIT_04 V1.1 (`KIT_04_XuatModule_BepAn_DoDungVanPhong_20261205_V1.1.py`, chạy
chỉ-đọc trên site gốc 05/12/2026).

## File JS: nguyên bản, chỉ định dạng lại

Thân mỗi file là Client Script gốc, định dạng lại bằng prettier 2.7.1 (bắt buộc: CI chạy
pre-commit trên mọi file). Đã kiểm cây cú pháp (acorn, bỏ vị trí và dạng dấu nháy) của từng file
**giống hệt** script gốc bọc cùng lớp hàm; đổi một tên nhóm hàng là phép so báo khác.
`tests/test_do_dung_van_phong.py` giữ một phép so nhẹ hơn chạy được trong bench: chuỗi tên, từ
khoá, số và giá trị chuỗi theo đúng thứ tự.

Mỗi file được bọc trong `(function () { ... })();`. Frappe nối mọi file JS của cùng một DocType
(của ERPNext và mọi app) vào **một** hàm; hai file khai cùng một hằng ở cấp cao nhất thì cả form
hỏng. Item đã có bốn file như thế (ERPNext, TBYT, Warehouse Operations, Sinh mã vật tư). Client
Script gốc thì chạy riêng, nên lớp bọc không đổi hành vi.

## Triển khai trên site gốc

Site gốc (05/12/2026) **chưa cài** miyano_erp: `bench --site <site> install-app miyano_erp`.
Nếu miyano_erp đã được cài từ trước: `bench --site <site> migrate`, ba patch
`do_dung_van_phong.patches.v1_0.*` làm đúng việc của `setup.before_install` / `after_install`.

Cả hai đường đều:

1. đổi module của workspace "Đồ dùng văn phòng" (Stock -> Do Dung Van Phong), không đổi `modified`;
   nội dung workspace trong database được giữ (Frappe chỉ ghi file đè khi file mới hơn);
2. **tắt** (không xoá) 3 Client Script cũ. Để cả hai chạy thì mỗi sự kiện chạy hai lần (thêm hai
   dòng nhà cung cấp trên mặt hàng mới...);
3. tạo khối HTML nếu site chưa có; có rồi thì giữ nguyên.

Không cần `bench build`: file JS khai trong `doctype_js` được máy chủ đọc và gửi kèm metadata của
form, không qua bước build. install-app / migrate đã xoá cache; người dùng chỉ cần tải lại trang.

### Stock Settings có 11 dòng DocField trùng (không thuộc module này)

`field_order` của Stock Settings trong ERPNext 15.83 (và bản erpnext đã sửa) khai hai lần 11 trường
(khối Stock Reservation và khối Quality Inspection). Mỗi lần đồng bộ DocType từ JSON,
`DocType.prepare_for_import` của Frappe tạo dòng DocField cho cả hai lần. Site gốc có đúng 11 dòng
trùng đó (kiểm ngày 06/12/2026). Hệ quả: thêm Custom Field vào Stock Settings đều bị chặn với
`UniqueFieldnameError: ... appears multiple times`.

Trong miyano_erp, chỉ phần sinh mã vật tư (`miyano_material_code.setup.after_migrate`) thêm Custom
Field vào Stock Settings, và chỉ khi erpnext **không còn** `erpnext/stock/item_code_rule.py`:

- erpnext đã sửa, nhánh develop hiện nay, và erpnext trên site gốc (còn tệp đó, kiểm ngày
  06/12/2026): phần này bỏ qua, install-app / migrate không gặp lỗi. Không cần sửa database site gốc;
- ERPNext gốc (site thử): install-app dừng ở lỗi trên. Trên site thử, các dòng trùng đã được xoá
  (giữ dòng `idx` nhỏ nhất) trước khi cài — bước chuẩn bị site thử, không phải bước của module.

Kiểm (chỉ đọc, trong thư mục bench):

```bash
ls apps/erpnext/erpnext/stock/item_code_rule.py
bench --site <site> mariadb -e "select fieldname, count(*) from tabDocField where parent='Stock Settings' group by fieldname having count(*) > 1"
```

Ngày bỏ quy tắc sinh mã vật tư khỏi erpnext đã sửa: xoá dòng trùng bằng tay trước khi migrate
**không đủ**, vì JSON của Stock Settings đổi nên migrate đồng bộ lại DocType và tạo lại dòng trùng
ngay trước `after_migrate`. Phải bỏ 11 tên trùng khỏi `field_order` trong `stock_settings.json` cùng
lần đó, giữ lần xuất hiện thứ hai (tab Stock Reservation sau tab Serial & Batch, mục Quality
Inspection trong tab Quality): đó là thứ tự ERPNext version-15 mới hơn đã sửa.

## Dữ liệu danh mục mà file JS nhắc tên (module KHÔNG gieo)

| Giá trị | Dùng ở |
|---|---|
| Kho "Kho văn phòng - M" | cả ba file |
| Nhóm hàng KVP-01 Văn phòng phẩm, KVP-02 Mực in & vật tư máy in, KVP-03 Đồ dùng nhà bếp & vệ sinh, KVP-04 Đồ dùng văn phòng lâu bền | cả ba file |
| Mã hàng bắt đầu VPP- / MIN- / BEP- / LBN- | stock_entry.js, stock_reconciliation.js |
| Nhà cung cấp SUP-2026-00001, thương hiệu "Văn phòng phẩm (chung)", công ty "Miyano" | item.js |
| Tài khoản "6423 - Chi phí đồ dùng văn phòng - M", "6427 - Chi phí dịch vụ mua ngoài - M" | item.js |

Đây là dữ liệu có sẵn của site gốc, viết cứng y như script gốc. Đổi tên một trong số đó trên giao
diện là chế độ đồ dùng văn phòng ngừng nhận ra chứng từ. Site không có chúng thì các file JS không
làm gì (điều kiện bật chế độ không bao giờ đúng).

## Kiểm chứng

`do_dung_van_phong/tests/`:

- `goc/`: nguyên bản của site gốc (3 Client Script, workspace, khối HTML).
- `test_do_dung_van_phong.py`: mỗi Client Script gốc có file JS thay thế đúng DocType, file JS là
  script gốc, workspace và khối HTML (file của module và bản trên site) như site gốc, gieo khối
  HTML không ghi đè, patch tắt script, patch chuyển chạy lại không đổi gì, patch / hook cài đặt.

Đã chạy trên site thử (06/12/2026, frappe 15.120.1 + ERPNext 15.83 gốc, nạp nguyên bản của site gốc
vào): cả hai đường, install-app và cài develop rồi migrate sang nhánh này, đều cho workspace đổi
module mà `modified` và nội dung giữ nguyên, khối HTML không đổi, 3 Client Script tắt, 10/10 test.

Giao diện thử bằng Chromium headless trên cùng site: mở form mới Item / Stock Entry / Stock
Reconciliation, chọn nhóm KVP và Kho văn phòng, gọi validate với một dòng hàng ngoài nhóm. Ghi lại
giá trị trên form (NCC, kho, tài khoản, thương hiệu, bộ lọc mã hàng, cột hiện, nhãn cột, ô quét mã,
thông báo chặn). Kết quả khi chạy bằng Client Script gốc và khi chạy bằng module (cả hai đường)
giống hệt nhau.
