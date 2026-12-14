# Kế hoạch: Tách phần Miyano khỏi core ERPNext và nâng cấp lên v16

> Trạng thái: **đề xuất, chưa duyệt** (30/11/2026). Chưa có thay đổi code nào theo kế hoạch này.
> Phạm vi: app `erpnext` (fork `mvl26/erpnext`), app `hrms` (fork `mvl26/hrms`), tuỳ biến lưu trong DB của site `miyano` **trên cloud (production)**; nâng cả bench lên Frappe / ERPNext / HRMS v16.
> **Q1 đã trả lời (30/11/2026):** production chạy trên cloud, có dữ liệu thật từ 12/2025. Code trên cloud trùng với repo, nhưng **DB cloud có nhiều cấu hình tạo thẳng trên DB, không có trong code**. Vì vậy đi theo **cách B** (mục 4). DB cloud đã được kiểm kê ngày 30/11/2026 (mục 2.6).
> Số liệu code ở mục 2.1 đo ngày 30/11/2026 trên nhánh `fix/raven-widget-ui` (HEAD `28f1883`, cùng nội dung với `1d9160f` đang chạy trên cloud), so với tag upstream `v15.83.0` và `v16.61.0`. **Mục 2.2 là DB local (site dev), chỉ để tham khảo; số liệu production ở mục 2.6.** Cách đo lại ở Phụ lục C.

---

## 1. Mục tiêu

1. Chạy Miyano ERP trên **Frappe / ERPNext / HRMS v16**.
2. `erpnext` và `hrms` trở về **đúng bản gốc upstream**. Mọi thứ riêng của Miyano nằm trong **một app riêng** (`miyano_erp`, tên hiển thị "Miyano ERP"; chốt ở Q2).
3. **Mọi tuỳ biến trong DB đều có bản gốc trong git**: cài một site trắng chỉ từ code phải ra đúng cấu trúc của site đang chạy.
4. Lần nâng cấp sau (v16.x, v17) chỉ còn là: đổi phiên bản upstream, sửa app `miyano_erp` theo thay đổi của upstream.

### 1.1 Không làm

- Không làm lại hay thêm tính năng trong lúc chuyển. Hành vi người dùng thấy phải giữ nguyên, trừ thay đổi do v16 mang tới và đã báo trước.
- Không đổi tên DocType, không biến đổi dữ liệu nghiệp vụ.
- Không đụng `mvl_accounting` (đang PARKED, xem `CLAUDE.md`).

### 1.2 Coi là thất bại nếu

- Mất dữ liệu hoặc lệch số liệu kế toán, kho sau khi chuyển.
- Một tính năng Miyano lặng lẽ biến mất vì phần sửa core bị trả về bản gốc mà chưa có thay thế.
- Sau khi xong vẫn còn sửa core nằm ngoài danh sách ngoại lệ (mục 5.4).

### 1.3 Đảo ngược nguyên tắc hiện hành

`CLAUDE.md` hiện ghi: *"core code is edited directly… Shaping core to fit Miyano's business is the goal, not staying upgrade-clean"*, và xếp kế toán VN vào core `erpnext`. Kế hoạch này làm ngược lại. Khi được duyệt phải sửa `CLAUDE.md`, path map trong `scripts/file_structure/gate.py` và các ghi chú liên quan (mục 10).

---

## 2. Hiện trạng

### 2.1 Code `erpnext`

`erpnext` là bản **v15.83.0** (tag ngày 14/10/2025) cộng **458 commit** của Miyano. Commit gốc `ec5e362d` đã chứa sẵn sửa đổi cục bộ.

| Loại khác biệt so với v15.83.0 | Số file | Ghi chú |
|---|---:|---|
| File mới | 838 | Trong đó 197 file test, 139 file ngoài package (`docs/`, `scripts/`…) |
| File bị xoá | 139 | Hầu hết là `.github/`, metadata repo; không ảnh hưởng chạy |
| File sửa, **chỉ xoá header bản quyền hoặc comment thương hiệu** | 1.560 | Trả về bản gốc, không mất gì |
| File sửa **thật** | **264** | 209 JSON, 41 `.py`, 7 `.js`, `vi.csv`, `ja.csv`, `modules.txt`, `pyproject.toml`… |

**Phần mới (dễ tách):**

- 5 module mới trong `modules.txt`: Einvoice, TBYT, Supply Notification, Warehouse Operations, Debt Reconciliation.
- Package `erpnext/access/` (RBAC) và `erpnext/regional/vietnam/`.
- 41 DocType mới: Supply Notification 12, Warehouse Operations 12, Einvoice 5, TBYT 5, Accounts 4 (`fs_*`), Debt Reconciliation 2, Setup 1 (`mvl_approval_limits`).
- 28 report mới (15 ở Regional: sổ sách, tờ khai, BCTC), 7 page, 32 patch.
- 6 print format: 4 phiếu thu, chi, nhập kho, xuất kho ở Regional; 2 biên bản đối chiếu công nợ ở Debt Reconciliation.
- File mới nằm lẫn trong module core: `stock/item_code_rule.py`, `setup/department_catalog.py`, `utilities/branding.py`, `utilities/raven.py`, `utilities/email_guard.py`, `public/js/*` và `vn_chart_of_accounts.json`.

**Liên kết giữa core và phần mới yếu.** Ngoài `hooks.py`, chỉ 2 file core gọi vào code Miyano:

- `controllers/accounts_controller.py` → `erpnext.access.pricing_guard`.
- `setup/doctype/company/company.py` → `erpnext.supply_notification.setup`.

Không app nào khác trên bench import các module Miyano của `erpnext`.

**Phần sửa core thật** gồm 264 file. Phân loại từng file ở Phụ lục A và B. Tóm tắt:

- **JSON DocType (172 file):**
  - 521 lần đặt `precision = 0` cho trường tiền.
  - 59 lần tăng `length` (chủ yếu lên 500).
  - 47 trường mới.
  - Nhãn tiếng Việt viết thẳng vào JSON.
  - Contract bị chuyển thành DocType cây (`is_tree`) và thêm 23 trường.
- **Workspace chuẩn bị sửa:** 13 cái (accounting, stock, buying, crm, projects…).
- **Code:** 41 `.py` và 7 `.js`. Gồm: quy tắc sinh mã vật tư, chuyển NCC mặc định sang bảng Item Supplier, chốt RBAC trong controller, sửa lỗi địa chỉ, gắn dashboard, branding.
- **Bản dịch:** `vi.csv` (khoảng 18.500 dòng thay đổi). `ja.csv` thay đổi từ commit gốc, chưa rõ lý do.

### 2.2 Database site `miyano` trên local (site dev, không phải production)

Bảng dưới đo trên local. Đối chiếu với kiểm kê cloud (mục 2.6): Employee Certificate, 7 Custom Field tạo tay, 2 Client Script, 2 Server Script và 22 workflow của `assetcore` **chỉ có trên local, không có trên production**. 4 phiếu VN và Custom DocPerm của RBAC thì có ở cả hai nơi.

| Loại | Số lượng | Nguồn gốc | Đánh giá |
|---|---:|---|---|
| Custom Field | 261 | ~250 cái tìm thấy trong code của các app (`erpnext`, `hrms`, `assetcore`, `erp_ai`, `antmed_crm`…). **7 cái tạo tay**: Employee (`bien_so_xe`, `certificates`, `custom_certificates_section`, `custom_ghi_chu_noi_bo`, `custom_ma_nhan_vien`), Purchase Invoice (`custom_so_to_khai_hai_quan`), Income Tax Slab (`marginal_relief_limit`, rác) | Chỉ có trên local; xử lý ở 6.2 |
| Property Setter | 182 | 60 do bật/tắt "làm tròn", "bằng chữ" trong thiết lập (hệ thống tự sinh lại). Phần lớn còn lại trên DocType của `assetcore` (AC*, IMM*) | Phần của core: đưa vào app; phần của `assetcore`: app đó chịu |
| DocType tạo trên UI | 1 | **Employee Certificate** (module HR, do `ai.agent` tạo 19/11/2026) | Chỉ có trên local; xử lý ở 6.2 |
| Client Script / Server Script | 2 / 2 | Đều cho Employee (chứng chỉ, ghi chú nội bộ, cỡ chữ), do `ai.agent` tạo | Chỉ có trên local; xử lý ở 6.2 |
| Print Format VN | 4 | Phiếu thu, Phiếu chi, Phiếu nhập kho, Phiếu xuất kho. Có file trong `regional/print_format/` nhưng đặt `standard = "No"` | Thành print format chuẩn của app |
| Workflow | 23 | 22 của `assetcore` (IMM-*, AC Asset), 1 do RBAC tạo (Cong Tac Approval) | Phần `assetcore` chỉ có trên local |
| Custom DocPerm | 1.365 | RBAC sync (`access/permissions/sync.py`) tự sinh lại khi migrate | Đi theo module `access` |
| Rác | — | Custom Field / Property Setter của app không cài (`antmed_crm`, CRM Deal, AntMed*), `_Test Print Format 1`, `_Test Report 1`; xem thêm ghi chú về `mvl_accounting` | Dọn trước khi chuyển |

Có 9 Scheduled Job Type và 28 dòng Patch Log mang đường dẫn `erpnext.<module Miyano>.*`. Đường dẫn đổi khi chuyển module (mục 5.3).

**Dữ liệu nghiệp vụ** trên site local rất ít: 38 Item, 5 Customer, 11 Supplier, 14 Employee, 5 Sales Invoice, 0 Purchase Invoice, 79 GL Entry. Production trên cloud có nhiều hơn hẳn (mục 2.6).

### 2.3 Các app khác trên bench

Bảng này mô tả **bench local**. Bench cloud khác: có thêm 6 app và không có `assetcore` (mục 2.6).

| App | Cài trên site `miyano` local | Tình trạng | v16 |
|---|---|---|---|
| frappe 15.126.1 | có | Gần như nguyên bản (chỉ `yarn.lock`). Cloud chạy 15.120.1 | `version-16` |
| **hrms** 15.51.0 | có | **Fork bị sửa nhiều**: 394 commit, 818 file, khoảng 55 nghìn dòng thêm | Có `version-16`, nhưng bản fork phải xử lý như `erpnext` (luồng `hrms` ở Phase 3) |
| assetcore 0.2.0 | có | App nội bộ, ghi `frappe <16`. **Không có trên cloud** | Chỉ port nếu production cần dùng |
| erp_ai 0.0.1 | có | App nội bộ, ghi `frappe <16`. Tạo tuỳ biến thẳng vào DB. Trên local đã sửa file của `helpdesk` | Phải port và đổi cách làm (mục 6.4) |
| helpdesk 15.1.0 | có | Trên local có file bị `erp_ai` sửa. Cloud chạy nhánh `main` (v1.30.1), không có sửa đổi đó | Có `version-16` (v16.2.x) |
| raven 3.2.0 | có | Nguyên bản | Một nhánh `main` hỗ trợ cả v15 lẫn v16 |
| telephony | có | Nguyên bản, chỉ có `develop` | **Chưa xác nhận** chạy được trên v16 |
| antmed_crm, normcore_dmktkt, norm_himedic, workflowcore, mvl_accounting | **không** | Chỉ nằm trên đĩa local. Bench cloud không có các app này | Q4. Không đưa lên bench v16 |

### 2.4 Môi trường

Local: Python 3.12.3, Node 22.22, MariaDB 10.11.14. Bench chạy dưới supervisor (gunicorn `--preload`). Cloud: Python 3.12.3, MariaDB 10.11.14, `developer_mode = 0` (mục 2.6).

### 2.5 DB cloud khác DB local

Production chạy trên cloud (site cũng tên `miyano`). Code `erpnext` trên cloud trùng với repo, nhưng DB cloud có nhiều cấu hình tạo trên giao diện, không có trong code và không có trên local. Phiên bản app trên cloud cũng khác local: frappe 15.120.1 (cũ hơn local 15.126.1), `hrms` mới hơn nhánh local 18 commit, và có thêm 6 app (mục 2.6).

**Phân biệt hai loại dữ liệu:**

- **Dữ liệu nghiệp vụ** (chứng từ, danh mục, nhân sự, sổ sách): cloud và local khác nhau là bình thường. Khi nâng cấp, `bench migrate` tự chuyển.
- **Dữ liệu cấu hình**: Custom Field, Property Setter, DocType tạo tay, Client/Server Script, Workflow, Print Format, Workspace, report tạo bằng Report Builder, Notification, quyền sửa bằng Role Permission Manager, Translation, Letter Head. Thực chất đây là code nằm trong DB. Đây là loại phải kiểm kê.

**Ảnh hưởng ngay bây giờ, chưa cần nâng cấp:**

| Cơ chế | Hệ quả trên cloud |
|---|---|
| Code tạo lại Custom Field ở mỗi lần migrate với `update=True` (ví dụ trường HĐĐT trên Sales Invoice, Delivery Note trong `einvoice/setup.py`) | Ai sửa nhãn, vị trí các trường này trên cloud thì sau migrate bị trả về như code |
| DocType chuẩn, workspace chuẩn, print format và report chuẩn được sync lại từ file JSON khi file mới hơn | Sửa tay trên cloud bị mất sau lần deploy kế tiếp |
| Fixtures của app (khai trong `hooks.py` của từng app) | Ghi đè bản ghi cùng tên trên cloud |
| Property Setter tạo tay trên cloud luôn đè lên JSON của code | Thay đổi trong code deploy lên có thể không có hiệu lực, ví dụ code bỏ ẩn một trường nhưng cloud vẫn ẩn |
| Trùng tên trường | Frappe chặn tạo Custom Field trùng tên trường chuẩn, nhưng **không chặn chiều ngược lại**. Code thêm sau một trường cùng tên với trường tạo tay trên cloud thì migrate lỗi, hoặc form có hai trường cùng tên |
| Client/Server Script trên cloud gọi hàm, trường của code | Code đổi tên hàm hay trường thì script hỏng. Không test nào phát hiện vì script không nằm trong git |
| Test chạy trên local | Không đại diện cho cloud: lỗi chỉ xảy ra trên cloud thì local không tái hiện được |

**Ảnh hưởng tới kế hoạch này:**

- Mốc kiểm kê và mốc so meta (6.3) phải lấy từ **bản sao DB cloud**, không phải local.
- Mọi lần tập dượt (chuyển module, trả core về gốc, migrate v16) chạy trên bản sao DB cloud.
- Khi app mới đưa ra `custom/*.json`, nó sẽ ghi đè Property Setter và Custom Field cùng tên trên cloud. Phải gộp phần riêng của cloud vào code trước.
- v16 ghi đè workspace chuẩn, khai tử print format kiểu cũ và đổi API. Những thứ tạo tay trên cloud (workspace, print format, Client Script dùng `/app/`, Server Script dùng API cũ) sẽ hỏng hoặc mất mà không có cảnh báo.

**Kiểm kê (thuộc Phase 1):**

Đã làm ngày 30/11/2026:

- Chạy `scripts/upgrade_v16/kiem_ke_site.py` **thẳng trên production, ở chế độ chỉ đọc**: phiên DB đặt `READ ONLY` và chặn `commit`. Cách chạy ở Phụ lục C.
- Ghi lại phiên bản thật của từng app, liệt kê mọi loại cấu hình nêu ở trên, đối chiếu DocType chuẩn với file JSON, so với local. Kết quả ở mục 2.6.

Còn lại:

1. Lấy bản sao lưu DB cloud, restore vào một **site staging riêng**. Không restore đè site `miyano` local. Bản sao này dùng để dump meta làm mốc (6.3), xuất fixtures (6.5) và tập dượt.
2. Phân loại từng mục chỉ có trên cloud theo mục 6.5: **bỏ**, **giữ dạng fixture**, **chuyển thành code**, hoặc **xung đột với code** (quyết định riêng).
3. **Đóng băng cấu hình tay trên cloud** từ Phase 0 đến G3 (mục 7.2). Nếu không, danh sách lại lệch ngay. Trước khi xuất fixtures, chạy lại script để xác nhận không có gì mới.

### 2.6 Kết quả kiểm kê cloud (30/11/2026)

Script `scripts/upgrade_v16/kiem_ke_site.py` chạy trên cloud lúc 15:09 ngày 30/11/2026. Kết quả nằm trong `docs/kiem_ke_cloud/`. Các file này chứa mã script và email nhân viên nên **không commit**: thư mục đã nằm trong `.gitignore`.

**Dữ liệu nghiệp vụ:** 1 công ty (Miyano, VND, tạo 19/09/2025, hệ thống tài khoản mẫu `Standard`). Chứng từ từ 12/2025: 1.293 Item, 65 Customer, 61 Supplier, 23 Employee, 148 Purchase Order, 142 Sales Order, 129 Purchase Invoice, 85 Sales Invoice, 468 Payment Entry, 3.100 GL Entry, 2.068 Stock Ledger Entry, 61 Salary Slip, 222 HD Ticket. DB khoảng 490 MB.

**Code và app:**

- `erpnext` trên cloud là `origin/develop` ở commit `1d9160f` (merge PR #47). Nội dung trùng với HEAD `28f1883` của nhánh local `fix/raven-widget-ui`. Nhánh `develop` local đang chậm hơn `origin/develop`.
- `hrms` trên cloud là `develop` ở commit `2d5fbaa`. Nhánh local `feat/timesheet-and-payroll` thiếu 18 commit của bản này.
- **Cả 1.205 DocType chuẩn trên cloud đều khớp file JSON**: không ai sửa thẳng DocType chuẩn trong DB.
- Môi trường: frappe 15.120.1 (local đang 15.126.1), Python 3.12.3, MariaDB 10.11.14, `developer_mode = 0`.

| App | Cloud | Local | Ghi chú cho v16 |
|---|---|---|---|
| frappe, erpnext, hrms, erp_ai, telephony, raven | có | có | như mục 2.3 |
| helpdesk | có, nhánh `main` (v1.30.1) | có, `version-15` | v16 dùng nhánh `version-16`, phải đổi nhánh |
| education | có (`version-15.2`, 87 DocType) | không | chưa kiểm tra bản v16 |
| payments | có | không | chưa kiểm tra bản v16 |
| chat | có (commit cuối 11/2023) | không | app gần như ngừng phát triển; khả năng không có bản v16 (Q10) |
| miyano_portal | có (25 DocType, tạo 58 Custom Field) | không | app nội bộ, phải port |
| miyano_pda | có | không | app nội bộ, phải port |
| miyano_kho_tep | có | không | app nội bộ; **remote là một file bundle trên server**, không có trên GitHub (Q11) |
| assetcore | **không** | có | không nằm trên đường nâng cấp production |

Các app chỉ có trên local (`antmed_crm`, `normcore_dmktkt`, `norm_himedic`, `workflowcore`, `mvl_accounting`) cũng không có trên bench cloud. Mọi app trên bench cloud đều đã cài lên site.

**Tuỳ biến chỉ có trong DB cloud** (tạo trên giao diện, không có trong code):

| Loại | Số lượng | Ghi chú |
|---|---:|---|
| DocType tạo trên UI | 34 | 24 cái có dữ liệu, khoảng 1.260 bản ghi. Gồm cả phân hệ: truyền thông nội bộ / intranet (9), bếp ăn – suất ăn (7), bot Telegram (8), HR (Employment Contract, Daily Uniform 5S Check…), CRM (Contract Category, Contract Reminder Log, Partner), đào tạo (Course Content, Monthly Training Plan…), Helpdesk (Phan He ERP). Đều gắn vào module của app khác (HR, CRM, Integrations, Education, Helpdesk) hoặc module tạo tay. `Clinical Procedure Template` (0 bản ghi) trùng tên một DocType của app `healthcare` |
| Server Script | 95 (72 đang bật) | Khoảng 3.900 dòng. Đang bật: 53 DocType Event, 11 Scheduler, 6 API, 2 Permission Query. Nhiều nhất trên Purchase Order (10), Purchase Invoice (7). 3 script gọi `frappe.db.commit` |
| Client Script | 85 (83 đang bật) | Khoảng 3.900 dòng, chủ yếu form và danh sách của PO, SO, PI, PR, DN, Payment Entry. 4 script dùng đường dẫn `/app/` |
| Custom Field tạo tay | 161 | Lead 23, Contract 22, Clinical Procedure Template 20, HD Ticket 20, Campaign 19, Purchase Order 10… Theo app chứa DocType: `erpnext` 109, `hrms` 30 (kể cả DocType tạo tay ở module HR), `helpdesk` 20, `chat` 1, `frappe` 1 |
| Property Setter tạo tay | 269 | `precision` 87, `label` 29, `in_list_view` 22, `hidden` 21… Theo app: `erpnext` 249, `hrms` 13, `frappe` 3, `helpdesk` 2, `chat` 1, `education` 1 |
| Report không chuẩn | 61 | 48 Query Report, 7 Script Report, 5 Report Builder, 1 Custom Report. Có **báo cáo TT99 viết bằng SQL trong DB** (KQHĐKD, Tình hình tài chính, Lưu chuyển tiền tệ, Thuyết minh B09), trùng chức năng với report VN trong code (Q12) |
| Mẫu in không chuẩn | 37 | 35 Jinja, 2 JS. Kể cả 4 phiếu VN của Regional (có file trong code nhưng `standard = "No"`) |
| Workspace | 28 chỉ có trong DB; 15 workspace chuẩn bị sửa | Nội dung 15 workspace chuẩn này khác local. v16 sẽ ghi đè workspace chuẩn |
| Dashboard Chart / Number Card không chuẩn | 50 / 63 | |
| Notification tạo tay | 20 | Nhắc nợ, hoá đơn mua đến hạn, Portal… |
| Translation | 1.369 | |
| Email Template / Assignment Rule | 13 / 17 | |
| Workflow | 25, 3 đang bật | 21 cái do RBAC sinh ra (`access/permissions/workflows.py`: `WF-*` và Cong Tac Approval), đều đang tắt, **không phải tạo tay**. 4 cái tạo tay: Lead Approval (bật), Quotation - Client Portal (bật), Sales Order - Client Portal (bật), Payment Entry - Xác nhận thanh toán (tắt). Hai workflow Client Portal có thể do `miyano_portal` tạo, cần kiểm tra |
| Module Def tạo tay | 3 | Dự án và công việc, CRM for sales, Truyền thông nội bộ |
| Custom DocPerm | 2.578 dòng trên 577 DocType | Phần lớn do RBAC sync hoặc Role Permission Manager |

**Ai tạo (trả lời một phần Q9):**

- Phần lớn do các tài khoản `anh.dn`, `xuan.tt`, `viet.bh`, `hieu.cv2` và `ai.agent`.
- Dồn vào tháng 10–11/2026: ví dụ 86/161 Custom Field và 160/269 Property Setter được tạo trong tháng 10/2026.
- Có một tài khoản gmail ngoài công ty cũng tạo cấu hình: 1 Custom Field, 10 Property Setter, 1 report (Q13).

**Vận hành đang lỗi:**

- Job `shift_schedule_assignment.process_auto_shift_creation` lỗi 184 lần trong 14 ngày.
- Đẩy thông báo Raven Cloud lỗi vì thiếu `push_notification_api_secret`: khoảng 80 dòng Error Log trong 30 ngày.
- 14 lỗi SQL `Column 'name' in SELECT is ambiguous`, nhiều khả năng từ một Query Report hoặc Server Script.
- 5 job đang dừng (`stopped`), đều là Server Script chạy theo lịch: cảnh báo hạn dùng lô hàng, nhắc check in / check out và job xoá log của nó, nhắc hợp đồng sắp hết hạn, lập phiếu thu quỹ bếp ăn đầu tháng.

**Hệ quả cho kế hoạch:**

1. Phần chuyển tuỳ biến DB vào app (Phase 3) lớn hơn nhiều: từ khoảng 1 tuần lên **4–6 tuần**. Cách làm ở mục 6.5.
2. Thêm 6 app phải xem xét khi lên v16: `education`, `payments`, `chat`, `miyano_portal`, `miyano_pda`, `miyano_kho_tep`. `helpdesk` phải đổi nhánh. `assetcore` ra khỏi đường găng của production.
3. Có 87 Property Setter `precision` trên cloud cộng 521 lần sửa `precision` trong core. Q7 càng nên giải bằng **một thiết lập precision cho toàn hệ thống**.
4. Phải chọn một bản báo cáo TT99 chuẩn (Q12).
5. Tuỳ biến của cloud không chỉ nằm trên DocType của `erpnext` / `hrms`: có phần trên `helpdesk`, `education`, `chat`. Điều này ảnh hưởng `required_apps` của `miyano_erp` (mục 5.1).
6. Những việc trong mục 6.2 lấy từ DB local. Phần lớn không có trên production (xem đầu mục 2.2).

---

## 3. v16 thay đổi gì

### 3.1 Nền tảng

| | Hiện tại | v16 yêu cầu |
|---|---|---|
| Python | 3.12 | **đúng 3.14** (`>=3.14,<3.15`) |
| Node | 22 | **24+** |
| MariaDB | 10.11 | **11.8** (khuyến nghị theo tài liệu cài đặt; chưa xác nhận 10.11 có chạy được không) |
| PDF | wkhtmltopdf | Chromium (`bench setup-chrome`) |
| Phiên bản app | — | `erpnext` v16 cần `frappe >= 16.60`; `hrms` v16 cần `erpnext >= 16.50` |

### 3.2 Thay đổi đụng tới code Miyano

| Thay đổi ở v16 | Chỗ bị ảnh hưởng ở Miyano | Việc cần làm |
|---|---|---|
| Hook `has_permission` phải `return True` rõ ràng | `access/scope.py`, `access/contract_scope.py` đang trả `None` ở các nhánh "không ý kiến" | Sửa và test lại ma trận RBAC |
| Cấm `frappe.db.commit()` trong doc hook | `einvoice/gateway.py:157`, `access/permissions/sync.py:141`; trên cloud có 3 Server Script gọi `frappe.db.commit` | Kiểm tra có chạy trong doc hook không; đưa sang job nền nếu có |
| Workspace chuẩn bị ghi đè khi migrate; sidebar và desktop mới; `/app` → `/desk` | Code: 13 workspace chuẩn đã sửa, 8 file có đường dẫn `/app/`. Cloud: 15 workspace chuẩn bị sửa trong DB, 28 workspace riêng, 4 Client Script dùng `/app/` | Tạo workspace riêng của Miyano; dùng `frappe.set_route` thay cho URL cứng |
| Print format kiểu cũ (classic) bị khai tử; đổi class CSS | 4 phiếu VN, 2 biên bản đối chiếu công nợ, 37 mẫu in không chuẩn trên cloud | Chuyển sang kiểu mới, in thử từng mẫu |
| `item_wise_tax_detail` (JSON) → bảng con `Item Wise Tax Detail` | Code Miyano hiện không đọc trường này (chỉ nhắc trong comment `phan_bo.py`) | Kiểm tra lại số liệu thuế theo dòng ở Einvoice và các report VN |
| Khấu trừ thuế: Advance Tax, Tax Withheld Vouchers bị bỏ. Budget, Accounts Settings đổi cấu trúc | 2 JSON Miyano đã sửa (`advance_tax`, `tax_withheld_vouchers`) không còn ở v16 | Bỏ phần sửa đó; kiểm tra các report sổ sách, tờ khai |
| Kho: `default_warehouse` chuyển từ Stock Settings sang Company; Item bỏ trường `customer` | Warehouse Operations, quy tắc mã vật tư | Rà lại khi port |
| Sắp xếp mặc định đổi `modified` → `creation`; `get_list` chạy trên query builder | Mọi chỗ gọi `get_all` / `get_list` không truyền `order_by` | Rà và thêm `order_by` ở chỗ cần thứ tự |
| `frappe.flags.in_test` → `frappe.in_test`; `FrappeTestCase` bị khai tử | 7 chỗ `flags.in_test`; khoảng 570 chỗ `FrappeTestCase` (chủ yếu trong test) | Đổi dần; `FrappeTestCase` vẫn chạy được nên không chặn |
| `override_doctype_class` phải kế thừa đúng lớp gốc. **Có hook mới `extend_doctype_class`** | — | Đây là công cụ chính để thay cho sửa controller core (mục 5.4) |
| Bản dịch dùng `.po` thay cho `.csv` | `vi.csv` của Miyano | `bench migrate-csv-to-po`, đưa vào `miyano_erp/locale/vi.po` |

Nguồn ở Phụ lục D.

---

## 4. Các cách làm

| Cách | Mô tả | Đánh giá |
|---|---|---|
| A | Gộp v16 vào fork, tiếp tục sửa core | **Không nên.** 226 trong 262 file Miyano đã sửa (trừ bản dịch) cũng bị upstream sửa; 26 file không còn ở v16; riêng `accounts_controller.py` đổi 2.279 dòng. Lần nâng cấp sau lại lặp lại |
| **B** | **Tách app trên v15 → đưa `erpnext`/`hrms` về bản gốc → chạy ổn → nâng v16** | **Khuyến nghị nếu đã có production.** Mỗi bước chỉ đổi một thứ nên kiểm chứng được: tách xong trên v15 thì test và cấu trúc phải y như cũ |
| C | Dựng bench v16 mới, port thẳng phần Miyano vào app mới trên v16 | Nhanh hơn khoảng 3–4 tuần, nhưng đổi hai thứ cùng lúc nên khó biết lỗi do tách app hay do v16. **Chỉ hợp lý nếu chưa go-live** |

**Đã chọn B:** production trên cloud đã có dữ liệu thật (Q1). Cách C không còn phù hợp. Các phần thiết kế ở mục 5 và 6 vẫn dùng như cũ.

---

## 5. Thiết kế app mới

### 5.1 Cấu trúc

App `miyano_erp` (`app_name = "miyano_erp"`, `app_title = "Miyano ERP"`), `required_apps = ["erpnext", "hrms"]`, repo git riêng `miyano_erp` (Q5). Mọi đường dẫn hàm có dạng `miyano_erp.<module>.<hàm>`.

**Phụ thuộc vào app khác:** tuỳ biến của cloud có phần trên `helpdesk` (HD Ticket, DocType Phan He ERP), `education` (DocType đào tạo) và `chat`. Frappe tự bỏ qua file `custom/<doctype>.json` khi DocType chưa có trên site (`frappe/modules/utils.py`, `sync_customizations_for_doctype`). Nhưng DocType, script, report liên kết tới DocType của app khác thì cần app đó đã cài. Hướng đề xuất: thêm `helpdesk` vào `required_apps`; phần của `education` và `chat` tuỳ Q10, Q14. Nếu giữ chúng, gom vào module riêng để dễ bỏ khi gỡ app.

```
miyano_erp/
├── hooks.py                 # toàn bộ hooks Miyano hiện nằm trong erpnext/hooks.py
├── modules.txt
├── patches.txt              # bắt đầu mới; patch cũ không chuyển
├── locale/vi.po
├── public/                  # logo, favicon, JS (raven widget, supply notification, warehouse_operations…)
├── miyano_core/             # module "Miyano Core": branding, access (RBAC), quy tắc mã vật tư,
│   │                        #   NCC mặc định, overrides, core_patches
│   └── custom/*.json        # Custom Field + Property Setter trên DocType core (tự sync khi migrate)
├── vietnam_accounting/      # module "Vietnam Accounting" (tên tạm): regional/vietnam, report VN,
│                            #   DocType fs_*, MVL Approval Limits, print format VN, hệ thống tài khoản
├── einvoice/                # giữ nguyên tên module
├── tbyt/
├── supply_notification/
├── warehouse_operations/
├── debt_reconciliation/
└── miyano_hr/               # phần tách ra từ fork hrms (Phase 3)
```

**Giữ nguyên tên 5 module hiện có**, chỉ đổi app chứa nó. Nhờ vậy `tabDocType.module` của 36 DocType không phải sửa.

Phần chuyển từ cloud về (mục 2.6) đặt vào module mới theo nghiệp vụ: bếp ăn, truyền thông nội bộ, bot Telegram, hợp đồng, đào tạo… Tên module không dấu và không trùng module đã có trên site (Phase 2, mục 7.1).

**Tên "Miyano ERP" trên màn hình chọn app:** hiện `erpnext/hooks.py` đang mang `app_title = "Miyano ERP"` cùng logo Miyano. Khi trả `hooks.py` của `erpnext` về bản gốc (Phase 4), chuyển `add_to_apps_screen` và logo sang `miyano_erp`. Như vậy màn hình chọn app chỉ còn một ô "Miyano ERP", không có hai ô trùng tên trong giai đoạn chuyển.

### 5.2 Ánh xạ: từ `erpnext` sang app mới

| Hiện ở `erpnext` | Chuyển bằng |
|---|---|
| 5 module mới, `access/`, `regional/vietnam/` | Chuyển nguyên thư mục (mục 5.3) |
| DocType, report, page, print format Miyano nằm trong module core (Accounts, Setup, Regional, Stock, Projects) | Đổi `module` sang module của app mới (JSON và DB), rồi chuyển file |
| `hooks.py` (khoảng 180 dòng Miyano) | Sang `miyano_erp/hooks.py`. Frappe cộng dồn hooks của các app nên không mất gì |
| Sửa JSON DocType core | Custom Field và Property Setter trong `miyano_erp/<module>/custom/<doctype>.json`. Nhãn tiếng Việt chuyển vào `vi.po` |
| `precision = 0` trên 521 trường tiền | Kiểm tra xem thiết lập precision tiền tệ trong System Settings có thay được không. Nếu không, dùng Property Setter (Q7) |
| Sửa controller `.py` | Theo thứ tự ưu tiên ở mục 5.4 |
| Sửa form `.js` (`item.js` 489 dòng…) | `doctype_js`, `doctype_tree_js` trong hooks app mới |
| `erpnext.bundle.js` import thêm file | `app_include_js` của app mới |
| Dashboard (Batch, Purchase Receipt, Delivery Note, Sales Invoice) | Hook `override_doctype_dashboards` |
| Branding: logo, tên, `help_links.js`, footer email, navbar, `product_name`, chuỗi "[ERPNext]" | Hooks của app mới (`app_logo_url`, `website_context`, `boot_session`, `app_include_js`) cộng bản dịch `vi.po` cho chuỗi bọc `_()`. Mã nguồn `erpnext` giữ branding upstream, còn runtime hiển thị Miyano |
| 13 workspace chuẩn đã sửa | Workspace riêng của Miyano; v16 sẽ ghi đè workspace chuẩn |
| Hệ thống tài khoản VN (`vn_chart_of_accounts.json`) | `get_chart` / `get_charts_for_country` chỉ đọc thư mục của `erpnext` và không có hook. Công ty trên production được tạo bằng mẫu `Standard` (mục 2.6), nên file này chỉ dùng khi tạo công ty mới. Tạm thời vá trong `core_patches` để đọc thêm thư mục của app; về lâu dài gửi PR lên upstream |
| `setup_wizard/data/country_wise_tax.json` (mẫu thuế GTGT VN) | Bước setup wizard hoặc `after_install` của app mới |
| 32 patch đã chạy | **Không chuyển** (đã ghi trong Patch Log). Logic khởi tạo cần cho site mới thì đưa vào `after_install`. Tuân theo ghi chú "after_migrate không tạo bù dữ liệu nghiệp vụ" |
| `vi.csv` | `bench migrate-csv-to-po`, chỉ giữ phần khác bản dịch upstream |

### 5.3 Chuyển module sang app khác mà giữ dữ liệu

Bảng dữ liệu đặt theo tên DocType nên **dữ liệu không di chuyển**. Chỉ phần "DocType thuộc app nào" thay đổi. Quy trình cho mỗi module (phải tập dượt trên staging):

1. Cài app `miyano_erp` **rỗng** lên site trước, trong một bản phát hành riêng. Patch của `miyano_erp` chỉ chạy được khi app đã cài.
2. Chuyển thư mục module sang `miyano_erp/`. Nếu muốn giữ lịch sử git thì dùng `git filter-repo`.
3. Bỏ tên module khỏi `erpnext/modules.txt` và thêm vào `miyano_erp/modules.txt`. Patch `pre_model_sync` của `miyano_erp` cập nhật `tabModule Def.app_name`.
4. Đổi mọi chuỗi đường dẫn `erpnext.<module>.` thành `miyano_erp.<module>.`:
   - Trong code: hooks, JS (`frappe.call`, `frappe.xcall`), report, page, print format jinja.
   - Trong DB: Scheduled Job Type (9 dòng, sync lại từ hooks), Custom Field có `options` / `fetch_from` trỏ tới hàm.
   - Hàng đợi RQ: **xả hết hàng đợi trước khi chuyển**, vì job cũ mang đường dẫn cũ.
5. `bench migrate`. Kiểm tra: controller nạp đúng, report chạy, test của module pass như mốc ở Phase 0.

### 5.4 Thay sửa core bằng gì

Ưu tiên từ trên xuống. Chỉ xuống bậc dưới khi bậc trên không làm được.

1. **Cấu hình**: Custom Field, Property Setter, bản dịch, Settings.
2. **Hook**: `doc_events`, `extend_doctype_class` (v16; trên v15 dùng `override_doctype_class` kế thừa lớp gốc), `override_whitelisted_methods`, `override_doctype_dashboards`, `doctype_js`, `regional_overrides`, `boot_session`, hook phân quyền.
3. **Vá hàm (monkey-patch)** tập trung ở `miyano_erp/miyano_core/core_patches.py`. Mỗi bản vá ghi rõ:
   - hàm bị vá và lý do;
   - test chứng minh hành vi;
   - **kiểm tra chữ ký hoặc mã băm của hàm gốc lúc khởi động**, để khi upstream đổi hàm thì báo lỗi ngay chứ không chạy sai trong im lặng.
4. **Gửi PR lên upstream** cho các sửa lỗi chung (lỗi địa chỉ hiển thị, `accounting_period.py`, hệ thống tài khoản VN). Bỏ bản vá khi upstream đã nhận.
5. **Ngoại lệ cuối cùng**: giữ sửa trong `erpnext`. Phải ghi vào `miyano_erp/CORE_DEVIATIONS.md` kèm lý do. Đích là **danh sách rỗng**.

### 5.5 Các điểm khó, cần quyết định riêng

| Điểm | Vì sao khó | Hướng đề xuất |
|---|---|---|
| **NCC mặc định chuyển từ Item Default sang Item Supplier** (`buying_controller`, `material_request`, `production_plan`, `supplier_quotation_comparison`, `item_supplier`) | Logic mua hàng của core đọc `Item Default.default_supplier` ở nhiều chỗ | **Thử trước:** giữ `Item Default.default_supplier` đồng bộ từ dòng tích mặc định ở Item Supplier (doc_events trên Item). Khi đó core không phải sửa. Nếu không được thì vá từng hàm |
| **Contract thành DocType cây** (`is_tree`, `nsm_parent_field`, 23 trường) | `is_tree` là thuộc tính cấp DocType, cần cột `lft` / `rgt`; Property Setter khó làm sạch | Chốt hướng ở Phase 1, làm ở Phase 3. Phương án: Custom Field `lft`/`rgt`/parent cộng Property Setter, hoặc DocType riêng của Miyano liên kết với Contract |
| **Chốt kiểm soát giá trong `update_child_qty_rate`** (`accounts_controller.py`) | Nằm giữa hàm core | `override_whitelisted_methods` bọc hàm gốc: kiểm tra trước, rồi gọi hàm gốc |
| **`ignore_permissions` khi hệ thống tự tạo Journal Entry** (`accounts_controller`, `deferred_revenue`, `payment_reconciliation`, `accounts/utils`) | Sửa giữa hàm core, liên quan RBAC | Xem lại ma trận RBAC: cấp quyền cho vai trò liên quan, hoặc vá hàm |
| **Quy tắc sinh mã vật tư** (Item, Brand, Item Group, Item Manufacturer, Stock Settings) | Đụng `autoname`, đổi tên và lựa chọn `item_naming_by` | `extend_doctype_class` cộng `doctype_js`. Thêm lựa chọn "Quy tắc mã vật tư" bằng Property Setter `options` |

---

## 6. Tuỳ biến trong database

### 6.1 Nguyên tắc

Mọi tuỳ biến phải có chỗ ở trong một app nằm trong git. DB chỉ là bản đang chạy. Không sửa cấu trúc bằng tay trên production.

### 6.2 Việc có sẵn trong code hoặc chỉ có trên local

Tuỳ biến tạo tay trên production xử lý ở mục 6.5. Mục này gồm những thứ code đã tạo (có ở cả cloud lẫn local) và những thứ chỉ có trên DB local.

**Có ở cả cloud lẫn local:**

| # | Việc | Cách làm |
|---|---|---|
| 1 | Property Setter do thiết lập tự sinh (bật/tắt "làm tròn", "bằng chữ"…) | Không export. Đưa giá trị thiết lập vào `after_install`; hệ thống tự sinh lại |
| 2 | 4 phiếu VN (thu, chi, nhập kho, xuất kho) | Đặt `standard = "Yes"`, chuyển module sang `vietnam_accounting`. Đổi sang kiểu mới ở Phase 5 |
| 3 | 21 workflow của RBAC (`WF-*`, Cong Tac Approval) | Đi theo module `access`, code tự tạo lại. Không export làm fixture |
| 4 | Custom DocPerm và Role | Đi theo module `access`; RBAC sync tự sinh lại. Phần do Role Permission Manager tạo tay trên cloud thì phân loại ở 6.5 |

**Chỉ có trên DB local** (không có trên production):

| # | Việc | Cách làm |
|---|---|---|
| 5 | Dọn rác | Xoá Custom Field / Property Setter của app không cài, `_Test Print Format 1`, `_Test Report 1`, `marginal_relief_limit`. Lập danh sách trước, sao lưu, rồi mới xoá |
| 6 | Employee Certificate, 7 Custom Field, 2 Client Script, 2 Server Script do `ai.agent` tạo trên local (19/11/2026) | Hỏi người phụ trách: nếu tính năng cần lên production thì làm thành code đúng cách (DocType chuẩn trong `miyano_hr`, `doc_events`, `scheduler_events`, `doctype_js`), có test. Nếu không thì xoá |
| 7 | 22 workflow của `assetcore` | Không thuộc đường nâng cấp production (cloud không có `assetcore`). Chỉ xử lý nếu `assetcore` được đưa lên production |

### 6.3 Kiểm chứng bằng "site trắng"

1. Phase 0: dump `frappe.get_meta(dt).as_dict()` của mọi DocType trên **bản sao DB cloud** ra JSON làm mốc (mục 2.5).
2. Phase 4: tạo site trắng, cài `frappe → erpnext → hrms → miyano_erp` (và các app khác), rồi dump lại.
3. So hai bản dump. Mọi chênh lệch phải giải thích được hoặc đã sửa.

### 6.4 Ngăn tái phát

- Production: không tạo Module Def, DocType, Report/Page/Workspace chuẩn, Custom Field, Property Setter, Client/Server Script bằng tay. Mọi thay đổi đi qua app rồi `bench migrate`.
- Module Def trùng tên module của app (TBYT, Warehouse Operations, Supply Notification, Contract Management trên cloud) do `miyano_erp/module_defs.py` lo chung, ở cả `install-app` lẫn `migrate`. Quy tắc, cách đọc `bao_cao` và quy trình diễn tập: `docs/QUY_TAC_CAI_DAT_VA_MIGRATE.md`.
- `erp_ai` (tài khoản `ai.agent`) hiện tạo tuỳ biến thẳng vào DB, cả trên cloud lẫn local. Trên local nó còn sửa file của `helpdesk`. Phải đổi: thay đổi do agent đề xuất đi vào app `miyano_erp`, qua review và commit như code thường.
- Thêm kiểm tra định kỳ: chạy lại `scripts/upgrade_v16/kiem_ke_site.py` để liệt kê tuỳ biến trong DB không có trong code.
- Thêm kiểm tra Module Def: `bench --site <site> execute miyano_erp.module_defs.bao_cao` liệt kê Module Def sai app, thừa, tạo tay, và DocType/Report/Page chuẩn mà migrate sẽ xoá vì không còn file.

### 6.5 Cách xử lý tuỳ biến của cloud

Khối lượng lớn (mục 2.6) nên làm hai bước, không viết lại tất cả cùng lúc.

**Bước 1 — Đưa vào git nguyên trạng.** Bước này nhanh và không đổi hành vi.

1. Khai `fixtures` trong `miyano_erp/hooks.py` cho các loại: Server Script, Client Script, Report không chuẩn, Print Format không chuẩn, Workspace riêng, Notification, Email Template, Assignment Rule, Dashboard Chart / Number Card không chuẩn, Workflow. Lọc theo tên, chỉ lấy những thứ tạo tay. Không lấy 21 workflow của RBAC và những thứ do app khác tạo, vì code đã tạo lại chúng.
2. Custom Field và Property Setter tạo tay: gán `module` của app, rồi export vào `custom/*.json`.
3. Translation: chuyển vào `vi.po`.
4. 34 DocType tạo trên UI và 3 Module Def tạo tay: chuyển thành DocType và module chuẩn của `miyano_erp` (đặt `custom = 0`, đổi module từ HR, CRM, Integrations, Education, Helpdesk sang module của `miyano_erp`, export ra file). Bảng dữ liệu giữ nguyên. `Clinical Procedure Template` nên đổi tên hoặc bỏ (0 bản ghi), vì trùng tên DocType của `healthcare`.
5. Chạy `bench export-fixtures --app miyano_erp` trên **bản sao DB cloud**, rồi commit.

Từ lúc này mọi thay đổi phải đi qua git, vì fixtures ghi đè bản trong DB ở mỗi lần migrate.

**Bước 2 — Phân loại từng mục, xử lý dần:**

| Nhóm | Tiêu chí | Xử lý |
|---|---|---|
| Bỏ | Đang tắt, bản sao lưu (ví dụ workspace "Selling - sao lưu 20261025"), bản thử, trùng tính năng đã có trong code | Xoá sau khi người dùng phụ trách xác nhận |
| Giữ dạng fixture | Đơn giản, ít rủi ro: Notification, Email Template, report Report Builder, Number Card, Translation | Giữ trong fixtures |
| Chuyển thành code | Server Script nghiệp vụ (mua hàng, hoá đơn, hợp đồng, bếp ăn), Client Script dài, Query Report kế toán | Viết lại bằng Python / JS trong module tương ứng của `miyano_erp`, có test. Xoá script khi xong |
| Kiểm cho v16 | Mọi script, report, mẫu in, workspace còn lại | Rà API cũ, đường dẫn `/app/`, mẫu in kiểu cũ (mục 3.2) |

**Ưu tiên chuyển thành code trước:**

- Server Script chạy theo lịch và Permission Query: chúng chạy ngầm, hỏng thì khó thấy.
- Script trên chứng từ kế toán và mua hàng.

---

## 7. Lộ trình

Dự án chạy qua 7 giai đoạn (Phase 0–6) với 4 cổng kiểm soát. **Chưa qua cổng thì không sang giai đoạn sau.**

| Cổng | Cuối phase | Nghĩa là |
|---|---|---|
| **G1** | 4, trên staging | Bản "v15 sạch + `miyano_erp`" chạy đúng trên staging |
| **G1b** | 4, trên production | Bản đó đã lên production và chạy ổn |
| **G2** | 5 | v16 đạt UAT trên staging |
| **G3** | 6 | v16 chạy ổn trên production |

Production được nâng hai lần: v15 sạch trước (sau G1), v16 sau (sau G2). Mỗi lần chỉ đổi một thứ, nên khi có lỗi thì biết ngay do đâu, và rủi ro được tách thành hai lần go-live nhỏ.

Thời gian là **ước lượng thô** cho 1–2 lập trình viên, chốt lại ở cuối Phase 1.

### 7.1 Các giai đoạn

#### Phase 0 — Chuẩn bị và đóng băng (1–2 tuần)

- Ban hành quy định (mục 7.2):
  - Không sửa core.
  - **Không tạo hay sửa cấu hình trên giao diện production**: Custom Field, Property Setter, Client/Server Script, DocType, report, mẫu in, workspace.
  - Gửi cho team và cho các tài khoản đang tạo cấu hình (mục 2.6).
- Tạm dừng tính năng tự áp dụng thay đổi của `erp_ai`. Quyết định quyền của tài khoản gmail ngoài công ty (Q13).
- Sửa `CLAUDE.md` và các tài liệu nội bộ theo quy định mới (mục 10).
- Backup đầy đủ production: `bench --site miyano backup --with-files`, cộng snapshot server. Thử restore bản backup để chắc là dùng được.
- Đẩy `miyano_kho_tep` lên GitHub (Q11).
- Dựng hai môi trường:
  - Site **staging** clone từ production.
  - Một **bench v16 rỗng** để thử môi trường (Python 3.14, Node 24, MariaDB 11.8).
- Tạo repo `miyano_erp` (Q5), quy ước nhánh `version-15` / `version-16`.
- Lấy mốc trên staging:
  - Chạy và lưu **kết quả test mốc** của các bộ test Miyano, kèm danh sách test core vốn đã hỏng.
  - Dump meta làm mốc (mục 6.3).

**Đầu ra:**
- Staging chạy được, repo sẵn sàng.
- Quy định đã gửi team.
- Có test mốc và meta mốc.

#### Phase 1 — Kiểm kê và phân loại (1–2 tuần, song song với Phase 2)

- **Đã làm:**
  - Diff code so với upstream (mục 2.1, Phụ lục A, B).
  - Kiểm kê DB cloud bằng `kiem_ke_site.py` (mục 2.6).
- **Còn khảo sát:** fork `hrms`, đo như mục 2.1 (chưa đo chi tiết).
- Lập sheet **"Danh mục tuỳ biến"**:
  - Mỗi dòng là một mục: sửa core, Custom Field, script, DocType, report…
  - Các cột: loại, tên, nguồn (core / cloud / local), người tạo, quyết định, module đích, người xác nhận, trạng thái.
  - Quyết định là một trong: bỏ, giữ dạng fixture, chuyển thành code, kiểm cho v16 (mục 6.5).
  - Phần tuỳ biến DB sinh tự động được từ file JSON kiểm kê.
- Trưởng phòng nghiệp vụ xác nhận mục nào còn dùng.
- Chốt Q3, Q4, Q7, Q10, Q12, Q14 và hướng xử lý các điểm khó ở mục 5.5.
- Ngay trước khi chốt danh mục, chạy lại `kiem_ke_site.py` để bắt những gì mới phát sinh.

**Đầu ra:**
- Danh mục đã duyệt.
- Khối lượng ước lượng lại, timeline đã chốt.

#### Phase 2 — Dựng app `miyano_erp` (khoảng 1 tuần)

- `bench new-app miyano_erp`.
- Cấu trúc theo mục 5.1: `hooks.py`, `patches.txt`, `overrides/`, `miyano_core/core_patches.py`, `CORE_DEVIATIONS.md`.
- Đặt module theo ba quy tắc:
  1. **Giữ nguyên tên** 5 module đang có: Einvoice, TBYT, Supply Notification, Warehouse Operations, Debt Reconciliation. Như vậy 36 DocType không phải đổi `module` trong DB.
  2. Phần mới chuyển từ cloud thì tạo module theo nghiệp vụ: bếp ăn, truyền thông nội bộ, bot Telegram, hợp đồng, đào tạo…
  3. Tên module **không dấu** và không trùng module đã có trên site. Tên module là duy nhất trên cả site, nên Buying, Stock, Accounts, HR… không dùng được vì đã thuộc `erpnext` / `hrms`. Tên thư mục code cũng sinh ra từ tên module.
- Cài **bản rỗng** của app lên staging, rồi lên production bằng một bản phát hành riêng, không đổi hành vi. Lý do (`frappe/installer.py`):
  - Khi cài app, Frappe đánh dấu mọi patch có sẵn của app là đã chạy.
  - Frappe báo lỗi nếu module của app trùng Module Def đã có.

  Vì vậy patch chuyển module chỉ chạy được khi app đã cài từ trước (mục 5.3).
- CI cơ bản: pre-commit và test của app.

**Đầu ra:** app rỗng đã cài trên staging và production.

#### Phase 3 — Chuyển tuỳ biến vào app (5–8 tuần, cuốn chiếu theo nghiệp vụ)

Làm theo hai bước của mục 6.5.

**3a — Đưa vào git nguyên trạng (khoảng 1 tuần):**
- Script, report, mẫu in, workspace… xuất làm fixtures.
- Custom Field và Property Setter vào `custom/*.json`.
- 34 DocType tạo tay thành DocType chuẩn.

Từ đây mỗi lần migrate sẽ ghi đè sửa tay trên giao diện. Đóng băng được chặn bằng kỹ thuật, không chỉ bằng quy định. Bước này không đổi hành vi nên lên production sớm được, bằng một bản phát hành riêng.

**3b — Chuyển thành code, theo từng nghiệp vụ** (mua hàng, bán hàng, kho, kế toán, nhân sự…):
- Chuyển 5 module, `access`, `regional/vietnam` và các file Miyano nằm lẫn trong core (mục 5.3).
- Thay sửa core theo thứ tự ở mục 5.4: cấu hình, rồi hook, rồi vá hàm. Làm các điểm khó ở mục 5.5 theo hướng đã chốt ở Phase 1.
- Chuyển script và Query Report thành code có test. Ưu tiên script chạy theo lịch và script trên chứng từ kế toán, mua hàng.
- Xong nghiệp vụ nào thì chạy test nghiệp vụ đó, rồi đánh dấu trên sheet.

**Luồng `hrms` chạy song song:** tách phần sửa của fork `hrms` (394 commit, 818 file) vào module `miyano_hr` theo cùng cách. Không có luồng này thì khi Phase 4 trả `hrms` về upstream, các sửa đổi đó sẽ mất.

**Đầu ra:**
- 100% mục "giữ" trên sheet đã nằm trong app, dạng fixture hoặc code.
- Mục "chuyển thành code" chưa xong vẫn được qua G1 ở dạng fixture. Nhưng trước G2, mục đó phải xong, hoặc đã được kiểm là chạy được trên v16.

#### Phase 4 — Làm sạch core v15, kiểm thử hồi quy, go-live v15 → Cổng G1 và G1b (3–5 tuần, gồm 1–2 tuần theo dõi)

**Trả core về upstream:**
- `erpnext` về `v15.83.0`, đúng bản gốc của fork. Không nâng bản v15 cùng lúc, để khi lệch thì biết là do việc tách app.
- `hrms` về tag upstream gốc của fork (xác định ở Phase 1).
- `frappe` trên cloud đã sạch (v15.120.1): giữ nguyên.
- Trả 1.560 file chỉ đổi header về bản gốc.
- Custom Field thay cho 47 trường Miyano thêm vào JSON core phải có sẵn trong app **trước** khi trả JSON về gốc, và chạy trong **cùng một lần** `bench migrate`. Nếu không, các trường đó biến mất khỏi form (dữ liệu vẫn còn trong cột).

**Kiểm tra trên staging:**
- Cài app lên **site trắng** (`frappe → erpnext → hrms → miyano_erp` và các app khác), so meta với mốc (mục 6.3).
- Chạy bộ test nghiệp vụ, so với test mốc của Phase 0.
- Đối chiếu báo cáo của staging với production trên cùng bộ dữ liệu:
  - bảng cân đối số phát sinh;
  - tồn kho;
  - công nợ phải thu / phải trả;
  - báo cáo TT99 đã chọn (Q12);
  - tờ khai thuế.

**Tiêu chí G1:**
- Diff core so với tag upstream rỗng, **hoặc chỉ còn các mục trong `CORE_DEVIATIONS.md` đã được duyệt**. Ví dụ: hệ thống tài khoản VN, vì `get_chart` không có hook.
- 100% kịch bản test pass, meta site trắng khớp mốc, báo cáo khớp.
- Đã diễn tập go-live trên một bản clone production **mới lấy** và đo được thời gian.
- Đã diễn tập rollback thành công.

**Go-live v15:** chạy theo kịch bản ở mục 7.3. Lấy bản clone production mới ngay trước khi go-live, vì staging dựng ở Phase 0 đã cũ vài tháng.

**Tiêu chí G1b:**
- 1–2 tuần trên production không có lỗi nghiêm trọng do việc tách.
- Số liệu đối chiếu sau go-live khớp.

#### Phase 5 — Nâng v16 trên staging và UAT → Cổng G2 (3–5 tuần)

- Dựng bench v16 theo mục 3.1: Python 3.14, Node 24, MariaDB 11.8 (Q6), Chromium.
- Restore **DB production lấy sau G1b**, không dùng lại staging cũ.
- Chuyển các app sang nhánh v16, rồi chạy `bench migrate`:
  - `frappe`, `erpnext`, `hrms` từ 16.60 trở lên;
  - `miyano_erp` nhánh `version-16`;
  - `helpdesk` đổi sang `version-16`;
  - `raven` nhánh `main`.
- Thử `telephony`, `education`, `payments`. Quyết định `chat` (Q10).
- Sửa `miyano_erp` theo thay đổi của v16 (mục 3.2). Port các app nội bộ: `erp_ai`, `miyano_portal`, `miyano_pda`, `miyano_kho_tep`.
- Việc riêng của Miyano:
  - Workspace và sidebar mới; trên cloud có 15 workspace chuẩn đã bị sửa.
  - Chuyển sang mẫu in kiểu mới: 37 mẫu không chuẩn và 6 mẫu trong code.
  - Sửa script dùng `/app/` hoặc `frappe.db.commit`.
  - Bản dịch `.csv` → `.po`.
- Người dùng nghiệp vụ chạy UAT theo kịch bản.

**Tiêu chí G2:**
- Migrate không lỗi.
- UAT được ký duyệt.
- Đối soát số liệu trước/sau khớp.
- Đã diễn tập migrate trên bản sao dữ liệu **ít nhất 2 lần**.
- Đã diễn tập rollback thành công.

#### Phase 6 — Go-live v16 và hypercare → Cổng G3 (2–3 tuần)

- Go-live theo kịch bản ở mục 7.3.
- Hypercare 2 tuần: có người trực xử lý ticket ưu tiên.
- Gỡ đóng băng. Từ đây mọi thay đổi cấu hình đi qua git và `bench migrate` (mục 6.4).

**Tiêu chí G3:**
- 2 tuần không có lỗi nghiêm trọng.
- Đã bàn giao tài liệu As-Built: cấu trúc app, danh sách `CORE_DEVIATIONS.md`, cách nâng cấp lần sau.

Sau G3 mới được xoá bench v15 cũ.

**Tổng ước lượng:** khoảng 15–25 tuần (4–6 tháng).
- So với bản trước (13–22 tuần), tăng chủ yếu vì đã tính thêm bước phân loại cùng nghiệp vụ ở Phase 1, thời gian theo dõi sau go-live v15, và 2 tuần hypercare.
- Biên độ còn rộng vì chưa phân loại xong 95 Server Script và 85 Client Script.

### 7.2 Quy định trong thời gian dự án

Áp dụng từ Phase 0 đến G3.

| Loại thay đổi | Cách làm |
|---|---|
| Sửa lỗi gấp trong code | Sửa ở nơi code đang nằm. Phần đã chuyển: sửa trong `miyano_erp`. Phần chưa chuyển: sửa trong fork `erpnext` / `hrms`, và ghi vào sheet để không sót khi chuyển |
| Yêu cầu cấu hình mới (trường, script, report…) | Trước bước 3a: hoãn. Nếu gấp, người phụ trách dự án duyệt, làm trên production và ghi ngay vào sheet. Sau 3a: làm trong app, qua review, deploy bằng `bench migrate` |
| Tính năng mới | Hoãn đến sau G3, trừ khi người phụ trách dự án duyệt |
| Từ Phase 5 | Mọi sửa trên nhánh `version-15` phải đưa sang `version-16`, nếu không lúc go-live v16 sẽ mất |

### 7.3 Kịch bản go-live

Dùng cho cả hai lần go-live (sau G1 và sau G2). Trước khi chạy thật, phải diễn tập trọn kịch bản trên bản clone production mới nhất và đo thời gian. Khi diễn tập, chạy `bench --site <site> execute miyano_erp.module_defs.bao_cao` trước và sau bước 5, so hai kết quả như `docs/QUY_TAC_CAI_DAT_VA_MIGRATE.md`.

**Trước ngày go-live:**
- Chốt khung bảo trì và báo người dùng.
- Chốt mốc go/no-go: quá giờ đó mà chưa xong bước 7 thì rollback.
- Có người có quyền `sudo` để khởi động lại supervisor (mục 8).

**Trong khung bảo trì:**

1. Bật maintenance mode và tắt scheduler. Chờ worker chạy xong và **xả hết hàng đợi RQ**, vì job cũ mang đường dẫn hàm cũ.
2. Backup `--with-files` cộng snapshot server. Kiểm tra file backup đủ dung lượng.
3. Ghi số liệu kiểm soát: bảng cân đối số phát sinh, tồn kho theo kho, công nợ phải thu / phải trả, số chứng từ theo loại.
4. Đổi code:
   - Lần go-live v15: checkout các tag đã duyệt ở G1.
   - Lần go-live v16: trỏ supervisor và nginx sang bench v16.
5. `bench --site miyano migrate`, `bench build`, khởi động lại dịch vụ.
6. Smoke test theo checklist:
   - đăng nhập theo từng vai trò;
   - mở và lưu thử từng loại chứng từ chính;
   - in các mẫu VN;
   - chạy report TT99;
   - kiểm tra kết nối HĐĐT, không phát hành hoá đơn thật;
   - kiểm tra scheduled job.
7. So số liệu kiểm soát với bước 3: phải khớp.
8. Bật scheduler, tắt maintenance mode, báo người dùng.

**Rollback** khi smoke test lỗi hoặc số liệu không khớp trước mốc go/no-go:
- Lần go-live v15: checkout lại tag cũ của các app, restore backup ở bước 2, build và khởi động lại.
- Lần go-live v16: trỏ supervisor và nginx về bench v15 cũ (không đụng tới từ trước), restore backup ở bước 2.

---

## 8. Rủi ro

| Rủi ro | Cách giảm |
|---|---|
| Cấu hình tạo tay trên cloud bị ghi đè khi deploy, hoặc hỏng khi lên v16 | Đã kiểm kê (mục 2.6). Đóng băng cấu hình tay. Tập dượt trên bản sao DB cloud |
| Khoảng 7.800 dòng script trong DB chạy trên chứng từ thật mà không có test | Đưa vào git nguyên trạng trước (6.5 bước 1). Chuyển thành code có test theo thứ tự ưu tiên. UAT từng quy trình |
| App nội bộ chỉ có mã nguồn trên server (`miyano_kho_tep`) | Đẩy lên GitHub ở Phase 0 (Q11) |
| App `chat` ngừng phát triển, chặn bench v16 | Thay bằng Raven hoặc gỡ (Q10) |
| Tính năng mất trong im lặng khi trả file core về bản gốc | Test mốc ở Phase 0. So meta. Checklist UAT theo từng tính năng ở Phụ lục A |
| Đường dẫn cũ `erpnext.<module>` còn trong DB hoặc hàng đợi | `grep` cả code lẫn DB. Xả hàng đợi RQ. Tập dượt trên staging |
| Bản vá hàm hỏng khi upstream đổi | Kiểm tra chữ ký hoặc mã băm lúc khởi động. Mỗi bản vá có test. Danh sách vá ngắn nhất có thể |
| NCC mặc định và Contract dạng cây không tách sạch | Quyết định riêng ở 5.5; dồn thời gian cho Phase 3 |
| Mô hình kế toán v16 đổi (thuế khấu trừ, Budget, thuế theo dòng) làm lệch sổ sách, tờ khai VN | Đối chiếu số liệu report VN trước/sau migrate trên cùng bộ dữ liệu |
| Nâng MariaDB lên bản lớn | Làm trên staging trước; sao lưu bằng `mariadb-dump` độc lập với bench |
| App chưa hỗ trợ v16 làm hỏng bench (cộng đồng báo lỗi `ModuleNotFoundError`, sao lưu thất bại) | Bench v16 chỉ gồm các app đang cài trên cloud. Thử riêng `telephony`, `education`, `payments`, `chat`. Port `erp_ai`, `miyano_portal`, `miyano_pda`, `miyano_kho_tep` trước khi chuyển đổi |
| `erp_ai` tiếp tục tạo tuỳ biến DB hoặc sửa app khác trong lúc chuyển | Tạm dừng tính năng tự áp dụng thay đổi của `erp_ai` từ Phase 0 tới G3 |
| Python cần `sudo` để khởi động lại supervisor | Lên lịch cửa sổ bảo trì có người có quyền |

---

## 9. Câu hỏi cần chốt

| # | Câu hỏi | Ảnh hưởng |
|---|---|---|
| ~~Q1~~ | ~~Đã có production chạy dữ liệu thật chưa?~~ **Đã trả lời 30/11/2026:** có, trên cloud; DB cloud có cấu hình không nằm trong code | Đã chọn cách B; kiểm kê cloud đã chạy (mục 2.6) |
| Q9 | Cách lấy bản sao DB cloud về staging (ai làm, tần suất). *Đã rõ phần "ai đang tạo cấu hình tay" (mục 2.6)*; cần thống nhất với những người này về việc đóng băng | Điều kiện để bắt đầu Phase 0 |
| Q10 | App `chat` còn dùng không? Thay bằng Raven được không? | Có phải port `chat` lên v16 không |
| Q11 | Đẩy `miyano_kho_tep` lên GitHub ở đâu (hiện chỉ có file bundle trên server)? | Rủi ro mất mã nguồn; làm ở Phase 0, cần cho Phase 5 |
| Q12 | Báo cáo TT99: dùng bản trong code (`regional/report/*`) hay bản Query Report trên cloud? | Bỏ một bên, tránh hai số liệu khác nhau |
| Q13 | Tài khoản ngoài công ty (gmail) đang có quyền tuỳ biến: giữ hay thu hồi? | An toàn, và để việc đóng băng có hiệu lực |
| Q14 | `education` (đào tạo nội bộ) và `payments` có cần lên v16 không? | Phạm vi Phase 5 |
| ~~Q2~~ | ~~Tên app?~~ **Đã chốt 30/11/2026:** `miyano_erp`, tên hiển thị "Miyano ERP" | Tên package Python, đường dẫn hàm `miyano_erp.*` |
| Q3 | Đưa `hrms` vào phạm vi (luồng `hrms` ở Phase 3)? Đề xuất: **có**, vì không xử lý thì `hrms` chặn đường lên v16 | Thêm 2–3 tuần |
| Q4 | 5 app chỉ nằm trên đĩa local (`antmed_crm`, `normcore_dmktkt`, `norm_himedic`, `workflowcore`, `mvl_accounting`), cộng `assetcore`: có cần lên v16 không? *Kiểm kê cho thấy production không có app nào trong số này* | Mặc định không đưa lên bench v16; chỉ port app nào sắp đưa lên production |
| Q5 | Repo git: tên dự kiến `miyano_erp`. Còn mở: đặt ở tài khoản GitHub nào (cùng chỗ với `mvl26/erpnext`?) và ai được push | Hạ tầng Phase 0 |
| Q6 | Nâng MariaDB 11.8 trên máy hiện tại hay dựng máy mới cho v16? | Cách rollback ở Phase 5–6 |
| Q7 | Số tiền ngoại tệ (mua hàng bằng USD) có cần số lẻ không? | Chọn precision toàn hệ thống hay Property Setter từng trường |
| Q8 | Người phụ trách và thời hạn mong muốn | Ước lượng ở mục 7 |

---

## 10. Việc cần làm khi kế hoạch được duyệt

Làm trong Phase 0, trừ kiểm tra CI về diff core: bật từ G1.

- Sửa `CLAUDE.md`:
  - Bỏ nguyên tắc "sửa thẳng core".
  - Thêm "không sửa `erpnext`/`hrms`; mọi thứ vào app `miyano_erp`".
  - Chuyển ngoại lệ "kế toán VN ở core" sang app mới.
  - Viết lại quy tắc branding: runtime hiển thị Miyano, mã nguồn upstream giữ nguyên.
- Cập nhật path map trong `scripts/file_structure/gate.py` cho app mới.
- Thêm kiểm tra CI: `erpnext` và `hrms` không có diff so với tag upstream đã ghim (trừ `CORE_DEVIATIONS.md`).
- Cập nhật các tài liệu trong `docs/` đang ghi "sửa trực tiếp core" (ví dụ `ke-hoach-build-sinh-ma-vat-tu.md`).

---

## Phụ lục A — 48 file code core đã sửa, phân loại

Số trong ngoặc là số dòng thay đổi thật (không tính header, comment).

| Nhóm | File | Thay bằng |
|---|---|---|
| **Branding, telemetry, chữ hiển thị** | `public/js/help_links.js` (803), `setup/install.py` (29; footer email, navbar), `utilities/__init__.py` (18; bỏ `get_site_info`), `startup/__init__.py` (9; `product_name`), `public/js/utils.js` (8; link payments), `stock/reorder_item.py`, `portal/doctype/homepage/homepage.py`, `setup/utils.py`, `setup/demo.py` (telemetry), `stock/stock_ledger.py` (chữ thông báo), `templates/includes/footer/footer_powered.html` | Hook branding cộng bản dịch `vi.po` cho chuỗi `_()`. Phần telemetry chấp nhận bản gốc hoặc tắt bằng thiết lập |
| **Chú thích kiểu tự sinh theo JSON** | `assets/doctype/asset/asset.py`, `crm/doctype/lead/lead.py`, `projects/doctype/task/task.py`, `manufacturing/doctype/blanket_order/blanket_order.py`, `stock/doctype/batch/batch.py`, `stock/doctype/warehouse/warehouse.py`, `quality_management/…/quality_feedback_template_parameter.py`, `setup/doctype/transaction_deletion_record/transaction_deletion_record.py` | Tự hết khi JSON về bản gốc. Custom Field không cần chú thích kiểu |
| **Quy tắc sinh mã vật tư** | `stock/doctype/item/item.py` (14), `stock/doctype/item/item.js` (489), `setup/doctype/brand/brand.py` / `.js`, `setup/doctype/item_group/item_group.py` / `.js` / `_tree.js`, `stock/doctype/item_manufacturer/item_manufacturer.py`, `stock/doctype/stock_settings/stock_settings.py`, cộng file mới `stock/item_code_rule.py` | `extend_doctype_class`, `doctype_js`, `doctype_tree_js`, Property Setter `options` cho `item_naming_by` |
| **NCC mặc định ở Item Supplier** | `stock/doctype/item_supplier/item_supplier.py` (131), `controllers/buying_controller.py`, `stock/doctype/material_request/material_request.py`, `manufacturing/doctype/production_plan/production_plan.py`, `buying/report/supplier_quotation_comparison/supplier_quotation_comparison.py` | Xem 5.5 (thử đồng bộ ngược sang Item Default trước) |
| **RBAC và quyền** | `controllers/accounts_controller.py` (pricing guard, `ignore_permissions`), `accounts/deferred_revenue.py`, `accounts/doctype/payment_reconciliation/payment_reconciliation.py`, `accounts/utils.py` | Xem 5.5 |
| **Sửa lỗi core** | `accounts/party.py` (51) cộng `controllers/selling_controller.py` (16): chuỗi địa chỉ bị dựng lại mỗi lần lưu. `accounts/doctype/accounting_period/accounting_period.py`: truy cập khoá an toàn | Kiểm tra v16 đã sửa chưa. Nếu chưa: PR upstream, tạm thời vá hàm |
| **Gắn tính năng Miyano vào màn hình core** | `stock/doctype/batch/batch_dashboard.py`, `stock/doctype/purchase_receipt/purchase_receipt_dashboard.py`, `stock/doctype/delivery_note/delivery_note_dashboard.py`, `accounts/doctype/sales_invoice/sales_invoice_dashboard.py`, `stock/doctype/purchase_receipt/purchase_receipt.py` (thêm Batch Entry), `public/js/erpnext.bundle.js`, `setup/doctype/company/company.py` (147; tiền tệ mặc định theo quốc gia, thiết lập Supply Notification) | `override_doctype_dashboards`, `doc_events`, `extend_doctype_class`, `app_include_js` |
| **Contract dạng cây** | `crm/doctype/contract/contract.py` (29) cộng `contract.json` | Xem 5.5 |
| **Wiring** | `hooks.py` (181) | `miyano_erp/hooks.py` |

## Phụ lục B — File JSON và workspace

- **172 JSON DocType**: 521 lần `precision → 0`, 59 lần đổi `length`, 47 trường mới, nhãn tiếng Việt, một số `options` / `hidden` / `reqd` / `depends_on`.
- **Trường mới theo DocType** (điển hình): Contract (23), Item (9), Employee (4), Batch, Item Group, Item Supplier (2 mỗi cái), Stock Settings (1).
- **13 workspace chuẩn đã sửa**: accounting, stock, projects, crm, quality, buying, home, assets, manufacturing, support, payables, receivables, financial_reports.
- **26 file Miyano đã sửa không còn ở v16**: workspace payables / receivables, `advance_tax`, `tax_withheld_vouchers`, `bom_scrap_item`, `job_card_scrap_item`, `homepage.py`, cùng các file onboarding và form tour. Bỏ phần sửa, không port.
- **Mẫu thuế setup wizard**: `setup/setup_wizard/data/country_wise_tax.json` (258 dòng).

## Phụ lục C — Cách đo lại số liệu

```bash
# 1. Bản gốc để so (thư mục tạm, không đụng repo)
git clone --depth 1 --branch v15.83.0 https://github.com/frappe/erpnext /tmp/up/v15
git clone --depth 1 --branch v16.61.0 https://github.com/frappe/erpnext /tmp/up/v16

# 2. Ảnh chụp các file đang được git theo dõi ở HEAD
mkdir -p /tmp/up/cur && git -C apps/erpnext archive HEAD | tar -x -C /tmp/up/cur

# 3. Danh sách khác biệt
cd /tmp/up && git diff --no-index --name-status v15 cur

# 4. Với mỗi file sửa: diff -U0 -w, bỏ dòng có copyright/license/frappe/erpnext
#    -> file chỉ đổi header vs sửa thật. JSON so theo từng trường (bỏ modified/creation/owner).
# 5. Mức trùng với upstream: git diff --no-index --numstat v15/<file> v16/<file>
```

**Tuỳ biến DB** đo bằng `scripts/upgrade_v16/kiem_ke_site.py`. Script chỉ đọc: phiên DB `READ ONLY`, chặn `commit`, tự kiểm tra trước khi đọc. Nó đối chiếu với mã nguồn các app trên bench để biết cái nào do code tạo. Script từ chối ghi kết quả vào trong `apps/` hoặc `sites/`.

```bash
# Trên server cloud, từ thư mục bench
cd ~/frappe-bench
./env/bin/python ~/kiem_ke_site.py --site miyano --out ~/kiem_ke

# Trên máy local: chép kết quả về thư mục đã nằm trong .gitignore
scp 'mvl@<máy cloud>:kiem_ke/kiem_ke_miyano_*' docs/kiem_ke_cloud/
```

Muốn gửi kết quả ra ngoài thì thêm `--no-code` (chỉ xuất mã băm của script) và `--an-email` (che email).

## Phụ lục D — Nguồn về v16

- Frappe — Migrating to version 16: https://github.com/frappe/frappe/wiki/Migrating-to-version-16
- Frappe `pyproject.toml` (Python 3.14): https://raw.githubusercontent.com/frappe/frappe/version-16/pyproject.toml
- Frappe `package.json` (Node ≥ 24): https://raw.githubusercontent.com/frappe/frappe/version-16/package.json
- Hướng dẫn cài đặt (MariaDB 11.8): https://docs.frappe.io/framework/user/en/installation
- Điều hướng mới (sidebar): https://docs.frappe.io/framework/user/en/desk/navigation/migrating-to-the-new-navigation
- ERPNext — Item Wise Tax Details JSON → bảng con: https://github.com/frappe/erpnext/wiki/Item-Wise-Tax-Details:-JSON-%E2%86%92-Child-Table
- ERPNext — Migration guide v16 (không còn được cập nhật đầy đủ): https://github.com/frappe/erpnext/wiki/Migration-Guide-To-ERPNext-Version-16
- Bài v16.50: https://frappe.io/blog/product-updates/announcing-framework-erpnext-and-hrms-v1650
- Kinh nghiệm cộng đồng nâng v15 → v16: https://discuss.frappe.io/t/guide-to-upgrading-bench-frappe-and-erpnext-from-v15-to-v16-on-debian-12/159062
- Tách phiên bản CRM / Helpdesk theo v15 / v16: https://discuss.frappe.io/t/moving-frappe-crm-helpdesk-learning-to-v15-and-v16-specific-versions/165604
- Raven (hỗ trợ v15 và v16): https://github.com/frappe/raven
