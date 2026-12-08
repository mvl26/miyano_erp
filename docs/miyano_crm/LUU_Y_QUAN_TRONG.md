# Miyano CRM (chấm điểm Lead) — lưu ý khi triển khai

Lấy từ bản xuất site chính ngày 04/12/2026.

| Nội dung | Trên site chính | Nay ở đâu |
|---|---|---|
| Lead mới: gắn chiến dịch theo UTM, suy ra kênh, chuẩn hoá số điện thoại, đánh dấu khả năng trùng, chấm điểm | Server Script "CRM - Lead: gắn chiến dịch, chống trùng, chấm điểm" (Lead, Before Insert) | `lead.truoc_khi_tao` |
| 17 trường "Nguồn chiến dịch & Marketing" trên Lead, 19 trường trên Campaign | Custom Field | `du_lieu/tuy_bien.json` (tạo khi thiếu) |

Bảng điểm vai trò mua sắm, tên phân khúc và tên kênh viết cứng như script gốc; đổi lựa chọn
của các trường Select trên form thì phải đổi cả trong `lead.py`.

## KHÔNG nằm trong module này

- Các trường Lead cũ hơn (hướng dẫn chọn trạng thái / loại khách hàng / thông tin yêu cầu,
  nhóm khách hàng, mã số doanh nghiệp, tên người phụ trách), nhãn tiếng Việt và cột danh sách
  của Lead (33 Property Setter), `workflow_state`: chưa chuyển.
- Nguồn tạo Lead từ bên ngoài (form web, Facebook/Zalo) và báo cáo chiến dịch: không có trong
  bản xuất script, chưa xem.

## Kiểm chứng

`tests/test_lead.py` đưa cùng một Lead qua script gốc (chạy trong sandbox Server Script của
Frappe) và qua hàm của module, so mọi trường script đụng tới, trên 20 tình huống; thêm test đi
qua hook khi tạo Lead thật, test trường và patch tắt script cũ.
