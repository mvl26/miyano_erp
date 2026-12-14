# Báo cáo lỗi site miyano2 sau khi nâng lên v16

- **Ngày quét:** 10/12/2026 (19:26 – 21:00)
- **Site kiểm tra:** miyano2 (`http://miyano2:8001`), site thử nghiệm
- **Người thực hiện:** Claude, theo yêu cầu "rà tất cả các lỗi xảy ra trên site"
- **Phạm vi:** toàn bộ chức năng ERP + HRMS + hai app miyano_erp, miyano_hrm

## 1. Môi trường

| Thành phần | miyano2 (đã kiểm tra) | Site chính erp.miyano.com.vn |
|---|---|---|
| Frappe | 16.65.0 | 15.120 |
| ERPNext | 16.63.0 | 15.83 (bản fork Miyano) |
| HRMS | 16.60.3 | 15.51 |
| miyano_erp | nhánh `thu/v16` | — |
| miyano_hrm | nhánh `thu/v16` | — |

Ghi chú:

- Nhánh `thu/v16` chưa có trên GitHub nên chưa đọc được code của nhánh này. Mọi vị trí file và số dòng trong tài liệu này lấy theo nhánh **develop** (miyano_erp `bb1fdbf`, miyano_hrm `d9b9536`). Khi đối chiếu với `thu/v16`, số dòng có thể lệch.
- v16 dùng đường dẫn `/desk/...` thay cho `/app/...`. Link `/app/...` cũ vẫn tự chuyển hướng, không gây lỗi.
- Site chính không được đụng tới (chỉ đọc). Lúc 19:25 site chính đang ở chế độ bảo trì (503), nên đợt này không đối chiếu lại với site chính.

## 2. Phạm vi và cách quét

| Hạng mục | Số lượng | Cách kiểm tra |
|---|---|---|
| DocType (không tính bảng con) | 639 | Gọi danh sách, đếm, mở bản ghi, số liệu trên form, docinfo |
| Thanh lọc nhóm bên trái (group-by) | 557 doctype | Lọc theo người tạo, người được giao |
| Report | 302 report đang bật | Chạy qua API, sau đó mở lại trên giao diện |
| Number card | 144 | Tính giá trị |
| Chart | 124 | Lấy dữ liệu, kể cả chart nguồn Custom |
| Workspace | 50 | Tải trang, đối chiếu link tới doctype/report/page |
| Màn hình giao diện | 349 | Mở thật trên trình duyệt, bắt lỗi JS, lỗi server, popup |
| Ghi dữ liệu | 310 doctype | Sao chép một bản ghi, lưu, rồi xóa |
| Submit + hủy | 15 loại chứng từ | Tạo, submit, cancel trên dữ liệu thử |
| Code | Toàn bộ `.py`, `.js`, `.json` của hai app | Quét tĩnh theo quy tắc truy vấn mới của v16 |
| Error Log | Từ 16:30 ngày 10/12 | Gom nhóm theo lỗi |

## 3. Tổng hợp

| Nhóm | Số lỗi | Ghi chú |
|---|---|---|
| A. Code Miyano chưa tương thích v16 | 10 | Cần sửa code. 4 lỗi nghiêm trọng |
| B. Lỗi của Frappe/ERPNext/HRMS v16 | 6 | Không do code Miyano |
| C. Do dữ liệu, cấu hình riêng của miyano2 | 7 | Không phải lỗi code |
| D. Lỗ hổng logic có từ trước, không do v16 | 2 | Nên sửa cùng đợt |
| E. Dữ liệu thử còn sót | 6 bản ghi | Cần chạy lệnh trên server để dọn |

### Thứ tự ưu tiên sửa

1. **A-01 → A-04**: chấm công, bảng lương, nghỉ phép, Lead. Đây là các luồng hằng ngày, hỏng hoàn toàn trên v16.
2. **A-05, A-06**: lỗi hàm SQL dạng chuỗi (9 chỗ) và form Fast EInvoice không có nút.
3. **A-07, A-08**: hai report lỗi.
4. **A-09, A-10**: lỗi hiển thị nhỏ trên workspace.
5. **D-01, D-02**: logic Business Trip.

---

## 4. Nhóm A — Lỗi do code Miyano, cần sửa

### Quy tắc mới của v16 cần nhớ

Frappe v16 (`frappe/database/query.py`, hàm `_validate_select_field`) **không cho viết hàm SQL dạng chuỗi** trong `fields`. Các cách viết sau đều bị chặn:

```python
fields=["sum(base_grand_total) as total", "count(name) as cnt"]   # lỗi trên v16
frappe.db.get_value("Employee Checkin", filters, "min(time)")     # lỗi trên v16
```

Thông báo lỗi: `SQL functions are not allowed as strings in SELECT: ... Use dict syntax like {'COUNT': '*'} instead.`

Cách viết đúng trên v16 (dạng dict):

```python
fields=[{"SUM": "base_grand_total", "as": "total"}, {"COUNT": "name", "as": "cnt"}]
```

Nếu code phải chạy được trên **cả v15 (site chính) và v16**, nên dùng `frappe.qb`, vì nó chạy đúng trên cả hai bản:

```python
from frappe.query_builder.functions import Count, Sum, Min

A = frappe.qb.DocType("Attendance")
rows = (
    frappe.qb.from_(A)
    .select(A.employee, Sum(A.custom_lunch).as_("lunch"))
    .where(A.employee.isin(list(employees)))
    .where(A.attendance_date[start_date:end_date])
    .where(A.docstatus == 1)
    .groupby(A.employee)
).run(as_dict=True)
```

Với JavaScript cần chạy được trên cả hai bản:

```js
const v16 = parseInt(((frappe.boot.versions || {}).frappe || "15").split(".")[0]) >= 16;
const fields = v16
	? [{ SUM: cfg.amount, as: "total" }, { COUNT: "name", as: "cnt" }, "docstatus"]
	: [`sum(${cfg.amount}) as total`, "count(name) as cnt", "docstatus"];
```

Đã thử trực tiếp trên miyano2: `frappe.client.get_list` với dạng dict chạy đúng.

---

### A-01. Không tạo được bản ghi chấm công (Employee Checkin) — Nghiêm trọng

- **File:** `miyano_hrm/miyano_hrm/overrides/employee_checkin.py`, dòng 82–89
- **Lỗi:** `frappe.db.get_value("Employee Checkin", {...}, "min(time)")` bị v16 chặn vì là hàm SQL dạng chuỗi.
- **Ảnh hưởng:**
  - Mọi lần lưu Employee Checkin đều lỗi.
  - Nút Check-in / Check-out trên workspace Home và HR (block "Attendance" gọi `frappe.client.insert` tạo Employee Checkin) không dùng được.
  - Dữ liệu đồng bộ từ máy chấm công không ghi được.
  - Kéo theo: không có chấm công thì không tính được công, OT, ăn trưa, bảng lương.
- **Cách sửa gợi ý:** lấy giờ chấm sớm nhất theo cách chạy được cả v15 và v16:

```python
earliest = frappe.get_all(
	"Employee Checkin",
	filters={
		"employee": self.employee,
		"time": ["between", [f"{when.date()} 00:00:00", f"{when.date()} 23:59:59"]],
		"name": ["!=", self.name or ""],
	},
	fields=["time"],
	order_by="time asc",
	limit=1,
	pluck="time",
)
earliest = earliest[0] if earliest else None
return min(get_datetime(earliest), when) if earliest else when
```

### A-02. Không tạo được phiếu lương / Payroll — Nghiêm trọng

- **File:** `miyano_hrm/miyano_hrm/overrides/salary_slip.py`, dòng 45
- **Lỗi:** HRMS v16 gọi `get_working_days_details(..., lwp_days_corrected=...)`, nhưng hàm ghi đè `MiyanoSalarySlip.get_working_days_details(self, lwp=None, for_preview=0)` không nhận tham số này, nên báo `TypeError: unexpected keyword argument 'lwp_days_corrected'`.
- **Ảnh hưởng:** không tạo, không tính lại được Salary Slip; Payroll Entry tạo phiếu lương hàng loạt cũng lỗi.
- **Cách sửa gợi ý:**
  - Thêm tham số vào chữ ký hàm: `def get_working_days_details(self, lwp=None, for_preview=0, lwp_days_corrected=None, **kwargs):`
  - Đọc hàm gốc của HRMS v16 (`hrms/payroll/doctype/salary_slip/salary_slip.py`) xem `lwp_days_corrected` dùng để làm gì, rồi đưa phần logic tương ứng vào bản ghi đè của Miyano. Hàm ghi đè hiện **không gọi `super()`**, nên mọi thay đổi logic của v16 trong hàm này đều đang bị bỏ qua.

### A-03. 8 bản vá lõi của miyano_hrm không áp được — Nghiêm trọng

- **Nguồn:** Error Log `ihg278mvsl`, lúc 18:05 ngày 10/12 (khi migrate lên v16)
- **Các bản vá lỗi:**
  1. `api_get_holidays_for_calendar`
  2. `leave_application_get_holidays`
  3. `leave_application_add_holidays`
  4. `upload_attendance_get_data`
  5. `upload_attendance_get_holidays_for_employees` (doctype Upload Attendance đã bị bỏ ở v16)
  6. `employees_working_on_a_holiday_get_data`
  7. `employee_checkin_mark_attendance_and_link_log`
  8. `payroll_entry_create_salary_slips_for_employees`
- **Nguyên nhân:** các hàm gốc của HRMS mà bản vá thay thế đã đổi tên, đổi chữ ký hoặc bị xóa ở v16.
- **Ảnh hưởng đã thấy:**
  - Đơn nghỉ phép từ thứ Sáu 18/12 đến thứ Hai 21/12 bị tính **4 ngày** thay vì 2 (tính cả T7, CN), vì bản vá loại ngày nghỉ hằng tuần không chạy.
  - Lịch ngày lễ, báo cáo người làm ngày lễ, đánh dấu chấm công từ checkin và tạo phiếu lương hàng loạt chạy theo logic gốc HRMS, không theo quy định Miyano.
- **Cách sửa gợi ý:** viết lại từng bản vá theo code HRMS v16. Bỏ hai bản vá Upload Attendance (doctype không còn). Sau khi sửa, kiểm tra lại đơn nghỉ 18/12–21/12 phải ra 2 ngày.

### A-04. Không tạo được Lead — Nghiêm trọng

- **File:** `miyano_erp/miyano_erp/miyano_crm/lead.py`, dòng 42 (hàm `truoc_khi_tao`)
- **Lỗi:** `AttributeError: 'Lead' object has no attribute 'campaign_name'`. Trên v16, Lead không còn trường `campaign_name`. Dòng 27 chỉ gán giá trị khi tìm thấy Campaign theo UTM; nếu không, dòng 42 đọc `doc.campaign_name` sẽ lỗi.
- **Ảnh hưởng:** mọi Lead mới đều không lưu được: tạo tay trên form, từ form landing page, từ bot tư vấn, từ Meta Lead Ads.
- **Cách sửa gợi ý:**
  - Trước mắt: đổi thành `doc.get("campaign_name")` để không vỡ.
  - Về lâu dài: kiểm tra trường chiến dịch chuẩn của Lead trên v16 (có thể là trường UTM như `utm_campaign`) và chuyển logic gán chiến dịch sang trường đó, nếu không dữ liệu chiến dịch sẽ không được lưu.

### A-05. 9 chỗ dùng hàm SQL dạng chuỗi — Cao

| # | File | Dòng | Đoạn lỗi | Ảnh hưởng trên giao diện |
|---|---|---|---|---|
| 1 | `miyano_hrm/miyano_hrm/overrides/employee_checkin.py` | 87 | `"min(time)"` | Xem A-01 |
| 2 | `miyano_hrm/miyano_hrm/miyano_payroll/lunch.py` | 457 (hàm `lunch_days_map`) | `"sum(custom_lunch) as lunch"` | **Monthly Attendance Report** và trang **attendance-review** báo lỗi, không mở được |
| 3 | `miyano_hrm/miyano_hrm/miyano_timekeeping/rebuild_attendance_from_checkin.py` | 154 | `"count(name) as c"` | Chức năng dựng lại chấm công từ checkin lỗi |
| 4 | `miyano_erp/miyano_erp/public/js/miyano_buying_selling/sales_order_list.js` | 39 | `` `sum(${cfg.amount}) as total` ``, `"count(name) as cnt"` | Danh sách Sales Order báo lỗi ở dòng tổng tiền |
| 5 | `miyano_erp/miyano_erp/public/js/miyano_buying_selling/purchase_order_list.js` | 69 | như trên | Danh sách Purchase Order |
| 6 | `miyano_erp/miyano_erp/public/js/miyano_buying_selling/payment_entry_list.js` | 39 | như trên | Danh sách Payment Entry (đã thấy lỗi trên giao diện) |
| 7 | `miyano_erp/miyano_erp/contract_management/du_lieu/custom_html_block.json` | block "Dashboard quản trị hợp đồng" | `"sum(base_grand_total) as g"`, `"sum(outstanding_amount) as o"` | Mở workspace **Hợp đồng** hiện popup lỗi |
| 8 | `miyano_erp/miyano_erp/supply_notification/preview.py` | 250 (hàm `point_stats`) | `"count(name) as total"` | Thống kê điểm nhận thông báo cung ứng |
| 9 | `miyano_erp/miyano_erp/supply_notification/department_catalog.py` | 150 | `"count(name) as total"` | Danh mục theo khoa/phòng |

Lưu ý: block số 7 là dữ liệu (Custom HTML Block) do miyano_erp đẩy vào site. Sửa file JSON xong cần chạy lại bước cài đặt dữ liệu, hoặc sửa trực tiếp block trên site.

### A-06. Form Fast EInvoice Document không hiện nút thao tác — Cao

- **File:** `miyano_erp/miyano_erp/miyano_einvoice/doctype/fast_einvoice_document/fast_einvoice_document.js`, dòng 231 (hàm `render_validation`)
- **Lỗi:** `TypeError: Cannot read properties of undefined (reading 'find')`. Đoạn `frm.dashboard.wrapper.find(...)` lỗi vì v16 không còn `frm.dashboard.wrapper`.
- **Ảnh hưởng:** `render_validation` lỗi nên `render_buttons` phía sau không chạy. Đã kiểm trên FEI-2026-00003 (trạng thái "01 - Nháp"): form không có nút nghiệp vụ nào, chỉ còn nút Save, nên không thao tác được với Fast (gửi, kiểm tra…).
- **Cách sửa gợi ý:** đổi sang đối tượng có ở cả v15 và v16:

```js
frm.$wrapper.find("[data-fei-field]").on("click", function (event) { ... });
```

Đây là chỗ duy nhất trong hai app dùng `frm.dashboard.wrapper`.

### A-07. Report "khoản tạm ứng" báo "Report None not found" — Trung bình

- **File:** `miyano_hrm/miyano_hrm/miyano_hrm/seed_data/hr_reports.json`
- **Lỗi:** bản ghi report thiếu `"reference_report": "Employee Advance Summary"` (site chính có giá trị này).
- **Cách sửa:** thêm trường trên vào file seed và cập nhật lại report trên site.

### A-08. Report "Báo giá chưa chốt" lỗi "Unknown column 'q.workflow_state'" — Trung bình

- **File:** `miyano_erp/miyano_erp/miyano_reports/du_lieu/reports.json`, dòng 634
- **Lỗi:** câu truy vấn đọc `q.workflow_state` của Quotation. Cột này chỉ có khi site có Workflow cho Quotation; miyano_erp không tạo Workflow này (chính test `miyano_reports/tests/test_bao_cao.py:16` cũng ghi chú điều đó). miyano2 không có Workflow Báo giá nên report lỗi.
- **Cách sửa gợi ý (chọn một):**
  - Đóng gói Workflow Báo giá vào miyano_erp để site nào cài app cũng có; hoặc
  - Bỏ cột "Bước duyệt" khỏi truy vấn, hoặc chuyển report sang dạng Script Report và chỉ lấy cột này khi Quotation có trường `workflow_state`.

### A-09. Popup "Field not permitted in query: user" trên workspace Home và HR — Thấp

- **File:** `miyano_hrm/miyano_hrm/miyano_hrm/seed_data/hr_workspaces.json`, hai block:
  - "Biểu đồ chấm công của tôi" (dòng 3073), hàm `getEmployeeFromUser`
  - "Attendance" (dòng 3105), hàm `handleCheckAfterPhoto`
- **Lỗi:** sau khi tìm Employee theo `user_id` không thấy, code thử tiếp `frappe.db.get_value("Employee", { user: user }, ...)`. Employee không có trường `user`, v16 báo lỗi thay vì trả rỗng.
- **Ảnh hưởng:** chỉ gặp với tài khoản **không gắn hồ sơ nhân viên** (ví dụ Administrator, tài khoản quản trị). Nhân viên bình thường không thấy lỗi này.
- **Cách sửa:** xóa nhánh tìm theo `{ user: user }`, chỉ giữ `{ user_id: user }`.

### A-10. Workspace còn link tới mục không còn tồn tại — Thấp

Các workspace do hai app đẩy vào site còn link tới doctype, report, page đã bị bỏ ở v16 hoặc thuộc app chưa cài. Bấm vào sẽ báo "Not found". Workspace **Website** và **Calendar** báo lỗi ngay khi mở.

**File `miyano_erp/miyano_erp/miyano_workspace/du_lieu/workspaces.json`:**

| Workspace | Link lỗi |
|---|---|
| Buying | Report: Supplier-Wise Sales Analytics |
| CRM | DocType: Lead Source, Newsletter |
| Selling | DocType: Lead Source |
| Manufacturing | Report: BOM Stock Report |
| Projects | Report: Project Billing Summary |
| Tools | DocType: Newsletter |
| Users | Page: user-profile |
| Integrations | DocType: Dropbox Settings, S3 Backup Settings, Google Drive |
| Website | DocType: Blog Post, Blogger, Blog Category |
| Calendar, Education | DocType: Course Schedule, Program Enrollment, Student Attendance (app Education chưa cài trên miyano2, xem C-04) |

**File `miyano_hrm/miyano_hrm/miyano_hrm/seed_data/hr_workspaces.json`:**

| Workspace | Link lỗi |
|---|---|
| HR | DocType: Daily Work Summary Group · Page: team-updates · Report: Daily Work Summary Replies |
| Tổng quan | DocType: Daily Work Summary Group · Report: Daily Work Summary Replies |
| Employee Lifecycle | DocType: Daily Work Summary, Daily Work Summary Group · Report: Daily Work Summary Replies |
| Performance | DocType: Energy Point Rule, Energy Point Settings, Energy Point Log, Daily Work Summary, Daily Work Summary Group · Report: Daily Work Summary Replies |
| Recruitment | DocType: Interview Round |
| Shift & Attendance | DocType: Upload Attendance |
| Salary Payout | Report: Provident Fund Deductions, Professional Tax Deductions |

**Cách sửa:** xóa các link trên khỏi file seed, hoặc thay bằng chức năng tương đương trên v16.

---

## 5. Nhóm B — Lỗi của Frappe/ERPNext/HRMS v16 (không do code Miyano)

Các lỗi dưới đây nằm trong code gốc, xảy ra khi chạy với bộ lọc mặc định. Chỉ cần theo dõi bản cập nhật của Frappe/ERPNext/HRMS, hoặc ẩn report nếu Miyano không dùng.

| # | Chức năng | Lỗi |
|---|---|---|
| B-01 | Report Consolidated Trial Balance | `TypeError: cannot unpack non-iterable NoneType object` (consolidated_financial_statement.py:770) |
| B-02 | Report Deferred Revenue and Expense | `UnboundLocalError` |
| B-03 | Report Employee Birthday | `ValueError` |
| B-04 | Report Exponential Smoothing Forecasting | Lỗi khi chạy |
| B-05 | Report Incorrect Serial and Batch Bundle | `Unknown column 'from_date'` |
| B-06 | Form Employee Grade, phần số liệu liên kết (dashboard) | `TypeError: argument of type 'NoneType' is not a container` (frappe query.py:924), do cấu hình dashboard thiếu fieldname |

---

## 6. Nhóm C — Do dữ liệu, cấu hình riêng của miyano2 (không phải lỗi code)

| # | Hiện tượng | Nguyên nhân | Việc cần làm |
|---|---|---|---|
| C-01 | Khoảng 9 report của Miyano báo `KeyError: b'company'`: các report "Doanh thu & lợi nhuận gộp" (theo khách hàng, mặt hàng, nhóm hàng, tháng), "Chu kỳ đơn hàng – giao hàng đúng hạn", "Giao hàng đúng hạn theo tháng", "Đơn hàng chưa giao / chưa xuất hóa đơn", "Hóa đơn quá hạn thanh toán", "Trial Balance (Simple)" | Bộ lọc mặc định là công ty "Miyano", còn miyano2 đặt tên "Miyano2" | Không cần sửa code. Đã thử chọn công ty Miyano2: cả 9 report chạy đúng |
| C-02 | Report "Doi Chieu Tong Cong No" báo thiếu tài khoản | Công ty Miyano2 chưa có tài khoản 331 | Bổ sung tài khoản / Cài đặt đối chiếu công nợ |
| C-03 | Cây tài khoản TT99 trống | Chưa nạp dữ liệu | Nạp cây tài khoản TT99 |
| C-04 | Workspace Calendar báo "DocType Course Schedule not found" | App Education chưa cài trên miyano2 (`miyano_erp/hooks.py:128` còn gắn script cho Course Schedule) | Nếu site chính đang dùng Education cho mảng "Đào tạo nội bộ", cần cài app này trên miyano2 để kiểm tra phần đó |
| C-05 | Error Log "Stock Closing Entry Failed" (CBAL-00002) | Bị khóa chéo cơ sở dữ liệu (deadlock) khi migrate | Chạy lại kết sổ kho |
| C-06 | Report "_Test Report 1" lỗi "Must specify a Query to run"; có 9 công ty "_Test Company…" | Dữ liệu sinh ra từ một lần chạy test lúc 18:32 ngày 09/12 | Xóa dữ liệu test nếu không cần |
| C-07 | Các tác vụ định kỳ chưa được kiểm tra thực tế | Scheduler đang tắt (`enable_scheduler = 0`) | Bật scheduler trên miyano2 để thử, lưu ý các kênh gửi tin thật (Telegram, Zalo, email) trước khi bật |

---

## 7. Nhóm D — Lỗ hổng logic có từ trước (không do v16)

### D-01. Expense Claim mới ghi đè liên kết của chuyến công tác

- **File:** `miyano_hrm/miyano_hrm/miyano_business_trip/doctype/business_trip/business_trip.py`, hàm `link_claim_to_trip`, dòng 242–250
- **Hiện tượng:** mỗi Expense Claim mới (kể cả bản nháp sao chép) đều ghi đè trường `expense_claim` trên dòng người đi công tác của Business Trip, không kiểm tra dòng đó đã gắn với Expense Claim khác hay chưa.
- **Đã xảy ra trên miyano2:** dòng của HR-EMP-00005 trong CT-2026-00003 bị đổi từ HR-EXP-2026-00005 sang HR-EXP-2026-00006. Trường này được phép sửa sau submit nhưng không sửa ngược lại được qua giao diện.
- **Cách sửa gợi ý:** chỉ gán khi dòng còn trống hoặc đang trỏ tới chứng từ đã hủy; nếu dòng đã gắn với một Expense Claim còn hiệu lực thì báo lỗi.

### D-02. Hủy chuyến công tác không xóa chấm công "Công tác"

- **File:** cùng file trên, không có xử lý `on_cancel`
- **Hiện tượng:** hủy một Business Trip đã duyệt nhưng các bản ghi chấm công công tác đã sinh ra vẫn còn.
- **Cách sửa gợi ý:** thêm `on_cancel` để hủy chấm công do chuyến công tác tạo ra.

---

## 8. Những hiện tượng đã kiểm tra và loại khỏi danh sách lỗi

| Hiện tượng | Kết luận |
|---|---|
| Lỗi JS "removeChild … not a child of this node" ở workspace Selling, System, report Quyet Toan TNCN, So Cai | Chỉ xảy ra khi chuyển trang liên tục rất nhanh lúc quét. Mở lại từng trang: không lỗi |
| ResizeObserver trên form Contract | Cảnh báo vô hại của trình duyệt |
| Balance Sheet bị nhân đôi bộ lọc, báo "Filter missing" | Chỉ xảy ra sau khi mở liên tục hàng trăm report trong cùng một phiên. Mở mới: Balance Sheet 42 dòng, Profit and Loss 25 dòng, hiển thị đúng; mở P&L hay Custom Financial Statement trước rồi quay lại cũng đúng |
| Report báo "Filter missing" / "Please select month and year" khi chưa nhập bộ lọc | Đúng thiết kế |
| Report kho, mua hàng dạng truy vấn báo `KeyError` khi chạy qua API | Trên giao diện, bộ lọc được điền tự động nên chạy bình thường |
| Khoảng 115 lỗi khi sao chép bản ghi để thử ghi | Là các kiểm tra nghiệp vụ đúng thiết kế (trùng mã, vượt số lượng…) |
| Link `/app/...` trong code | v16 tự chuyển sang `/desk/...`, không lỗi |

### Các chức năng đã chạy đúng

- **Đọc dữ liệu:** 638/639 doctype đọc danh sách và mở bản ghi bình thường (lỗi duy nhất là B-06).
- **Thanh lọc nhóm:** group-by của 557 doctype không lỗi.
- **Ghi dữ liệu:** 200 doctype tạo và xóa thử thành công. Lỗi code duy nhất ở bước ghi là A-04 (Lead).
- **Number card, chart, workspace:** 144 number card, 124 chart, 50 workspace tải được (trừ các lỗi đã nêu).
- **Submit + hủy thành công:**
  - Bán hàng: Quotation, Sales Order, Delivery Note (tạo từ Sales Order).
  - Mua hàng: Material Request, Purchase Order, Purchase Receipt (tạo từ Purchase Order), Purchase Invoice.
  - Kế toán: Journal Entry, Payment Entry.
  - Nhân sự: Employee Advance, Leave Application, Expense Claim, Additional Salary, Leave Allocation.
- **Quy tắc riêng của Miyano vẫn hoạt động:**
  - Purchase Invoice bắt buộc đính kèm file mới cho submit.
  - Quy tắc hợp đồng.
  - Nhật ký gửi thông báo cung ứng (Sent / Skipped).

---

## 9. Nhóm E — Dữ liệu thử còn sót, cần dọn bằng lệnh trên server

Khi thử ghi dữ liệu bằng cách sao chép bản ghi, một số bản nháp đã vô tình trỏ lại liên kết của chứng từ gốc. Không sửa ngược được qua giao diện hay API thông thường.

| Bản ghi | Vấn đề |
|---|---|
| Expense Claim HR-EXP-2026-00006 (nháp) | Chiếm chỗ HR-EXP-2026-00005 trên dòng `7938e2cu33` (HR-EMP-00005) của Business Trip CT-2026-00003 |
| POS Invoice ACC-PSINV-2026-00002 (nháp) | Gói lô hàng `47883a8590648a9e1cc3` của hóa đơn gốc ACC-PSINV-2026-00001 bị trỏ sang bản nháp này |
| Subcontracting Receipt MAT-SCR-2026-00002 (nháp) | Gói lô hàng `6fde08d6eddec7169e4e` của phiếu gốc MAT-SCR-2026-00001 bị trỏ sang bản nháp này |
| Serial and Batch Bundle `bc10af7bee80249a8377` (nháp) | Gói mồ côi, gắn với Delivery Note MAT-DN-2026-00008 đã submit, không xóa được |
| Supply Notification Point "NTF-13 copy16" | Không xóa được do quy tắc điểm mặc định; đã tắt (`enabled = 0`) |
| Appointment APMT-Hà Minh Đức-0028 | Đã xóa xong |

Chạy đoạn sau trong `bench --site miyano2 console` để trả dữ liệu về như cũ:

```python
import frappe

sv = lambda dt, n, f, v: frappe.db.set_value(dt, n, f, v, update_modified=False)

# 1. Trả liên kết về chứng từ gốc
sv("Business Trip Traveler", "7938e2cu33", "expense_claim", "HR-EXP-2026-00005")
sv("Serial and Batch Bundle", "47883a8590648a9e1cc3", "voucher_no", "ACC-PSINV-2026-00001")
sv("Serial and Batch Bundle", "6fde08d6eddec7169e4e", "voucher_no", "MAT-SCR-2026-00001")

# 2. Gỡ gói lô hàng khỏi 2 bản nháp, rồi xóa các bản nháp
for t in ("POS Invoice Item", "Subcontracting Receipt Item", "Subcontracting Receipt Supplied Item"):
    for f in ("serial_and_batch_bundle", "rejected_serial_and_batch_bundle"):
        if frappe.db.has_column(t, f):
            frappe.db.sql(
                f"update `tab{t}` set `{f}`=NULL "
                "where parent in ('ACC-PSINV-2026-00002','MAT-SCR-2026-00002')"
            )
for dt, n in [
    ("Expense Claim", "HR-EXP-2026-00006"),
    ("POS Invoice", "ACC-PSINV-2026-00002"),
    ("Subcontracting Receipt", "MAT-SCR-2026-00002"),
]:
    frappe.delete_doc(dt, n)

# 3. Gói lô hàng nháp mồ côi: chỉ xóa khi không còn chỗ nào tham chiếu
b = "bc10af7bee80249a8377"
if not frappe.db.exists("Stock Ledger Entry", {"serial_and_batch_bundle": b}) and not frappe.db.exists(
    "Delivery Note Item", {"serial_and_batch_bundle": b}
):
    frappe.db.delete("Serial and Batch Entry", {"parent": b})
    frappe.db.delete("Serial and Batch Bundle", {"name": b})

frappe.db.commit()
```

Ngoài ra, các đợt thử trước còn để lại một số chứng từ đã hủy (Quotation SAL-QTN-2026-00005, Material Request MAT-MR-2026-00009, Purchase Order PUR-ORD-2026-00022, Sales Order SAL-ORD-2026-00012, Journal Entry ACC-JV-2026-00019, Payment Entry ACC-PAY-2026-00009, Purchase Receipt MAT-PRE-2026-00015, Delivery Note MAT-DN-2026-00009, Purchase Invoice ACC-PINV-2026-00011, Employee Advance HR-EAD-2026-00002, Leave Application HR-LAP-2026-00021, Expense Claim HR-EXP-2026-00007, Additional Salary HR-ADS-26-12-00017, Leave Allocation HR-LAL-2026-00078) và 2 email trong hàng đợi gửi nội bộ. Các bản ghi này không ảnh hưởng số liệu, có thể giữ làm dữ liệu thử.

---

## 10. Danh sách kiểm tra lại sau khi sửa

- [ ] Bấm Check-in / Check-out trên workspace HR: tạo được Employee Checkin (A-01)
- [ ] Tạo Salary Slip lẻ và Payroll Entry tạo phiếu lương hàng loạt (A-02)
- [ ] Error Log sau migrate không còn lỗi bản vá miyano_hrm; đơn nghỉ 18/12–21/12 tính 2 ngày (A-03)
- [ ] Tạo Lead trên form, có và không có UTM chiến dịch (A-04)
- [ ] Mở Monthly Attendance Report, trang attendance-review, workspace Hợp đồng; danh sách Sales Order, Purchase Order, Payment Entry hiện dòng tổng tiền (A-05)
- [ ] Mở Fast EInvoice Document nháp: hiện đủ nút thao tác (A-06)
- [ ] Mở report "khoản tạm ứng" và "Báo giá chưa chốt" (A-07, A-08)
- [ ] Đăng nhập Administrator mở Home, HR: không còn popup (A-09)
- [ ] Mở các workspace ở mục A-10: không còn link "Not found"
- [ ] Quét lại toàn bộ code hai app (ví dụ bằng `grep "sum(\|count(\|min(\|max("`) để chắc không còn hàm SQL dạng chuỗi trong `fields`, `get_value`, `order_by`, `group_by`
