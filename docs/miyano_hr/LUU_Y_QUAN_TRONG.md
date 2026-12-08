# Miyano HR (phần nhân sự của Miyano) — lưu ý khi triển khai

Lấy từ bản xuất site chính ngày 04/12/2026.

| Nội dung | Trên site chính | Nay ở đâu |
|---|---|---|
| Hợp đồng lao động | DocType tạo tay "Employment Contract" (module HR) | `doctype/employment_contract/` |
| Kiểm tra và tính trạng thái khi lưu | HĐLĐ - Kiểm tra và trạng thái | `hop_dong_lao_dong.kiem_tra_va_trang_thai` |
| Ngày hết hạn hợp đồng trên hồ sơ nhân viên | HĐLĐ - Cập nhật hồ sơ nhân viên | `hop_dong_lao_dong.cap_nhat_ho_so_nhan_vien` |
| Cập nhật trạng thái và nhắc hết hạn, 07:05 hằng ngày | HĐLĐ - Trạng thái và nhắc hết hạn hằng ngày | `hop_dong_lao_dong.trang_thai_va_nhac_het_han` |
| Người duyệt mặc định của yêu cầu chấm công | Yêu cầu chấm công - Người duyệt mặc định Lan | `cham_cong.nguoi_duyet_mac_dinh` |
| Dữ liệu cho lưới "Lịch tháng dạng lưới" | API `mg_lich_thang` | `lich_thang.mg_lich_thang` (giữ nguyên tên gọi cũ) |
| Nút tạo Employee Advance / Expense Claim trên Travel Request; độ rộng cột danh sách Expense Claim | 2 Client Script | `public/js/miyano_hr/` |
| Vai trò "HĐLĐ - Xem lương"; trường "Người duyệt" (Attendance Request), "Trưởng bộ phận" (Department) | Role, Custom Field | `setup.dam_bao_cau_truc` (tạo khi thiếu) |
| Khối HTML "Lịch tháng dạng lưới", mẫu in "HĐLĐ Miyano" | Custom HTML Block, Print Format | `du_lieu/tuy_bien.json` (gieo khi site chưa có) |

Cả năm Server Script này chạy được trong sandbox của Frappe (khác ba script hỏng ở các module
Mua bán, Helpdesk, Hành chính), nên cả năm đều được nối như site chính.

## Điều cần biết

1. **Phụ thuộc app hrms.** Attendance Request, Travel Request, Expense Claim, nghỉ phép, chấm
   công, ca làm là của hrms. Site không cài hrms thì "Employment Contract" vẫn dùng được; trường
   trên Attendance Request không được tạo và API lịch tháng không gọi được.
2. **Giá trị viết cứng giữ nguyên như script gốc**: người duyệt chấm công mặc định (một địa chỉ
   email) và mốc áp dụng 25/10/2026 trong `cham_cong.py`; bộ phận "Ban lãnh đạo - M" trong
   `lich_thang.py`; vai trò nhận nhắc "HĐLĐ - Xem lương".
3. **Phần lương trên hợp đồng ở mức quyền 1**: chỉ vai trò "HĐLĐ - Xem lương" có dòng quyền
   mức 1, như site chính. "Employment Contract" được khai `keep_standard` trong ma trận RBAC
   (`access/permissions/matrix/doctypes_hrms.json`) để giữ nguyên các dòng quyền đó.
4. **Nhật ký nhắc** dùng DocType "Contract Reminder Log" của module Contract Management (khoá
   `EC::<hợp đồng>::<loại>`): hai module phải cùng có mặt.
5. Một dòng gán biến không dùng (`allowed_ids`) trong script lịch tháng được bỏ; không đổi kết quả.

## KHÔNG nằm trong module này

- Các trường khác của site chính trên Employee, Department, Attendance Request, Expense Claim,
  Travel Request (mã nhân viên, miễn chấm công, buổi nửa ngày, công tác…), `workflow_state`,
  DocType "Business Trip": chưa chuyển.
- Script đang tắt "Employee - Cấp Mã nhân viên MVL-HR", "Nhắc check in và check out", "In words
  expense invoice": không chuyển.
- Workspace và các khối khác đang dùng "Employment Contract" (bảng điều khiển hợp đồng): thuộc
  module Contract Management.

## Kiểm chứng

Mỗi hàm được so với chính script gốc chạy trong sandbox Server Script của Frappe, trên cùng dữ liệu:

- `tests/test_hop_dong_lao_dong.py`: 17 tình huống lưu hợp đồng (trạng thái hoặc thông báo lỗi);
  6 tình huống cập nhật hồ sơ nhân viên; job hằng ngày qua chuỗi 8 ngày có cuối tuần và ngày
  nghỉ bù (trạng thái, email, nhật ký nhắc), và riêng một lần chạy vào ngày nghỉ.
- `tests/test_lich_thang.py`: 37 tổ hợp người xem × phạm vi (lãnh đạo, trưởng bộ phận, nhân viên,
  người đã nghỉ, người không có hồ sơ). Bài này tự bỏ qua trên site không có hrms.
- `tests/test_cham_cong_va_noi_day.py`: 7 tình huống người duyệt; cấu trúc, hook, API, patch.

Chưa kiểm: hai file JS và khối lịch tháng trên trình duyệt; mẫu in HĐLĐ mới kiểm nội dung được
gieo đúng, chưa in thử.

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
