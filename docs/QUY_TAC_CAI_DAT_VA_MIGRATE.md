# Cài đặt và migrate miyano_erp: quy tắc để không lặp lại sự cố Module Def

## Chuyện đã xảy ra

- DB production có Module Def ghi `app_name = erpnext` cho các module mà miyano_erp giữ nguyên tên: TBYT, Warehouse Operations, Supply Notification, Contract Management (kiểm kê cloud 30/11/2026). Các dòng này do bản erpnext đã sửa tạo ra.
- Frappe không tự dọn chúng. Bỏ module khỏi `modules.txt` của erpnext rồi `bench migrate` thì dòng vẫn còn. Chỉ `bench uninstall-app` mới xoá, và nó xoá luôn bảng dữ liệu của mọi DocType trong module.
- `bench install-app miyano_erp` tạo Module Def bằng `insert` thường. Gặp dòng có sẵn là dừng với `DuplicateEntryError` và hoàn tác cả lần cài.
- Site trắng, site dev và CI không có các dòng cũ nên không bao giờ thấy lỗi. Bản sửa cho TBYT (#16) bị gỡ (#21) mà không test nào đỏ. Contract Management chưa từng có xử lý.

## Hai đường cài khác nhau

| | `bench install-app` | `bench migrate` |
|---|---|---|
| Thứ tự | `before_install` → tạo Module Def → đồng bộ DocType → `after_install` | `before_migrate` → patch → đồng bộ → `after_migrate` |
| Patch của app | Chỉ đánh dấu là đã chạy, **không chạy** | Chạy patch chưa chạy |
| Module Def | `insert` thường: trùng là dừng | Không tạo cho module không có DocType; không xoá Module Def thừa |
| Bản ghi mất file | Không đụng | Xoá định nghĩa DocType chuẩn không còn file (bảng dữ liệu còn). v16 xoá thêm Report, Page, Workspace chuẩn không còn file |

Hệ quả: việc gì patch làm mà site production cần ngay lúc cài thì phải làm cả trong `before_install` / `after_install`.

## Module Def: một chỗ lo chung

`miyano_erp/module_defs.py`:

- `before_install`, hook **đầu tiên** trong `hooks.py`: ghi nhớ rồi xoá Module Def trùng tên module của app để Frappe tạo lại. Dừng nếu một app khác đã cài vẫn khai cùng module.
- `ensure`, chạy ở `before_migrate`: tạo Module Def còn thiếu, chuyển Module Def đang ghi app khác về miyano_erp. Cũng dừng nếu app khác còn khai cùng module.
- `da_co_truoc_khi_cai(module)`: hook cài đặt nào cần biết site đã có module trước khi cài (để không gieo lại dữ liệu) thì gọi hàm này, như Supply Notification. Không tự tra bảng Module Def, vì lúc đó dòng cũ đã bị xoá.

Thêm module mới, hoặc chuyển module từ app khác sang mà giữ tên: chỉ cần thêm vào `modules.txt`. **Không** viết hook hay patch Module Def riêng cho từng module.

Test `miyano_erp/miyano_erp/tests/test_module_def_cai_dat.py` dựng lại đúng trạng thái DB cloud, chạy các hook `before_install` thật rồi gọi `add_module_defs` như Frappe.

## Kiểm tra site: `bao_cao`

```bash
bench --site <site> execute miyano_erp.module_defs.bao_cao
```

| Mục | Nghĩa | Cần làm |
|---|---|---|
| `thieu` | Module được app khai, site chưa có Module Def | `bench migrate` |
| `sai_app` | Module Def ghi app khác app đang khai module | `bench migrate` (hoặc `install-app` lần đầu) chuyển về đúng app |
| `trung` | Hai app đã cài cùng khai một module | Gỡ module khỏi app kia trước. Cài và migrate miyano_erp đều dừng cho tới lúc đó |
| `mo_coi` | Module Def chuẩn mà không app nào đã cài khai | Dòng thừa, ví dụ Einvoice, Debt Reconciliation của erpnext trên cloud. Kiểm không còn DocType hay Report trỏ tới rồi mới xoá, bằng patch |
| `tao_tay` | Module Def tạo tay trên site (`custom = 1`) | Vi phạm quy tắc bên dưới: đưa vào code hoặc xoá |
| `doctype_mat_file` | DocType chuẩn mà app của module không có file | `bench migrate` sẽ xoá định nghĩa (bảng dữ liệu còn). Trước go-live phải bằng 0, hoặc từng dòng có lý do |
| `report_mat_file`, `page_mat_file` | Report, Page chuẩn không có file | Migrate v16 sẽ xoá. Như trên |

## Diễn tập trên bản sao production

Làm mỗi khi thêm, chuyển hoặc đổi tên module, khi đổi hook cài đặt, và trước mọi lần go-live:

1. Restore backup production mới nhất lên một site staging. Không dùng site dev hay site trắng: chúng không có dữ liệu và cấu hình cũ của production.
2. Chạy `bao_cao`, lưu kết quả làm mốc "trước".
3. Chạy **đúng** các lệnh sẽ chạy khi go-live: lần đầu là đổi code, `bench migrate`, `bench install-app miyano_erp`; các lần sau là `bench migrate`.
4. Chạy lại `bao_cao`. So với mốc: không được có mục mới ở `thieu`, `sai_app`, `trung`, `*_mat_file`.
5. So số liệu kiểm soát như mục 7.3 của kế hoạch nâng cấp v16 (cân đối số phát sinh, tồn kho, công nợ).

Job CI `Server (cai-dat)` làm một bản thu nhỏ trên mỗi PR: dựng site có 7 Module Def cũ của erpnext như cloud, rồi `install-app`, `migrate`, `bao_cao` và test Module Def. Job này không thay được việc diễn tập, vì không có dữ liệu thật.

## Không tạo bằng tay trên production

Không tạo hay sửa trực tiếp trên site production, kể cả qua `erp_ai` (tài khoản `ai.agent`):

- Module Def, DocType;
- Report, Page, Workspace chuẩn;
- Custom Field, Property Setter, Client Script, Server Script.

Mọi thay đổi đi vào app `miyano_erp`, qua review, rồi lên site bằng `bench migrate`. `bao_cao` (mục `tao_tay`, `mo_coi`) và script kiểm kê ở mục 6.4 của kế hoạch nâng cấp v16 phát hiện vi phạm.

## CI và review

- CI chạy đúng bản production sẽ dùng: Frappe v15.120.1 (bản trên cloud), ERPNext v15.83.2, hrms v15.51.0 (bản fork ghi), Python 3.12 và MariaDB 10.11 như cloud. Bản vá lõi của app (`core_patches`) chỉ được áp khi mã băm hàm gốc khớp bản ERPNext này; ERPNext khác thì không tạo được công ty TT99 và các bản vá RBAC không được áp. ERPNext v15.83.0 ghi trùng 11 trường trong `field_order` của Stock Settings, mọi lần tạo Custom Field trên Stock Settings (kể cả `install-app miyano_erp`) dừng ở `UniqueFieldnameError`; v15.83.2 đã sửa và chỉ thêm 8 commit sửa lỗi.
- CI có ba job:
  - `Server (cai-dat)`: cài lên DB giống production, migrate, `bao_cao`, test Module Def. Phải xanh.
  - `Server (toan-bo)`: site trắng, RBAC tắt (production trước go-live), toàn bộ test.
  - `Server (rbac)`: site trắng, RBAC bật và đã đồng bộ (production sau go-live), toàn bộ test.

  Bài chỉ đúng ở một cấu hình thì tự bỏ qua ở cấu hình kia: bài cần ma trận đã đồng bộ bỏ qua khi `mvl_rbac_enabled` tắt; bài so với kết quả ghi trên site gốc (RBAC tắt) bỏ qua khi RBAC bật.
- Dữ liệu dùng chung cho test (công ty, kho, đối tác, người dùng của site dev cũ) dựng trong `miyano_erp/testing.py` (`before_tests`). Fixture Employee dùng `testing.nguoi_duyet_bat_buoc()`: khi RBAC bật, người duyệt nghỉ phép và chi phí là bắt buộc.
- Chủ repo bật branch protection cho `develop`: bắt buộc check `Server (cai-dat)` và `Frappe Linter` xanh, cần 1 người duyệt. Thêm `Server (toan-bo)` vào danh sách bắt buộc khi bộ test đã xanh trên site trắng.
- PR sửa lỗi cài đặt hoặc migrate phải kèm test tái hiện lỗi, dựng đúng trạng thái DB gây lỗi, không chỉ chạy trên site trắng.
- PR revert ghi lý do, và kiểm commit bị gỡ có đang chặn lỗi nào (đọc message, chạy test).
