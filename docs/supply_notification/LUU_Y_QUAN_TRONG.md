# Supply Notification — LƯU Ý QUAN TRỌNG (đọc trước khi triển khai)

Module `miyano_erp/supply_notification` (thông báo chuỗi cung ứng) chuyển từ `mvl26/erpnext`, nhánh `develop` tại `95890eac` (30/11/2026). Tên module giữ nguyên "Supply Notification", nên 12 DocType và dữ liệu trên site không đổi.

## A. Đã kiểm trên bench nào

ERPNext gốc v15.83.0 + Frappe v15.113.4, không có bản erpnext đã sửa:

| Việc | Kết quả |
|---|---|
| `bench install-app miyano_erp` trên site mới | Chạy sạch; tạo công ty đầu tiên thì gieo 13 điểm, 3 mẫu câu |
| `bench migrate` trên site đã cài miyano_erp từ trước | Chạy sạch; patch `gieo_lan_dau` gieo 13 điểm, 3 mẫu câu |
| 16 file test trong `tests/` và 2 test báo cáo | 243 bài xanh (3 bài tự bỏ qua) |
| Duyệt một Purchase Order thật | Điểm NTF-03 bắn, ghi nhật ký gửi (cần worker đang chạy) |

**Chưa kiểm:** đường nâng cấp một site ĐANG chạy module trong bản erpnext đã sửa (đổi Module Def, giữ dữ liệu, không gieo lại). Code cho đường này có, nhưng chưa có bản erpnext đã gỡ module để thử.

## B. Khác gì so với lúc nằm trong erpnext

| Trước (trong erpnext) | Nay (trong miyano_erp) |
|---|---|
| `erpnext/setup/department_catalog.py` | `supply_notification/department_catalog.py` |
| `dispatch.py` nhập `is_enabled` từ `erpnext.access.permissions.sync` | `dispatch.is_enabled` đọc thẳng `mvl_rbac_enabled` trong site config; hành vi như cũ |
| Đoạn gieo điểm chèn trong `Company.on_update` | `doc_events["Company"]["on_update"]` → `setup.gieo_khi_tao_cong_ty_dau_tien` |
| 2 file JS nhập trong `erpnext.bundle.js` | `app_include_js` → `public/js/supply_notification/` |
| `doc_events["*"]`, 2 job định kỳ, `after_migrate`, `extend_bootinfo` trong `erpnext/hooks.py` | `miyano_erp/hooks.py` |
| Patch `add_supply_notification_module_def`, `seed_supply_notification_points` | Patch `tach_app.chuyen_module_def_supply_notification`, `supply_notification.patches.v1_0.gieo_lan_dau`, hook cài đặt trong `setup.py` |

Namespace JS đổi từ `erpnext.supply_notification` sang `miyano_erp.supply_notification`. Client Script nào trên site gọi tên cũ thì phải sửa.

## C. Việc còn lại ở phía erpnext

1. **Gỡ module khỏi bản erpnext đã sửa** trước khi cài hoặc migrate miyano_erp trên site đang dùng bản đó: thư mục `erpnext/supply_notification/`, dòng trong `modules.txt`, các hook trong `hooks.py`, 2 dòng import trong `erpnext.bundle.js`, đoạn gieo trong `company.py`. Nếu erpnext còn khai module, miyano_erp dừng lại và báo lỗi — hai app cùng khai thì mỗi sự kiện gửi hai thông báo.
2. **`Company.create_default_departments`** của bản erpnext đã sửa gọi `erpnext.setup.department_catalog` để tạo bộ phòng ban tiếng Việt. File đó nay nằm ở miyano_erp. Phải chọn: để `company.py` gọi sang miyano_erp, hoặc bỏ sửa đổi đó (công ty mới sẽ có phòng ban tiếng Anh của bản gốc; `ensure_departments` vẫn tạo bù phòng mà điểm thông báo cần).
3. **Phần RBAC ở lại erpnext** còn gọi module theo tên: `access/permissions/matrix/doctypes_erpnext_finance.json` (6 DocType của module) và `access/tests/test_workflow_guard.py` (khẳng định `erpnext.supply_notification.events.on_change` có trong hook của erpnext — sẽ đỏ sau khi gỡ).
4. **Thứ tự `on_change`:** trong erpnext, móc của module đứng TRƯỚC `access.workflow_guard.on_change` trong cùng một danh sách. Sang app riêng, hook của erpnext chạy trước hook của miyano_erp, nên thứ tự đảo lại. Chưa kiểm hai móc có phụ thuộc thứ tự không.

## D. Patch cũ của module

`patches/v1_0/migrate_supply_notification_v2.py` và `khoa_dieu_kien_diem_thong_bao.py` **không khai trong `patches.txt`**: site đang chạy đã chạy chúng dưới tên cũ (`erpnext.patches.v15_0...`), khai lại là chạy lại patch chuyển dữ liệu. Giữ file vì là tài liệu của lần chuyển đổi.

## E. Gieo dữ liệu mặc định — đúng một lần

Quyết định 10/11/2026 vẫn giữ: `after_migrate` không gieo gì. Ba đường gieo, mỗi site chỉ đi một đường:

- tạo công ty đầu tiên (`Company.on_update`);
- `install-app` trên site đã có công ty và chưa từng có module (`setup.after_install`);
- `migrate` trên site đã cài miyano_erp từ trước khi có module (patch `gieo_lan_dau`; bỏ qua nếu nhật ký patch còn dòng gieo cũ của erpnext hoặc site đã có điểm).

## F. Tài liệu nghiệp vụ

Spec và BA của module vẫn nằm ở repo erpnext (`docs/`, `docs/superpowers/specs/2026-09-23-thong-bao-tu-thiet-lap-design.md`), chưa chuyển sang đây. Docstring trong `setup.py` còn trỏ tới đường dẫn đó.
