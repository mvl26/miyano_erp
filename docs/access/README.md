# Access (RBAC — phân quyền theo ma trận TK_01)

Chuyển từ mvl26/erpnext:
- `develop` tại commit `95890ea`: RBAC của hivx, gồm 9 commit ngày 26–27/10/2026, cộng vai trò Jira của Tiennt và report Đối chiếu mua vào bán ra của vietbuihoang trong ma trận;
- cộng 2 commit của nhánh `feat/rbac-permissions` chưa vào develop: `87d015a` (công tắc `workflows_enabled`, đang tắt 15 workflow duyệt) và `4758806` (dọn workflow "MVL Duyệt thanh toán" của mvl_accounting).

Tên module trong app là "Access", giữ đúng tên gói `access` của bản erpnext. Tên DocType, tên role, tên Role Profile và tên workflow không đổi.

| Trước (trong erpnext) | Nay (trong miyano_erp) |
|---|---|
| `erpnext/access/` (ma trận, sync, cleanup, cutover, các chốt chặn H1–H11, test) | `miyano_erp/access/` |
| Single "MVL Approval Limits" (hạn mức H1, H2, H3) trong module "Setup" | `access/doctype/mvl_approval_limits/`, module "Access" |
| `hooks.py` của erpnext: `after_migrate` (sync, đứng cuối), `permission_query_conditions` / `has_permission` (35 DocType nhân sự + Contract), `doc_events` (`"*"`, ToDo, User, 7 DocType kiểm toán, Quotation, SO, PO, SI, PI, Payment Entry), `scheduler_events` daily | `miyano_erp/hooks.py`, cùng thứ tự trong từng danh sách |
| Sửa thẳng lõi: 4 hàm tạo bút toán hệ thống đặt `ignore_permissions` (`deferred_revenue`, `payment_reconciliation`, `accounts/utils`, `accounts_controller.create_advance_and_reconcile`) và kiểm giá H2 trong `update_child_qty_rate` | Vá hàm tập trung `access/core_patches.py`: kiểm mã băm hàm gốc, chèn đúng các dòng đó, áp ở `before_request` / `before_job` / `before_tests`. Hàm sau khi vá giống từng ký tự hàm của bản erpnext đã sửa (`tests/test_core_patches.py`) |
| `docs/rbac/` | `docs/access/` (lệnh trong RUNBOOK đã đổi sang `miyano_erp.access`) |

Các chỗ đổi khi chuyển, ngoài việc đổi đường dẫn `erpnext.access` → `miyano_erp.access`:
- Phạm vi app của ma trận (`site.APPS`, `settings.APPS`) có thêm `miyano_erp`. Module đã tách sang app (TBYT, Warehouse Operations, HĐĐT…) vẫn do ma trận quản quyền, và Module Profile vẫn chặn được chúng (`tests/test_app_scope.py`).
- Tên 6 Role Profile VN cũ (`VN_ROLE_PROFILES`, để cleanup và cutover gỡ) được lấy từ module kế toán VN đang có trên site: `miyano_erp.vietnam_accounting` hoặc `erpnext.regional.vietnam`. Site không có module kế toán VN thì danh sách rỗng (`cutover.vn_role_profiles`).
- Test gọi sang module khác dùng đường dẫn trong app: HĐĐT là `miyano_erp.miyano_einvoice`, thông báo chuỗi cung ứng là `miyano_erp.supply_notification`, chốt kiểm role của ba trang PDA là `miyano_erp.warehouse_operations.tests.test_vai_tro_pda.GUARDS`.
- Áp lại phần RBAC trong module kho (mục C1 của commit `1986cf5`): `vitri/vai_tro.py`, bộ role `VAI_TRO_*` của 8 tệp `vitri/` (không còn `System Manager` sau go-live, thêm `MVL Kho PDA` cho quét, xếp, lấy hàng, đặt ô), role `MVL Kho PDA` trên 3 trang PDA, `tests/test_vai_tro_pda.py`. Lúc tách Warehouse Operations sang app, phần này bị gỡ vì nó import `erpnext.access`, và được lưu ở `docs/warehouse_operations/rbac-patches/rbac-vai-tro-kho-1986cf5.patch` để áp lại khi RBAC chuyển sang app (`docs/warehouse_operations/LUU_Y_QUAN_TRONG.md` mục B). Nhánh này áp patch đó, chỉ đổi import sang `miyano_erp.access`. Khi cờ `mvl_rbac_enabled` tắt, `System Manager` vẫn vận hành kho như trước.

## Thứ tự hook sau khi chuyển

Frappe chạy hook theo thứ tự app cài trên site: frappe, erpnext, hrms, (assetcore…), rồi miyano_erp.
- `after_migrate`: trên bản erpnext đã sửa, sync RBAC đứng cuối danh sách của erpnext, tức là trước hrms và assetcore. Nay nó đứng cuối danh sách của miyano_erp, tức là sau hrms và assetcore.
  - Profile ghép `RP-*+AC-*` dựng từ profile assetcore của chính lần migrate đó, không còn chậm một nhịp (R-12).
  - Lần migrate đầu tiên có `workflows_enabled` tắt mà sync đã từng sửa workflow "Cong Tac Approval" (WF-BT): cleanup xoá workflow này sau khi hrms đã chạy xong, nên hrms chỉ dựng lại bản gốc ở lần migrate kế tiếp. Trên bản erpnext đã sửa, hrms dựng lại ngay trong cùng lần migrate. Chạy `bench migrate` hai lần thì kết quả giống nhau. Việc này chỉ xảy ra khi site đã bật `mvl_rbac_enabled` và đã sync với workflow bật.
- `doc_events "*"`: chốt chặn workflow chạy sau mọi hook `"*"` của erpnext và hrms. `validate` vẫn đứng cuối (R-16) và `before_validate` vẫn chạy trước controller (R-15).

## Triển khai

Nhánh này đi cùng nhánh `feat/tach-rbac-sang-miyano-erp` của mvl26/erpnext (nhánh đó chỉ commit trên máy, chưa đẩy). Hai nhánh phải lên trong cùng một lần `bench migrate`. Nhánh erpnext làm các việc sau:
- gỡ `erpnext/access`, DocType "MVL Approval Limits", `docs/rbac`, các hook RBAC và 5 chỗ sửa lõi (các tệp đó trở lại giống ERPNext v15.83.0);
- để lại hai tệp đệm `erpnext/access/permissions/sync.py` (`is_enabled`) và `matrix.py` (`load_matrix`) cho einvoice, supply_notification, warehouse_operations và kế toán VN còn nằm trong erpnext.

Patch `access.patches.chuyen_module_access` (pre_model_sync) tạo Module Def "Access" và đổi module của "MVL Approval Limits" từ "Setup" sang "Access". Hạn mức đã nhập giữ nguyên.

Bản vá lõi có hiệu lực cho cả tiến trình. Lệnh chạy tay không đi qua request hay job (`bench execute`, `bench console`) thì gọi `miyano_erp.access.core_patches.apply()` trước, nếu lệnh đó tạo bút toán hệ thống hoặc chạy "Update Items".
