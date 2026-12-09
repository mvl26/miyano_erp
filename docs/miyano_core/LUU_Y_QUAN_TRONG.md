# Miyano Core (phần bản erpnext đã sửa ghi thẳng vào lõi) — lưu ý khi triển khai

## Module gồm những gì

Những chỗ bản erpnext đã sửa (fork `mvl26/erpnext`, commit 95890ea) sửa thẳng vào lõi ERPNext
mà **không thuộc module nghiệp vụ nào**. Danh sách lấy từ đối chiếu hai site: site dựng bằng
bản đã sửa và site dựng bằng ERPNext gốc 15.83 + miyano_erp (xem mục Kiểm chứng).

| Nội dung | Bản đã sửa | Nay ở đâu |
|---|---|---|
| Logo Miyano trên navbar Desk, trang đăng nhập; favicon, ảnh chờ; tên app "Miyano ERP"; bỏ 4 mục trợ giúp trỏ ra docs.erpnext.com, diễn đàn, Frappe School, GitHub | `hooks.py`, `utilities/branding.py`, `setup/install.py` | `branding.py`; hook `extend_bootinfo`, `update_website_context`, `website_context` |
| Chân email "Công ty TNHH Miyano Việt Nam", bỏ dòng "Sent via ERPNext"; ảnh thương hiệu email | `hooks.py` | hook `default_mail_footer`, `email_brand_image`; `templates/emails/email_footer.html` |
| "Powered by Miyano ERP" ở chân trang web | `templates/includes/footer/footer_powered.html` | cùng đường dẫn trong app |
| Bỏ liên kết trợ giúp docs.erpnext.com trên form | `public/js/help_links.js` | `public/js/miyano_core/help_links.js` |
| Bong bóng chat Raven trên Desk; nút "Về ERP" trên trang Raven | `public/js/raven_widget.js`, `utilities/raven.py` | `public/js/miyano_core/`, `raven.py` (hook `after_request`) |
| Không gửi tới địa chỉ đã ngừng nhận; thư trả về đánh dấu ngừng nhận | `utilities/email_guard.py` (trước đó là 2 Server Script) | `email_guard.py` (doc_events Email Queue, Communication); patch tắt 2 Server Script |
| Chuỗi địa chỉ chứng từ bán: dùng lại chuỗi đang giữ (lỗi quyền trang Lấy hàng PDA) | `accounts/party.py`, `controllers/selling_controller.py` (573a16a) | `core_patches.py` + `dia_chi.py` |
| Nhóm "Hóa đơn điện tử" trên Connections của hóa đơn bán | `sales_invoice_dashboard.py` | `dashboards.py` |
| 8 trường (Employee: số người phụ thuộc, lương đóng BHXH, mã chính sách BHXH, mã số thuế; mã vạch Batch, Warehouse; mô tả tham số phản hồi chất lượng) | DocType JSON | `du_lieu/tuy_bien.json` → Custom Field |
| 37 thuộc tính: nhãn tiếng Việt Project/Task/Timesheet, Task bắt buộc mô tả, 20 tệp đính kèm, theo dõi thay đổi; Lead; Employee; Asset; Share Balance tiền tệ... | DocType JSON | `du_lieu/tuy_bien.json` → Property Setter |
| Task: Phòng ban ngay sau Dự án | DocType JSON | Property Setter `field_order` (`setup.dam_bao_thu_tu_task`) |
| General Ledger không có dòng tổng tự động | `general_ledger.json` | `setup.tat_dong_tong_so_cai` |
| 13 workspace đã chỉnh (Accounting, Buying, Stock, CRM, Home...), workspace "Bán hàng" thay "Selling" | `*/workspace/*.json` | `workspace/` (Frappe tự đồng bộ) |
| Bỏ workspace "Selling", "ERPNext Settings", "ERPNext Integrations" | xoá tệp | `setup.bo_workspace_goc` (mỗi lần migrate) |
| Ẩn workspace Support | `support.json` | `setup.an_workspace` (chỉ lúc cài app: Frappe giữ `is_hidden` trong database khi nhập tệp) |
| Báo cáo "Today task", biểu đồ "Project Summary" | `projects/report`, `projects/dashboard_chart` | `report/`, `dashboard_chart/` |
| Bản dịch tiếng Việt: 8.058 câu bản đã sửa thêm hoặc dịch khác ERPNext gốc | `translations/vi.csv` | `miyano_erp/translations/vi.csv` |

Cùng nhánh, ngoài module này:

- 4 DocType thuyết minh BCTC (FS Note Qualitative Info và 3 bảng con) chuyển từ module Accounts
  sang **Vietnam Accounting**. Thiếu chúng thì migrate trên ERPNext gốc XOÁ các DocType này
  (DocType mồ côi); dữ liệu còn trong bảng nhưng không mở được.
- Công ty mới nhận bộ phòng ban chuẩn tiếng Việt (`MiyanoCompany.create_default_departments`,
  danh mục ở `supply_notification/department_catalog.py`).
- TBYT: `before_install` nhường Module Def "TBYT" (nhánh `fix/tbyt-cai-app-tren-site-cu`).

## Cách dựng

- `setup.dam_bao_cau_truc` chạy khi cài app và mỗi lần migrate, **chỉ tạo cái còn thiếu**.
  Property Setter / trường người dùng đã chỉnh qua Customize Form không bị ghi đè. Property
  Setter có sẵn chỉ được gắn module Miyano Core khi **cùng giá trị** với bản đã sửa; khác giá trị
  là tuỳ biến của người dùng, gắn module app thì `uninstall-app miyano_erp` sẽ xoá nó. Tên app chỉ
  đổi khi đang là "ERPNext" hoặc trống.
- Workspace, báo cáo, biểu đồ giữ nguyên `modified` của bản đã sửa (riêng "Today task" đổi
  module sang Miyano Core nên đặt `modified` mới). Frappe chỉ nhập tệp mới hơn bản trong
  database: site đang chạy giữ bản của mình (kể cả bản đã chỉnh trên giao diện), site mới
  nhận bản của Miyano. `tests/test_dong_bo.py` đỏ khi ERPNext gốc ra bản mới hơn cho cùng
  workspace — khi đó gộp thay đổi của bản gốc vào tệp trong app và đặt `modified` mới hơn.
- Bản vá địa chỉ: so sha256 mã nguồn 3 hàm gốc (ERPNext v15.83.0). Khác mã băm thì KHÔNG vá
  và in lỗi; `tests/test_core_patches.py` đỏ. Áp ở `before_request`, `before_job`,
  `before_tests`; lệnh chạy tay gọi `miyano_erp.miyano_core.core_patches.apply()` trước.

## Điều cần biết trước khi lên site gốc

- **Share Balance `rate`, `amount`**: ERPNext gốc là Int, bản đã sửa là Currency. Lần migrate
  đầu tiên sau khi đổi sang ERPNext gốc mà miyano_erp (bản có Miyano Core) CHƯA cài trên site
  thì Frappe đổi cột decimal → int, mất phần lẻ. `before_migrate` của module tạo Property
  Setter trước khi đồng bộ, nên: cài / cập nhật miyano_erp **trước**, rồi mới đổi erpnext.
  Nếu bắt buộc theo thứ tự ngược lại, kiểm `select count(*) from tabShare Balance` trước —
  bảng trống thì không mất gì.
- Cùng lý do thứ tự: migrate trên ERPNext gốc khi miyano_erp chưa cài thì Frappe xoá bản ghi
  DocType "mồ côi" (đã thấy trên site thử: 4 DocType FS, Jira Issue, Jira Settings, MVL Approval
  Limits). Bảng dữ liệu và giá trị Singles KHÔNG bị xoá; install-app miyano_erp tạo lại DocType
  từ JSON. Không mất dữ liệu, nhưng giữa hai bước các form đó không mở được.
- **Nhãn Task trên site gốc vẫn là tiếng Anh**: bản sao lưu cấu hình site gốc ngày 04/12/2026 có
  3 Property Setter tạo bằng Customize Form ngày 25/02/2026, nhãn "Expected Start Date",
  "Expected End Date", "Expected Time (in hours)" cho `exp_start_date`, `exp_end_date`,
  `expected_time`. Chúng đang thắng nhãn tiếng Việt trong JSON của bản đã sửa, và module giữ
  nguyên chúng, nên sau khi lên nhãn hiển thị không đổi. Site mới nhận nhãn tiếng Việt. Muốn
  site gốc hiện tiếng Việt thì xoá đúng 3 bản ghi Property Setter đó (`Task-exp_start_date-label`,
  `Task-exp_end_date-label`, `Task-expected_time-label`) rồi migrate; KHÔNG dùng "Reset to
  defaults" của Customize Form (xoá mọi tuỳ biến của Task).
  Property Setter "Task-subject-length" của site gốc cùng giá trị với bản đã sửa.
- Hai Server Script email cũ bị tắt (không xoá) ở patch `tat_script_email_cu`.
- Workspace "Selling" / "ERPNext Settings" / "ERPNext Integrations" bị xoá ở mỗi lần migrate
  (ERPNext gốc tạo lại chúng mỗi lần).
- Workspace Home trỏ tới 4 khối HTML (chấm công, sinh nhật...) chỉ có trong database
  production; bản đã sửa cũng không mang theo. Site mới: trang Home vẫn mở, khối thiếu không
  hiện (đã thử với người dùng thường và Administrator).

## KHÔNG nằm trong module này

- Workspace "Thong Bao": module Thông báo đã cố ý bỏ (patch `xoa_workspace_thong_bao`).
- Báo cáo "Doi Chieu Mua Vao Ban Ra" và trang `doi-chieu-mua-ban`: chưa chuyển, chờ người phụ
  trách quyết định.
- Bộ chỉnh workspace "Đối chiếu công nợ", mẫu in BB DCCN: module Đối chiếu công nợ.
- Không chuyển: `add_to_apps_screen` (tên, logo ô app ERPNext), chữ "ERPNext" trong
  onboarding / form tour, `ja.csv`, bỏ hook `get_site_info` (app khác không gỡ được hook của
  erpnext).

## Kiểm chứng

- `tests/test_cau_truc.py`: trường, Property Setter có hiệu lực trên meta (trừ tuỳ biến của người
  dùng có từ trước, phải giữ giá trị và không bị gắn module app), cột Share Balance
  là decimal, thứ tự Task, General Ledger, workspace bị xoá lại sau khi migrate tạo lại, tên
  app, menu trợ giúp, chân email, Connections hóa đơn bán, hook email; chạy lại không tạo thêm.
- `tests/test_core_patches.py`, `tests/test_dong_bo.py`, `tests/test_branding.py`,
  `tests/test_raven.py`, `tests/test_email_guard.py` (ba tệp cuối chuyển từ bản đã sửa).
- Luồng thật của bản vá địa chỉ: `warehouse_operations/tests/test_quyen_thu_kho.py`.
- Đối chiếu site: bench `~/frappe/bench-core-goc` (bản đã sửa, site `core-goc.localhost`) và
  `~/frappe/bench-core-tach` (ERPNext gốc + miyano_erp; `core-mig.localhost` = bản sao
  core-goc rồi migrate, `core-moi.localhost` = site mới). Script chụp / so trong
  `config/doi_chieu/` của hai bench.
