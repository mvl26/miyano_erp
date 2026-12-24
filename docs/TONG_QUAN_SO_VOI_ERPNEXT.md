# Tổng quan: Miyano ERP so với ERPNext gốc. Đã tách gì, còn thiếu gì

> Đo ngày **03/12/2026**. Tài liệu chỉ ghi hiện trạng, không đổi code.
>
> - **ERPNext gốc:** tag upstream `v15.83.0` (fork dựa trên bản này).
> - **ERPNext hiện tại của Miyano:** `mvl26/erpnext`, nhánh `origin/develop` tại `95890ea` (30/11/2026). Đây cũng là mốc mà các nhánh tách app đang lấy code.
> - **miyano_erp:** `origin/develop` tại `79df1b2` và các nhánh đang làm `feat/supply-notification`, `feat/vn-accounting-tt99-miyano`.
> - Đã loại nhiễu: commit `2825f23` chỉ gỡ header bản quyền ở 1.591 file, và file `.claude/`, `docs/`, test bị dời chỗ.
>
> Tài liệu liên quan: `mvl26/erpnext` → `docs/ke-hoach-nang-cap-v16-tach-app-miyano.md` (kế hoạch tách app và nâng v16, ngày 30/11/2026, **chưa commit**). Tài liệu đó có kiểm kê đầy đủ. Tài liệu này chỉ đối chiếu **đã chuyển gì vào `miyano_erp`** và **còn gì chưa chuyển**.

---

## 1. Tóm tắt

Fork `erpnext` là bản v15.83.0 cộng **462 commit** của Miyano. So với bản gốc, fork có thêm **43 DocType**, **28 report**, 7 page, 6 mẫu in và **265 file bị sửa thật** (không tính file chỉ bị gỡ header bản quyền).

| Tình trạng trong `miyano_erp` | Phần |
|---|---|
| ✅ **Đã merge vào `develop`** (4) | Hóa đơn điện tử Fast (PR #3), Warehouse Operations (PR #4), TBYT (PR #5), Đối chiếu công nợ (PR #6) |
| 🟡 **Đang ở nhánh** (2) | Thông báo chuỗi cung ứng (PR #7, đang mở). Kế toán VN TT99 (nhánh `feat/vn-accounting-tt99-miyano`, **chưa có PR**, xung đột 3 file với `develop`) |
| ❌ **Chưa có ai làm**: module, tính năng mới trong code fork | **(1)** Phân quyền RBAC `erpnext/access`, **(2)** Tích hợp Jira, **(3)** Đối chiếu mua vào – bán ra, **(4)** Sinh mã vật tư và NCC mặc định, **(5)** Chặn email (email guard), **(6)** Thương hiệu Miyano và Raven, **(7)** 4 DocType thuyết minh BCTC `FS *`, report Today Task, workspace "Bán hàng" |
| ❌ **Chưa có ai làm**: sửa thẳng vào core | Làm tròn VND (`precision = 0` trên khoảng 521 trường tiền), `item_name` dài 500 ký tự, Contract dạng cây cộng 23 trường, trường mới trên Employee, Task, Warehouse…, nhãn tiếng Việt cộng `vi.csv`, 13 workspace chuẩn, sửa lỗi địa chỉ trong `party.py` |
| ⏳ **Fork đang phát triển, chưa vào `develop` của erpnext** | Bộ "Kiểm giá và mua hàng 4 đợt" (4 nhánh chồng nhau, khoảng 21 nghìn dòng), nhánh `feat/rbac-permissions` (2 commit) |
| ⚠️ **Không nằm trong code** (chỉ có trong DB production) | 34 DocType tạo trên giao diện (bếp ăn, truyền thông nội bộ, bot Telegram…), 72 Server Script đang bật, 83 Client Script, 61 report, 37 mẫu in… (kiểm kê cloud ngày 30/11) |

**Kết luận ngắn:** `miyano_erp` đã có 4 trên 6 module nghiệp vụ lớn, 2 module còn lại đang ở nhánh. Phần còn thiếu nhiều nhất và rủi ro nhất là **RBAC** (khoảng 4.200 dòng code, móc vào mọi DocType). Kế đến là **làm tròn VND**: thiếu phần này thì hóa đơn lệch 1 đồng so với HĐĐT khi trả erpnext về bản gốc. Sau đó là **sinh mã vật tư và NCC mặc định**, vì phần này sửa vào giữa các controller mua hàng của core.

---

## 2. Bảng tổng: mọi phần Miyano phát triển thêm trên ERPNext gốc

| # | Phần | Vị trí trong fork `erpnext` | Quy mô | Trong `miyano_erp` |
|---|---|---|---|---|
| 1 | Hóa đơn điện tử Fast | `erpnext/einvoice/`, `public/js/einvoice/` | 5 DocType, 1 report, 3 job theo lịch | ✅ PR #3, module **"Miyano Einvoice"** (xem lưu ý 4.1) |
| 2 | Kho theo vị trí, PDA, tem lô | `erpnext/warehouse_operations/` | 12 DocType, 4 page, 4 report, workspace "Quản lý kho" | ✅ PR #4. Còn thiếu sửa lỗi địa chỉ và phần RBAC (lưu ý 4.3) |
| 3 | Hồ sơ pháp lý TBYT | `erpnext/tbyt/` | 5 DocType, 1 report, 8 trường trên Item | ✅ PR #5. Phần kiểm soát số lưu hành (12/2026) là tính năng mới của `miyano_erp`, không có trong fork: `docs/tbyt/LUU_Y_QUAN_TRONG.md` |
| 4 | Đối chiếu công nợ (BB 131/331) | `erpnext/debt_reconciliation/` | 2 DocType, 2 report, 2 mẫu in, workspace | ✅ PR #6, module **"Miyano Debt Reconciliation"** (lưu ý 4.1) |
| 5 | Thông báo chuỗi cung ứng | `erpnext/supply_notification/`, `setup/department_catalog.py` | 12 DocType, 2 page, 2 report, workspace "Thông báo" | 🟡 PR #7 đang mở |
| 6 | Kế toán VN TT99 | `regional/vietnam/`, `regional/report/` (15), `regional/print_format/` (4), `vn_chart_of_accounts.json`, `country_wise_tax.json`, `company.py` | 15 report, 4 phiếu, hệ thống tài khoản, mẫu thuế | 🟡 Nhánh `feat/vn-accounting-tt99-miyano`. Thiếu `FS *` và làm tròn VND (lưu ý 4.2) |
| 7 | **Phân quyền RBAC** | `erpnext/access/`, `setup/doctype/mvl_approval_limits/` | Khoảng 4.200 dòng code, 31 file test, ma trận 11 file JSON, 1 DocType | ❌ |
| 8 | **Tích hợp Jira** | `erpnext_integrations/jira_*.py`, DocType `Jira Issue`, `Jira Settings`, workspace Jira | 684 dòng, 2 DocType, trường trên Task và HD Ticket | ❌ |
| 9 | **Đối chiếu mua vào – bán ra** | `accounts/page/doi_chieu_mua_ban/`, `accounts/report/doi_chieu_mua_vao_ban_ra/` | Khoảng 2.500 dòng, 1 page, 1 report | ❌ |
| 10 | **Sinh mã vật tư và NCC mặc định** | `stock/item_code_rule.py`, `item.js`, `item_supplier.py`, Brand, Item Group, `buying_controller`… | 907 dòng quy tắc cộng khoảng 600 dòng sửa core, 1 report | ❌ |
| 11 | **Chặn email ngưng nhận và bounce** | `utilities/email_guard.py` | 175 dòng | ❌ |
| 12 | **Thương hiệu Miyano và Raven** | `hooks.py`, `utilities/branding.py`, `utilities/raven.py`, `public/js/raven_*.js`, `help_links.js`, ảnh logo | Khoảng 1.000 dòng, phần lớn là `help_links.js` | ❌ |
| 13 | **Thuyết minh BCTC (B09)** | `accounts/doctype/fs_*` | 4 DocType (1 chính, 3 bảng con) | ❌ (nhánh TT99 không lấy) |
| 14 | **Lẻ** | `projects/report/today_task/`, `selling/workspace/bán_hàng/` | 1 report, 1 workspace | ❌ |
| 15 | **Sửa core dạng JSON và nhãn** | khoảng 172 JSON DocType, 13 workspace, `vi.csv` | Xem mục 3.2 | ❌ |

---

## 3. Chi tiết phần còn thiếu

### 3.1 Module và tính năng mới trong code fork (tách được theo thư mục)

#### (1) Phân quyền RBAC: `erpnext/access/`. Lớn nhất, đụng nhiều chỗ nhất

- **Cấu trúc:** `permissions/` (ma trận, đồng bộ Custom DocPerm, workflow, hồ sơ vai trò, cutover), các chốt chặn `workflow_guard`, `pricing_guard`, `bank_account_guard`, `scope` (phạm vi hồ sơ nhân sự), `contract_scope`, `assign_share`, `audit_mail`, `temp_profiles`. Kèm DocType `MVL Approval Limits` (module Setup).
- **Móc vào core:**
  - `doc_events["*"]` gồm `before_validate`, `validate`, `before_submit`, `before_cancel`, `on_change`.
  - `permission_query_conditions` và `has_permission` cho 35 DocType HR cộng Contract.
  - Chốt giá H2 trên Quotation, SO, PO, SI, PI, và gọi thẳng trong `accounts_controller.update_child_qty_rate`.
  - `ignore_permissions` khi hệ thống tự tạo Journal Entry (`accounts_controller`, `deferred_revenue`, `payment_reconciliation`, `accounts/utils`).
  - Móc trên ToDo, User, Has Role, Custom DocPerm…
  - Job hằng giờ `temp_profiles.expire`.
  - `after_migrate` đồng bộ RBAC (phải đứng cuối danh sách).
- **Sinh ra trong DB:** khoảng 1.365 Custom DocPerm trên local, 21 workflow `WF-*` cộng "Cong Tac Approval" (đang tắt trên production). Trường `mvl_dung_gia_hd` trên Sales Order.
- **Phụ thuộc chéo:**
  - Ma trận khai quyền cho DocType của mọi module khác: Warehouse Operations, TBYT, Đối chiếu mua bán, Jira…
  - Warehouse Operations đã gỡ phần RBAC khi tách. Bản lưu nằm ở `docs/warehouse_operations/rbac-patches/`.
  - Kế toán VN (nhánh TT99) bỏ qua bước kiểm nhóm quyền khi không có `erpnext.access`.
- **Nhánh fork chưa merge:** `feat/rbac-permissions`, 2 commit: công tắc `workflows_enabled`, dọn workflow "MVL Duyet thanh toan" của `mvl_accounting`.
- **Gợi ý:** tách **sau cùng** trong nhóm code, khi các module khác đã ổn định đường dẫn `miyano_erp.*`.

#### (2) Tích hợp Jira: mới nhất (30/11/2026), có thể chưa lên production

- DocType `Jira Issue`, `Jira Settings`, workspace "Jira".
- File `jira_issue.py`, `jira_sync.py`, `jira_setup.py`, `jira_helpdesk.py`, cùng test và `scripts/deploy_jira.sh`.
- Hooks:
  - `before_migrate` và `after_migrate` tạo vai trò Jira Manager, Jira User.
  - Trường và nút Jira trên HD Ticket qua HD Form Script, chỉ khi đã cài `helpdesk`.
  - Hai job đồng bộ trạng thái và issue.
- Sửa core: 7 trường Jira trên **Task** (`sb_jira`, `jira_project_key`, `jira_issue_key`…), `task.js`.
- Phụ thuộc `helpdesk`. Nếu chuyển vào `miyano_erp` thì phải xử lý `required_apps`, hoặc giữ cách kiểm "đã cài helpdesk chưa" như hiện nay.

#### (3) Đối chiếu mua vào – bán ra

- Page `doi_chieu_mua_ban` và report `Doi Chieu Mua Vao Ban Ra`, khoảng 2.500 dòng. Ghép 3 tầng: SO–PO–PI, cặp SO–PO, theo mã hàng.
- Có test `accounts/test/test_doi_chieu_phan_bo.py`. Ma trận RBAC đã mở report này cho AU, AM, VW.
- **Không** nằm trong module Đối chiếu công nợ (PR #6). Hai phần là hai tính năng khác nhau.
- Tự chứa, ít móc vào core. **Dễ tách nhất** trong nhóm còn thiếu.

#### (4) Sinh mã vật tư và NCC mặc định ở Item Supplier (fork PR #29, #30)

- Quy tắc mã: nhóm, thương hiệu, mã hàng NCC (`stock/item_code_rule.py`, 907 dòng).
- Sửa core:
  - `item.js` (khoảng 489 dòng), `item.py`.
  - Brand và Item Group (`.py`, `.js`, `_tree.js`, trường mã), `item_manufacturer.py`, Stock Settings.
- NCC mặc định chuyển từ `Item Default.default_supplier` sang dòng tích mặc định ở **Item Supplier**. Sửa `item_supplier.py` (131 dòng), `buying_controller.py`, `material_request.py`, `production_plan.py`, `supplier_quotation_comparison.py`.
- Report `Vat Tu Chua Co NCC Mac Dinh`. Patch `mark_default_item_supplier`, `move_default_supplier_to_item_supplier`. Test: `stock/tests/test_item_code_rule.py`, `test_default_supplier.py`.
- **Khó nhất khi đưa về core sạch:** logic mua hàng của core đọc `default_supplier` ở nhiều chỗ. Hướng đề xuất trong kế hoạch v16 (mục 5.5): đồng bộ ngược sang `Item Default` bằng `doc_events`, để khỏi phải vá hàm core.

#### (5) Email guard

`utilities/email_guard.py` thay cho Server Script cũ. Móc vào `Email Queue.before_insert` để chặn người đã ngưng nhận, và `Communication.before_insert` để xử lý thư bounce. Có patch `disable_email_guard_server_scripts` và test `tests/test_email_guard.py`. Nhỏ, tự chứa.

#### (6) Thương hiệu Miyano và Raven

- **`hooks.py`:** `app_title`, `app_publisher`, `app_logo_url`, `add_to_apps_screen`, favicon, splash, `email_brand_image`, footer email. Bỏ `get_site_info`.
- **File mới:** `utilities/branding.py` (logo navbar, logo trang đăng nhập), `utilities/raven.py` (`after_request` chèn nút "Về ERP" vào trang Raven).
- **JS và ảnh:** `public/js/raven_widget.js`, `public/js/raven_back_to_erp.js`, 3 ảnh logo.
- **Sửa core:** `help_links.js` (khoảng 800 dòng), `setup/install.py`, `startup/__init__.py` (`product_name`), `utilities/__init__.py`, `setup/demo.py` và các chuỗi "ERPNext" khác. Patch `rebrand_app_name_to_miyano`.
- **Lưu ý:** khi `erpnext` về bản gốc, phải chuyển `add_to_apps_screen` và logo sang `miyano_erp` **cùng lúc**, để màn hình chọn app không có hai ô.

#### (7) Phần lẻ

- **DocType `FS Note Qualitative Info`** và 3 bảng con (`FS Accounting Policy Item`, `FS Related Party Txn Item`, `FS Subsidiary Entity Item`), module Accounts. Dùng cho thuyết minh B09.
  - Không code nào trong fork đọc 4 DocType này. Có thể report B09 viết bằng SQL trên production đang dùng chúng (kế hoạch v16, Q12).
  - Nhánh TT99 **chưa lấy**.
- **Report `Today Task`** (Query Report trên Task). Có từ commit gốc ngày 19/05/2026.
- **Workspace `Bán hàng`** thay cho workspace `Selling` gốc.

### 3.2 Sửa thẳng vào core: phải đổi thành Custom Field, Property Setter hoặc hook

| Nội dung | Phạm vi | Ghi chú |
|---|---|---|
| **Làm tròn VND về đồng nguyên** (commit `4a31050`) | `precision = 0` cho khoảng 521 trường tiền trên khoảng 145 DocType JSON (SI, PI, SO, PO, DN, PR, GL Entry, SLE…). Patch `set_vnd_rounding_settings` (Commercial Rounding, `round_row_wise_tax`) | **Chưa có trong `miyano_erp`.** Chỉ `testing.py` bắt chước phần thiết lập cho test. Trả core về gốc mà thiếu phần này thì tiền từng dòng lại có số lẻ, **lệch 1 đồng với HĐĐT**. Cần đi cùng Kế toán VN hoặc HĐĐT. Kế hoạch v16 (Q7) đề xuất thử một thiết lập precision chung trước khi dùng Property Setter |
| **`item_name` dài 500 ký tự** (hotfix `vn-item-name-500`) | Khoảng 59 lần đổi `length` trên Item và các bảng con của chứng từ | Property Setter `length` |
| **Contract** | Chuyển thành DocType cây (`is_tree`). Thêm 23 trường: `contract_manager`, `contract_number`, `contract_value`, `vat_included`, `blanket_order`, `depend_on_contract`, `reminder_10d_sent_on`… | Không code nào trong fork đọc `reminder_10d_sent_on` hay `contract_manager`. Logic nhắc hợp đồng có lẽ nằm trong Server Script trên production. Kế hoạch v16, mục 5.5, cần chốt hướng làm |
| **Employee** | `autoname` theo `employee_number`. Thêm số người phụ thuộc, lương đóng BHXH, mã chính sách BHXH, `tax_id`. Bớt lựa chọn tình trạng hôn nhân | Thuộc nghiệp vụ HR. Nên gom về `miyano_hrm` |
| **Trường mới lẻ** | Warehouse (`barcode_nxld`), Quality Feedback Template Parameter (`mô_tả`), Blanket Order, Item Group, Item Supplier, Stock Settings | Custom Field |
| **Nhãn tiếng Việt viết thẳng vào JSON** cộng `translations/vi.csv` | Project, Task, Timesheet… `vi.csv` thêm khoảng 1.100 dòng so với gốc | Chuyển sang `vi.po` của app (`bench migrate-csv-to-po`) |
| **13 workspace chuẩn bị sửa** | accounting, stock, projects, crm, quality, buying, home, assets, manufacturing, support, payables, receivables, financial_reports. Bỏ workspace `ERPNext Settings` | Làm workspace riêng của Miyano. v16 sẽ ghi đè workspace chuẩn |
| **Sửa lỗi core** | `accounts/party.py` và `controllers/selling_controller.py`: quyền đọc Address, chuỗi địa chỉ bị dựng lại. `accounting_period.py` | Lỗi `accounting_period` **đã có** trong `core_patches` của nhánh TT99. Lỗi địa chỉ **chưa có**. README Warehouse Operations đã cảnh báo: thiếu bản sửa này thì thủ kho không lưu được phiếu giao trên trang Lấy hàng PDA |
| **Connections của Sales Invoice** | Nhóm "Hóa đơn điện tử" trong `sales_invoice_dashboard.py` | `miyano_erp` chưa khai `override_doctype_dashboards` cho Sales Invoice. Hiện chỉ có nút mở chứng từ HĐĐT trên form |
| **Mẫu thuế GTGT VN** trong `country_wise_tax.json` | 258 dòng | **Đã có** trong nhánh TT99 (`data/country_wise_tax_vietnam.json`) |

### 3.3 Nhánh fork chưa vào `develop` của erpnext (đang phát triển)

Các nhánh này viết thẳng vào `erpnext`. Nếu merge vào fork thì sau này lại phải tách thêm một lần.

| Nhánh | Hơn `develop` | Nội dung |
|---|---:|---|
| `feat/auto-check-selling-price` | 51 commit, 125 file, +20.914 dòng | Nhánh tổng của bộ **"Kiểm giá và mua hàng 4 đợt"**, gồm 3 nhánh dưới cộng Đợt 1 |
| ├ `feat/auto-check-selling-price-poc` | 9 commit | **Đợt 1:** kiểm giá bán theo % lãi trên Quotation và SO, cấu hình % lãi theo khách và mặt hàng, chặn Submit SO lệch giá, ghi giá mua từ báo giá NCC, report `Doi Chieu Gia Ban Gia Mua` |
| ├ `feat/bao-truoc-doi-gia-himedic` | 19 commit | **Đợt 2 (BA12):** hệ số giá theo khách và theo mặt hàng (`Customer Price Coefficient`, `Customer Item Price Coefficient`), report `Thong Bao Doi Gia Bao Gap`, `Doi Soat Gia Mua Gia Ban`, JS `kiem_gia` |
| ├ `feat/doi-soat-pr-pi` | 25 commit | **Đợt 3 (YC5):** đối soát Phiếu nhập với Hóa đơn mua, ĐNTT nháp (`Purchase Invoice PR Difference`, `Purchase Invoice PR Reconciliation Log`) |
| └ `feat/tiep-nhan-chung-tu-ncc` | 38 commit | **Đợt 4:** tiếp nhận chứng từ NCC (`Supplier Invoice Intake`, `… Settings`, `Supplier Item Alias`), đơn khung có mẫu điều khoản. Ghi chú trong spec: Đợt 3 và Đợt 4 phải lên production cùng nhau |
| `feat/rbac-permissions` | 2 commit | Xem (1) ở mục 3.1 |
| `feat/gamelane` | 6 commit | Chỉ có tài liệu và script cài Gameplan (`mvl26/gameplan`, repo riêng). Không phải module |
| `feat/chat-noi-bo` | 0 commit riêng | Chỉ có commit merge, không có nội dung |

Cả 4 nhánh kiểm giá đang **chậm 51 commit** so với `develop`. Có một commit sửa `supply_notification/tests` (`7dc74dd`), nên sẽ đụng module Thông báo vừa tách.

**Đề xuất:** chốt viết bộ này thẳng vào `miyano_erp`, thành module mới, ví dụ "Pricing Control", thay vì merge vào fork rồi tách lại.

### 3.4 Không nằm trong code: chỉ có trong DB production

Số liệu lấy từ kiểm kê cloud ngày 30/11/2026, mục 2.6 của kế hoạch v16. Đây cũng là phần "phát triển thêm ngoài ERPNext gốc", nhưng không có trong repo nào nên `miyano_erp` chưa thể có:

- **34 DocType tạo trên giao diện**, 24 cái có dữ liệu, khoảng 1.260 bản ghi:
  - truyền thông nội bộ (9), bếp ăn – suất ăn (7), bot Telegram (8);
  - HR: Employment Contract, Daily Uniform 5S Check…;
  - CRM: Contract Category, Contract Reminder Log, Partner;
  - đào tạo; Helpdesk (Phan He ERP).
- **Script:** 72 Server Script đang bật (khoảng 3.900 dòng), 83 Client Script đang bật.
- **Tùy biến trường:** 161 Custom Field và 269 Property Setter tạo tay.
- **Report và mẫu in:** 61 report không chuẩn, có **báo cáo TT99 viết bằng SQL trùng với report trong code**. 37 mẫu in.
- **Giao diện:** 28 workspace chỉ có trong DB, 50 Dashboard Chart, 63 Number Card.
- **Khác:** 20 Notification, 3 Module Def tạo tay.

Cách xử lý từng loại có ở mục 6.5 của kế hoạch v16: bỏ, giữ dạng fixture, chuyển thành code, hoặc quyết định riêng khi xung đột với code.

### 3.5 Ngoài `erpnext` (để tham khảo, không thuộc phạm vi so sánh)

- **`hrms`** cũng là fork `mvl26/hrms`, bị sửa nhiều: khoảng 394 commit, 818 file. Đích tách là app `miyano_hrm`, hiện mới có khung, chưa có DocType nào.
- Trên cloud còn các app nội bộ `miyano_portal`, `miyano_pda`, `miyano_kho_tep`. Chúng không có trên bench local.

---

## 4. Lưu ý cho các phần đã hoặc đang tách

### 4.1 HĐĐT và Đối chiếu công nợ đã **đổi tên module** khi tách

- TBYT và Warehouse Operations **giữ nguyên tên module**. Hai module này có patch `tach_app.chuyen_module_def_*` để chuyển `Module Def` sang `miyano_erp`, và README có mục triển khai.
- HĐĐT và Đối chiếu công nợ thì khác:
  - Đổi tên thành **"Miyano Einvoice"** và **"Miyano Debt Reconciliation"**. Fork đang dùng "Einvoice" và "Debt Reconciliation".
  - **Không có** patch chuyển `Module Def`. README cũng chưa có mục triển khai cho hai module này.
- **Cần kiểm tra trên bản sao DB production trước khi deploy.** Trên site đang chạy, các DocType này (`Fast EInvoice *`, `Debt Reconciliation *`) đã thuộc module cũ của app `erpnext`. Cần xem:
  - DocType có đổi module sạch sẽ không;
  - `Module Def` cũ có bị bỏ lại không;
  - workspace "Đối chiếu công nợ" có bị trùng không;
  - Scheduled Job Type mang đường dẫn `erpnext.einvoice.*` và `erpnext.debt_reconciliation.*` có được dọn không.

### 4.2 Nhánh Kế toán VN (`feat/vn-accounting-tt99-miyano`)

- Rẽ nhánh trước PR #4, #5, #6, nên **xung đột** ở `hooks.py`, `modules.txt`, `patches.txt` khi merge vào `develop`. Xung đột đơn giản, chỉ do cùng thêm dòng.
- **Chưa lấy:**
  - 4 DocType `FS *`;
  - làm tròn VND (mục 3.2);
  - bản dịch `vi.csv`;
  - report Đối chiếu mua vào – bán ra.
- Nhánh có `override_doctype_class["Company"]`. PR #7 lại thêm `doc_events["Company"].on_update`. Hai cách móc không đè nhau, nhưng nên chạy test cả hai module sau khi gộp.

### 4.3 Warehouse Operations

Theo `docs/warehouse_operations/LUU_Y_QUAN_TRONG.md`: còn thiếu bản sửa quyền đọc Address (`party.py`, `selling_controller.py`). Phần RBAC đã gỡ, đang chờ module RBAC có trong `miyano_erp` để gắn lại.

### 4.4 Thứ tự deploy

Mỗi module tách ra phải lên **cùng một lần `bench migrate`** với nhánh gỡ module đó khỏi `mvl26/erpnext`. Hiện chỉ thấy ghi chú cho TBYT (`feat/tach-tbyt-sang-miyano-erp`) và TT99 (`feat/tach-accounting-tt99-sang-miyano-erp`). Hai nhánh này **chưa có trên remote** `mvl26/erpnext`.

---

## 5. Đề xuất thứ tự tách tiếp

1. **Đóng 2 nhánh đang dở:**
   - Merge PR #7 (Thông báo).
   - Rebase nhánh TT99 lên `develop`, bổ sung 4 DocType `FS *` và **làm tròn VND**, rồi mở PR.
2. **Phần nhỏ, tự chứa**, có thể gom vào module "Miyano Core": email guard, thương hiệu và Raven, report Today Task, workspace "Bán hàng", Connections HĐĐT trên Sales Invoice.
3. **Đối chiếu mua vào – bán ra**: page cộng report, đặt vào module Kế toán VN hoặc module riêng.
4. **Sinh mã vật tư và NCC mặc định**: chốt cách thay sửa core theo mục 5.5 của kế hoạch v16 trước khi làm.
5. **Jira**: chốt `required_apps` hay giữ kiểm `helpdesk` lúc chạy.
6. **RBAC**: tách sau cùng trong nhóm code, sau khi đường dẫn `miyano_erp.*` của các module khác đã ổn định. Gắn lại `rbac-patches` của Warehouse Operations.
7. **Sửa core dạng JSON:** `item_name` 500, Contract dạng cây, nhãn và `vi.po`, workspace. Làm theo Phase 3 của kế hoạch v16.
8. **Bộ kiểm giá 4 đợt**: quyết định viết thẳng vào `miyano_erp`.
9. **Tùy biến chỉ có trong DB production**: theo mục 6.5 của kế hoạch v16, sau khi có bản sao DB cloud làm staging.

---

## Phụ lục: cách đo lại

```bash
# 1. Bản gốc
git clone --depth 1 --branch v15.83.0 https://github.com/frappe/erpnext.git upstream
# 2. Ảnh chụp fork
(cd apps/erpnext && git archive origin/develop) | tar -x -C fork_dev
# 3. Khác biệt, bỏ header bản quyền
diff -rq -B -I '[Cc]opyright' -I '[Ll]icen[sc]e' -I '^# *MIT' -I '^# *GPL' \
     -x .git -x __pycache__ -x '*.csv' upstream fork_dev
# 4. Nhánh fork chưa merge
git rev-list --count origin/develop..origin/<nhánh>
# 5. Nội dung miyano_erp theo nhánh
git ls-tree -r --name-only origin/<nhánh> | grep -E '(doctype|report|page)/[^/]+/[^/]+\.json$'
```
