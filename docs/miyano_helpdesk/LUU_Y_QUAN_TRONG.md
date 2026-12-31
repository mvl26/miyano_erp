# Miyano Helpdesk (phần chỉnh sửa của Miyano trên app helpdesk) — lưu ý khi triển khai

## Module gồm những gì

Lấy từ bản xuất site chính ngày 04/12/2026. HD Ticket, HD Customer là DocType của app
`helpdesk`; module không sửa schema của app đó mà thêm Custom Field và móc sự kiện. **Site
không cài app helpdesk thì module chỉ tạo danh mục "Phan He ERP", không làm gì khác.**

| Nội dung | Script trên site chính | Nay ở đâu |
|---|---|---|
| Phiếu mới không chọn khách hàng thì gán công ty mặc định của site (site chính: "Miyano") | Helpdesk - Mac dinh khach hang Miyano | `ticket.mac_dinh_khach_hang` |
| Đếm thời gian xử lý khi lưu phiếu | HD Ticket - Đếm thời gian xử lý (khi lưu) | `ticket.dem_thoi_gian_khi_luu` |
| Đếm thời gian xử lý mỗi giờ | HD Ticket - Đếm thời gian xử lý (mỗi giờ) | `ticket.dem_thoi_gian_moi_gio` |
| Giao phiếu: gửi email cho người được giao | HD Ticket - Email khi duoc giao viec | `giao_viec.email_khi_duoc_giao` |
| Giao phiếu: tạo Task cho người được giao | HD Ticket - Tự tạo Task khi được giao | `giao_viec.tao_task_khi_duoc_giao` |
| Phiếu xử lý xong: Task liên quan tự hoàn thành | HD Ticket - Tự hoàn thành Task khi xử lý xong | `ticket.tu_hoan_thanh_task` — **chưa nối**, xem dưới |
| Khách hàng / NCC của ERP có trong danh sách khách hàng helpdesk | Helpdesk - Dong bo Customer / Supplier sang HD Customer | `ticket.dong_bo_khach_hang`, `ticket.dong_bo_nha_cung_cap` |
| Nút Tạo Task / Tạo Maintenance Visit trên HD Ticket (màn hình desk); ghi phiếu bảo trì về HD Ticket | 2 Client Script | `public/js/miyano_helpdesk/` |
| 20 trường trên HD Ticket, trường "HD Ticket" trên Task | Custom Field | `du_lieu/tuy_bien.json` (tạo khi thiếu) |
| Danh mục "Phan He ERP" và 11 dòng | DocType tạo tay (module Helpdesk) | `doctype/phan_he_erp/`; dữ liệu gieo khi bảng trống |

## Ba điều phải biết

1. **Script "Tự hoàn thành Task khi xử lý xong" trên site chính đang lỗi.** Nó gọi
   `frappe.parse_json`, hàm không có trong Server Script: với mỗi Task nó ghi một Error Log
   "Không hoàn thành được Task …" và Task vẫn mở. Code đã chuyển và đã đối chứng phần logic,
   nhưng **chưa nối vào `on_update` của HD Ticket**. Nối vào là bật một việc mới: phiếu chuyển
   Resolved/Closed thì mọi Task gắn với phiếu được đánh dấu hoàn thành. Cần quyết định bật
   hay bỏ.
2. **Công ty lấy theo site, dự án vẫn viết cứng.** Công ty của phiếu, công ty của Task và khách
   hàng helpdesk mặc định lấy từ Global Defaults → Default Company (site chính: "Miyano", như
   script gốc); site chưa có công ty thì để trống. Trường Công ty không đặt default, vì chữ cố
   định làm hỏng việc cài helpdesk trên site không có công ty đó. Dự án nhận Task `PROJ-0094`
   giữ nguyên như script gốc; site không có dự án đó thì Task được tạo không gắn dự án (script
   gốc báo lỗi liên kết và chặn việc giao phiếu).
3. **Bản helpdesk.** Site chính chạy Frappe 15.120.1; kiểm chứng ở đây dùng helpdesk 1.28.0
   trên Frappe 15.113.4 (bản helpdesk mới nhất đòi Frappe ≥ 15.123.1). Chưa biết chính xác bản
   helpdesk của site chính.

## KHÔNG nằm trong module này

- Hai script đang tắt trên site chính: "Tính bù thời gian xử lý (API 1 lần)" và "Quyền đổi
  trạng thái (giao/nhận việc)". Không chuyển, không đụng tới.
- Các trường `ai_*` trên HD Ticket và `ai_ticket` trên Task: của app `erp_ai`. Các trường
  `jira_*`: module Miyano Jira.
- Cấu hình bên trong app helpdesk (trạng thái phiếu, mẫu phiếu, SLA, HD Form Script, quy tắc
  giao việc) và bot Telegram: không có trong bản xuất, chưa xem.
- Thứ tự trường trên form HD Ticket (Property Setter `field_order`) và ba cột danh sách của
  Maintenance Visit: chưa chuyển.

## Kiểm chứng

- `tests/test_doi_chieu_site_goc.py`: 15 bước kịch bản (`tests/kich_ban.py`) chạy trên site đối
  chứng có app helpdesk với Server Script nguyên văn, và trên site cài app; so khách hàng mặc
  định, thời gian xử lý, người nhận / tiêu đề / toàn bộ HTML của email giao việc, Task và việc
  cần làm được tạo, Task tự hoàn thành, kết quả job mỗi giờ, đồng bộ khách hàng. Site không có
  helpdesk thì bài này tự bỏ qua. Riêng script tự hoàn thành Task, để chạy được trên site đối
  chứng phải đổi đúng lời gọi `frappe.parse_json` sang `json.loads`.
- `tests/test_noi_day.py`: trường, danh mục, thứ tự hook, patch tắt script cũ, patch chuyển
  DocType tạo tay, hành vi trên site không có helpdesk.

Chưa kiểm: hai file JS trên trình duyệt; giao phiếu qua giao diện agent của helpdesk (kịch bản
tạo ToDo trực tiếp); đường nâng cấp trên bản sao database thật.
