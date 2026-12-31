# Miyano Reports (báo cáo tạo tay của site chính) — lưu ý khi triển khai

Lấy từ bản xuất site chính ngày 04/12/2026: 43 báo cáo người dùng tạo trên giao diện, lưu trong
database (39 Query Report viết bằng SQL, 3 Report Builder, 1 Custom Report) — không có file
trong bất kỳ app nào. Báo cáo "khoản tạm ứng" (Custom Report trên Employee Advance) nay do `miyano_hrm`
gieo (`miyano_hrm.miyano_hrm.hr_reports`, spec mục 5.9). "Báo giá chưa chốt" nay là Script Report
chuẩn của module (mục "Báo giá chưa chốt" bên dưới). `du_lieu/reports.json` còn 41 báo cáo (38 Query
Report, 3 Report Builder). Các số dưới đây tính cả báo cáo đã chuyển.

| Nhóm | Số báo cáo |
|---|---|
| Kho ("Kho - …": nhập xuất tồn, tra cứu, lô sắp hết hạn, biến động giá, đối soát đặt hàng…) | 9 |
| Mua hàng ("Mua hàng - …": công nợ, tuổi nợ, so sánh giá, lead time, yêu cầu mua chờ…) | 9 |
| Bán hàng (doanh thu & lợi nhuận gộp, hóa đơn quá hạn, đơn chưa giao, báo giá chưa chốt, khách có nguy cơ rời bỏ…) | 14 |
| Helpdesk | 4 |
| Dự án, CRM, đào tạo, nhân sự, khác | 7 |

## Cách chuyển: gieo bản ghi, không biến thành báo cáo chuẩn

`du_lieu/reports.json` chép nguyên câu SQL, đoạn JS bộ lọc, cấu hình, bộ lọc và vai trò của từng
báo cáo. `setup.gieo_bao_cao` (chạy lúc cài và ở mọi lần migrate) **chỉ tạo báo cáo còn thiếu**:

- trên site chính mọi báo cáo đã có sẵn nên không có gì bị đụng tới, kể cả bản người dùng đã sửa;
- trên site mới, báo cáo được tạo y như trên site chính (vẫn là báo cáo không chuẩn, sửa được
  trên giao diện);
- báo cáo của app chưa cài (helpdesk, hrms, education) được bỏ qua và tự gieo ở lần migrate sau
  khi cài app đó;
- vai trò không có trên site thì bỏ dòng vai trò đó; module không có thì dùng module của app.

Lý do không chuyển thành báo cáo chuẩn: tên nhiều báo cáo có ký tự không dùng làm tên thư mục
được ("Đơn hàng chưa giao / chưa xuất hóa đơn"), và người dùng đang tự sửa SQL trên site chính.
Hệ quả: **sửa một báo cáo trên site chính sau ngày xuất thì bản trong app cũ đi**; site đã có báo
cáo sẽ không nhận bản mới từ app. Muốn quản lý bằng code thì phải chuyển từng báo cáo thành báo
cáo chuẩn — đó là việc khác.

## Điều cần biết

- "Báo giá chưa chốt": xem mục riêng bên dưới.
- Bộ lọc Công ty (8 báo cáo bán hàng gieo sẵn và "Báo giá chưa chốt") lấy công ty mặc định của người
  dùng / site bằng JS `onload`; bản xuất gốc viết cứng "Miyano". Patch `bo_cong_ty_co_dinh` sửa báo cáo
  đã có trên site khi chưa ai sửa JS của nó.
- Các báo cáo "Kho - …" lọc kho văn phòng theo tên viết cứng "Kho văn phòng - M".
- Một báo cáo Script Report đang bật, "Bảng theo dõi chứng từ Mua hàng - Bán hàng", không gieo
  theo cách này mà được chuyển thành báo cáo chuẩn có code trong module Miyano Buying Selling
  (Script Report không chuẩn chỉ chạy khi bật Server Script).

## "Báo giá chưa chốt": Script Report chuẩn (ERP-09, 11/12/2026)

Query Report gốc đọc `Quotation.workflow_state`, trường chỉ có khi site có Workflow cho Quotation.
Trên site chính đó là Workflow "Quotation - Client Portal" của cổng khách hàng, tạo tay: không có
trong app này, trong bản fork, hay trong repo `miyano_portal` (repo đó chỉ tạo "Sales Order - Client
Portal"). Site không có workflow (site trắng, `miyano2` trên v16) thì báo cáo lỗi
`Unknown column 'q.workflow_state'`.

- Báo cáo nay là Script Report chuẩn: `report/báo_giá_chưa_chốt/`. Câu SQL, cột (nhãn, kiểu, độ
  rộng, thứ tự), bộ lọc, vai trò giữ nguyên; cột "Bước duyệt" chỉ có khi Quotation có
  `workflow_state`. Cột vẫn trả dạng chuỗi như Query Report nên `fieldname` không đổi.
- Patch `patches/v1_0/chuyen_bao_cao` (pre_model_sync, gọi cả trong `before_install`) chuyển bản ghi
  Query Report đã có trên site thành báo cáo của module. **Bản SQL người dùng tự sửa trên site
  chính (nếu có) bị thay** bằng bản trong app.
- Không đóng gói Workflow vào app này: làm vậy là áp quy trình cổng khách hàng lên mọi site. Không
  bỏ cột: trên site chính cả 5 báo giá đang mở đều có bước của cổng (11/12/2026). Việc còn lại
  (kế hoạch nâng cấp mục 6.5, workflow tạo tay phải vào code): đưa Workflow "Quotation - Client
  Portal" vào `miyano_portal`, cạnh `setup/install_workflow.py`.

## KHÔNG nằm trong module này

- 5 báo cáo TT99 (kết quả kinh doanh, lưu chuyển tiền tệ, tình hình tài chính, thuyết minh
  BCTC): thuộc module Kế toán VN.
- "Đơn chậm xử lý": của cổng khách hàng. Báo cáo hợp đồng, bếp ăn, lô sắp hết hạn (Script
  Report): đã thuộc module tương ứng.
- Hai Script Report đang tắt ("Theo dõi chứng từ PO - SO", "Bảng theo dõi chứng từ MH-BH (thử
  doanh thu KH)").
- Thẻ số (52), biểu đồ (47), bảng điều khiển và workspace đang gắn các báo cáo này: chưa chuyển.

## Kiểm chứng

`tests/test_bao_cao.py`: bản ghi được gieo giống bản xuất (SQL, JS, cấu hình, bộ lọc, vai trò);
mọi Query Report có DocType trên site đều chạy được với bộ lọc trống (37 báo cáo trên site thử
có helpdesk và hrms; báo cáo đào tạo không chạy được ở đó); gieo lại không tạo thêm, không ghi đè bản đã sửa; báo cáo bị xoá được gieo
lại. `tests/test_bao_gia_chua_chot.py`: "Báo giá chưa chốt" cho đúng kết quả câu SQL gốc trên site
có workflow, chạy được khi không có (chỉ thiếu cột "Bước duyệt"), patch chuyển đúng bản ghi cũ. Site thử không có dữ liệu nghiệp vụ nên bài này chứng minh SQL hợp lệ với cấu trúc bảng,
**không** chứng minh số liệu đúng — số liệu là của chính câu SQL gốc.
