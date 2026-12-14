# Miyano Office (hành chính văn phòng) — lưu ý khi triển khai

Lấy từ bản xuất site chính ngày 04/12/2026.

| Nội dung | Trên site chính | Nay ở đâu |
|---|---|---|
| Nhắc nộp báo cáo định kỳ về lao động và ATVSLĐ (tạo việc, email, chuông; nhắc lại khi còn 7 ngày và 1 ngày) | Server Script lịch "Nhắc báo cáo định kỳ - Lao động & ATVSLĐ" | `bao_cao_dinh_ky.nhac_bao_cao_dinh_ky` — **chưa nối lịch**, xem dưới |
| Phiếu kiểm tra đồng phục & 5S | DocType tạo tay "Daily Uniform 5S Check" (module HR) | `doctype/daily_uniform_5s_check/` |
| Nhân viên thường chỉ xem phiếu 5S của mình | Server Script loại Permission Query | `daily_uniform_5s_check.chi_xem_cua_minh` |
| Nút "Xác nhận hoàn thành" / "Mở lại sự kiện" trên Event | Client Script | `public/js/miyano_office/event.js` |

## Ba điều phải biết

1. **Script nhắc báo cáo lao động trên site chính chưa từng chạy được.** Dòng
   `ngay, thang, cong_nam = bc["han"]` tách một bộ giá trị bằng phép gán, thứ sandbox Server
   Script của Frappe không hỗ trợ (`name '_unpack_sequence_' is not defined`, đúng cả với Frappe
   15.120.1 của site chính): job lỗi ngay ở báo cáo đầu tiên, mỗi sáng thứ Hai đến thứ Sáu.
   Code đã chuyển và đã đối chứng phần logic, nhưng **lịch `0 8 * * 1-5` chưa được nối** trong
   `hooks.py`. Nối vào là bật một việc mới: tạo việc ưu tiên Cao, gửi email và chuông cho người
   phụ trách. Cần quyết định bật hay bỏ. Lưu ý các báo cáo hạn 05/12/2026 đã qua hạn; lần nhắc
   đầu sau khi bật sẽ là các báo cáo hạn tháng 01/2027.
2. **Danh mục báo cáo, người phụ trách (hai địa chỉ email) và một việc một lần của năm 2027
   viết cứng trong `bao_cao_dinh_ky.DANH_MUC`**, chép nguyên từ script gốc. Đổi người phụ
   trách hay thêm báo cáo là sửa code.
3. **Phân quyền RBAC.** "Daily Uniform 5S Check" được khai `keep_standard` trong ma trận
   (`access/permissions/matrix/doctypes_hrms.json`): giữ quyền của chính DocType như site chính
   hiện nay. Bộ lọc "chỉ xem của mình" được thêm vào danh sách hook ngoại lệ trong
   `access/tests/test_matrix_data.py`.

## Kiểm chứng

- `tests/test_bao_cao_dinh_ky.py`: một chuỗi 13 ngày chạy (có đóng việc giữa chừng, có ngày
  nghỉ, có lỡ ngày) thực hiện hai lần trên cùng dữ liệu — bằng script gốc trong sandbox của
  Frappe (đã đổi đúng dòng lỗi sang ba phép gán theo chỉ số) và bằng hàm của module; sau mỗi
  ngày so email, việc cần làm, chuông, ghi chú. Bài test cũng khẳng định script nguyên văn lỗi
  trong sandbox.
- `tests/test_5s_va_noi_day.py`: bộ lọc 5S so với script gốc cho 6 loại người dùng và áp vào
  truy vấn danh sách thật; DocType, patch chuyển DocType tạo tay, nút Event, patch tắt script cũ.

Chưa kiểm: nút trên Event trên trình duyệt.
