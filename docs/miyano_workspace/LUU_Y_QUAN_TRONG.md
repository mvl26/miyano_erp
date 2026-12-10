# Workspace của site chính — lưu ý quan trọng

Nguồn: bản xuất cấu hình site chính ngày 04/12/2026. Module `miyano_workspace` không có DocType, chỉ có
dữ liệu (`du_lieu/*.json`) và code gieo (`setup.py`).

**Phần nhân sự đã chuyển sang `miyano_hrm`** (spec mục 5.9, 10/12/2026): 10 workspace chuẩn của hrms đã chỉnh
(HR, Employee Lifecycle, Expense Claims, Leaves, Performance, Recruitment, Shift & Attendance, Payroll, Salary
Payout, Tax & Benefits), workspace tạo tay "Tổng quan" và sáu khối HTML của chúng (Attendance, Biểu đồ chấm
công của tôi, Chi phí (Tạm ứng + hoàn ứng), Chưa chấm công hôm nay + nghỉ hôm nay + công tác tuần + sinh nhật
tháng, Phần dưới module nhân sự, Phần dưới module chi phí) nay do `miyano_hrm` gieo
(`miyano_hrm.miyano_hrm.hr_workspaces`). Các số và nhóm dưới đây là số còn lại ở app này. "Home" và "Calendar"
vẫn ở đây, dùng các khối HTML do `miyano_hrm` gieo.

## Module gồm những gì

| Loại | Số lượng | Ghi chú |
|---|---|---|
| Workspace | 25 | 18 workspace chuẩn của app khác đã chỉnh trên site chính, 5 tạo tay, 2 của app bên thứ ba |
| Thẻ số (Number Card) | 41 | Thẻ mà các workspace và bảng điều khiển trên trỏ tới |
| Biểu đồ (Dashboard Chart) | 37 | Như trên |
| Bảng điều khiển (Dashboard) | 3 | Quản trị Kho, Quản trị Mua hàng, Quản trị bán hàng |
| Khối HTML (Custom HTML Block) | 8 | Như trên |

Workspace theo nhóm:

- **Chuẩn của erpnext (13):** Accounting, Payables, Receivables, Assets, Buying, CRM, Manufacturing, Projects,
  Quality, Selling, Home, Stock, Support (ẩn như site chính).
- **Chuẩn của frappe (4):** Tools, Users, Integrations, Website.
- **Chuẩn của hrms (0):** 10 workspace đã chuyển sang `miyano_hrm`.
- **Chuẩn của helpdesk (1):** Helpdesk.
- **Tạo tay (5):** Calendar, Project CRMCore (ẩn, là trang cha), Công việc của tôi, Dự án và công việc,
  Quản trị Kho ("Tổng quan" đã chuyển sang `miyano_hrm`).
- **App bên thứ ba (2):** Education, Raven — chỉ gieo khi site có app đó.

## Quy tắc gieo (lúc cài và mọi lần migrate)

1. Workspace chưa có trên site → tạo.
2. Workspace đang đúng là bản gốc của app (nội dung trong database trùng file JSON của app, tức chưa ai
   chỉnh) → thay bằng bản site chính.
3. Workspace đã khác bản gốc → KHÔNG đụng tới. Site chính rơi vào trường hợp này cho mọi workspace.
4. Workspace thuộc module của app chưa cài → bỏ qua; lần migrate sau khi cài app đó sẽ gieo.
5. Thẻ số, biểu đồ, bảng điều khiển, khối HTML: chỉ tạo cái còn thiếu. Thẻ / biểu đồ đọc DocType hay báo
   cáo chưa có trên site thì chờ; bảng điều khiển chờ đủ mọi biểu đồ và thẻ số của nó.
6. Workspace chuẩn của erpnext mà site chính KHÔNG có ("ERPNext Settings", "ERPNext Integrations"; bản
   erpnext đã sửa bỏ tệp của chúng) → xoá. erpnext gốc tạo lại chúng ở mỗi lần migrate, nên mỗi lần migrate
   đều xoá lại (`setup.bo_workspace_thua`, chỉ chạy lúc cài / migrate / test để không xoá thư mục
   workspace của erpnext ở chế độ developer).

## Selling hay "Bán hàng"

Bản erpnext đã sửa đổi workspace "Selling" thành "Bán hàng" (commit 9502d9b), nhưng bản xuất site chính
ngày 04/12/2026 cho thấy người dùng đang dùng **"Selling" (hiện)**, còn **"Bán hàng" đang ẩn**. Module theo
site chính: gieo "Selling" như các workspace chuẩn khác, không gieo "Bán hàng", không ẩn hay xoá "Selling".
Site chính giữ nguyên bản ghi "Bán hàng" (đang ẩn) của mình.

## Điều cần biết

- **Nâng cấp erpnext / hrms:** nếu bản mới đổi file workspace và Frappe nạp lại bản gốc, lần migrate đó
  module thay lại bằng bản site chính (quy tắc 2). Thay đổi của bản mới trên workspace đó sẽ không hiện ra.
- **Bản trong app là ảnh chụp ngày 04/12:** chỉnh workspace trên site chính sau ngày đó không tự vào app.
- **Phiên bản app:** bản site chính của các workspace hrms / helpdesk được làm trên phiên bản hrms / helpdesk
  của site chính. Trên bản thử (hrms v15.56, helpdesk v1.28) chúng mở được, nhưng liên kết tới DocType
  không có ở phiên bản đang cài sẽ không hiện.
- **Vai trò trên workspace** chép theo site chính, bỏ vai trò chưa có trên site. Khi bật RBAC, module
  Access đặt lại vai trò theo ma trận phân quyền (hook của module này đứng trước hook RBAC).
- **Một chỗ cố ý khác site chính:** lối tắt "Task" trên workspace Projects ở site chính có bộ đếm lọc cứng
  theo email của một cá nhân. App không chép bộ lọc đó (không đưa email cá nhân vào mã nguồn); lối tắt
  vẫn còn, chỉ không có bộ đếm.
- **Chế độ developer:** lưu workspace công khai sẽ ghi file JSON vào thư mục app sở hữu module (kể cả
  erpnext). `setup.gieo()` bật cờ `in_migrate` trong lúc ghi để chặn việc đó.
- Hai thứ do module khác gieo, không chép lần hai ở đây: thẻ số "Lô hàng sắp hết hạn" (expiry_alert) và
  khối HTML "Lịch tháng dạng lưới" (`miyano_hrm`, `hr_customizations`).

## KHÔNG nằm trong module này

- Workspace đã là workspace chuẩn của app: Hợp đồng, Jira, Đối chiếu công nợ, Quản lý kho.
- Workspace thuộc phần người khác đang chuyển: Đồ dùng văn phòng, Bếp ăn, Truyền thông nội bộ, Mạng nội bộ.
- Workspace của app riêng: Kho khách hàng (miyano_portal), Máy quét PDA, Kho tài liệu.
- Workspace chỉ khác bản gốc ở vai trò (Financial Reports, Build, Welcome Workspace): vai trò do RBAC quản.
- 14 workspace đang ẩn trên site chính (trừ Project CRMCore và Support), trong đó có "Bán hàng", và 2
  workspace riêng của cá nhân.
- Thẻ số, biểu đồ, khối HTML không được workspace nào ở trên dùng.

## Kiểm chứng

- `miyano_workspace.tests.test_workspace` (13 test) trên site có hrms + helpdesk và site chỉ có erpnext:
  nội dung từng workspace, từng dòng bảng con, thẻ số / biểu đồ / khối HTML so với bản xuất; gieo lại
  không đổi gì; workspace đã chỉnh không bị thay; workspace còn là bản gốc thì được thay; cái thiếu được
  tạo lại; mọi workspace đã gieo mở được qua API của trang desk.
- Đầu-cuối: đưa toàn bộ workspace chuẩn về đúng bản gốc của app, xoá workspace tạo tay, chạy
  `bench migrate` thật → 27 workspace được thay, 6 được tạo, test qua; không file nào của erpnext /
  hrms / frappe bị ghi.
- Chưa kiểm: hiển thị trên trình duyệt (bố cục, khối HTML chạy JavaScript), số liệu của thẻ số và biểu
  đồ trên dữ liệu thật, và hành vi khi bật RBAC.
