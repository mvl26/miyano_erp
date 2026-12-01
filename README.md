### Miyano ERP

Custom app tách riêng các tùy biến ERPNext của Miyano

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
