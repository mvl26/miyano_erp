### Miyano ERP

Custom app tách riêng các tùy biến ERPNext của Miyano

### Các module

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
