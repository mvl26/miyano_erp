### Miyano ERP

Custom app tách riêng các tùy biến ERPNext của Miyano

### Cập nhật máy chủ

```bash
cd ~/frappe-bench && bash apps/miyano_erp/scripts/cap_nhat.sh <site>
```

Lệnh này sao lưu DB, lấy code, cài thư viện Python app cần, migrate, build rồi khởi động lại; bước nào hỏng thì dừng ở bước đó. Riêng `git pull` rồi `bench migrate` **không** cài thư viện mới. Không dùng `bench update`.

### Các module

#### TBYT (hồ sơ pháp lý thiết bị y tế)

Chuyển từ mvl26/erpnext (nhánh `feat/vn-tbyt-ho-so-phap-ly`, đã vào `develop`, lấy tại `95890ea`).
Giữ nguyên tên module "TBYT", nên DocType và dữ liệu trên site không đổi.

| Trước (trong erpnext) | Nay (trong miyano_erp) |
|---|---|
| `erpnext/tbyt/` (5 DocType, báo cáo Tình trạng hồ sơ TBYT, test) | `miyano_erp/tbyt/` |
| 8 trường tab "Hồ sơ TBYT" trong `item.json` | Custom Field `miyano_erp/tbyt/custom/item.json` |
| Trường `la_tbyt` trong `item_group.json` | Custom Field `miyano_erp/tbyt/custom/item_group.json` |
| Khối hồ sơ TBYT trong `item.js` | `doctype_js` → `miyano_erp/public/js/tbyt/item.js` |
| `hooks.py`: Item `validate`, job hằng ngày `expiry.update_document_status` | `miyano_erp/hooks.py` |
| `modules.txt`, patch `add_tbyt_module_def` | `modules.txt`, patch `tach_app.chuyen_module_def_tbyt` |

Tài liệu nghiệp vụ: `docs/tbyt/`.

**Triển khai:** đi cùng nhánh `feat/tach-tbyt-sang-miyano-erp` của mvl26/erpnext. Nhánh đó gỡ TBYT khỏi erpnext và thêm `miyano_erp` vào phạm vi app của RBAC (`erpnext/access`). Cả hai phải lên **trong cùng một lần `bench migrate`**:

- Custom Field cùng tên gắn lại vào đúng cột đang có trên bảng `tabItem` và `tabItem Group`, nên dữ liệu được giữ.
- Nếu chỉ một bên lên, hai app sẽ cùng khai module TBYT hoặc module biến mất.
- App miyano_erp phải đã được cài trên site từ trước, khi app còn rỗng. Lý do: Frappe đánh dấu mọi patch là đã chạy ngay lúc cài app, nên patch chuyển Module Def chỉ chạy nếu app đã có sẵn.

Danh mục 23 loại chứng từ và 92 quy tắc do patch `seed_tbyt_document_types` của erpnext gieo. Site đang chạy đã có sẵn danh mục này nên không gieo lại. Bản erpnext đã sửa trước đây cũng không gieo danh mục này cho site trắng.

#### Warehouse Operations (quản lý kho theo vị trí)

Chuyển từ mvl26/erpnext (`develop`, lấy tại `95890ea`). Phạm vi là nhánh kho: từ commit `48a40e54` (11/09/2026) đến `3dd114a8` (21/10/2026).
Giữ nguyên tên module "Warehouse Operations", nên DocType và dữ liệu trên site không đổi.

| Trước (trong erpnext) | Nay (trong miyano_erp) |
|---|---|
| `erpnext/warehouse_operations/` (14 DocType, 4 trang PDA, 4 báo cáo, workspace "Quản lý kho", `vitri/`, test) | `miyano_erp/warehouse_operations/` |
| `erpnext/public/js/warehouse_operations/` | `miyano_erp/public/js/warehouse_operations/` |
| `hooks.py`: `doctype_js`, `doc_events`, `after_migrate`, `auto_cancel_exempted_doctypes` | `miyano_erp/hooks.py` |
| Nhóm "Vị trí kho" sửa thẳng trong 3 file `*_dashboard.py` (Batch, Purchase Receipt, Delivery Note) | `override_doctype_dashboards` → `warehouse_operations/dashboards.py` |
| Dòng "Batch Entry" chèn vào `PurchaseReceipt.on_cancel` | `doc_events` → `warehouse_operations/overrides/purchase_receipt.py` |
| `modules.txt`, 11 patch `v1_0` của module và 2 patch `v15_0` | `modules.txt`, patch `tach_app.chuyen_module_def_warehouse_operations`, `warehouse_operations/setup.py` (`after_migrate`) |

Tài liệu nghiệp vụ, spec và plan: `docs/warehouse_operations/`.

**Đọc `docs/warehouse_operations/LUU_Y_QUAN_TRONG.md` trước khi triển khai.** Hai điểm chính:

- Bản sửa quyền đọc Address trong `erpnext/accounts/party.py` và `erpnext/controllers/selling_controller.py` vẫn nằm ở bản erpnext đã sửa, chưa có trong miyano_erp. Khi erpnext về core, thủ kho sẽ không lưu được phiếu giao trên trang Lấy hàng PDA.
- Phần phân quyền RBAC thêm vào module ngày 26/10/2026 (commit `1986cf5`) đã được gỡ để module không phụ thuộc `erpnext.access`. Bản lưu nằm ở `docs/warehouse_operations/rbac-patches/`.

**Triển khai:** erpnext trên bench phải là bản **đã gỡ module kho** trước khi cài hoặc migrate miyano_erp. Nếu erpnext còn khai module "Warehouse Operations", miyano_erp sẽ dừng lại và báo lỗi, vì hai app cùng khai thì mọi hook chạy hai lần và sổ vị trí bị ghi đôi.

Thứ tự trên site đang chạy:

```bash
bench --site <site> backup --with-files
# 1. cập nhật apps/erpnext lên bản đã gỡ module kho (git pull, KHÔNG bench update)
# 2a. miyano_erp CHƯA cài trên site:
bench --site <site> install-app miyano_erp
# 2b. miyano_erp ĐÃ cài trên site: cập nhật code app (git pull)
# 3.
bench --site <site> migrate
bench build --app miyano_erp && bench --site <site> clear-cache
```

Cả hai đường đều được: `install-app` tự nhường Module Def cho miyano_erp và dựng custom field (hook `before_install`, `after_install`); `migrate` làm việc đó qua patch `tach_app` và hook `after_migrate`. Không chạy `migrate` khi erpnext đã gỡ module mà miyano_erp chưa có code module: Frappe sẽ xoá bản ghi DocType của 14 DocType kho (bảng dữ liệu vẫn còn).

#### Supply Notification (thông báo chuỗi cung ứng)

Chuyển từ mvl26/erpnext (`develop`, lấy tại `95890eac`). Giữ nguyên tên module "Supply Notification", nên DocType và dữ liệu trên site không đổi.

| Trước (trong erpnext) | Nay (trong miyano_erp) |
|---|---|
| `erpnext/supply_notification/` (12 DocType, 2 trang, 2 báo cáo, workspace "Thông báo", test) | `miyano_erp/supply_notification/` |
| `erpnext/setup/department_catalog.py` | `miyano_erp/supply_notification/department_catalog.py` |
| `erpnext/public/js/utils/supply_notification_{toast,manual}.js` (nhập trong `erpnext.bundle.js`) | `miyano_erp/public/js/supply_notification/` (`app_include_js`) |
| `hooks.py`: `doc_events["*"]`, 2 job định kỳ, `after_migrate`, `extend_bootinfo` | `miyano_erp/hooks.py` |
| Đoạn gieo điểm chèn trong `Company.on_update` | `doc_events["Company"]` → `supply_notification/setup.py` |
| Patch tạo Module Def và gieo điểm | patch `tach_app.chuyen_module_def_supply_notification`, `supply_notification.patches.v1_0.gieo_lan_dau` |

**Đọc `docs/supply_notification/LUU_Y_QUAN_TRONG.md` trước khi triển khai.** erpnext trên bench phải là bản đã gỡ module thông báo; nếu còn khai module thì miyano_erp dừng lại và báo lỗi. Gửi thông báo chạy ở hàng đợi nền, nên bench phải có worker.

#### Contract Management (nghiệp vụ hợp đồng)

Khác các module trên: nghiệp vụ này trên site gốc không nằm trong code của erpnext mà nằm trong database (Server Script, Client Script, Script Report, DocType tạo tay, trường tuỳ biến). Module chuyển nguyên văn về code.

| Trước (trên site gốc) | Nay (trong miyano_erp) |
|---|---|
| 31 Server Script "Hợp đồng - …", "Thỏa thuận khung - …", "Hợp đồng khung - …" | `contract_management/{hop_dong,thoa_thuan_khung,chung_tu,tai_chinh,nhac_viec}.py`, khai trong `hooks.py` |
| 9 Client Script trên Contract và 6 chứng từ mua/bán | `public/js/contract_management/` (`doctype_js`) |
| 2 Script Report, 2 báo cáo Report Builder | `contract_management/report/` |
| DocType tạo tay `Contract Category`, `Contract Reminder Log` | `contract_management/doctype/` |
| Trường thêm vào `Contract` / `Blanket Order` trong bản erpnext đã sửa, trường tuỳ biến, Property Setter | `contract_management/tuy_bien.json`, dựng bởi `setup.py` |
| Hàm `Contract.autoname` bị bỏ trong bản erpnext đã sửa | hook `autoname` → `hop_dong.dat_ten` |
| Workspace "Hợp đồng", 10 Loại hợp đồng, vai trò "Duyệt hợp đồng khung" | `workspace/`, `du_lieu/`, `setup.py` |

Bộ test chạy 155 bước nghiệp vụ và so từng bước với kết quả của chính các script gốc. **Đọc `docs/contract_management/LUU_Y_QUAN_TRONG.md` trước khi triển khai.**

#### Miyano Buying Selling (chỉnh sửa trên chứng từ mua/bán)

Làm tròn thành tiền về đồng nguyên (530 trường), tên hàng 500 ký tự (58 DocType), đơn giá 4 số lẻ, chỉnh form và danh sách, 12 mẫu in, email hóa đơn mua đến hạn, và các script form mua hàng (Kho Himedic, đồ dùng văn phòng). Nguồn là DocType JSON của bản erpnext đã sửa cùng Property Setter, Print Format, Server/Client Script trong database của site gốc. **Đọc `docs/miyano_buying_selling/LUU_Y_QUAN_TRONG.md` trước khi triển khai.**

### Installation

You can install this app using the [bench](https://github.com/frappe/bench) CLI:

```bash
cd $PATH_TO_YOUR_BENCH
bench get-app $URL_OF_THIS_REPO --branch develop
bench install-app miyano_erp
```

### Contributing

This app uses `pre-commit` for code formatting and linting. Please [install pre-commit](https://pre-commit.com/#installation) and enable it for this repository:

```bash
cd apps/miyano_erp
pre-commit install
```

Pre-commit is configured to use the following tools for checking and formatting your code:

- ruff
- eslint
- prettier
- pyupgrade

### CI

This app can use GitHub Actions for CI. The following workflows are configured:

- CI: Installs this app and runs unit tests on every push to `develop` branch.
- Linters: Runs [Frappe Semgrep Rules](https://github.com/frappe/semgrep-rules) and [pip-audit](https://pypi.org/project/pip-audit/) on every pull request.


### License

mit
