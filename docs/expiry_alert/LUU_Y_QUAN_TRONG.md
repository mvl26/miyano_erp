# Expiry Alert (cảnh báo lô hàng sắp hết hạn) — lưu ý khi triển khai

## Module gồm những gì

Lấy từ bản xuất site chính ngày 04/12/2026. Trên site chính, một hàm `get_expiry_rows` được
chép lại ba lần trong ba đoạn script; nay là một hàm trong `lo_sap_het_han.py`.

| Nội dung | Trên site chính | Nay ở đâu |
|---|---|---|
| Báo cáo "Lô hàng sắp hết hạn" | Script Report trong database (module Stock) | `report/lô_hàng_sắp_hết_hạn/` — báo cáo chuẩn của module |
| Số trên thẻ "Lô hàng sắp hết hạn" | Server Script API `miyano_hsd_count_lo_sap_het_han` | `lo_sap_het_han.miyano_hsd_count_lo_sap_het_han` |
| Email + chuông 7h00 thứ Hai, thứ Năm | Server Script lịch "Cảnh báo HSD - Lô hàng sắp hết hạn (7h T2, T5)" | `lo_sap_het_han.gui_canh_bao`, cron `0 7 * * 1,4` |
| Trường "HSD tối thiểu khi xuất (tháng)" trên Item, Item Group | Custom Field | `du_lieu/tuy_bien.json` (tạo khi thiếu) |
| Thẻ số "Lô hàng sắp hết hạn" | Number Card | `du_lieu/tuy_bien.json` (gieo khi site chưa có) |

Ngưỡng của một lô: trường trên Mã hàng; để trống thì lấy của Nhóm hàng, rồi nhóm cha; không đâu
khai thì 6 tháng. Lô có hạn dùng trước ngày "hôm nay + ngưỡng" và còn tồn thì được cảnh báo.

API vẫn gọi được bằng tên cũ nhờ `override_whitelisted_methods`, nên thẻ số trên site chính
không phải sửa.

## Điều cần biết trước khi lên site chính

- **Giá trị viết cứng giữ nguyên như script gốc** (`lo_sap_het_han.py`): bốn vai trò nhận
  (Sales Manager, Sales User, Stock Manager, Purchase Manager), địa chỉ
  `https://erp.miyano.com.vn` trong đường dẫn tới báo cáo trong email, một hộp thư bị loại
  khỏi danh sách nhận email (vẫn nhận chuông).
- **Migrate tắt (không xoá) ba Server Script** "Cảnh báo HSD - …" và chuyển Script Report thành
  báo cáo chuẩn của module (xoá script lưu trong database, lùi mốc `modified` để bước đồng bộ
  nhận file của app). Bản "(7h T2-T7)" vốn đã tắt trên site chính.
- Thẻ số và trường tuỳ biến đã có trên site chính được giữ nguyên.

## KHÔNG nằm trong module này

- Báo cáo "Kho - Lô hàng sắp hết hạn" (Query Report, lọc theo số ngày): thuộc bộ báo cáo
  "Kho - …" dùng chung một đoạn JS, chưa chuyển.
- Các trường HSD trên Sales Order / Sales Order Item (HSD khách yêu cầu, ngoại lệ HSD): của
  cổng khách hàng.
- Workspace "Quản trị Kho", "Quản trị bán hàng", "Home" đang gắn thẻ số này: chưa chuyển.

## Kiểm chứng

- `tests/test_doi_chieu_site_goc.py`: 6 bước kịch bản (`tests/kich_ban.py`) chạy trên site đối
  chứng với Script Report và Server Script nguyên văn, và trên site cài app; so từng dòng báo
  cáo, số trên thẻ, người nhận, tiêu đề và toàn bộ HTML của email, nội dung chuông. Tồn kho của
  kịch bản được ghi thẳng vào sổ kho (cả kiểu số lô trên dòng sổ lẫn kiểu Serial and Batch
  Bundle), không qua chứng từ nhập xuất.
- `tests/test_noi_day.py`: trường, báo cáo chuẩn, thẻ số, lịch, patch tắt script cũ và patch
  chuyển báo cáo.

Chưa kiểm: thẻ số và báo cáo trên trình duyệt; đường nâng cấp trên bản sao database thật.
