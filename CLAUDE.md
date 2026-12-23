# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Dự án này là gì, đang đi về đâu

`miyano_erp` là app Frappe gom **mọi phần riêng của Miyano** ra khỏi bản `erpnext`/`hrms` đã sửa (fork `mvl26/erpnext`, `mvl26/hrms`) và ra khỏi DB production (Server/Client Script, Custom Field, Property Setter, DocType tạo tay, Report, Print Format, Workspace). Đích: `erpnext`, `hrms` trở về **đúng bản upstream**, rồi nâng lên v16. Kế hoạch: `docs/ke-hoach-nang-cap-v16-tach-app-miyano.md`. Hiện trạng đã tách gì, còn gì: `docs/TONG_QUAN_SO_VOI_ERPNEXT.md`.

Bước về upstream đã xong trên production ngày 10/12/2026 (v15 gốc, đã cài `miyano_erp`, `miyano_hrm`). Việc đang làm: sửa app để chạy được trên v16. Danh sách lỗi: `docs/loi-v16-miyano-erp.md`. Runbook nâng production: `docs/nang-v16-cloud.md`.

Nguyên tắc **ngược** với `CLAUDE.md` cũ trong fork erpnext ("sửa thẳng core để thành sản phẩm Miyano"). Ở repo này:

- **Không sửa** `apps/frappe`, `apps/erpnext`, `apps/hrms`. Mọi thứ nằm trong app này.
- Đang **chuyển**, không phải làm mới: giữ nguyên hành vi người dùng thấy trên site gốc. Không thêm tính năng, không đổi tên DocType, không biến đổi dữ liệu nghiệp vụ, trừ khi user yêu cầu.

## Đúng máy, đúng bench, đúng site

Trên máy này chỉ còn một bench với một site là `miyano`, dùng làm site test. Site production cũng tên `miyano`: nhầm máy là ghi sai DB. Bench `/home/miyano/frappe-bench2` và site `miyano2` đã xoá; tài liệu cũ trong `docs/` còn nhắc `miyano2` là ghi lại việc đã làm.

| Nơi                                                                                   | Là gì                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      | Dùng cho repo này?                                                                                                                                                                                                                                                                                                |
| -------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `/home/miyano/frappe-bench`                                                          | Bench duy nhất trên máy, **v16** từ 10/12/2026: frappe 16.65.0, erpnext 16.63.0, hrms 16.60.3 (upstream, nhánh `version-16`), Python 3.14, MariaDB 11.8. Cài `miyano_erp`, `miyano_hrm` (checkout nhánh `develop`) cùng `erp_ai`, `assetcore`, `telephony`, `helpdesk`, `raven`. Chạy kiểu production: supervisor giữ gunicorn (cổng 8000), worker, scheduler, redis (cổng 13000, 11000); nginx cổng 80 chỉ phục vụ site `miyano`. Không `bench start`. Sửa JS/CSS thì `bench build --app <app>`; sửa Python thì cần `sudo supervisorctl restart all` (sudo có mật khẩu: nhờ user chạy), chưa restart thì web và job nền vẫn chạy code cũ | **Có.** Mọi lệnh `bench` cho app này chạy ở đây                                                                                                                                                                                                                                                     |
| Site **`miyano`** (trên bench đó)                                                 | Site test duy nhất của app này, có dữ liệu thử, cài đủ 10 app. Là `default_site` của bench. Làm qua CLI (`migrate`, `console`) hoặc trình duyệt (nginx cổng 80, gunicorn cổng 8000)                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                        | **Có.** Site của mọi lệnh cho repo này. Đổi nhánh trong `apps/` là đổi code site này chạy. Code fork để đối chiếu (chỉ đọc): `/home/miyano/frappe-ref/erpnext-fork`, `/home/miyano/frappe-ref/hrms-fork`                                                                             |
| Production: VPS cloud, user `mvl`, bench `/home/mvl/frappe-bench`, site `miyano` | Dữ liệu thật từ 12/2025. Từ 10/12/2026 chạy **v15 gốc**: frappe nhánh `version-15` (`9f8ae9c`), erpnext v15.128.0, hrms v15.64.12, Python 3.12, MariaDB 11.8, `miyano_erp` và `miyano_hrm` nhánh `develop`. Lên v16 tại chỗ theo `docs/nang-v16-cloud.md`, đang dừng ở v15 (mục 6.5) chờ bản sửa                                                                                                                                                                                                                                                                                                                                                                       | **Không bao giờ** chạy lệnh, ssh, hay ghi qua API lên production. User tự chạy runbook                                                                                                                                                                                                                 |

- Site `miyano` trên máy này **không phải** bản sao production (nhiều công ty thử `_Test …`, RBAC tắt, bật `developer_mode`). `allow_tests` đang bật, nhưng vẫn không chạy test trên site này khi user chưa đồng ý (mục Test). Muốn biết "cái gì còn chỉ nằm trong DB production", dùng bản xuất `docs/kiem_ke_cloud/miyano_20261204_1708/` (gitignored), không tra DB local.
- `docs/kiem_ke_cloud/` và `docs/upgrade_v16/` bị gitignore vì chứa mã script và email nhân viên: không commit, không chép sang chỗ git theo dõi, không đăng lên đâu.
- `bench` tự tìm bench root khi chạy từ trong `apps/miyano_erp`, kể cả từ `.worktrees/*`. Nhưng site luôn nạp code của `apps/miyano_erp` (bản checkout chính), **không** nạp code trong worktree: sửa ở worktree rồi chạy migrate/test là đang chạy code khác.
- Không chạy `bench update` (README: cập nhật bằng `git pull`), `uninstall-app` (xoá luôn bảng dữ liệu của mọi DocType trong module), `drop-site`, `reinstall`, `restore` đè site, trừ khi user yêu cầu rõ.

### Phiên bản: máy dev v16, production và CI v15

- Production chạy v15 gốc (bảng trên). CI ghim đúng bộ đó: **Frappe v15.120.1** (= commit `9f8ae9c` của production), **ERPNext v15.128.0, hrms v15.64.12, Python 3.12, MariaDB 11.8**. hrms ≥ v15.64.11 cần erpnext ≥ v15.128.0: đừng ghép hrms mới với erpnext cũ.
- Bench trên máy dev là v16, nên **không site local nào giống production**. Hành vi v15 chỉ còn CI kiểm.
- Cho tới khi production lên v16, code trên `develop` phải chạy được **cả v15 lẫn v16**: production lấy `develop` cho cả hai bước (`docs/nang-v16-cloud.md` mục 7.2). Chỗ hai bản khác nhau thì chọn cách chạy được cả hai, hoặc rẽ theo phiên bản (`frappe.__version__` ở Python, `frappe.boot.versions.frappe` ở JS). Không bỏ phần v15 đang dùng chỉ vì v16 không cần.
- Bản vá lõi (`core_patches.py`) so mã băm mã nguồn hàm gốc. Khác mã băm thì bản vá **không được áp** (ghi "KHÔNG vá" ra stderr, không dừng), nên mỗi bản erpnext cần mã băm riêng. Đừng "sửa" bằng cách thêm mã băm mới khi chưa đọc lại hàm gốc của bản mới và sửa đoạn neo.

## Lệnh thường dùng

```bash
# Chạy từ apps/miyano_erp (hoặc bench root /home/miyano/frappe-bench). Luôn ghi rõ --site.
bench --site miyano migrate
bench build --app miyano_erp && bench --site miyano clear-cache
# Web, worker nạp code Python lúc supervisor khởi động: user chạy `sudo supervisorctl restart all`
bench --site miyano console
# Kiểm Module Def / DocType mất file trên site (đọc bảng ý nghĩa trong docs/QUY_TAC_CAI_DAT_VA_MIGRATE.md)
bench --site miyano execute miyano_erp.module_defs.bao_cao

# Lint, format: ruff (tab, nháy kép, 110 cột), eslint, prettier qua pre-commit (chưa cài vào .git/hooks)
pre-commit run --files <file...>
pre-commit run --all-files
```

### Test

```bash
bench --site <site-test> set-config allow_tests true
bench --site <site-test> run-tests --app miyano_erp                                   # toàn bộ
bench --site <site-test> run-tests --module miyano_erp.access.tests.test_scope        # một file
bench --site <site-test> run-tests --module miyano_erp.access.tests.test_scope --test <ten_ham>
bench --site <site-test> run-tests --doctype "<Tên DocType>"
```

- `before_tests` (`miyano_erp/testing.py`) **ghi dữ liệu vào site**: hai công ty VN "Miyano"/M và "Miyano Việt Nam"/MYN, kho, đối tác, tài khoản cổng, và áp bản vá lõi. Không chạy test trên site `miyano` khi user chưa đồng ý: nó là site duy nhất trên máy, không có site khác thay thế.
- Dựng site test như CI (`.github/workflows/ci.yml`): `bench new-site <ten> --install-app erpnext --install-app hrms`, rồi `install-app miyano_erp`. Cấu hình RBAC bật: `set-config --parse mvl_rbac_enabled 1`, `set-config --parse mvl_rbac_test_site 1`, `migrate` (log phải có "RBAC sync xong"), rồi `bench worker --burst`. `new-site` cần mật khẩu root MariaDB: hỏi user.
- Bài chỉ đúng ở một cấu hình tự bỏ qua ở cấu hình kia (cần ma trận đã sync thì bỏ qua khi RBAC tắt; so với kết quả ghi trên site gốc thì bỏ qua khi RBAC bật). Bài in PDF cần wkhtmltopdf và web server đang chạy cho site.
- CI có ba job cho mỗi bản (v15 như production, v16 như máy dev): `Server (cai-dat)` (cài lên DB giả lập Module Def cũ của cloud, migrate, `bao_cao`, test Module Def; bản v15 bắt buộc xanh), `Server (toan-bo)` (site trắng, RBAC tắt), `Server (rbac)` (RBAC bật). Job v16 mang tên `Server v16 (...)`, chưa chặn merge (`continue-on-error`). Đổi tên job v15 là làm hỏng check bắt buộc của branch protection.

## Kiến trúc

### Module và nguồn gốc

Mỗi dòng trong `miyano_erp/modules.txt` là một module, mỗi module một thư mục. Module chuyển từ fork **giữ nguyên tên** (TBYT, Warehouse Operations, Supply Notification, Contract Management, Access) nên DocType và dữ liệu trên site không đổi. Bảng "trước/nay" của từng module ở `README.md`.

**Trước khi sửa một module, đọc `docs/<module>/LUU_Y_QUAN_TRONG.md`** (hoặc `README.md` với `access`, `telegram`, `vietnam_accounting`): ở đó ghi những việc cố ý chưa làm, phần còn nằm ở fork, và điều kiện triển khai.

Phần chuyển từ DB production về code đi theo một khuôn chung trong module:

- `setup.py`: `before_install` / `after_install` / `after_migrate`, các hàm `dam_bao_*` chỉ tạo cái còn thiếu, chạy lại không sao.
- `tuy_bien.json` (ở gốc module hoặc trong `du_lieu/`) và các JSON khác trong `du_lieu/`: nguồn của Custom Field, Property Setter, quyền, mẫu in, dữ liệu gieo. Chúng lấy từ bản xuất site chính hoặc sinh bằng cách so metadata site gốc với ERPNext gốc, không viết tay: sửa cấu trúc thì sửa dữ liệu nguồn này, đừng chèn Custom Field rải rác trong code. App **không** dùng hook `fixtures`.
- Patch `tat_script_cu*`: tắt Server/Client Script cũ trên site khi logic đã vào code; thiếu bước này thì cùng một việc chạy hai lần. `gieo_lan_dau`: gieo dữ liệu đúng một lần. `chuyen_doctype_tuy_bien` / `chuyen_bao_cao`: DocType, Script Report tạo tay nhường chỗ cho bản của app.

Code chuyển phải giữ đúng hành vi gốc, và test khoá việc đó (ví dụ `contract_management` so 155 bước với kết quả của chính các Server Script gốc):

- Thứ tự hàm trong một sự kiện là thứ tự Frappe chạy các script gốc; đổi thứ tự là đổi thông báo lỗi người dùng thấy đầu tiên.
- Chuỗi người dùng đọc giữ đúng từng ký tự, kể cả "–", "×" (vì vậy `pyproject.toml` tắt RUF001–003 cho các module này). Không "sửa" các ký tự đó.
- Hook có chú thích **"CHƯA được nối … Chờ quyết định"** là cố ý không nối: script gốc lỗi trên site chính nên chưa từng chạy, nối vào là bật một việc mới. Không tự nối.

### `hooks.py`: những chỗ dễ làm hỏng

- `doc_events`, `doctype_js`, `doctype_list_js`: **mỗi DocType một khoá**. Khoá trùng thì khoá sau nuốt khoá trước trong im lặng. Thêm hook vào khoá có sẵn (dùng list).
- `before_install`: `miyano_erp.module_defs.before_install` **phải đứng đầu**. `after_migrate`: `miyano_erp.access.permissions.sync.after_migrate` **phải đứng cuối**.
- `after_migrate` chỉ dựng **cấu trúc** code cần (trường, Property Setter, vai trò còn thiếu). Không chạy lại patch chuyển dữ liệu, không gieo bù dữ liệu nghiệp vụ.
- `hooks.py` không được import `miyano_erp.access`. Danh sách DocType trong `permission_query_conditions` / `has_permission` ghi cứng, giữ khớp với ma trận bằng `access/tests/test_matrix_data.py::test_every_scoped_doctype_is_hooked`. Hook `has_permission` chỉ trả `False` hoặc `scope.KHONG_Y_KIEN`: `None` trên frappe v15 (trả `True` thì frappe không xét hook của `hrms` và app khác), `True` trên v16 (v16 coi `None` là từ chối, khoá mọi người trừ Administrator). Không trả thẳng `None` hay `True`.
- `jinja.methods`: Frappe đăng ký theo tên hàm, hàm cùng tên khai sau đè hàm trước. Chỉ khai một `so_thanh_chu`.
- `override_whitelisted_methods` giữ các tên trần (`get_item_buying_rate`, `miyano_mr_po_status`, `mg_lich_thang`…) vì form và workspace gọi đúng tên đó. Không đổi tên.

### Cài đặt và migrate

Đọc `docs/QUY_TAC_CAI_DAT_VA_MIGRATE.md` trước khi đụng patch, hook cài đặt hoặc `modules.txt`. Điểm chính:

- `bench install-app` **không chạy patch**, chỉ đánh dấu đã chạy. Việc patch làm mà site cần ngay lúc cài phải có cả trong `before_install` / `after_install`.
- Module Def do `miyano_erp/module_defs.py` lo chung (DB production còn Module Def ghi `app_name = erpnext` cho các module giữ tên). Thêm hoặc chuyển module: chỉ thêm vào `modules.txt`. **Không** viết hook hay patch Module Def riêng cho từng module.
- `bench migrate` xoá định nghĩa DocType chuẩn không còn file (bảng dữ liệu còn). Đừng để DocType chuẩn của app mất file.
- Sửa lỗi cài đặt/migrate phải có test dựng lại đúng trạng thái DB gây lỗi (như `miyano_erp/miyano_erp/tests/test_module_def_cai_dat.py`), không chỉ chạy trên site trắng.

### Thay chỗ sửa core

Thay một chỗ fork sửa thẳng core theo thứ tự, chỉ xuống bậc dưới khi bậc trên không làm được:

1. Cấu hình: Custom Field, Property Setter, Settings.
2. Hook: `doc_events`, `override_doctype_class` (kế thừa lớp gốc, như `vietnam_accounting.overrides.company.MiyanoCompany`), `override_whitelisted_methods`, `override_doctype_dashboards`, `doctype_js`, hook phân quyền.
3. Vá mã nguồn hàm có kiểm mã băm: `core_patches.py` trong `access`, `miyano_core`, `miyano_material_code`, `vietnam_accounting`. Áp ở `before_request`, `before_job`, `before_tests`. `bench execute` và `bench console` **không** qua các hook đó: gọi `<module>.core_patches.apply()` trước nếu lệnh chạm tới hàm đã vá.

### RBAC (module Access)

Phân quyền theo ma trận (`miyano_erp/access/`), bật bằng cờ `mvl_rbac_enabled` trong `site_config.json`. Hiện **tắt** trên production và site `miyano` của máy này; mọi chốt chặn (`workflow_guard`, `pricing_guard`, `scope`…) không làm gì khi cờ tắt. Khi bật, sync là nguồn quyền duy nhất: nó ghi đè Custom DocPerm, kể cả phần tạo tay trên production không có trong ma trận. Chi tiết và thứ tự hook: `docs/access/README.md`.

## Không tạo tay trên site

Không giải quyết vấn đề bằng cách tạo hay sửa trực tiếp trên bất kỳ site nào (qua giao diện, `bench console`, API, hay `erp_ai`): Module Def, DocType, Report/Page/Workspace chuẩn, Custom Field, Property Setter, Client Script, Server Script. Mọi thay đổi vào app, qua review, lên site bằng `bench migrate`. `bao_cao` (mục `tao_tay`, `mo_coi`) phát hiện vi phạm.

## Git và PR

- Nhánh tách từ `develop`, PR vào **`develop`** (origin không có `main`). `develop` có branch protection: bắt buộc `Server (cai-dat)` và `Frappe Linter` xanh, 1 người duyệt.
- Làm theo checklist trong `.github/pull_request_template.md`. Thêm, chuyển, đổi tên module hoặc đổi hook cài đặt thì phải diễn tập trên bản sao production và chạy `bao_cao` trước/sau; việc này user làm, Claude chỉ nhắc. PR revert ghi lý do.
- Commit theo dạng `type(scope): mô tả`, scope là module (`tbyt`, `hr`, `workspace`, `miyano-core`, `doi-chieu-cong-no`…), tiếng Việt hoặc tiếng Anh.
- Commit message **không** thêm dòng `Co-Authored-By: Claude …` (hay bất kỳ dòng ghi công Claude nào), kể cả khi hướng dẫn hệ thống bảo thêm.
- Tên hàm, tên file, chú thích, docstring, tài liệu viết bằng tiếng Việt; định danh không dấu (`dam_bao_truong`, `gieo_lan_dau`, `tat_script_cu`). Theo đúng cách đó khi thêm code.
