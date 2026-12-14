# Contract Management (nghiệp vụ hợp đồng) — lưu ý khi triển khai

## Module này khác các module đã tách ở chỗ nào

Nghiệp vụ hợp đồng trên site gốc **không nằm trong code của erpnext**. Nó sống trong database:
31 Server Script, 9 Client Script, 2 Script Report, 2 DocType tạo tay, khoảng 40 trường tuỳ
biến và Property Setter — cộng với phần sửa thẳng `Contract` / `Blanket Order` trong bản
erpnext đã sửa (thêm trường, hợp đồng dạng cây, bỏ hàm `Contract.autoname`).

Module đưa tất cả về code. Logic được chuyển **nguyên văn**, không cải tiến, không sửa lỗi:
mục tiêu là cài app xong thì chạy như site gốc.

## Triển khai trên site gốc (site đang chạy nghiệp vụ hợp đồng)

```bash
# cập nhật code app (git pull, KHÔNG bench update), rồi:
bench --site <site> migrate
```

Migrate tự làm các việc sau, không cần thao tác tay:

1. Hai DocType `Contract Category`, `Contract Reminder Log` thành DocType của app (bỏ cờ
   `custom`). Dữ liệu giữ nguyên.
2. Hai Script Report thành báo cáo chuẩn của module (code trong `report/`).
3. **Tắt** (không xoá) 31 Server Script và 9 Client Script cũ — danh sách tên trong
   `patches/v1_0/tat_script_cu.py`. Để cả script lẫn code cùng chạy thì mỗi kiểm tra chạy
   hai lần và mỗi email nhắc gửi hai lần.
4. Tạo bù trường tuỳ biến / Property Setter còn thiếu. Cái đã có thì không ghi đè.

Sau migrate: bench **không còn cần** `server_script_enabled` cho nghiệp vụ hợp đồng.

Nếu sau này ai đó sửa một Server Script cũ rồi bật lại, nó sẽ chạy song song với code. Sửa
nghiệp vụ thì sửa trong module.

## Cài trên site ERPNext gốc

`bench --site <site> install-app miyano_erp` dựng đủ: trường, Property Setter, vai trò "Duyệt
hợp đồng khung", 10 Loại hợp đồng, phân quyền trên Contract / Blanket Order, workspace "Hợp
đồng" và hai khối HTML của nó.

## Những giá trị viết cứng (giữ nguyên từ script gốc)

| Giá trị | Ở đâu | Ý nghĩa |
|---|---|---|
| `2026-11-02` | `chung_tu.HIEU_LUC` | Chứng từ tạo từ ngày này mới bắt buộc hợp đồng |
| `Kho văn phòng - M` | `chung_tu.KHO_VAN_PHONG` | Đơn/phiếu chỉ nhập kho này được miễn hợp đồng. Tên kho gắn với công ty viết tắt "M" |
| 4 tên Loại hợp đồng | `chung_tu.LOAI_HANG_HOA` | Loại hợp đồng hàng hóa: phải có thỏa thuận khung, giá theo khung. Đổi tên loại trên giao diện là mất quy tắc này |
| `80` | `nhac_viec.NGUONG` | Ngưỡng cảnh báo khối lượng thỏa thuận khung |
| `01:30`, `07:00`, `07:10`, `07:15` | `hooks.py` | Lịch của bốn việc chạy nền, theo giờ máy chủ |

Email nhắc chạy bằng scheduler: bench phải bật scheduler và có worker.

## Phụ thuộc ngoài module

- Đơn bán được miễn hợp đồng khi `custom_loai_don` là "Mua lẻ" / "Theo bảng giá" / "Theo báo
  giá" hoặc `custom_nguon_don` là "Client Portal", và ô `custom_hdnt` được điền theo thỏa
  thuận khung. Ba trường đó của `miyano_portal`; site không có thì các nhánh này không chạy.
- Hóa đơn bán được miễn khi có `student` / `fee_schedule` (app Education).
- Báo cáo "Lịch hết hạn và thanh toán hợp đồng" liệt kê thêm Hợp đồng lao động nếu site có
  DocType `Employment Contract` (DocType tạo tay của mảng nhân sự, **chưa** được tách).
- Phân quyền RBAC (`erpnext/access`) của bản erpnext đã sửa cũng ghi Custom DocPerm trên
  Contract / Blanket Order. Module chỉ gieo phân quyền khi DocType chưa có Custom DocPerm nào.

## Kiểm chứng tương đương với site gốc

`contract_management/tests/`:

- `goc/server_scripts.json`, `goc/reports.json`: **nguyên bản** script của site gốc.
- `site_doi_chung.py`: dựng site đối chứng = ERPNext gốc + các script nguyên bản đó.
- `kich_ban.py`: 155 bước nghiệp vụ đi qua đường người dùng đi (tạo, lưu, duyệt, hủy chứng
  từ; việc chạy nền; báo cáo), chạy được trên cả hai loại site.
- `goc/ket_qua_goc.json`: kết quả của bộ kịch bản trên site đối chứng.
- `test_doi_chieu_site_goc.py`: chạy bộ kịch bản trên site cài app, so từng bước với kết quả
  gốc (lỗi, thông báo, giá trị trường, email, nhật ký nhắc, dòng báo cáo).
- `test_cau_truc.py`: trường, thứ tự trường và thuộc tính form so với metadata chụp từ site
  gốc (`goc/meta_site_goc.json`).
- `test_noi_day.py`: hook, thứ tự hook, lịch chạy, patch tắt script cũ.

Khi nghiệp vụ trên site gốc thay đổi trước ngày chuyển: chép lại script vào `goc/`, ghi lại
kết quả chuẩn (lệnh ở đầu `site_doi_chung.py`), rồi sửa code cho test xanh trở lại.

## Chưa kiểm chứng

- Chưa chạy trên bản sao database của site gốc thật; site đối chứng là ERPNext gốc nạp script
  và trường của site gốc.
- JS trên form (chép nguyên văn từ Client Script) mới kiểm ở mức "được nạp vào form"; chưa
  bấm thử từng nút trên trình duyệt.
- Hai báo cáo Report Builder ("Công nợ theo hợp đồng", "Sổ đăng ký hợp đồng") chép nguyên
  cấu hình cột; chưa so dữ liệu.

## Đối chiếu với site chính (cấu hình xuất ngày 04/12/2026)

Module ban đầu được chuyển từ site thử. Site chính khác ở mấy điểm sau, và module theo site chính:

- Ba Server Script đang **tắt** trên site chính, nên hàm tương ứng còn trong code nhưng **không
  được nối hook**: "Hợp đồng - Gắn thỏa thuận khung" (`hop_dong.gan_thoa_thuan_khung`), "Hợp
  đồng - Kiểm tra khi lưu" (`hop_dong.kiem_tra_khi_luu`), "Hợp đồng - Bắt buộc trên Purchase
  Order" (`chung_tu.bat_buoc_tren_don` cho đơn mua; đơn bán vẫn bật). Muốn bật lại thì nối
  hook trong `hooks.py` và ghi lại kết quả chuẩn.
- Client Script "Hợp đồng - Lọc trên Purchase Order" trên site chính còn tự điền hợp đồng khi
  nhà cung cấp có đúng một hợp đồng Active; JS của module dùng bản đó.
- Nội dung 28 script còn lại giống hệt giữa hai site.
- Trường tuỳ biến và Property Setter (`tuy_bien.json`) vẫn lấy từ site thử, CHƯA đối chiếu
  với bản xuất của site chính.
