# Warehouse Operations — LƯU Ý QUAN TRỌNG (đọc trước khi đưa erpnext về core)

Module `miyano_erp/warehouse_operations` chỉ chứa **phần kho của nhánh kho** trong `mvl26/erpnext` (commit `48a40e54` ngày 11/09/2026 đến `3dd114a8` ngày 21/10/2026). Có 2 việc cần biết:

| # | Việc | Ảnh hưởng | Trạng thái |
|---|---|---|---|
| A | Bản sửa quyền đọc Address nằm trong `erpnext/accounts/party.py` và `erpnext/controllers/selling_controller.py` của fork, không nằm trong miyano_erp | Khi erpnext về core, thủ kho không lưu được phiếu giao trên trang Lấy hàng PDA (`PermissionError`) | **Chưa xử lý**, phải chọn cách ở mục A |
| B | Phần hivx thêm vào module kho ngày 26/10/2026 (phân quyền theo ma trận RBAC) | Đã gỡ khỏi module lúc tách kho. Áp lại khi RBAC chuyển sang miyano_erp (module Access): `vai_tro.py` gọi `miyano_erp.access` | Đã áp lại trên nhánh `feat/rbac-phan-quyen-miyano`, xem mục B |

Sau khi gỡ mục B, theo đối chiếu code với ERPNext v15.83.0 gốc, module không còn dùng module, field, doctype hay hàm JS nào riêng của fork. Chỗ duy nhất còn dựa vào fork là mục A.

Các nhận định dưới đây rút ra từ việc đọc code và thử áp patch. Chưa chạy trên bench hay site nào.

---

## A. Bản sửa quyền đọc Address khi lưu phiếu giao

### Chuyện gì xảy ra

Mọi hàm ghi của trang Lấy hàng PDA (`ghi_da_lay`, `doi_lo`, `tach_dong_theo_lo`, `hoan_tat`… trong `vitri/lay_hang.py`) đều gọi `doc.save()` trên Delivery Note. Mỗi lần lưu, core nạp lại thông tin khách và dựng lại chuỗi địa chỉ:

```
vitri/lay_hang.py  doc.save()
→ SellingController.set_missing_lead_customer_details
→ erpnext/accounts/party.py  _get_party_details → set_address_details → render_address
→ Address.check_permission()  → PermissionError
```

`Address` chỉ cho đọc khi là người tạo (`if_owner = 1`). Địa chỉ khách do nhân viên bán hàng tạo, nên thủ kho (`Stock User` / `Stock Manager`) không đọc được. Lỗi thật đã gặp ngày 24/09/2026.

### Bản sửa đang nằm trong fork (KHÔNG nằm trong miyano_erp)

- `party.py`: thêm hàm `_chuoi_dia_chi`, thêm tham số `chuoi_dia_chi_co_san` cho `_get_party_details` và `set_address_details`. Nếu chứng từ đã có sẵn chuỗi địa chỉ thì dùng lại, không gọi `render_address`.
- `selling_controller.py`: gom `address_display` và `shipping_address` chứng từ đang giữ rồi truyền xuống.

Bản sửa đầy đủ nằm ở `docs/warehouse_operations/core-patches/dia-chi-phieu-giao-pda.patch`.

| Áp vào | Kết quả `git apply --check` |
|---|---|
| ERPNext v15.83.0 (bản gốc của fork) | Áp sạch |
| ERPNext `version-16` (16.61.0, commit `d770a3a`, 25/11/2026) | **Không áp sạch** |

Ở v16, đường gọi trên vẫn còn nguyên: `set_address_details` vẫn gọi `render_address(..., check_permissions=not ignore_permissions)`. Nghĩa là lỗi vẫn tồn tại ở v16, chỉ là patch lệch dòng.

### Test canh gác

`warehouse_operations/tests/test_quyen_thu_kho.py` (8 bài) chạy các hàm ghi dưới quyền thủ kho thật. Trên core chưa có bản sửa, các bài ghi sẽ đỏ. Dùng file này để xác nhận sau khi xử lý.

### Cách xử lý khi lên v16 (chọn một)

1. **Xử lý trong app, không sửa core.** Trong các hàm ghi của `vitri/lay_hang.py`, sau bước kiểm vai trò và trước `doc.save()`, đặt `doc.flags.ignore_permissions = True`. Core truyền cờ này xuống `render_address(check_permissions=False)` (đúng ở cả v15 và v16). Đổi lại: lần lưu đó bỏ qua mọi kiểm quyền của Frappe, chỉ còn kiểm vai trò của app. Chưa thử.
2. **Cấp quyền đọc Address cho vai trò kho** (Role Permission Manager hoặc ma trận RBAC). Không cần code, nhưng thủ kho sẽ đọc được địa chỉ khách. Bài `test_khong_doc_duoc_dia_chi_khach` sẽ đỏ theo đúng thiết kế, cần viết lại bộ test.
3. **Áp lại bản sửa lên core v16 bằng tay** (4 chỗ, theo file patch). Vẫn là sửa core, trái mục tiêu nâng cấp.

---

## B. Phần hivx thêm vào module kho (gỡ lúc tách kho, áp lại cùng RBAC)

Nhánh `feat/rbac-phan-quyen-miyano` chuyển RBAC sang `miyano_erp/access` và áp lại bản patch dưới đây, chỉ đổi dòng import trong `vai_tro.py` thành `from miyano_erp.access.permissions.sync import is_enabled`. Hành vi của module kho trở lại giống bản erpnext công ty tại `95890ea`. Các đoạn "Vì sao gỡ" và "Hành vi sau khi gỡ" bên dưới mô tả giai đoạn trước nhánh đó.

Sau commit cuối của nhánh mình, hivx có 3 commit sửa thẳng vào `warehouse_operations`, cùng ngày 26/10/2026:

| Commit | Nội dung | Trong miyano_erp |
|---|---|---|
| `4846849` | Định dạng lại code theo ruff (`vitri/`) | Giữ. Chỉ đổi định dạng |
| `1986cf5` | Đưa quyền nghiệp vụ kho về ma trận RBAC (mục C1 của commit) | **Đã gỡ** |
| `3bf8039` | Ghi chú H6 về kiểm quyền ở API (8 dòng chú thích, 5 file) | Giữ. Chỉ là chú thích |

### Commit `1986cf5` làm gì trong module kho (14 file)

- Tạo `vitri/vai_tro.py`. File này import `erpnext.access.permissions.sync.is_enabled` (đọc cờ `mvl_rbac_enabled` trong site config).
- Ở 8 file `vitri/` (`bat_kho`, `gan`, `lay_hang`, `nhap_lo`, `o_tem`, `quet`, `tem`, `xep`): bỏ `System Manager` khỏi các hằng `VAI_TRO_*`, đổi cách kiểm quyền sang `vai_tro.co_quyen(...)`.
- Thêm vai trò `MVL Kho PDA` cho quét, xếp, lấy hàng, đặt ô. Vai trò này do ma trận RBAC tạo (`erpnext/access/permissions/matrix/roles.json`).
- Cấp `MVL Kho PDA` cho 3 trang PDA (`lay_hang_pda`, `xep_hang_pda`, `quet_ma_tra_cuu`).
- Thêm `tests/test_vai_tro_pda.py`, sửa 3 dòng trong `tests/test_giao_dien.py`.

### Vì sao gỡ

`erpnext.access` là module riêng của Miyano trong fork, core không có. Nếu giữ commit này thì khi erpnext về core, module không nạp được (`ModuleNotFoundError`) và mọi chứng từ kho không duyệt được, vì hook `Stock Ledger Entry.on_submit` đi qua `vai_tro.py`.

### Hành vi sau khi gỡ (đúng như tại `3dd114a8`)

- Kiểm quyền kho quay về kiểm thẳng `frappe.get_roles()` với `Stock User` / `Stock Manager`.
- `System Manager` lại vận hành được kho (quét, xếp, lấy hàng, in tem, đặt ô).
- **Tài khoản chỉ có vai trò `MVL Kho PDA` không dùng được PDA nữa.** Nếu site đang có tài khoản như vậy thì phải cấp thêm `Stock User`.

### Muốn đưa phần của hivx trở lại

Bản lưu đã đổi sang đường dẫn của miyano_erp: `docs/warehouse_operations/rbac-patches/rbac-vai-tro-kho-1986cf5.patch`. Đã thử `git apply --check` trên nhánh này, áp sạch. Áp từ thư mục gốc của repo:

```bash
git apply docs/warehouse_operations/rbac-patches/rbac-vai-tro-kho-1986cf5.patch
```

Chỉ áp khi `erpnext.access` còn tồn tại (erpnext vẫn là fork), hoặc sau khi RBAC đã chuyển sang app riêng và dòng import trong `vai_tro.py` đã đổi theo.

### Phần RBAC ở erpnext vẫn gọi tới module (thuộc phần của hivx, không nằm trong miyano_erp)

Các file dưới đây nằm trong `erpnext/access/` của fork và gọi doctype, report, workspace, module kho theo tên. Khi erpnext về core, toàn bộ `erpnext/access/` phải được chuyển đi nơi khác, và các mục này đi theo.

| File trong `erpnext/access/` | Gọi tới |
|---|---|
| `permissions/matrix/doctypes_erpnext_scm.json` | Storage Location, Warehouse Location Setup, Location Generator, Item Location Preference, Batch Entry, Location Transfer, Location Balance, Location Ledger Entry |
| `permissions/matrix/config.json` | Batch Entry, Location Transfer, Location Balance, Location Ledger Entry; module "Warehouse Operations" |
| `permissions/matrix/reports_ui.json` | 4 report vị trí; workspace "Quản lý kho" |
| `permissions/matrix/roles.json` | vai trò `MVL Kho PDA` |
| `tests/test_kich_ban_he_thong.py` | import `GUARDS` từ `tests/test_vai_tro_pda.py` của module kho |
| `tests/test_ui_roles.py`, `tests/test_settings.py` | trang `lay-hang-pda`, module "Warehouse Operations" |

Lưu ý: `test_vai_tro_pda.py` thuộc commit đã gỡ, nên `erpnext/access/tests/test_kich_ban_he_thong.py` sẽ lỗi ở dòng import cho tới khi áp lại patch của hivx vào miyano_erp. Nhánh `feat/rbac-phan-quyen-miyano` đã chuyển toàn bộ `erpnext/access/` sang `miyano_erp/access/` và áp lại patch, nên `miyano_erp/access/tests/test_kich_ban_he_thong.py` lấy `GUARDS` từ `miyano_erp.warehouse_operations.tests.test_vai_tro_pda`.

---

## C. Phần gọi vào core chuẩn (không cần xử lý, chỉ cần kiểm lại ở v16)

Module gọi 4 hàm của core. Cả 4 vẫn có ở `version-16`, nhưng chưa đối chiếu tham số:

- `erpnext.stock.utils.scan_barcode`
- `erpnext.selling.doctype.sales_order.sales_order.make_delivery_note`
- `erpnext.stock.doctype.purchase_receipt.purchase_receipt.make_purchase_return`
- `erpnext.stock.doctype.inventory_dimension.inventory_dimension.get_inventory_dimensions`

Module không dùng field nào mà fork thêm thẳng vào JSON core (`barcode_nxld`, `batch_bar_code`, `item_bar_code`…). Các custom field module cần đều do `warehouse_operations/setup.py` tạo.

---

## D. Khi gộp nhánh này với nhánh module khác của miyano_erp

`miyano_erp/hooks.py` là file chung. Trong một dict của Python, khoá khai sau **nuốt khoá khai trước mà không báo lỗi**. Khi gộp với các nhánh khác, phải gộp giá trị vào cùng một khoá (dùng list), không để hai khoá trùng tên:

| Hook | Khoá module kho dùng | Nhánh khác đang dùng cùng khoá |
|---|---|---|
| `doctype_js` | `Item`, `Delivery Note`, `Warehouse`, `Batch`, `Purchase Receipt` | `Item` (TBYT), `Delivery Note` (e-invoice) |
| `doc_events` | `Item`, `Stock Ledger Entry`, `Batch`, `Purchase Receipt`, `Delivery Note` | `Item` (TBYT), `Delivery Note` (e-invoice) |
| `after_migrate` | 2 hàm của module kho | e-invoice |

Bài test `tests/test_app_khoi_dong.py` và `tests/test_giao_dien.py` bắt được trường hợp hook của module kho bị nuốt.

## E. Patch cũ của module

13 patch trong `warehouse_operations/patches/v1_0/` **không khai trong `patches.txt`**. Site đang chạy đã chạy chúng dưới tên cũ (`erpnext.warehouse_operations...`); khai lại dưới tên mới là chạy lại cả các patch chuyển dữ liệu. Phần cấu trúc (custom field, unique index) do `warehouse_operations/setup.py` giữ qua `after_migrate`, chỉ tạo cái còn thiếu. Các file patch được giữ lại vì `setup.py` và bộ test gọi tới chúng.

## F. Cài đặt và điều kiện phía erpnext

- **erpnext trên bench phải đã gỡ module kho.** `before_install`, patch `tach_app` và `after_migrate` đều kiểm `erpnext/modules.txt`; nếu còn dòng "Warehouse Operations" thì dừng và báo lỗi. Lý do: hai app cùng khai module thì hook `Stock Ledger Entry.on_submit` chạy hai lần, sổ vị trí bị ghi đôi.
- **`bench install-app miyano_erp` chạy được trên cả site mới và site đã có module.** Site đã có module: `before_install` xoá đúng dòng Module Def cũ (thuộc erpnext) để Frappe tạo lại cho miyano_erp; DocType và dữ liệu giữ nguyên. Site mới: `after_install` dựng custom field và unique index ngay.
- **Site đã cài miyano_erp từ trước** thì chỉ cần cập nhật code rồi `bench migrate`.
- Bản gỡ module kho khỏi erpnext hiện mới có ở dạng file patch (`erpnext-go-module-kho.patch`, áp vào `mvl26/erpnext` develop tại `95890ea`), chưa có nhánh trên `mvl26/erpnext`.
