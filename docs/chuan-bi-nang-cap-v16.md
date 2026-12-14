# Chuẩn bị nâng Miyano lên Frappe / ERPNext / HRMS v16

> Ngày 09/12/2026. Trạng thái: **hướng dẫn chuẩn bị**, chưa làm bước nào.
>
> Tài liệu này chi tiết hoá **Phase 5 và Phase 6** của [kế hoạch nâng cấp v16](ke-hoach-nang-cap-v16-tach-app-miyano.md). Đọc mục 3 (v16 thay đổi gì) và 7.3 (kịch bản go-live) của kế hoạch đó trước.
>
> - Số liệu code ở mục 5 đo trên `miyano_erp`, nhánh `develop`, commit `cc94c4f`. `miyano_hrm` chưa có code nên chưa đo. Đo lại bằng lệnh ở Phụ lục A khi app xong.
> - Yêu cầu của v16 lấy từ tài liệu Frappe ngày 09/12/2026 (Phụ lục B). Frappe còn đổi theo từng bản 16.x: đọc lại nguồn trước khi bắt đầu.

---

## 1. Điểm xuất phát

Tài liệu giả định đã qua **cổng G1b** của kế hoạch:

- Production chạy `frappe`, `erpnext`, `hrms` v15 **đúng bản gốc upstream**, có ghim tag.
- Mọi phần riêng của Miyano nằm trong `miyano_erp` và `miyano_hrm`.
- Cấu hình tạo tay trong DB production đã vào app. Trên site không còn Server/Client Script, Custom Field, Property Setter tạo tay.

Chưa qua G1b thì vẫn làm được mục 3 đến 6, vì các mục này không cần dữ liệu thật. Từ mục 7 trở đi phải dùng bản sao production lấy **sau** G1b.

## 2. Nguyên tắc

1. **Dựng bench v16 mới trên máy mới.** Không chuyển nhánh tại chỗ trên máy v15 như các hướng dẫn trên diễn đàn.
   - v16 đổi cùng lúc hệ điều hành tối thiểu, Python, Node, MariaDB và cách in PDF.
   - Máy v15 giữ nguyên thì rollback chỉ là trỏ nginx/DNS về máy cũ, DB v15 không bị đụng.
   - Đây là đề xuất cho Q6 của kế hoạch.
2. **Mỗi lần chỉ đổi một thứ.** Lần lên v16 không kèm tính năng mới, không kèm việc dọn dữ liệu nghiệp vụ.
3. **Diễn tập ít nhất hai lần** trên bản sao production và đo thời gian từng bước, trước khi đụng production.
4. **Hai nhánh chạy song song.** Từ lúc mở nhánh `version-16`, mọi sửa trên `version-15` phải mang sang `version-16`. Không mang sang thì sửa đó mất lúc go-live (kế hoạch, mục 7.2).
5. Trên production chỉ chạy đúng kịch bản go-live đã duyệt.

## 3. Môi trường v16

### 3.1 Yêu cầu

| Thành phần     | v15 hiện tại | v16                            | Ghi chú                                                                                                                              |
| ---------------- | -------------- | ------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------- |
| Hệ điều hành |                | Ubuntu 24.04+ hoặc Debian 13+ | Máy dev (bench2) đang chạy Ubuntu 24.04. **Chưa biết** hệ điều hành của VPS production                                |
| Python           | 3.12           | 3.14 (`>=3.14,<3.15`)        | Dùng bản khác 3.14 thì cài frappe báo `requires a different Python`, hoặc gặp `SyntaxError` ở cú pháp `type X = ...` |
| Node             | 22             | 24                             | Kèm yarn 1.22+, pip 25.3+                                                                                                            |
| MariaDB          | 10.11          | 11.8                           | Tài liệu chỉ ghi 11.8, không nói 10.11 còn chạy được. Coi 11.8 là bắt buộc                                               |
| Redis            |                | 6+ (hoặc valkey)              |                                                                                                                                       |
| In PDF           | wkhtmltopdf    | Chromium                       | `bench setup-chrome`, hoặc đặt `chromium_path` trong `common_site_config.json`                                               |
| bench CLI        |                | bản mới nhất                | `uv tool install frappe-bench`                                                                                                      |

Ràng buộc phiên bản giữa các app: `erpnext` v16 cần `frappe >= 16.60`, `hrms` v16 cần `erpnext >= 16.50`.

### 3.2 Dựng bench

```bash
# Công cụ
uv tool install frappe-bench
uv python install 3.14
nvm install 24 && npm install -g yarn
# MariaDB 11.8: cài từ kho của MariaDB, không dùng bản 10.11 của hệ điều hành

# Bench mới, không ghi đè bench v15
bench init frappe-bench-v16 --frappe-branch version-16 --python "$(uv python find 3.14)"
cd frappe-bench-v16
bench get-app --branch version-16 erpnext
bench get-app --branch version-16 hrms
bench setup-chrome
```

Chạy được rồi thì **ghim tag** cho từng app và ghi vào bảng ở mục 10. Mọi lần diễn tập và lần go-live dùng đúng một bộ tag. Đổi tag giữa chừng thì phải diễn tập lại.

## 4. Kiểm kê app

### 4.1 Từng app trên production

| App                                               | v15 trên production                   | Lên v16                                          | Việc                                                                                                              |
| ------------------------------------------------- | -------------------------------------- | ------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------ |
| frappe, erpnext, hrms                             | tag upstream v15 (sau G1b)             | nhánh `version-16`, ghim tag                   |                                                                                                                    |
| miyano_erp, miyano_hrm                            | nhánh `version-15`                  | nhánh `version-16`                             | Mục 5, 6                                                                                                          |
| helpdesk                                          | nhánh `main` (v1.30.1)              | nhánh `version-16`                             | Đổi nhánh. Kiểm phần tuỳ biến trên HD Ticket                                                               |
| raven                                             | 3.2.0                                  | nhánh `main` (một nhánh cho cả v15 và v16) |                                                                                                                    |
| telephony                                         | `develop`                            | **chưa rõ** có chạy trên v16 không    | Diễn đàn có người gặp lỗi `No module named 'telephony'` khi lên v16. Thử riêng; không dùng thì gỡ |
| education                                         | `version-15.2`                       | chưa kiểm                                       | Q14                                                                                                                |
| payments                                          |                                        | chưa kiểm                                       | Q14                                                                                                                |
| chat                                              | commit cuối 11/2023                   | gần như chắc chắn không có bản v16         | Q10: thay bằng Raven hoặc bỏ                                                                                    |
| erp_ai, miyano_portal, miyano_pda, miyano_kho_tep | app nội bộ, đang ghi `frappe <16` | phải port                                        | Cần người phụ trách từng app. `miyano_kho_tep` phải lên GitHub trước (Q11)                             |

### 4.2 Bẫy: site còn cài một app mà bench v16 không có

Nếu `installed_apps` của site còn tên một app mà bench không có, `migrate` lỗi và **backup cũng lỗi**, báo "Database or site_config.json may be corrupted". Trên diễn đàn, người gặp lỗi này phải restore snapshot, bỏ hết app ngoài frappe/erpnext/hrms rồi cài lại từng app.

Cách tránh:

1. Chốt danh sách app lên v16 (bảng 4.1) trước lần diễn tập đầu tiên.
2. App bỏ thì gỡ khỏi site **khi còn ở v15**, thành một lần phát hành riêng. `bench uninstall-app` xoá luôn bảng dữ liệu của mọi DocType trong app: phải chốt bỏ dữ liệu đó và backup trước khi gỡ.
3. App giữ thì phải có sẵn trên bench v16 trước khi restore.

## 5. Rà code `miyano_erp` và `miyano_hrm`

### 5.1 Cách làm

1. Trên bench v16, tạo site trắng rồi cài đúng thứ tự như CI: `erpnext` → `hrms` → `miyano_erp` → `miyano_hrm`. Lỗi lúc cài là việc phải sửa đầu tiên.
2. Chạy toàn bộ test theo ba cấu hình của CI: `cai-dat`, `toan-bo`, `rbac`. Test đỏ là việc tiếp theo.
3. Song song, rà theo bảng 5.2. Lệnh đo ở Phụ lục A. Cài được và test xanh **chưa đủ**: thay đổi về thứ tự sắp xếp, quyền và mẫu in không phải lúc nào cũng có test bắt được.

### 5.2 Thay đổi của v16 và chỗ bị ảnh hưởng

Số đếm đo trên `miyano_erp` (`cc94c4f`). Không tính thư mục `tests/`, trừ chỗ có ghi "kể cả test".

| #  | Thay đổi ở v16                                                                                                                                                              | Đo được                                                                                                                                                                                                                                      | Việc                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                  | Mức                                    |
| -- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------- |
| 1  | Hook `has_permission`: wiki v16 ghi hook phải **trả `True` rõ ràng**                                                                                             | 37 DocType khai `has_permission` trong `hooks.py`. Nhánh "không ý kiến" đang trả `None`                                                                                                                                              | Trên v15, `has_controller_permissions` (`frappe/permissions.py`) bỏ qua hook trả `None` và cuối cùng cho phép. Đọc lại hàm này trên v16. Nếu `None` bị coi là từ chối, mọi người dùng mất quyền trên 37 DocType. Phải sửa hook, đổi quy tắc "chỉ trả False hoặc None" trong `CLAUDE.md` của nhánh v16, và chạy lại test ma trận RBAC                                                                                                                                                                                  | **Cao**                           |
| 2  | Cấm `frappe.db.commit()` trong doc hook                                                                                                                                     | 6 chỗ: `miyano_einvoice/gateway.py:157`, `miyano_jira/jira_issue.py:161`, `miyano_jira/doctype/jira_settings/jira_settings.py:119`, `miyano_material_code/item_code_rule.py:700`, `access/permissions/sync.py:141`, `testing.py:90` | Xác định chỗ nào chạy trong doc hook. Chuyển sang `frappe.enqueue(..., enqueue_after_commit=True)` hoặc bỏ commit. `testing.py` chạy ở `before_tests`, không phải doc hook                                                                                                                                                                                                                                                                                                                                                                          | **Cao**                           |
| 3  | Thứ tự mặc định đổi từ `modified` sang `creation` (list view, `get_all`, `get_list`, `db.get_value`, `get_values`). `get_list` chạy trên query builder | 272 lệnh `get_all` / `get_list`                                                                                                                                                                                                             | Chỗ nào lấy "bản ghi mới nhất" hoặc dựa vào thứ tự thì ghi rõ `order_by`. Kiểm filter và field viết bằng SQL thô                                                                                                                                                                                                                                                                                                                                                                                                                                   | **Cao**: sai mà không báo lỗi |
| 4  | Bản vá lõi kiểm mã băm                                                                                                                                                   | 4 file `core_patches.py`: `access`, `miyano_core`, `miyano_material_code`, `vietnam_accounting`                                                                                                                                        | Đọc lại từng hàm gốc trên v16, sửa đoạn neo, rồi mới thêm mã băm. Bỏ bản vá nếu v16 đã sửa lỗi đó hoặc đã có hook thay thế (`extend_doctype_class`)                                                                                                                                                                                                                                                                                                                                                                                    | **Cao**                           |
| 5  | Desk chuyển từ `/app` sang `/desk`. Sidebar và màn hình desktop mới. Workspace chuẩn bị ghi đè khi migrate                                                       | 47 chỗ ghi cứng `/app/` (js, py, html, json). 9 workspace                                                                                                                                                                                    | Dùng `frappe.set_route` hoặc `frappe.utils.get_url_to_form` thay cho URL cứng. Khai `add_to_apps_screen`. Kiểm từng workspace trên sidebar mới                                                                                                                                                                                                                                                                                                                                                                                                            | Trung bình                             |
| 6  | Mẫu in kiểu cũ (classic) bị khai tử. Class CSS đổi. PDF in bằng Chromium                                                                                               | 6 mẫu đã kiểm (4 phiếu VN, 2 biên bản đối chiếu công nợ) đều là Jinja, không phải kiểu cũ. Chưa kiểm mẫu in của `miyano_buying_selling` và `miyano_hrm`. 2 chỗ gọi `get_pdf`                                     | Đổi `.print-format` → `.print-format-doc`, `.section-break` → `.section`. In thử **mọi** mẫu ra PDF: Chromium ngắt trang và dựng header/footer khác wkhtmltopdf                                                                                                                                                                                                                                                                                                                                                                               | Trung bình                             |
| 7  | ERPNext tái cấu trúc khấu trừ thuế (bảng con `Tax Withholding Entry`), bỏ Advance Tax, Tax Withheld Vouchers                                                         | 27 chỗ nhắc tới, nằm trong `miyano_buying_selling/du_lieu/lam_tron.json` (Property Setter làm tròn) và ma trận RBAC `doctypes_erpnext_scm.json`                                                                                      | Bỏ phần trỏ tới DocType hay trường không còn. Các hàm `dam_bao_*` gặp DocType hay trường không có thì phải bỏ qua, không được lỗi. Rà cả 26 file Miyano từng sửa mà v16 không còn (kế hoạch, Phụ lục B)                                                                                                                                                                                                                                                                                                                            | Trung bình                             |
| 8  | `override_doctype_class` phải kế thừa lớp gốc. v16 có thêm `extend_doctype_class`                                                                                   | 2 DocType                                                                                                                                                                                                                                        | Kiểm lớp kế thừa. Cân nhắc chuyển sang `extend_doctype_class` để nhiều app cùng mở rộng được một DocType                                                                                                                                                                                                                                                                                                                                                                                                                                            | Thấp                                   |
| 9  | `item_wise_tax_detail` (JSON) thành bảng con `Item Wise Tax Detail`                                                                                                      | 1 chỗ, chỉ là chú thích                                                                                                                                                                                                                     | Đối chiếu thuế theo dòng ở HĐĐT và report VN trên số liệu thật (mục 7)                                                                                                                                                                                                                                                                                                                                                                                                                                                                                   | Thấp, nhưng phải đối chiếu        |
| 10 | `default_warehouse` chuyển từ Stock Settings sang Company (kế hoạch, mục 3.2)                                                                                           | 3 chỗ                                                                                                                                                                                                                                           | Rà ở Warehouse Operations và mã vật tư                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                           | Thấp                                   |
| 11 | `frappe.flags.in_test` thành `frappe.in_test`                                                                                                                             | 25 chỗ (kể cả test)                                                                                                                                                                                                                           | Đổi                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                  | Thấp                                   |
| 12 | `FrappeTestCase` bị khai tử: còn chạy ở v16, bị bỏ ở v17. `setUpClass` ghi đè phải gọi `super()`. `test_dependencies` đổi tên                           | 681 chỗ (kể cả test)                                                                                                                                                                                                                          | Đổi dần sang `IntegrationTestCase` / `UnitTestCase`. Không chặn go-live                                                                                                                                                                                                                                                                                                                                                                                                                                                                                       | Thấp                                   |
| 13 | Bản dịch dùng `.po` thay cho `.csv`                                                                                                                                     | 1 file `.csv`                                                                                                                                                                                                                                  | `bench migrate-csv-to-po --app miyano_erp --locale vi`                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                               | Thấp                                   |
| 14 | Thay đổi nhỏ khác                                                                                                                                                          | chưa đo                                                                                                                                                                                                                                        | - JS của Report, Dashboard Chart, Page chạy trong IIFE: biến global không còn lộ ra ngoài.- `db.get_value` trên DocType Single trả đúng kiểu: so `== 1`, không so `== "1"`.- `get_doc(doctype, name, field=value)` không còn cập nhật giá trị.- `frappe.sendmail(now=True)` không còn commit.- `bleach` thay bằng `nh3`.- `site_cache` không nhận tham số kiểu dict.- Mã quốc gia phải theo ISO alpha-2.- `!= None` trong filter thành `IS NOT NULL`.- Vài API phải gọi bằng POST (`logout`, `upload_file`). | Thấp                                   |
| 15 | ERPNext bỏ `make_pricing_rule`, `make_bank_account`. Sales Invoice tạo qua API không còn tự lấy Timesheet                                                            | chưa đo                                                                                                                                                                                                                                        | grep trong JS và Python                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                               | Thấp                                   |

### 5.3 Nhánh và CI

- Cắt nhánh `version-15` từ tag đã lên production ở G1b, rồi mở `version-16` từ `version-15`. Áp cho cả `miyano_erp` và `miyano_hrm`.
- `pyproject.toml` trên nhánh `version-16`:
  - `requires-python = ">=3.14"`;
  - khai phụ thuộc trong `[tool.bench.frappe-dependencies]`: `frappe = ">=16.60.0,<17.0.0"`, `erpnext = ">=16.50.0,<17.0.0"`; với `miyano_hrm` thêm `hrms` theo dải v16;
  - nâng `target-version` của ruff khi ruff hỗ trợ.
- CI của nhánh `version-16`:
  - Python 3.14, Node 24, MariaDB 11.8 (service `mariadb:11.8`), Chromium cho các bài test in PDF;
  - giữ đủ ba job như hiện nay;
  - branch protection như `develop`.
- `CLAUDE.md` của nhánh `version-16`: sửa bảng phiên bản, quy tắc `has_permission` (dòng 1 bảng 5.2), ghi chú về wkhtmltopdf.
- Mang sửa từ `version-15` sang bằng cherry-pick theo từng PR. Mô tả PR bên v16 ghi số PR bên v15.

## 6. Việc làm sớm được trên v15

Các việc dưới đây chạy được trên v15. Làm sớm và lên production như phát hành v15 bình thường thì lần lên v16 bớt việc:

- Ghi rõ `order_by` ở mọi chỗ cần thứ tự (dòng 3 bảng 5.2). Trên v15 không đổi hành vi.
- Bỏ `frappe.db.commit()` khỏi doc hook (dòng 2).
- Bỏ URL `/app/` ghi cứng (dòng 5).
- `bench migrate-csv-to-po` (dòng 13). Lệnh đã có trên v15.
- Gỡ các app đã chốt bỏ (mục 4.2).
- Bắt đầu port các app nội bộ.

**Không** làm sớm trên v15:

- **Đổi hook `has_permission` sang trả `True`.** Trên v15, hook trả giá trị khác `None` thì dừng luôn, không xét các hook còn lại, kể cả hook của `hrms`. Trả `True` trên v15 là mở quyền.
- **`frappe.in_test`, `IntegrationTestCase`.** Hai thứ này chưa có trên v15.

## 7. Diễn tập trên bản sao production

### 7.1 Chuẩn bị bản sao

1. Người có quyền trên production chạy `bench --site miyano backup --with-files`. Claude không chạy lệnh trên production.
2. Chép bộ backup sang máy v16, kèm `encryption_key` trong `site_config.json` của production.

   - Thiếu khoá này thì mọi trường Password không giải mã được: thông tin đăng nhập HĐĐT Fast, token Jira, Telegram, email.
   - Khoá là bí mật: không commit, không dán vào chat hay tài liệu.
3. Restore rồi đặt khoá:

   ```bash
   bench --site <site-thu> restore <db.sql.gz> \
     --with-public-files <files.tar> --with-private-files <private-files.tar>
   bench --site <site-thu> set-config encryption_key '<khoá của production>'
   ```
4. **Cắt mọi đường ra ngoài trước khi chạy worker hay scheduler.** Bản sao gọi ra hệ thống thật thì có thể phát hành hoá đơn thật hoặc gửi tin cho khách.

   ```bash
   bench --site <site-thu> scheduler disable
   bench --site <site-thu> set-config mute_emails 1
   ```

   Ngoài ra:

   - đổi cấu hình HĐĐT Fast sang môi trường thử, hoặc xoá thông tin đăng nhập;
   - tắt đồng bộ Jira;
   - tắt bot Telegram và đẩy thông báo Raven.

### 7.2 Ghi mốc trước khi nâng

Restore **cùng bộ backup** vào site staging trên bench v15 (bench dựng ở Phase 0), và ghi mốc ở đó. Cũng cắt đường ra ngoài như 7.1.

Số liệu kiểm soát, dùng chung cho mục 7.4 và cho go-live:

- Bảng cân đối số phát sinh theo công ty, đến ngày backup.
- Tồn kho theo kho và theo mặt hàng: số lượng và giá trị.
- Công nợ phải thu, phải trả theo đối tượng.
- Số chứng từ theo loại và trạng thái: nháp, đã submit, đã huỷ.
- Nhân sự: tổng Salary Slip tháng gần nhất, Bảng công tháng gần nhất.
- Report TT99 (bản đã chọn ở Q12) và tờ khai thuế.
- Kết quả `bench --site <site> execute miyano_erp.module_defs.bao_cao`.
- Dump meta mọi DocType (kế hoạch, mục 6.3).

Viết một lệnh `bench execute` xuất các số này ra JSON để so tự động, viết một lần và dùng cho mọi lần diễn tập lẫn cả hai lần go-live. Luồng tách `hrms` cũng cần công cụ như vậy (Task 4 trong kế hoạch của `miyano_hrm`): dùng chung một công cụ.

### 7.3 Nâng

```bash
bench --site <site-thu> migrate 2>&1 | tee migrate_v16_lan<N>.log
bench build
```

Bấm giờ ba bước: restore, migrate, build.

Lần đầu, đi thẳng từ tag v15 đang ghim. Tài liệu Frappe không nói có phải lên bản v15 mới nhất trước hay không. Nếu patch lỗi vì thiếu patch của một bản v15 sau, thêm bước nâng lên bản v15 mới nhất, làm thành một lần phát hành riêng trên v15.

### 7.4 Kiểm

1. Log migrate không có lỗi. Khi bật RBAC, log phải có "RBAC sync xong".
2. So `bao_cao` sau migrate với trước migrate. Cách đọc: [`QUY_TAC_CAI_DAT_VA_MIGRATE.md`](QUY_TAC_CAI_DAT_VA_MIGRATE.md).
3. Bản vá lõi: Error Log không có lỗi "không vá".
4. So số liệu kiểm soát với mốc ở 7.2: phải khớp. Chỗ nào lệch phải giải thích được, ví dụ do thay đổi của v16 đã báo trước.
5. So meta với mốc.
6. Bật scheduler, vẫn giữ `mute_emails` và các tích hợp đang tắt. Xem Error Log và Scheduled Job Log.
7. Smoke test và UAT (mục 8).

### 7.5 Ghi lại

Mỗi lần diễn tập ghi:

- bộ tag đã dùng;
- thời gian từng bước;
- lỗi gặp phải và cách sửa (PR nào).

Các bản ghi này gộp lại thành runbook go-live. **Đạt** khi hai lần diễn tập liên tiếp không lỗi và số liệu khớp. Đây là tiêu chí G2 của kế hoạch.

## 8. Smoke test và UAT

- **Quyền:** đăng nhập lần lượt theo từng vai trò chính của ma trận RBAC.
- **Chứng từ:** mở danh sách, mở form, lưu, submit, huỷ thử Quotation, Sales Order, Delivery Note, Sales Invoice, Purchase Order, Purchase Receipt, Purchase Invoice, Payment Entry, Journal Entry, Stock Entry, Material Request.
- **Kho:** trang PDA lấy hàng, tem lô, vị trí kho.
- **Hợp đồng:** hợp đồng, thỏa thuận khung, nhắc việc.
- **HĐĐT:** kết nối thử với môi trường thử, không phát hành hoá đơn thật.
- **Nhân sự:** chấm công, Bảng công tháng, phiếu lương, nghỉ phép, công tác, PWA `/hrms`.
- **In:** in mọi mẫu ra PDF, so bố cục với bản in trên v15.
- **Report:** TT99, tờ khai thuế, đối chiếu công nợ, đối chiếu mua vào – bán ra.
- **Điều hướng:** trên workspace và sidebar mới, người dùng tìm được các chức năng quen dùng.
- **App khác:** Helpdesk, Raven, Telegram, Jira, Portal, PDA.

Người dùng nghiệp vụ ký UAT theo từng nhóm.

## 9. Go-live

Theo kịch bản ở mục 7.3 của kế hoạch. Khác biệt khi chuyển sang máy mới:

1. Trên máy v15: bật bảo trì, tắt scheduler, chờ worker xong và xả hết hàng đợi RQ.
2. Backup `--with-files` cộng snapshot. Ghi số liệu kiểm soát như 7.2.
3. Chép backup sang máy v16, restore, đặt `encryption_key`, migrate, build. **Không** tắt tích hợp như lúc diễn tập: đây là site thật.
4. Smoke test, so số liệu kiểm soát.
5. Chuyển nginx/DNS và chứng chỉ SSL sang máy v16. Bật scheduler.
6. Đặt mốc go/no-go **trước** khi mở cho người dùng. Người dùng đã nhập liệu trên v16 thì quay về v15 sẽ mất phần dữ liệu đó.

**Rollback:** trỏ nginx/DNS về máy v15 (chưa bị đụng tới) và tắt bảo trì bên đó.

**Sau go-live:**

- Hypercare 2 tuần.
- Giữ máy v15 đến khi qua G3.
- Sửa `CLAUDE.md` và tài liệu theo môi trường mới.

## 10. Quyết định cần chốt

| #   | Câu hỏi                                                                  | Đề xuất                                    | Cần trước mục |
| --- | -------------------------------------------------------------------------- | --------------------------------------------- | ----------------- |
| Q6  | Máy mới hay nâng tại chỗ?                                             | Máy mới (mục 2)                            | 3                 |
| —  | Hệ điều hành của VPS production?                                      | Máy v16 chạy Ubuntu 24.04+ hoặc Debian 13+ | 3                 |
| Q10 | App `chat`                                                               | Thay bằng Raven, hoặc bỏ                   | 4                 |
| —  | App `telephony`                                                          | Thử trên v16; không dùng thì gỡ         | 4                 |
| Q14 | App `education`, `payments`                                            |                                               | 4                 |
| —  | Ai port `erp_ai`, `miyano_portal`, `miyano_pda`, `miyano_kho_tep`? |                                               | 4                 |
| Q11 | Đưa `miyano_kho_tep` lên GitHub                                       |                                               | 4                 |
| Q12 | Bản báo cáo TT99 chuẩn                                                 |                                               | 7.2               |

**Bộ tag v16 đã ghim** (điền khi chốt, ở mục 3.2):

| App      | Tag | Ngày chốt |
| -------- | --- | ----------- |
| frappe   |     |             |
| erpnext  |     |             |
| hrms     |     |             |
| helpdesk |     |             |
| raven    |     |             |

---

## Phụ lục A — Lệnh đo lại

Chạy trong thư mục package của app (ví dụ `apps/miyano_erp/miyano_erp`). Lệnh bỏ thư mục `tests/`, trừ hai dòng có ghi "kể cả test".

```bash
# 2. frappe.db.commit ngoài test
grep -rn 'frappe.db.commit' --include=*.py . | grep -v /tests/
# 3. get_all / get_list
grep -rnE 'get_all\(|get_list\(' --include=*.py . | grep -v /tests/ | wc -l
# 5. URL /app/ ghi cứng
grep -rnE "[\"'\`(]/app/" --include=*.js --include=*.py --include=*.html --include=*.json . | grep -v /tests/
# 6. Mẫu in: kiểu nào (custom_format=1 là Jinja; print_format_builder=1 là kiểu kéo thả)
grep -rlE '"doctype": "Print Format"' --include=*.json .
# 7. DocType ERPNext v16 bỏ
grep -rnE 'Advance Tax|Tax Withheld Vouchers|tax_withholding' --include=*.py --include=*.json .
# 9, 10
grep -rn 'item_wise_tax_detail' --include=*.py --include=*.js .
grep -rn 'default_warehouse' --include=*.py --include=*.js . | grep -v /tests/
# 11, 12 (kể cả test)
grep -rn 'flags.in_test' --include=*.py . | wc -l
grep -rn 'FrappeTestCase' --include=*.py . | wc -l
# 15
grep -rnE 'make_pricing_rule|make_bank_account' --include=*.py --include=*.js .
```

Đếm số DocType có hook `has_permission` (dòng 1): đọc khối `has_permission = {...}` trong `hooks.py`.

## Phụ lục B — Nguồn

- Frappe, Migrating to version 16: https://github.com/frappe/frappe/wiki/Migrating-to-version-16
- ERPNext, Migration Guide To ERPNext Version 16: https://github.com/frappe/erpnext/wiki/Migration-Guide-To-ERPNext-Version-16
- Hướng dẫn cài đặt Frappe (yêu cầu hệ thống, `bench setup-chrome`): https://docs.frappe.io/framework/user/en/installation
- `pyproject.toml` nhánh `version-16`: [frappe](https://raw.githubusercontent.com/frappe/frappe/version-16/pyproject.toml), [erpnext](https://raw.githubusercontent.com/frappe/erpnext/version-16/pyproject.toml), [hrms](https://raw.githubusercontent.com/frappe/hrms/version-16/pyproject.toml)
- Kinh nghiệm cộng đồng nâng v15 lên v16 (lỗi Python, app thiếu, Redis): https://discuss.frappe.io/t/guide-to-upgrading-bench-frappe-and-erpnext-from-v15-to-v16-on-debian-12/159062
- Các nguồn khác: kế hoạch nâng cấp v16, Phụ lục D.
