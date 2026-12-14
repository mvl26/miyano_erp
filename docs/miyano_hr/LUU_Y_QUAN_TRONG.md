# Miyano HR (phần nhân sự của Miyano) — lưu ý khi triển khai

Lấy từ bản xuất site chính ngày 04/12/2026.

**Đã chuyển hết sang `miyano_hrm` (10/12/2026, spec tách hrms mục 5.9).** Module `Miyano HR` không còn ở `miyano_erp`:
`modules.txt`, thư mục `miyano_hr/`, hai hook `setup.after_install` / `after_migrate`, hai patch `tat_script_cu`,
`gieo_lan_dau` và các test của module đều đã gỡ. Mọi bản ghi mang module `Miyano HR` nay mang module `Miyano HRM`
(`miyano_hrm/miyano_hrm/hr_module_move.py`, chạy ở `before_install` và `before_migrate`). Bốn trường Employee
(số người phụ thuộc, lương đóng BHXH, mã chính sách BHXH, mã số thuế) và hai Property Setter Employee (`autoname`,
tình trạng hôn nhân) của `miyano_core` cũng sang `miyano_hrm`. Tài liệu này giữ lại làm lịch sử; chỗ ghi `setup.py`,
`du_lieu/tuy_bien.json`, `tests/` ở dưới nay là:

- `setup.py` thành `miyano_hrm/miyano_hrm/hr_customizations.py`;
- `du_lieu/tuy_bien.json` thành `miyano_hrm/miyano_hrm/seed_data/hr_customizations.json` (bỏ
  `Attendance Request-custom_approver`, vì fixtures của `miyano_hrm` là chủ);
- test thành `miyano_hrm/miyano_hrm/tests/test_hr_customizations.py`, `test_hr_print_formats.py`;
- hàm `dam_bao_cau_truc`, `dam_bao_property_setter`, `gieo_list_view_settings`, `gieo_mau_in`, `gieo_du_lieu` thành
  `ensure_structure`, `ensure_property_setters`, `seed_list_view_settings`, `seed_print_formats`, `seed_initial_data`.

**Ràng buộc nhánh (10/12/2026):** `miyano_erp` và `miyano_hrm` phải lên production trong **cùng một lần `migrate`**
(spec tách hrms mục 5.5, 5.7; `docs/cho-nguoi-dung.md` mục N15 của `miyano_hrm`). Lên trước thì mất luật: Server Script
đã tắt mà code chưa có ở `miyano_hrm`. Lên sau thì code chạy ở cả hai app.

| Nội dung | Trên site chính | Nay ở đâu |
|---|---|---|
| Hợp đồng lao động | DocType tạo tay "Employment Contract" (module HR) | `doctype/employment_contract/` (JSON; controller không có logic) |
| Kiểm tra và tính trạng thái khi lưu | HĐLĐ - Kiểm tra và trạng thái | `miyano_hrm`: `miyano_hrm/hop_dong_lao_dong.kiem_tra_va_trang_thai` |
| Ngày hết hạn hợp đồng trên hồ sơ nhân viên | HĐLĐ - Cập nhật hồ sơ nhân viên | `miyano_hrm`: `miyano_hrm/hop_dong_lao_dong.cap_nhat_ho_so_nhan_vien` |
| Cập nhật trạng thái và nhắc hết hạn, 07:05 hằng ngày | HĐLĐ - Trạng thái và nhắc hết hạn hằng ngày | `miyano_hrm`: `miyano_hrm/hop_dong_lao_dong.trang_thai_va_nhac_het_han` |
| Người duyệt mặc định của yêu cầu chấm công | Yêu cầu chấm công - Người duyệt mặc định ‹tên người› | `miyano_hrm`: `miyano_timekeeping/attendance_request_miyano.set_default_approver` (gộp với luật quản lý trực tiếp của hrms đã sửa) |
| Dữ liệu cho lưới "Lịch tháng dạng lưới" | API `mg_lich_thang` | `miyano_hrm`: `miyano_hrm/lich_thang.mg_lich_thang` (giữ nguyên tên gọi cũ) |
| Nút tạo Employee Advance / Expense Claim trên Travel Request; độ rộng cột danh sách Expense Claim | 2 Client Script | `miyano_hrm`: `public/js/travel_request.js`, `public/js/expense_claim_list.js` |
| Vai trò "HĐLĐ - Xem lương"; trường "Người duyệt" (Attendance Request), "Trưởng bộ phận" (Department) | Role, Custom Field | `miyano_hrm`: `hr_customizations.ensure_structure` (tạo khi thiếu) |
| Khối HTML "Lịch tháng dạng lưới", mẫu in "HĐLĐ Miyano" | Custom HTML Block, Print Format | `miyano_hrm`: `seed_data/hr_customizations.json` (gieo khi site chưa có) |

Cả năm Server Script này chạy được trong sandbox của Frappe (khác ba script hỏng ở các module
Mua bán, Helpdesk, Hành chính), nên cả năm đều được nối như site chính.

## Điều cần biết

1. **Phụ thuộc app hrms.** Attendance Request, Travel Request, Expense Claim, nghỉ phép, chấm
   công, ca làm là của hrms. "Employment Contract" nay thuộc `miyano_hrm` (từ 10/12/2026) và cần
   hrms: site không cài `miyano_hrm` thì không có DocType này.
2. **Giá trị viết cứng giữ nguyên như script gốc** (nay ở `miyano_hrm`): người duyệt chấm công mặc
   định (một địa chỉ email) và mốc áp dụng 25/10/2026; bộ phận "Ban lãnh đạo - M" của lịch tháng;
   vai trò nhận nhắc "HĐLĐ - Xem lương".
3. **Phần lương trên hợp đồng ở mức quyền 1**: chỉ vai trò "HĐLĐ - Xem lương" có dòng quyền
   mức 1, như site chính. "Employment Contract" được khai `keep_standard` trong ma trận RBAC
   (`access/permissions/matrix/doctypes_hrms.json`) để giữ nguyên các dòng quyền đó.
4. **Nhật ký nhắc** dùng DocType "Contract Reminder Log" của module Contract Management (khoá
   `EC::<hợp đồng>::<loại>`): hai module phải cùng có mặt.
5. Một dòng gán biến không dùng (`allowed_ids`) trong script lịch tháng được bỏ; không đổi kết quả.

## KHÔNG nằm trong module này

- Các trường, Property Setter, List View Settings nhân sự còn lại của site chính: đã chuyển ở
  đợt 2 (mục cuối). Phần không chuyển và lý do cũng ghi ở đó.
- Script đang tắt "Employee - Cấp Mã nhân viên MVL-HR", "Nhắc check in và check out", "In words
  expense invoice": không chuyển.
- Workspace và các khối khác đang dùng "Employment Contract" (bảng điều khiển hợp đồng): thuộc
  module Contract Management.

## Kiểm chứng

Test của phần code đã chuyển sang `miyano_hrm` (tách hrms, Task 16): kết quả của chính script gốc chạy trong sandbox
Server Script trên đúng các tình huống dưới đây được chụp lại trong test của `miyano_hrm`, và hàm của `miyano_hrm` phải
ra đúng bản chụp đó (`miyano_hrm/miyano_hrm/tests/test_hop_dong_lao_dong.py`: 17 tình huống lưu hợp đồng, 6 tình huống
cập nhật hồ sơ nhân viên, job hằng ngày qua chuỗi 8 ngày và một lần vào ngày nghỉ; `test_lich_thang.py`: 37 tổ hợp
người xem × phạm vi; `miyano_timekeeping/tests/test_attendance_request_miyano.py`: 7 tình huống người duyệt và ba ca
lưu thật). Phần cấu hình cũng đã chuyển:

- `miyano_hrm/miyano_hrm/tests/test_hr_customizations.py` (cấu trúc, và đợt 2): Property Setter có hiệu lực trên meta; chỉ tạo cái
  còn thiếu, giữ Property Setter người dùng đã đổi giá trị, chạy lại không tạo thêm; bỏ qua trường
  không có trên site; List View Settings gieo cái thiếu, không đè cái đã có; dữ liệu không chứa
  phần do RBAC hay hrms quản lý.

Chưa kiểm: khối lịch tháng trên trình duyệt (hai file JS nay có test chạy trong node ở `miyano_hrm`); mẫu in HĐLĐ mới
kiểm nội dung được gieo đúng, chưa in thử.

## Mẫu in trên chứng từ của hrms (bản xuất 04/12/2026)

Bảy mẫu in tạo tay, gieo cái còn thiếu ở mọi lần migrate (hrms có thể được cài sau):

| Mẫu in | Chứng từ | Trên site chính |
|---|---|---|
| Giấy đề nghị tạm ứng | Employee Advance | Mẫu in mặc định |
| Giấy thanh toán tiền tạm ứng | Expense Claim | Mẫu in mặc định |
| Giấy đề nghị đi công tác | Travel Request | Mẫu in mặc định nhưng đang **tắt** |
| Giấy đề nghị đi công tác 2.0 | Travel Request | Đang bật |
| Giấy đi đường ( quản lý tạo cho nhân viên) | Travel Request | Đang bật |
| Quyết định của ban giám đốc | Travel Request | Đang bật |
| Mẫu in lương | Salary Slip | Đang bật, không phải mặc định |

- Mẫu vừa được gieo mà là mẫu in mặc định trên site chính thì được đặt làm mặc định, với điều kiện
  DocType đó chưa có mẫu in mặc định nào. Mẫu đã có sẵn và lựa chọn của người dùng không bị đụng tới.
- Thêm năm trường tuỳ biến của Travel Request mà các mẫu công tác đọc (`custom_department`,
  `custom_designation`, `custom_fromdate_`, `custom_todate`, `custom_công_tác_tại_`).
- Các mẫu công tác còn đọc những trường KHÔNG có trên site chính (`custom_cong_lenh_so`,
  `custom_phuong_tien`, `custom_from_date`…): các ô đó in ra trống, trên site chính cũng vậy.
- **"Mẫu in lương" lỗi khi in trên hrms gốc v15.56**: gọi `doc.get_component_totals()` thiếu tham số bắt
  buộc (`PrintFormatError`). Chưa kiểm được trên site chính (bản hrms ở đó có thể khác).
  Chép nguyên để giống site chính, không sửa.
- Mẫu in mặc định của Salary Slip trên site chính là "Phiếu lương MVL"; mẫu này không nằm trong
  bản xuất mẫu in tạo tay nên không có trong app.

## Đợt 2 — tuỳ biến nhân sự còn lại trong database (bản xuất 04/12/2026)

Rà toàn bộ phần nhân sự của bản erpnext đã sửa (code) và của database site chính, so với `develop`
và các nhánh đang mở ngày 08/12/2026. Đợt này chuyển phần chưa có ở đâu:

| Nội dung | Trên site chính | Nay ở đâu |
|---|---|---|
| "Mã nhân viên" (`custom_employee_code`, duy nhất, chỉ đọc), "Không đưa vào bảng công" (`custom_exclude_from_attendance_sheet`) | Custom Field tạo tay trên Employee | `du_lieu/tuy_bien.json` → `custom_fields` |
| "Bank Account" (`custom_bank`), "Tài khoản yêu cầu" / "Tên người yêu cầu" (`custom_nguoi_yeu_cau`, `custom_ten_nguoi_yeu_cau`) | Custom Field tạo tay trên Expense Claim | như trên |
| 23 Property Setter cột danh sách, ẩn, bắt buộc: Employee (cột danh sách, ẩn Employee Number, bắt buộc Naming Series), Department, Attendance, Employee Checkin, Expense Claim, Leave Allocation, Salary Slip, Shift Location (ẩn nút lấy toạ độ) | Property Setter (Customize Form, List Settings) | `du_lieu/tuy_bien.json` → `property_setters`, dựng bởi `setup.dam_bao_property_setter` |
| Thứ tự trường trên form Expense Claim, Travel Request | Property Setter `field_order` | như trên |
| Cột và tuỳ chọn danh sách của 7 DocType: Attendance, Department, Employee, Employee Checkin, Expense Claim, Leave Allocation, Salary Slip | List View Settings | `du_lieu/tuy_bien.json` → `list_view_settings`, gieo bởi `setup.gieo_list_view_settings` |

Cách dựng:

- Chạy ở `after_install` và mọi lần `migrate`, chỉ tạo cái còn thiếu (hrms có thể được cài sau).
  Property Setter đã có (kể cả khác giá trị) và List View Settings đã có là lựa chọn của người
  dùng: giữ nguyên. Trên site chính mọi thứ đã có nên lên app không đổi gì.
- Property Setter bị bỏ qua khi DocType hoặc trường chưa có trên site: không cài hrms; trường
  `verification_image` của Employee Checkin chỉ có trong bản hrms đã sửa; hai trường BHXH (dưới).
  Cũng bỏ qua khi trường đã mang đúng giá trị.
- Không lấy 29 Property Setter trùng giá trị chuẩn của ERPNext / hrms gốc (naming series
  `HR-EMP-`, `HR-EXP-.YYYY.-`…, cột Employee Name…): trên site mới chúng không đổi gì.
- Cột "Lương đóng BHXH" / "Mã chính sách BHXH" của danh sách Employee chỉ được đặt khi hai trường
  đó đã có. Hai trường do nhánh `feat/miyano-core-tach-sua-erpnext` tạo; nếu `after_migrate` của
  module này chạy trước thì lần migrate sau mới đặt.
- "Không đưa vào bảng công" đặt sau `custom_exempt_from_checkin` (trường của bản hrms đã sửa).
  Trên hrms gốc không có trường đó, Frappe đặt trường xuống cuối form.
- "Mã nhân viên" do Server Script "Employee - Cấp Mã nhân viên MVL-HR" điền; script này đang tắt
  trên site chính và không chuyển. Trường được chuyển để giữ dữ liệu đã cấp; mã mới hiện không ai
  điền.

### Hiện trạng phần nhân sự (rà ngày 08/12/2026)

Code bản erpnext đã sửa (`mvl26/erpnext` `develop` 95890ea, so với v15.83.0) chỉ sửa ba DocType
nhân sự trong `setup/doctype`:

| Sửa trong code erpnext | Ở đâu |
|---|---|
| Employee: 4 trường (số người phụ thuộc, lương đóng BHXH, mã chính sách BHXH, mã số thuế), `autoname`, bớt lựa chọn tình trạng hôn nhân | Nhánh `feat/miyano-core-tach-sua-erpnext`, chưa merge. Nhánh `feat/missing-funtional` cũng tạo 3 trường đầu (module Vietnam Accounting): hai nhánh trùng nhau, phải chọn một khi gộp |
| `precision = 0`: Employee.ctc, Employee External Work History.salary, Vehicle.vehicle_value | `develop`, `miyano_buying_selling/du_lieu/lam_tron.json` |
| Phạm vi hồ sơ nhân sự của RBAC (`permission_query_conditions`, `has_permission` trên 35 DocType) | `develop`, module `access` |

Database site chính:

| Phần | Ở đâu |
|---|---|
| Hợp đồng lao động, chấm công, lịch tháng, Travel Request, 8 mẫu in | `develop`, đợt 1 của module này |
| Kiểm tra đồng phục & 5S | `develop`, module Miyano Office |
| 12 workspace nhân sự (workspace "Bếp ăn" đi cùng nhánh bếp ăn), khối HTML trang chủ, báo cáo "khoản tạm ứng" và "Weekly Reminder Trigger Report" | `develop`, module Miyano Workspace, Miyano Reports |
| Custom DocPerm; Property Setter `permlevel`, `reqd`, `default`; 11 Workflow `WF-*` và "Cong Tac Approval" cùng trường `workflow_state` | `develop`, ma trận RBAC (`access/permissions/matrix/doctypes_hrms.json`, `workflows.json`) |
| Bếp ăn: 6 DocType, các Server Script, 3 báo cáo, workspace, web form | Nhánh `feat/bep-an-miyano`, chưa merge |
| Trường tạo tay, Property Setter, List View Settings còn lại | Đợt 2 này |

Không chuyển:

- **Của bản hrms đã sửa (`mvl26/hrms`), do code của nó tạo:** các trường `custom_*` trên
  Attendance, Leave Application, Leave Type, Salary Slip, Salary Structure Assignment, Shift Type,
  Employee Checkin, Employee (số CCCD, số sổ BHXH, miễn chấm công, tự chấm ăn trưa), Expense
  Claim (`custom_business_trip`), Attendance Request (`custom_half_day_session`, lựa chọn lý do);
  DocType Business Trip, Monthly Attendance Sheet; mẫu in "Phiếu lương MVL" và mặc định của nó.
  Thuộc đợt tách fork hrms sang `miyano_hrm`.
- Hai trường Shift Type `custom_half_day_grace_minutes`, `custom_half_day_min_fraction`: bản hrms
  đã sửa đã bỏ (thay bằng luật giờ, `docs/spec/flex-shift-and-timekeeping-pipeline.md` của hrms).
  Còn trong database site chính nhưng không code nào đọc.
- Salary Slip `rounded_total` ẩn / hiện: Payroll Settings của hrms ghi.
- Đang tắt trên site chính: Server Script "In words expense invoice", "Employee - Cấp Mã nhân viên
  MVL-HR", "Nhắc check in và check out"; Client Script "Check IP device - Employee checkin", "In
  words expense invoice"; Notification "Bắn thông báo check-in/out"; Auto Email Report "Nhắc nhở
  báo cáo tuần", "Nhắc nhở báo cáo tháng" (gắn danh sách người nhận).
- DocType tạo tay "Document Record": rỗng (một Section Break), 0 bản ghi, chỉ System Manager.
- Email Template của hrms (Leave…, Interview…, Exit Questionnaire…): hrms tự tạo khi cài.
- Bản dịch (Translation): chuyển chung cho mọi module ở bước sau (`docs/upgrade_v16/`).

Chưa kiểm: tạo 5 trường trên site thật (cần `migrate`); phần trên DocType của hrms (Expense
Claim, Attendance…) vì bench thử không có hrms. Phần trên Employee, Department chạy thử trên site
không có hrms, trong một giao dịch rồi hoàn lại.
