# Lỗi của `miyano_hrm` khi lên v16

Gộp các lỗi thuộc code `miyano_hrm` từ hai nguồn:

- `docs/Bao_cao_loi_miyano2_v16_2026-12-10.md`: kiểm trên web site `miyano2` ngày 10/12/2026. Ghi là **[Web A-xx]**, **[Web D-xx]**.
- `docs/viec-sua-cho-v16.md`: rà code, so hàm lõi, chạy thử trên bench v16 ngày 11/12/2026. Ghi là **[Rà mục]**.

Lỗi của `miyano_erp` nằm ở `docs/loi-v16-miyano-erp.md`. Lưu ý: phần quyền trên các DocType nhân sự (Employee, Attendance, Leave Application, Salary Slip…) bị khoá trên v16 là do hook của `miyano_erp` (ERP-04), không phải của `miyano_hrm`.

**Nền đo:**

- Code `miyano_hrm` `d9b9536` (develop), cũng là bản đang chạy trên production.
- v16: frappe 16.65.0, erpnext 16.63.0, hrms 16.60.3.
- Production hiện nay: hrms v15.64.12. Cả 16 bản vá lõi của app khớp bản này.

## Tóm tắt

| Mã     | Lỗi                                                                      | Mức                        | Production v15 hiện nay              | Nguồn             |
| ------ | ------------------------------------------------------------------------ | -------------------------- | ------------------------------------ | ----------------- |
| HRM-01 | Property Setter `in_list_view` trên trường ảnh `verification_image`       | Trung bình                 | **Có**: lỗi khi cài app, khi lưu Customize Form | Rà A4 (N3) |
| HRM-02 | Không tạo được Employee Checkin                                          | **Nghiêm trọng, chặn v16** | Không                                | Web A-01          |
| HRM-03 | Không tạo được phiếu lương                                               | **Nghiêm trọng, chặn v16** | Không                                | Web A-02, Rà C1   |
| HRM-04 | Chấm công tự động theo ca hỏng                                           | **Nghiêm trọng, chặn v16** | Không                                | Rà C1             |
| HRM-05 | 8 bản vá lõi không áp: nghỉ phép tính cả T7, CN…                          | **Nghiêm trọng, chặn v16** | Không                                | Web A-03, Rà C2   |
| HRM-06 | 2 chỗ dùng hàm SQL dạng chuỗi (ăn trưa, dựng lại chấm công)               | Cao                        | Không                                | Web A-05          |
| HRM-07 | 5 phương thức chép hàm gốc mà hàm gốc đã đổi ở v16                        | Trung bình                 | Không                                | Rà C1             |
| HRM-08 | Report "khoản tạm ứng" báo "Report None not found"                       | Trung bình                 | Không                                | Web A-07          |
| HRM-09 | Popup "Field not permitted in query: user" trên workspace Home, HR        | Thấp                       | Không                                | Web A-09          |
| HRM-10 | Workspace còn link chết                                                  | Thấp                       | Không                                | Web A-10, Rà D4   |
| HRM-11 | Rà rộng theo bảng 5.2                                                    | Tuỳ mục                    | Không                                | Rà E              |
| HRM-12 | `pyproject.toml`, CI v16, `CLAUDE.md`                                     | Chặn CI v16                | Không                                | Rà F              |
| HRM-13 | Business Trip: Expense Claim mới ghi đè liên kết; huỷ chuyến không huỷ chấm công | Không do v16        | **Có** (lỗi có từ trước)             | Web D-01, D-02    |

### Thứ tự sửa

1. **Ngay, bản phát hành v15:** HRM-01. HRM-13 nên làm cùng đợt.
2. **Chặn v16:** HRM-02, HRM-03, HRM-04, HRM-05. Đây là chấm công, lương, nghỉ phép, các luồng chạy hằng ngày.
3. **Cao:** HRM-06.
4. Phần còn lại, rồi HRM-11, HRM-12.

**Một nhánh hay hai.** Bản vá lõi (`core_patches.py`) hiện chỉ nhận một mã băm (`sha256: str`) và một bộ đoạn neo, mà trên v16 nhiều đoạn neo đã đổi. Đề xuất nhánh `version-16` riêng (`chuan-bi-nang-cap-v16.md` mục 5.3). Nếu giữ một nhánh chạy cả v15 lẫn v16 thì mỗi bản vá phải nhận nhiều cặp (mã băm, đoạn neo). Cách sửa HRM-02, HRM-04, HRM-06, HRM-09 ghi dưới đây chạy được trên cả hai bản.

### Quy tắc v16: không viết hàm SQL dạng chuỗi

Frappe v16 (`frappe/database/query.py`, `_validate_select_field`) chặn hàm SQL viết thành chuỗi trong `fields` và trong `get_value`:

```python
frappe.db.get_value("Employee Checkin", filters, "min(time)")     # lỗi trên v16
fields=["employee", "sum(custom_lunch) as lunch"]                 # lỗi trên v16
```

Thông báo: `SQL functions are not allowed as strings in SELECT: ... Use dict syntax like {'COUNT': '*'} instead.`

- Chỉ chạy trên v16: `fields=[{"SUM": "custom_lunch", "as": "lunch"}]`.
- Chạy cả v15 lẫn v16: dùng `frappe.qb`:

  ```python
  from frappe.query_builder.functions import Sum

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

---

## 1. Đang ảnh hưởng production v15

### HRM-01. Property Setter `in_list_view` trên trường ảnh (N3)

- **File:** `miyano_hrm/miyano_hrm/seed_data/hr_customizations.json`, khoảng dòng 438–444: Property Setter `Employee Checkin` / `verification_image` / `in_list_view` = 1. Trường `verification_image` là `Attach Image` (`fixtures/custom_field.json`).
- **Lỗi:** Frappe cấm `In List View` với kiểu `Attach Image`.
- **Ảnh hưởng:**
  - Production ngày 10/12/2026: `install-app miyano_hrm` báo `'In List View' not allowed for type Attach Image in row 5` ở bước `sync_fixtures`.
  - Lưu Customize Form hay một Custom Field của Employee Checkin cũng báo lỗi này (`docs/cho-nguoi-dung.md` N3).
- **Cách sửa:**
  - Bỏ Property Setter đó khỏi dữ liệu gieo, hoặc đặt về 0.
  - Bản ghi đang có trên production thì gỡ bằng một patch của app, không sửa tay trên site.
  - List View Settings ở dòng 592 cùng file có cột `verification_image`: giữ hay bỏ do người phụ trách HR quyết định.

---

## 2. Chặn lên v16

### HRM-02. Không tạo được Employee Checkin

- **File:** `miyano_hrm/overrides/employee_checkin.py`, hàm `first_punch_of_day`, dòng 80–89.
- **Lỗi:** `frappe.db.get_value("Employee Checkin", {...}, "min(time)")` bị v16 chặn vì là hàm SQL dạng chuỗi.
- **Ảnh hưởng:**
  - Mọi lần lưu Employee Checkin đều lỗi.
  - Nút Check-in / Check-out trên workspace Home và HR (block "Attendance" gọi `frappe.client.insert`) không dùng được.
  - Dữ liệu đồng bộ từ máy chấm công không ghi được.
  - Kéo theo: không có chấm công thì không tính được công, OT, ăn trưa, lương.
- **Cách sửa (chạy cả v15 lẫn v16):**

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

### HRM-03. Không tạo được phiếu lương

- **File:** `miyano_hrm/overrides/salary_slip.py:45`, `MiyanoSalarySlip.get_working_days_details(self, lwp=None, for_preview=0)`.
- **Lỗi:**
  - hrms v16 `SalarySlip.process_salary_structure` (`salary_slip.py:2367`) gọi `get_working_days_details(for_preview=..., lwp_days_corrected=...)`.
  - `make_salary_slip` gọi hàm đó (`salary_structure.py:390`).
  - Kết quả: `TypeError: MiyanoSalarySlip.get_working_days_details() got an unexpected keyword argument 'lwp_days_corrected'`. Đã chạy thử trên bench v16 và ra đúng lỗi này.
- **Ảnh hưởng:** không tạo, không tính lại được Salary Slip; Payroll Entry tạo phiếu hàng loạt lỗi; báo cáo Income Tax Computation lỗi.
- **Cách sửa:**
  - Thêm tham số: `def get_working_days_details(self, lwp=None, for_preview=0, lwp_days_corrected=None, **kwargs):`.
  - Hàm Miyano dài 91 dòng, **chép** hàm gốc, không gọi `super()`. Phải đọc hàm gốc v16 (`hrms/payroll/doctype/salary_slip/salary_slip.py`) để đưa phần xử lý `lwp_days_corrected` vào. Chỉ thêm tham số mà bỏ qua nó thì hết lỗi, nhưng sai số ngày nghỉ không lương đã chỉnh.

### HRM-04. Chấm công tự động theo ca hỏng

- **File:** `miyano_hrm/overrides/shift_type.py:55`, `MiyanoShiftType.get_attendance(self, logs)`.
- **Lỗi:**
  - hrms v16 `ShiftType.process_auto_attendance` (`shift_type.py:173`) gọi `self.get_attendance(logs, working_hours_threshold_for_absent, working_hours_threshold_for_half_day)`.
  - Kết quả: `TypeError: MiyanoShiftType.get_attendance() takes 2 positional arguments but 4 were given`. Đã chạy thử trên bench v16 và ra đúng lỗi này.
  - Báo cáo web không gặp vì scheduler của `miyano2` đang tắt.
- **Ảnh hưởng:** job chấm công tự động theo ca không tạo được Attendance từ checkin.
- **Cách sửa (chạy cả v15 lẫn v16):** hàm này gọi `super()`, chỉ cần nhận thêm tham số và chuyển xuống:

  ```python
  def get_attendance(self, logs, *args, **kwargs):
      result = super().get_attendance(logs, *args, **kwargs)
  ```

  v16 chia đôi hai ngưỡng giờ khi là nửa ngày lễ (`shift_type.py:160-162`). Luật miễn chấm công của Miyano chạy sau `super()` nên không vướng, nhưng phải test.

### HRM-05. 8 bản vá lõi không áp được

- **File:** `miyano_hrm/core_patches.py`.
- **Lỗi:** Error Log `ihg278mvsl` lúc 18:05 ngày 10/12, khi migrate `miyano2` lên v16. Chi tiết từng bản:

| Bản vá                                            | Hàm gốc (hrms)                                         | Neo v16 | Mã băm v16 |
| ------------------------------------------------- | ------------------------------------------------------ | ------- | ---------- |
| `api_get_holidays_for_calendar`                   | `api/__init__.py` `get_holidays_for_calendar`          | [0]     | `b102d87ef0fff09f0f47b7e357c50448fad645d4cb866c130c8acba8f1d2599d` |
| `leave_application_get_holidays`                  | `leave_application.py` `get_holidays`                  | [0]     | `22ccfc2343bce50655f8c36724d879a43d6cefaa4f0a7e899067917c65106262` |
| `leave_application_add_holidays`                  | `leave_application.py` `add_holidays`                  | [0]     | `d09dc14b0acbe6db23f7989064a3ee16f0d3dcc1bb37b2c478fe19a6ab9ba993` |
| `employees_working_on_a_holiday_get_data`         | report `employees_working_on_a_holiday` `get_data`     | [0]     | `27f6decc793eb579250f4e21267f3fe406b419d36a95d8fca12780ab353749ee` |
| `employee_checkin_mark_attendance_and_link_log`   | `employee_checkin.py` `mark_attendance_and_link_log`   | [0,0]   | `8ff6b6599e1763798817fe4299a5624f3907b8ea39a11e5c7636253ba75ff188` |
| `payroll_entry_create_salary_slips_for_employees` | `payroll_entry.py` `create_salary_slips_for_employees` | [0]     | `0a0e39a261d1bf7e49e9d5f611c444f201251a514da4f097dadcd4ea34d3eadb` |
| `upload_attendance_get_data`                      | `upload_attendance.py` `get_data`                      | —       | **module bị xoá** |
| `upload_attendance_get_holidays_for_employees`    | `upload_attendance.py` `get_holidays_for_employees`    | —       | **module bị xoá** |

"Neo" là số lần mỗi đoạn neo có trong hàm v16, cần đúng 1. Chỉ dùng mã băm v16 **sau khi** đã đọc lại hàm và sửa đoạn neo.

- **Ảnh hưởng đã thấy trên web:**
  - Đơn nghỉ phép từ thứ Sáu 18/12 đến thứ Hai 21/12 bị tính **4 ngày** thay vì 2, vì bản vá loại ngày nghỉ hằng tuần không chạy.
  - Lịch ngày lễ, báo cáo người làm ngày lễ, đánh dấu chấm công từ checkin, tạo phiếu lương hàng loạt chạy theo logic gốc hrms, không theo quy định Miyano.
- **Cách sửa:**
  - Viết lại 6 bản vá theo code hrms v16.
  - hrms v16 bỏ Upload Attendance: bỏ hai bản vá, cùng link Upload Attendance trong workspace (HRM-10). Muốn nhập chấm công từ file thì dùng Data Import của Attendance.
  - Khớp sẵn trên v16, không phải làm gì: `attendance_add_holidays`, `employees_working_on_a_holiday_get_columns`, `employee_checkin_get_existing_half_day_attendance`, `monthly_attendance_sheet_get_columns`, `monthly_attendance_sheet_execute`, `payroll_entry_get_filtered_employees`, `payroll_entry_remove_payrolled_employees`, `income_tax_deductions_execute`.
- **Kiểm:** Error Log sau migrate không còn "miyano_hrm: bản vá lõi không áp được trên hrms đang cài"; đơn nghỉ 18/12–21/12 tính 2 ngày.

---

## 3. Mức cao

### HRM-06. 2 chỗ còn lại dùng hàm SQL dạng chuỗi

Không tính chỗ của HRM-02. Đã quét lại cả `.py`, `.js`, `.json` của app ngày 11/12: ngoài 3 chỗ này (kể cả HRM-02) không còn chỗ nào.

| File                                                        | Dòng                    | Đoạn lỗi                       | Ảnh hưởng                                                              |
| ----------------------------------------------------------- | ----------------------- | ------------------------------ | ---------------------------------------------------------------------- |
| `miyano_hrm/miyano_payroll/lunch.py`                         | 457 (`lunch_days_map`)  | `"sum(custom_lunch) as lunch"` | **Monthly Attendance Report** và trang **attendance-review** không mở được |
| `miyano_hrm/miyano_timekeeping/rebuild_attendance_from_checkin.py` | 154              | `"count(name) as c"`           | Chức năng dựng lại chấm công từ checkin lỗi                            |

Cách sửa: xem "Quy tắc v16" ở đầu file. Đoạn `frappe.qb` ở đó viết sẵn cho `lunch.py`.

---

## 4. Mức trung bình

### HRM-07. 5 phương thức chép hàm gốc mà hàm gốc đã đổi ở v16

So hrms v15.64.12 với v16.60.3. Các phương thức dưới đây chép hàm gốc, không gọi `super()`. Chạy không lỗi, nhưng thiếu phần v16 thêm vào hàm gốc. Phải so lại từng hàm:

| Lớp (`miyano_hrm/overrides/`)             | Phương thức                                                  |
| ----------------------------------------- | ------------------------------------------------------------ |
| `salary_slip.py` `MiyanoSalarySlip`       | `get_holidays_for_employee`, `add_additional_salary_components` (và `get_working_days_details`, HRM-03) |
| `shift_type.py` `MiyanoShiftType`         | `get_dates_for_attendance`, `should_mark_attendance`         |
| `leave_application.py` `MiyanoLeaveApplication` | `validate_attendance`                                  |

- Không có phương thức ghi đè nào mà v16 đã bỏ hẳn khỏi lớp gốc.
- Các lớp còn lại có hàm gốc không đổi ở v16: `Attendance`, `Employee Checkin`, `Shift Location`, `Attendance Request`, `Payroll Entry`, `Payroll Settings`, `Employee Onboarding`, `Employee Separation`.

### HRM-08. Report "khoản tạm ứng" báo "Report None not found"

- **File:** `miyano_hrm/miyano_hrm/seed_data/hr_reports.json` (report `khoản tạm ứng`, dòng 3).
- **Lỗi:** bản ghi report thiếu `"reference_report": "Employee Advance Summary"`. Site chính có giá trị này.
- **Cách sửa:** thêm trường đó vào file seed. Cập nhật report trên site qua bước cài đặt dữ liệu của app, không sửa tay.

---

## 5. Mức thấp

### HRM-09. Popup "Field not permitted in query: user" trên workspace Home và HR

- **File:** `miyano_hrm/miyano_hrm/seed_data/hr_workspaces.json`, hai block:
  - "Biểu đồ chấm công của tôi" (dòng 3073), hàm `getEmployeeFromUser`;
  - "Attendance" (dòng 3105), hàm `handleCheckAfterPhoto`.
- **Lỗi:** tìm Employee theo `user_id` không thấy thì code thử `frappe.db.get_value("Employee", { user: user }, ...)`. Employee không có trường `user`: v15 trả rỗng, v16 báo lỗi.
- **Ảnh hưởng:** chỉ gặp với tài khoản không gắn hồ sơ nhân viên, như Administrator.
- **Cách sửa (chạy cả v15 lẫn v16):** xoá nhánh tìm theo `{ user: user }`, chỉ giữ `{ user_id: user }`.

### HRM-10. Workspace còn link chết

- **File:** `miyano_hrm/miyano_hrm/seed_data/hr_workspaces.json`. Bấm vào link báo "Not found".

| Workspace          | Link lỗi                                                                                                                |
| ------------------ | ----------------------------------------------------------------------------------------------------------------------- |
| HR                 | DocType: Daily Work Summary Group. Page: team-updates. Report: Daily Work Summary Replies                               |
| Tổng quan          | DocType: Daily Work Summary Group. Report: Daily Work Summary Replies                                                   |
| Employee Lifecycle | DocType: Daily Work Summary, Daily Work Summary Group. Report: Daily Work Summary Replies                                |
| Performance        | DocType: Energy Point Rule, Energy Point Settings, Energy Point Log, Daily Work Summary, Daily Work Summary Group. Report: Daily Work Summary Replies |
| Recruitment        | DocType: Interview Round                                                                                                |
| Shift & Attendance | DocType: Upload Attendance                                                                                              |
| Salary Payout      | Report: Provident Fund Deductions, Professional Tax Deductions                                                          |

Cách sửa: bỏ các link khỏi file seed, hoặc thay bằng chức năng tương đương trên v16. Ma trận RBAC của `miyano_erp` cũng còn các DocType này (ERP-12).

---

## 6. Rà rộng và hạ tầng

### HRM-11. Rà theo bảng 5.2 của `chuan-bi-nang-cap-v16.md`

Số đo lại trên `d9b9536`, không tính `tests/` trừ dòng ghi "kể cả test":

| Việc                                                    | Đo được                                                                                                   | Ghi chú                                                         |
| ------------------------------------------------------- | --------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------- |
| `frappe.db.commit()`: v16 cấm trong doc hook             | 2 chỗ: `miyano_hrm/db_utils.py:19` (`commit_unless_test`, cho công cụ chạy ngoài request), `miyano_timekeeping/attendance_exempt.py:345` (job `process_exempt_employees`) | Không nằm trong doc hook                                        |
| Thứ tự mặc định đổi từ `modified` sang `creation`       | 142 lệnh `get_all` / `get_list`                                                                           | Chỗ cần "bản ghi mới nhất" phải ghi rõ `order_by`. Sai mà không báo lỗi |
| URL `/app/` ghi cứng                                     | 6 chỗ                                                                                                     | `/app/...` tự chuyển sang `/desk/...`: ưu tiên thấp             |
| `override_doctype_class`                                 | 10 lớp                                                                                                    | Đã rà: HRM-03, HRM-04, HRM-07                                   |
| `frappe.flags.in_test` → `frappe.in_test` (kể cả test)   | 11                                                                                                        | Chỉ làm trên nhánh v16                                          |
| `FrappeTestCase` (kể cả test)                            | 324                                                                                                       | Còn chạy ở v16, bỏ ở v17                                        |
| Bản dịch `.csv` → `.po`                                  | `translations/vi.csv`                                                                                     | `bench migrate-csv-to-po`, làm được trên v15                    |

### HRM-12. `pyproject.toml`, CI v16, `CLAUDE.md`

- `pyproject.toml`:
  - Hiện là `requires-python = ">=3.10"`, đổi thành `>=3.14`.
  - Khai `[tool.bench.frappe-dependencies]`: frappe, erpnext, hrms theo dải v16.
- CI: đang chạy Python 3.12, MariaDB 10.6, Node 18, frappe v15.129.0, erpnext v15.128.0, hrms v15.64.12. Đổi sang Python 3.14, Node 24, MariaDB 11.8, cùng bộ frappe/erpnext/hrms v16.
- `CLAUDE.md`:
  - Bảng phiên bản.
  - Đường dẫn production là `/home/mvl/frappe-bench`, user `mvl`.
  - Hai bench trên máy dev đã lên v16.

---

## 7. Không do v16

### HRM-13. Business Trip

Lỗi logic có từ trước, nên sửa cùng đợt.

**Expense Claim mới ghi đè liên kết của chuyến công tác** [Web D-01]

- **File:** `miyano_hrm/miyano_business_trip/doctype/business_trip/business_trip.py`, hàm `link_claim_to_trip`, dòng 242–250.
- **Hiện tượng:** mỗi Expense Claim mới, kể cả bản nháp sao chép, ghi đè trường `expense_claim` trên dòng người đi công tác của Business Trip, không kiểm dòng đó đã gắn Expense Claim khác chưa.
- **Đã xảy ra trên `miyano2`:**
  - Dòng của HR-EMP-00005 trong CT-2026-00003 bị đổi từ HR-EXP-2026-00005 sang HR-EXP-2026-00006.
  - Trường này sửa được sau submit, nhưng không sửa ngược lại được qua giao diện.
- **Cách sửa:** chỉ gán khi dòng còn trống hoặc đang trỏ tới chứng từ đã huỷ. Dòng đã gắn với một Expense Claim còn hiệu lực thì báo lỗi.

**Huỷ chuyến công tác không xoá chấm công "Công tác"** [Web D-02]

- **File:** cùng file trên, không có xử lý `on_cancel`.
- **Hiện tượng:** huỷ một Business Trip đã duyệt nhưng các bản ghi chấm công công tác đã sinh vẫn còn.
- **Cách sửa:** thêm `on_cancel` để huỷ chấm công do chuyến công tác tạo.

---

## 8. Kiểm sau khi sửa

Chạy trên site thử, không chạy test trên `miyano2` khi chưa đồng ý. `bench console` không qua `before_request`: gọi `apply()` như dưới đây.

**Bản vá lõi** (HRM-05):

```python
# bench --site <site> console < kiem.py
import miyano_hrm.core_patches as cp
cp.apply()
print("KQ không vá:", sorted(cp.FAILED) or "không có")
```

**Tham số ghi đè** (HRM-03, HRM-04), không ghi gì vào DB:

```python
import frappe
for dt, m, args, kw in [("Salary Slip", "get_working_days_details", (), {"for_preview": 0, "lwp_days_corrected": None}),
                        ("Shift Type", "get_attendance", ([], 0, 0), {})]:
    d = frappe.new_doc(dt)
    try:
        getattr(d, m)(*args, **kw); print("KQ", dt, m, "chạy được")
    except TypeError as e:
        print("KQ", dt, m, "TypeError:", e)
    except Exception as e:
        print("KQ", dt, m, "qua bước nhận tham số, lỗi sau đó:", type(e).__name__)
frappe.db.rollback()
```

Đạt khi không còn dòng `TypeError`. Lỗi khác sau bước nhận tham số là bình thường, vì chứng từ rỗng.

**Danh sách bấm thử trên giao diện:**

- [ ] Lưu Customize Form của Employee Checkin không báo lỗi `Attach Image` (HRM-01)
- [ ] Bấm Check-in / Check-out trên workspace HR: tạo được Employee Checkin (HRM-02)
- [ ] Tạo Salary Slip lẻ và Payroll Entry tạo phiếu hàng loạt; số ngày nghỉ không lương đúng (HRM-03)
- [ ] Bật scheduler trên site thử (tắt các kênh gửi tin thật trước), chạy chấm công tự động theo ca (HRM-04)
- [ ] Error Log sau migrate không còn lỗi bản vá `miyano_hrm`; đơn nghỉ 18/12–21/12 tính 2 ngày (HRM-05)
- [ ] Mở Monthly Attendance Report và trang attendance-review (HRM-06)
- [ ] Mở report "khoản tạm ứng" (HRM-08)
- [ ] Đăng nhập Administrator mở Home, HR: không còn popup (HRM-09)
- [ ] Mở các workspace ở HRM-10: không còn link "Not found"
- [ ] Tạo hai Expense Claim cho cùng một dòng công tác: dòng thứ hai bị chặn; huỷ Business Trip thì chấm công công tác bị huỷ (HRM-13)
