# Miyano Education (script đào tạo) — lưu ý khi triển khai

Lấy từ bản xuất site chính ngày 04/12/2026: 8 Client Script trên các DocType của app `education`,
chép nguyên văn thành 6 file JS trong `public/js/miyano_education/`.

| DocType | Màn hình | Script trên site chính |
|---|---|---|
| Course Enrollment | Form | Total time course enrollment; Tiến độ hoàn thành course percent; Tiến độ hoàn thành course |
| Course Enrollment | Danh sách | Hiển thị percent trên list |
| Course Schedule | Form | Course Schedule - Tài liệu buổi học |
| Monthly Training Plan | Form | fillter theo course student đã chọn |
| Program | Danh sách | Program - Mac dinh chuong trinh dang bat |
| Student Group | Danh sách | Student Group - Mac dinh nhom da bat |

Migrate tắt (không xoá) 8 Client Script cũ. Site không cài app `education` thì các file này
không bao giờ được nạp.

## Điều cần biết

- **Module chỉ có JS.** Các script dùng trường không có trong danh sách Custom Field của site
  chính (ví dụ bảng `table_zkmq` trên Course Enrollment), tức là các trường đó nằm trong chính
  bản `education` đang chạy trên site chính hoặc trong DocType tạo tay. Bốn DocType tạo tay
  liên quan (Monthly Training Plan, Monthly Training Plan Table, Course Content, Education
  Teacher) và trường "disabled" trên Program **chưa được chuyển**: trên một site mới, các script
  này chưa đủ để chạy.
- Thứ tự ba script trên form Course Enrollment theo ngày sửa cuối (bản xuất không có ngày tạo).
- Hai Client Script trên "Surgery" (từ 11/2025) không được chuyển: bản xuất không có DocType
  "Surgery" trong danh sách DocType tạo tay, cũng không có tuỳ biến hay dòng quyền nào cho nó,
  nên nhiều khả năng DocType này không còn trên site chính. Cần xác nhận trước khi bỏ hẳn.

## Kiểm chứng

`tests/test_noi_day.py`: mỗi script nằm đúng file, đúng thứ tự, file được nối trong hooks, patch
tắt đúng 8 script. Cú pháp 6 file đã kiểm bằng `node --check`. Chưa cài app `education` ở bench
thử, nên chưa mở các form này trên trình duyệt.
