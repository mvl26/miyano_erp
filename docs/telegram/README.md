# Bot Telegram — DocType trong miyano_erp

Module `Miyano Telegram` (`miyano_erp/miyano_telegram/`) chứa dữ liệu của bot Telegram Miyano.
Trước đây các DocType này tạo trên giao diện site `miyano` (module Integrations, custom). Nguồn
chuyển đổi: bản xuất cấu hình `miyano_20261204_1708` (ngày 04/12/2026).

## Thành phần

| DocType | Loại | Dùng cho |
|---|---|---|
| Telegram Bot Settings | Single | Cấu hình bot: nhận đơn, tạo SO/PO nháp, nhắc việc, giờ làm |
| Telegram Bot Nhom | Bảng con | Nhóm Telegram bot tham gia |
| Telegram Bot Nhan Vien | Bảng con | Nhân viên được xác nhận đơn |
| Telegram Bot Khach Hang | Bảng con | Cấu hình riêng theo khách hàng |
| Telegram Bot Ticket Mau | Bảng con | Yêu cầu chung gắn vào ticket Helpdesk tạo qua bot |
| Telegram Tai Lieu | Thường | File khách gửi vào nhóm và nội dung bot đọc được |
| Telegram Tai Lieu Hang | Bảng con | Dòng hàng đọc từ file, kết quả khớp mã hàng |
| Bot Miyano Log | Thường | Nhật ký hỏi đáp / thao tác của bot, chi phí API |

Custom Field (dựng ở `setup.after_migrate`, chạy lúc cài và mỗi lần migrate):

- `Contact.custom_telegram_id`: nhận ra người gửi đơn thuộc công ty nào.
- `Item.custom_ten_hay_goi`: tên khách / NCC hay ghi trên đơn, bot dùng để khớp mã hàng.

Phần xử lý của bot không nằm trong ERP. Bot chạy ngoài và đọc/ghi các DocType trên qua REST API.
Bản xuất cũng không có Server Script hay Client Script nào cho các DocType này.

## Lên site đang chạy

Tên DocType và tên field giữ nguyên, nên chỉ cần `bench --site miyano migrate`:

- 8 DocType chuyển từ `custom = 1`, module Integrations sang DocType chuẩn của module
  Miyano Telegram. Bảng `tab...` và dữ liệu cũ giữ nguyên.
- Hai Custom Field cũ được cập nhật tại chỗ (cùng tên), giá trị đã nhập còn nguyên.
- Bot ngoài không phải sửa gì.

Đã thử trên bench thử: dựng lại 8 DocType dạng custom có dữ liệu, rồi migrate sang code này.
Dữ liệu log, tài liệu, bảng con và cấu hình Single còn đủ. Migrate lần hai không lỗi.

## Lưu ý quyền

`Telegram Tai Lieu` giữ nguyên quyền như trên site: vai trò **All** được đọc, ghi, tạo, xoá.
Nếu tài khoản API của bot có vai trò riêng thì nên thu hẹp quyền này.
