# Nâng bench trên máy dev lên v16

> Ngày 10/12/2026. Áp cho máy dev (`/home/miyano`), không áp cho production. Production nâng tại chỗ theo [runbook cloud](nang-v16-cloud.md), lên v16 ngày 11/12/2026.
>
> - **Phần A**: `frappe-bench2` (site `miyano2`) đã nâng xong. Ghi lại các bước, lỗi gặp phải và kết quả.
> - **Phần B**: nâng `frappe-bench` (site `miyano`, bench cũ chạy fork): từ fork lên v15 gốc rồi lên v16. Đã làm xong ngày 10/12/2026; các lỗi gặp phải ghi ngay trong từng bước.
> - **Phần C**: dọn những gì còn lại của v15: Node cũ, env Python 3.12, cache, stash. Đã làm ngày 11/12/2026, trừ bước `apt-mark` cần sudo (C.5).
> - **Sau Phần C** (11/12/2026): xoá hẳn `frappe-bench2`. Site `miyano2` dời nguyên sang `frappe-bench` (cùng commit frappe, erpnext, hrms). `miyano_erp`, `miyano_hrm` ở `frappe-bench` chuyển sang `fix/loi-v16` (bỏ shallow clone), migrate cả hai site. Máy nay chỉ còn một bench: xem `CLAUDE.md`. Các chỗ dưới đây nhắc tới `frappe-bench2` là ghi lại lúc làm.

## Trạng thái chung của máy

Hai bench dùng chung MariaDB, Redis hệ thống và nvm, nên phần này đổi cho cả máy.

| Thành phần           | Trước  | Sau                                                                   |
| ---------------------- | -------- | --------------------------------------------------------------------- |
| MariaDB                | 10.11.14 | 11.8.10, từ kho của MariaDB                                         |
| Node mặc định (nvm) | 22       | 24. Node 20, 22 đã gỡ ngày 11/12/2026 (Phần C)                |
| Python của bench v16  | 3.12     | 3.14.3, cài bằng `uv`                                             |
| Gói hệ thống thêm  |          | `libmariadb-dev` (để biên dịch `mysqlclient` của frappe v16) |
| bench CLI              | 5.31.1   | 5.31.1, cài bằng pipx. Một bản dùng cho cả v15 và v16          |

Bench cũ vẫn chạy trên MariaDB 11.8: đã kiểm bằng `bench --site miyano list-apps` và truy vấn DB.

---

## Phần A — `frappe-bench2` (đã làm)

### A.1 Kết quả

| App        | Trước                   | Sau                                          |
| ---------- | ------------------------- | -------------------------------------------- |
| frappe     | 15.129.0                  | 16.65.0 (`314dec4`), nhánh `version-16` |
| erpnext    | v15.128.0                 | 16.63.0 (`316a03a`), nhánh `version-16` |
| hrms       | v15.64.12                 | 16.60.3 (`5853ecb`), nhánh `version-16` |
| miyano_erp | `develop` (`bb1fdbf`) | nhánh `thu/v16`, cùng commit             |
| miyano_hrm | `develop` (`d9b9536`) | nhánh `thu/v16`, cùng commit             |

`miyano2` migrate xong, không có traceback, `after_migrate` chạy hết, trang đăng nhập trả 200. Desk của v16 nằm ở `/desk`.

### A.2 Các bước

Đã sửa theo các lỗi ở A.3. Mọi lệnh chạy từ `/home/miyano/frappe-bench2`.

**0. Ghi trạng thái và backup.** Tắt `bench start` của cả hai bench.

```bash
mkdir -p ~/v15_truoc_nang
bench version > ~/v15_truoc_nang/bench2_version.txt
for a in frappe erpnext hrms miyano_erp miyano_hrm; do echo "$a $(git -C apps/$a rev-parse HEAD)"; done > ~/v15_truoc_nang/bench2_commits.txt
bench --site miyano2 backup --with-files --backup-path ~/v15_truoc_nang/miyano2
(cd /home/miyano/frappe-bench && bench --site miyano backup --with-files --backup-path ~/v15_truoc_nang/miyano)
sudo mariadb-dump -uroot -p --all-databases --routines --events --single-transaction | gzip > ~/v15_truoc_nang/all-db-10.11.sql.gz
```

**1. MariaDB 11.8 cho cả máy.** Không hạ cấp tại chỗ được: muốn về 10.11 phải cài lại và nạp bản dump ở bước 0.

```bash
curl -LsS https://r.mariadb.com/downloads/mariadb_repo_setup | sudo bash -s -- --mariadb-server-version="mariadb-11.8" --skip-maxscale
sudo apt-get update
sudo apt-get install mariadb-server mariadb-client   # hỏi file cấu hình: chọn N (giữ bản đang dùng)
sudo systemctl restart mariadb
sudo mariadb-upgrade -uroot -p
bench --site miyano2 list-apps                       # thử v15 trên 11.8 trước khi đổi code
```

**2. Công cụ.**

```bash
pipx upgrade frappe-bench
uv python install 3.14
nvm install 24 && nvm alias default 24 && npm install -g yarn
sudo apt-get install -y libmariadb-dev
```

**3. Đổi nhánh.** Không dùng `bench switch-to-branch --upgrade`: lệnh đó tải toàn bộ lịch sử git (`--unshallow`), cài thư viện bằng env cũ rồi migrate luôn. Ba app lõi của bench2 là bản clone nông, nên chỉ tải đầu nhánh:

```bash
for a in frappe erpnext hrms; do
  git -C apps/$a remote set-branches --add upstream version-16
  git -C apps/$a fetch --depth 1 upstream version-16
  git -C apps/$a checkout -B version-16 upstream/version-16
done
git -C apps/miyano_erp switch -c thu/v16
git -C apps/miyano_hrm switch -c thu/v16
```

**4. Env Python 3.14.** `bench setup env` chỉ tạo env khi thư mục `env` chưa có.

```bash
mv env env-py312
bench setup env --python "$(uv python find 3.14)"
bench setup requirements
env/bin/python -c "import MySQLdb, frappe; print(frappe.__version__)"
```

**5. In PDF bằng Chromium.**

```bash
bench setup-chrome     # báo "No such command" thì: bench set-config -g chromium_path /usr/bin/google-chrome
```

**6. Migrate.** Trên bench dev, redis chỉ chạy khi `bench start` chạy. Mở `bench start` ở terminal 1, rồi ở terminal 2:

```bash
bench --site miyano2 migrate 2>&1 | tee ~/v15_truoc_nang/migrate_miyano2_v16.log
bench --site miyano2 clear-cache
grep -nE "Traceback|Orphaned" ~/v15_truoc_nang/migrate_miyano2_v16.log
bench --site miyano2 execute miyano_erp.module_defs.bao_cao
```

### A.3 Lỗi đã gặp

| Lỗi                                                                                                | Nguyên nhân                                                                                                                                      | Cách sửa                                                                                                        |
| --------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------- |
| `bench setup env`: `Failed to build mysqlclient==2.2.7`, `Can not find valid pkg-config name` | frappe v16 dùng `mysqlclient`, phải biên dịch, cần header client MariaDB. v15 chỉ dùng PyMySQL nên trước giờ không cần              | `sudo apt-get install libmariadb-dev`, rồi `bench setup requirements`. Không phải chạy lại `setup env` |
| Trang đăng nhập trả 500: `Table '…tabStudio App' doesn't exist`                              | Migrate chưa hề chạy. Log chỉ có `Service redis_cache is not running`, vì `bench start` đã tắt ở bước 0. Code là v16, DB vẫn v15 | Chạy `bench start` trước, migrate ở terminal khác                                                          |

### A.4 Những gì v16 đổi trên `miyano2`

**`bao_cao` sau migrate** báo hai mục. Cả hai do v16 tạo ra, không phải ai tạo tay:

| Mục                                          | Nguồn gốc                                                                                                 | Việc                                      |
| --------------------------------------------- | ----------------------------------------------------------------------------------------------------------- | ------------------------------------------ |
| `tao_tay`: Module Def `Custom Workspaces` | Patch `frappe/patches/v16_0/backfill_workspace_module.py` tạo ra để chứa các workspace không chuẩn | Dạy `bao_cao` biết module này         |
| `mo_coi`: Module Def `Social`             | v16 bỏ module Social (Energy Point). Dòng Module Def cũ còn lại                                        | Phần thừa của upstream. Không xoá tay |

**Migrate xoá 36 DocType, 9 Report, 3 Page chuẩn** không còn file trong v16. Bảng dữ liệu vẫn còn, ví dụ `tabLead Source` còn 13 dòng. Danh sách đầy đủ là mục `doctype_mat_file`, `report_mat_file`, `page_mat_file` của `bao_cao` chạy trước migrate. Hai DocType chỉ chuyển chỗ, không mất: `Print Heading` sang module Printing của frappe, `SMS Log` sang Core.

**Code Miyano còn trỏ tới thứ v16 đã xoá:**

| File                                                                                                              | Trỏ tới                                                                                                                                                                                    | Hậu quả                                    |
| ----------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------- |
| `miyano_workspace/du_lieu/workspaces.json`                                                                      | Lead Source, Newsletter, Blog Post, Google Drive, Dropbox Settings, S3 Backup Settings, Project Billing Summary, BOM Stock Report, Supplier-Wise Sales Analytics, `user-profile`           | Workspace có link chết                     |
| `miyano_hrm/seed_data/hr_workspaces.json`                                                                       | Daily Work Summary, Daily Work Summary Replies, Energy Point Log/Rule/Settings, Interview Round, Upload Attendance, Professional Tax Deductions, Provident Fund Deductions, `team-updates` | Workspace có link chết                     |
| Ma trận RBAC: `doctypes_frappe.json`, `doctypes_hrms.json`, `doctypes_erpnext_*.json`, `reports_ui.json` | 16 DocType, 7 Report/Page ở trên                                                                                                                                                           | Bật RBAC thì sync có thể lỗi            |
| `miyano_buying_selling/du_lieu/lam_tron.json`                                                                   | Advance Tax, Tax Withheld Vouchers                                                                                                                                                           | Dòng 7 bảng 5.2 của tài liệu chuẩn bị |

**Bản vá lõi không áp được** (dự kiến trước, dòng 4 bảng 5.2): `access` 5, `miyano_core` 1, `miyano_material_code` 2, `miyano_hrm` 8. Có ba bản vá mà **hàm gốc đã bị xoá khỏi v16**, nên phải bỏ hoặc viết lại, không sửa mã băm được:

- `miyano_material_code`, `ncc_mr_supplier_query`: erpnext v16 không còn `get_default_supplier_query`.
- `miyano_hrm`, `upload_attendance_get_data` và `upload_attendance_get_holidays_for_employees`: hrms v16 bỏ Upload Attendance.

Cách báo lỗi khác nhau giữa hai app. Bản vá của `miyano_erp` chỉ in `KHÔNG vá …` ra stderr: xem log migrate và `logs/*.error.log`. `miyano_hrm` ghi thêm Error Log "miyano_hrm: bản vá lõi không áp được trên hrms đang cài". Mục 7.4 của tài liệu chuẩn bị ghi "Error Log không có lỗi 'không vá'", chưa đủ.

### A.5 Quay về v15

> Từ 11/12/2026 (Phần C) máy không còn `env-py312` và Node 22. Hai dòng `mv env-py312 env` và `nvm use 22` dưới đây đổi theo C.4.

MariaDB giữ 11.8: v15 chạy được trên đó (đã thử ở bước 1).

```bash
cd /home/miyano/frappe-bench2
git -C apps/frappe checkout version-15
git -C apps/erpnext checkout v15.128.0
git -C apps/hrms checkout v15.64.12
git -C apps/miyano_erp switch develop && git -C apps/miyano_hrm switch develop
rm -rf env && mv env-py312 env
nvm use 22 && bench setup requirements --node
bench --site miyano2 restore ~/v15_truoc_nang/miyano2/20261210_172848-miyano2-database.sql.gz \
  --with-public-files ~/v15_truoc_nang/miyano2/20261210_172848-miyano2-files.tar \
  --with-private-files ~/v15_truoc_nang/miyano2/20261210_172848-miyano2-private-files.tar
bench build
```

### A.6 Hệ quả

- Máy không còn bench v15 nào chạy bản gốc giống CI và production. Code nhắm v15 (G1b, tách hrms) chỉ còn CI kiểm. Một số thứ đúng trên v16 lại sai trên v15, ví dụ hook `has_permission` trả `True`.
- Bảng "Đúng máy, đúng bench, đúng site" trong `CLAUDE.md` của `miyano_erp` và `miyano_hrm` còn ghi bench2 là v15. Cần sửa.

---

## Phần B — `frappe-bench` (đã làm)

### B.0 Hiện trạng (đo 10/12/2026)

| App                    | Đang chạy                                                                | Lên v15 gốc (B.2)                           | Lên v16 (B.4)                                                                                       |
| ---------------------- | -------------------------------------------------------------------------- | --------------------------------------------- | ---------------------------------------------------------------------------------------------------- |
| frappe                 | 15.126.1, `version-15`, clone nông                                      | giữ nguyên (`erp_ai` cần `>=15.126.1`) | `version-16`                                                                                       |
| erpnext                | **fork** `mvl26/erpnext` `develop` (`cf24a76`)                 | tag gốc `v15.128.0`                        | `version-16`                                                                                       |
| hrms                   | **fork** `mvl26/hrms` `feat/timesheet-and-payroll` (`6c8e06b`) | tag gốc `v15.64.12`                        | `version-16`                                                                                       |
| miyano_hrm, miyano_erp | chưa có                                                                  | `develop`, cài mới                        | giữ `develop`                                                                                     |
| erp_ai                 | `develop`, ghi `frappe >=15.126.1,<16`                                 | giữ                                          | thử chạy trên v16                                                                                 |
| assetcore              | `feature/hieuc/develop-v0.2.0`, ghi `frappe <16`                       | giữ                                          | thử chạy trên v16                                                                                 |
| helpdesk               | `version-15` (15.1.0)                                                    | giữ                                          | `version-16`                                                                                       |
| raven                  | tag `v3.2.0`                                                             | giữ                                          | `main`                                                                                             |
| telephony              | `develop`                                                                | giữ                                          | `develop` mới nhất: khai `frappe >=14.101.0,<=17.0.0-dev` (kiểm 10/12/2026), chưa chạy thử |

Lý do chọn tag ở B.2:

- **erpnext `v15.128.0` cùng hrms `v15.64.12`**: bộ mà CI của `miyano_hrm` dùng. Từ `v15.64.11`, hrms gọi `get_mode_of_payment_account` của erpnext. Hàm này chỉ có từ erpnext `v15.128.0`, dù `pyproject.toml` của hrms ghi `erpnext >=15.0.0`.
  - Lần chạy đầu (10/12/2026) ghép với erpnext `v15.83.2`: migrate dừng ở 17% với `ImportError: cannot import name 'get_mode_of_payment_account'`.
- **Hệ quả:** bản vá lõi của `access` và `vietnam_accounting` chỉ có mã băm v15.83, nên không áp được ở mốc v15 này. Bench2 trước đây cũng vậy.
- **Việc của dự án, không riêng máy này:** hai app đang nhắm hai bộ không ghép được với nhau. CI của `miyano_erp` ghim erpnext `v15.83.2` + hrms `v15.51.0`, còn CI của `miyano_hrm` ghim erpnext `v15.128.0` + hrms `v15.64.12`. Phải chốt một bộ cho G1b.

Site `miyano`:

- DB khoảng 1 GB, bật `developer_mode`, scheduler đang chạy.
- `site_config.json` có cấu hình máy chủ mail: phải chặn mail trước khi web và worker chạy lại.

**Bench này chạy ở chế độ production, không dùng `bench start`.**

- nginx nghe cổng 80 (`/etc/nginx/conf.d/frappe-bench.conf`) và đặt cứng site là `miyano`. Vì vậy `http://localhost/` chính là site này.
- supervisor (`/etc/supervisor/conf.d/frappe-bench.conf`) chạy gunicorn ở cổng 8000, worker, scheduler, socketio và redis.
- Redis luôn chạy, nên `migrate` không cần `bench start`.
- **Không có tiến trình `watch` như bench dev.** Mỗi lần đổi code phải tự chạy `bench build`, rồi khởi động lại bằng `sudo supervisorctl restart all`.
- Trong Phần B:
  - "dừng web và worker" là `sudo supervisorctl stop frappe-bench-web: frappe-bench-workers:` (redis vẫn chạy);
  - "mở lại" là `sudo supervisorctl start all`.

**Đường đi đã chọn:** đi qua v15 gốc trước (B.2, cũng là bản diễn tập G1b trên dữ liệu của máy này), kiểm (B.3), rồi mới lên v16 (B.4). Giữ cả 5 app ngoài.

**Vai trò "chỉ đọc" của bench này.** `CLAUDE.md` của cả hai repo coi `frappe-bench` là chỗ đọc code fork. `miyano_hrm` còn trỏ tới `apps/hrms` của bench này và tới dữ liệu kiểm kê cloud trong `apps/hrms/docs/kiem_ke_cloud/`. Bước B.1 giữ lại bản đọc được của fork ở chỗ khác. Làm xong thì sửa các đường dẫn đó trong `CLAUDE.md` của hai repo.

### B.1 Chuẩn bị

Dừng web và worker của bench cũ (xem B.0). Mọi lệnh chạy từ `/home/miyano/frappe-bench`.

```bash
cd /home/miyano/frappe-bench
nvm use 22
mkdir -p ~/bench_cu_truoc_nang
bench version > ~/bench_cu_truoc_nang/version.txt
for a in apps/*/; do a=$(basename "$a"); echo "$a $(git -C apps/$a rev-parse --abbrev-ref HEAD) $(git -C apps/$a rev-parse HEAD)"; done > ~/bench_cu_truoc_nang/commits.txt
bench --site miyano backup --with-files --backup-path ~/bench_cu_truoc_nang/backup_fork

# Dữ liệu kiểm kê cloud chỉ có ở đây (gitignored, có email nhân viên): chép ra ngoài git, không đưa vào repo nào
cp -a apps/hrms/docs/kiem_ke_cloud ~/bench_cu_truoc_nang/kiem_ke_cloud_hrms

# Giữ bản đọc được của fork. Hai thư mục này chỉ để đọc
git -C apps/erpnext worktree add --detach /home/miyano/frappe-ref/erpnext-fork HEAD
git -C apps/hrms worktree add --detach /home/miyano/frappe-ref/hrms-fork HEAD

# Chặn đường ra ngoài trước khi web và worker chạy lại
bench --site miyano set-config --parse mute_emails 1
bench --site miyano scheduler disable
```

`erp_ai` có thể gọi dịch vụ AI bên ngoài khi worker chạy. Nếu không muốn, tắt tính năng đó trong cài đặt của nó.

### B.2 Từ fork lên v15 gốc, cài app Miyano

**Đổi code.** `erpnext` và `hrms` là clone đầy đủ của fork, nên **không** dùng `--depth`: fetch nông vào clone đầy đủ sẽ cắt lịch sử của fork.

```bash
git -C apps/hrms stash                     # chỉ có .gitignore bị sửa
git -C apps/erpnext remote add upstream https://github.com/frappe/erpnext.git
git -C apps/erpnext fetch upstream tag v15.128.0
git -C apps/erpnext checkout v15.128.0
git -C apps/hrms remote add upstream https://github.com/frappe/hrms.git
git -C apps/hrms fetch upstream tag v15.64.12
git -C apps/hrms checkout v15.64.12

bench get-app --branch develop https://github.com/mvl26/miyano_hrm.git
bench get-app --branch develop https://github.com/mvl26/miyano_erp.git
bench setup requirements
```

**Cài và migrate.** Đã `nvm use 22`. Redis do supervisor chạy nên không cần `bench start`:

```bash
L=~/bench_cu_truoc_nang
# Lần 1: chỉ đổi code fork sang bản gốc, chưa có app Miyano
bench --site miyano migrate 2>&1 | tee $L/migrate_v15_goc_lan1.log
grep -n "Orphaned DocType" $L/migrate_v15_goc_lan1.log
# Cài app Miyano
bench --site miyano install-app miyano_hrm 2>&1 | tee $L/install_miyano_hrm.log
bench --site miyano execute miyano_hrm.patches.v1_0.move_miyano_modules.execute
bench --site miyano install-app miyano_erp 2>&1 | tee $L/install_miyano_erp.log
# Lần 2: chạy before_migrate / after_migrate của app Miyano
bench --site miyano migrate 2>&1 | tee $L/migrate_v15_goc_lan2.log
bench --site miyano execute miyano_erp.module_defs.bao_cao > $L/bao_cao_sau_migrate_v15.txt
bench build
bench --site miyano clear-cache
sudo supervisorctl start all
```

Giải thích thứ tự:

- **Migrate trước, cài app sau**, đúng như [quy tắc cài đặt](QUY_TAC_CAI_DAT_VA_MIGRATE.md): "đổi code, migrate, install-app".
  - Lần chạy đầu (10/12/2026) làm ngược lại và cả hai `install-app` đều lỗi: `A field with the name designation already exists in Employee Advance` (`miyano_hrm`) và `A field with the name item_group_code already exists in Item Group` (`miyano_erp`).
  - Nguyên nhân: fork khai các trường này thẳng trong JSON, nên chúng là trường chuẩn trong DB. App Miyano lại tạo chúng thành Custom Field. Phải migrate với JSON gốc trước để các trường chuẩn của fork rời khỏi DocType. Cột dữ liệu vẫn còn.
- **Cái giá của thứ tự này:** lần migrate 1 xoá định nghĩa các DocType mà fork thêm vào module của erpnext hoặc hrms gốc (dòng "Orphaned DocType(s) found"). Bảng dữ liệu vẫn còn, và `install-app` tạo lại định nghĩa từ app Miyano.
  - DocType thuộc module mà không app nào đang cài khai (TBYT, Warehouse Operations…) thì không bị xoá: Frappe bỏ qua vì không tìm thấy module.
  - Ghi lại danh sách đó: DocType nào có trong danh sách mà app Miyano không tạo lại là phần fork chưa được chuyển.
- **Thứ tự cài** `miyano_hrm` rồi `miyano_erp`, theo `CLAUDE.md` của `miyano_hrm`.
- **Chạy tay `move_miyano_modules`:** `install-app` đánh dấu mọi patch là đã chạy, nên patch này không tự chạy (N15 trong `miyano_hrm/docs/cho-nguoi-dung.md`).
- **`install-app` lỗi ở `after_install` vẫn để app ở trạng thái "đã cài".** Frappe ghi app vào Installed Applications và đánh dấu patch trước khi chạy `after_install`. Vì vậy, gặp lỗi thì restore `backup_fork` rồi làm lại từ đầu. Không chạy lại `install-app` hay migrate chồng lên.
  - **Trừ một lỗi đã biết**, gặp ở lần chạy 10/12/2026: `install-app miyano_hrm` báo `'In List View' not allowed for type Attach Image in row 5`. Lỗi nằm ở `sync_fixtures`, sau khi mọi `after_install` đã chạy xong.
  - Nguyên nhân: fixture Custom Field `Employee Checkin-verification_image` (Attach Image) gặp Property Setter `in_list_view = 1` có sẵn trên site.
  - Lần migrate 2 đồng bộ lại fixture và không kiểm luật này, nên xong bình thường. Ghi chú N3 trong `miyano_hrm/docs/cho-nguoi-dung.md` cũng nói luật này chỉ chạy ngoài migrate.
  - Hệ quả cho runbook go-live: nếu production cài `miyano_hrm` bằng `install-app`, cũng sẽ gặp lỗi này.
- **Dòng `App erpnext already installed`** (cả `App hrms already installed`) là bình thường. `install-app` cài các app trong `required_apps` trước, gặp app đã cài thì bỏ qua.

### B.3 Kiểm mốc v15

```bash
grep -nE "Traceback|Orphaned DocType" $L/install_*.log $L/migrate_v15_goc_lan*.log
grep -nE "KHÔNG vá|không áp được" $L/migrate_v15_goc_lan2.log   # access, vietnam_accounting không áp được là đã biết (B.0)
cat $L/bao_cao_sau_migrate_v15.txt
```

- Lần migrate 2 không được có dòng "Orphaned DocType(s) found".
- Mở site ở `http://localhost/`, thử các màn hình: TBYT, kho, hợp đồng, Bảng Công Tháng, phiếu lương, in phiếu VN.
- Kiểm `erp_ai` và `assetcore` có lỗi import vì code fork không còn không: xem `logs/web.error.log`.

Ổn thì backup mốc này, để lần thử v16 hỏng còn quay về được mà không phải đi lại B.2:

```bash
bench --site miyano backup --with-files --backup-path ~/bench_cu_truoc_nang/backup_v15_goc
```

Không ổn thì quay về fork theo B.6.

### B.4 Lên v16

Dừng web và worker (B.0). Bốn app clone nông (`frappe`, `helpdesk`, `raven`, `telephony`) chỉ tải đầu nhánh. `erpnext`, `hrms` là clone đầy đủ, fetch không kèm `--depth`.

```bash
cd /home/miyano/frappe-bench
nvm use 24
git -C apps/frappe stash; git -C apps/helpdesk stash        # yarn.lock và file build bị sửa
git -C apps/hrms checkout -- yarn.lock                      # yarn sửa file này ở B.2; còn sửa thì checkout version-16 bị từ chối

git -C apps/frappe fetch --depth 1 upstream version-16
git -C apps/frappe checkout -B version-16 upstream/version-16
for a in erpnext hrms; do
  git -C apps/$a fetch upstream version-16
  git -C apps/$a checkout -B version-16 upstream/version-16
done
git -C apps/helpdesk remote set-branches --add upstream version-16
git -C apps/helpdesk fetch --depth 1 upstream version-16
git -C apps/helpdesk checkout -B version-16 upstream/version-16
git -C apps/raven remote set-branches upstream main
git -C apps/raven fetch --depth 1 upstream main
git -C apps/raven checkout -B main upstream/main
git -C apps/telephony fetch --depth 1 upstream develop
git -C apps/telephony checkout -B develop upstream/develop

mv env env-py312
bench setup env --python "$(uv python find 3.14)"
bench setup requirements
bench setup-chrome     # hoặc: bench set-config -g chromium_path /usr/bin/google-chrome
bench version          # frappe, erpnext, hrms, helpdesk phải là 16.x trước khi migrate
```

Từ lúc đổi code tới lúc migrate và build xong, site không dùng được.

`erp_ai` và `assetcore` ghi `frappe <16` trong `[tool.bench.frappe-dependencies]`. Ghi chú trong `assetcore` nói bench chỉ cảnh báo khi frappe ngoài dải đó. Nếu bench chặn hẳn thì nới dải trên một nhánh riêng của app (`git -C apps/<app> switch -c thu/v16`, sửa `<16.0.0` thành `<17.0.0`), không sửa thẳng nhánh đang dùng.

Migrate, build, rồi mở lại web và worker. Đã `nvm use 24`:

```bash
bench --site miyano migrate 2>&1 | tee $L/migrate_v16.log
bench build
bench --site miyano clear-cache
sudo supervisorctl restart all
grep -nE "Traceback|Orphaned" $L/migrate_v16.log
bench --site miyano execute miyano_erp.module_defs.bao_cao > $L/bao_cao_sau_migrate_v16.txt
bench version > $L/version_v16.txt
```

**Thiếu `bench build` thì desk báo "Not found / Page desk not found".**

- Server đã là v16, nhưng trình duyệt vẫn nạp JS của v15.
- Router JS của v15 hiểu `/desk` là một Page tên "desk", và không tìm thấy Page đó.
- Gặp lần đầu 10/12/2026: `sites/assets/assets.json` còn là bản build lúc 18:33 ở bước v15, có 47 bundle, trong khi bản v16 có 98.
- Build xong thì tải lại trang, bỏ cache trình duyệt (Ctrl+Shift+R).

So với Phần A: `bao_cao` sẽ có thêm hai mục `Custom Workspaces` và `Social`. Danh sách DocType bị xoá cũng sẽ dài hơn, vì có thêm DocType của `helpdesk`, `raven` và các app khác.

### B.5 Nếu một app ngoài không chạy được trên v16

Site còn tên một app mà bench không nạp được thì migrate và backup đều lỗi (mục 4.2 của tài liệu chuẩn bị). Muốn bỏ tạm một app mà **giữ bảng dữ liệu**:

```bash
bench --site miyano remove-from-installed-apps <app>
# rồi xoá dòng <app> trong sites/apps.txt; thư mục apps/<app> để nguyên
```

**Không** dùng `bench uninstall-app`: lệnh đó xoá bảng dữ liệu của mọi DocType trong app.

### B.6 Quay về

> Từ 11/12/2026 (Phần C) máy không còn `env-py312`, Node 22 và stash của `hrms`. Các dòng dùng chúng dưới đây đổi theo C.4.

- **Về mốc v15 gốc** (sau khi B.4 hỏng):
  - checkout lại tag và nhánh v15 như B.2;
  - `rm -rf env && mv env-py312 env`;
  - `nvm use 22 && bench setup requirements`;
  - `bench --site miyano restore` từ `~/bench_cu_truoc_nang/backup_v15_goc`;
  - `bench build`.
- **Về fork** (sau khi B.2 hỏng):
  - `git -C apps/erpnext checkout develop`;
  - `git -C apps/hrms checkout feat/timesheet-and-payroll && git -C apps/hrms stash pop`;
  - `bench setup requirements`;
  - `bench --site miyano restore` từ `~/bench_cu_truoc_nang/backup_fork`;
  - `bench build`.
  - Thư mục `apps/miyano_erp`, `apps/miyano_hrm` để lại không sao, vì site restore không cài chúng.

Lệnh `restore` đầy đủ có `--with-public-files` và `--with-private-files`, như A.5.

---

## Phần C — Dọn những gì còn lại của v15 (đã làm)

> Đo ngày 10/12/2026, khi cả `frappe-bench2` lẫn `frappe-bench` đã chạy v16. Máy không còn bench nào chạy v15. Đĩa `/home` còn trống 112 GB trên 468 GB.
>
> Đã dọn ngày 11/12/2026, kết quả ở C.5.

### C.1 Kiểm kê: xoá gì, giữ gì

**Xoá được.** Đều dựng lại được khi cần.

| Thứ | Dung lượng | Ghi chú |
| --- | --- | --- |
| Node `v22.22.3`, `v20.20.2` (nvm) | 204 MB, 167 MB | nvm mặc định là 24. Không dự án nào trong `/home/miyano` ghim Node qua `.nvmrc` hay `engines`. Cài lại bằng `nvm install 22`. **Đo lúc 10/12/2026:** `bench start` của bench2 đang chạy trong terminal mở bằng Node 22 (vite chạy `v22.22.3`). Tắt nó, mở terminal mới (`node -v` ra 24) rồi mới gỡ |
| `frappe-bench2/env-py312`, `frappe-bench/env-py312` | 779 MB, 862 MB | Chỉ để quay về v15 cho nhanh (A.5, B.6). Dựng lại bằng `bench setup env --python /usr/bin/python3.12` |
| Cache yarn, uv, npm, pip | 9,0 GB, 2,6 GB, 977 MB, 464 MB | Tải lại khi cần. Lần `bench setup requirements` hay `bench build` sau sẽ chậm hơn |
| git stash của `frappe`, `helpdesk` ở bench cũ | | Chỉ là `yarn.lock` và file sinh ra lúc build |
| git stash của `hrms` ở bench cũ | | Chứa dòng `.gitignore` che `docs/kiem_ke_cloud`. Chuyển dòng đó sang `.git/info/exclude` rồi mới xoá stash |
| `frappe-bench2/chromium/` | 243 MB | Không bắt buộc xoá. Bench2 đặt `chromium_path = /usr/bin/google-chrome` nên không dùng thư mục này. Bench cũ không đặt `chromium_path` nên dùng `chromium/` của nó. Giữ lại nếu muốn bench2 in giống production (`bench setup-chrome`) |

**Giữ lại:**

| Thứ | Lý do |
| --- | --- |
| Python 3.12 hệ thống, `python3.12-venv`, `python3-dev` | Ubuntu cần chúng. bench CLI (pipx) chạy trên Python 3.12. Cấu hình nginx/supervisor của bench cũ do bản bench cài ở `/usr/local/lib/python3.12/dist-packages` sinh ra (trang 502 trỏ vào đó) |
| `wkhtmltox` 0.12.6.1 | v16 vẫn hỗ trợ wkhtmltopdf: khai tử, sẽ bỏ ở v17. Trên `miyano2` có 23 Print Format chọn `pdf_generator = wkhtmltopdf`. Gỡ khi mọi mẫu in đã chuyển sang Chrome (dòng 6 bảng 5.2 của tài liệu chuẩn bị) |
| `mariadb-plugin-provider-*` (bzip2, lz4, lzma, lzo, snappy) | `apt autoremove` coi năm gói này là thừa và sẽ gỡ. Nhưng `/etc/mysql/mariadb.conf.d/provider_*.cnf` vẫn nạp chúng: gỡ đi thì MariaDB nạp plugin lỗi lúc khởi động. Đánh dấu là cài tay (C.2), và đừng chạy `apt autoremove` khi chưa đọc danh sách |
| `galera-4`, `libmysqlclient21` | `mariadb-server` cần `galera-4`. `libmysqlclient21` do `libdbd-mysql-perl` dùng, nhỏ |
| Kho apt của MariaDB | Để nhận bản vá của 11.8 |
| `nodejs` 18.19.1 của Ubuntu (`/usr/bin/node`) | Socketio của bench cũ chạy bằng bản này: supervisor gọi `bench socketio`, lệnh đó lấy `node` theo `PATH` của supervisor, không theo nvm. Frappe v16 ghi `engines.node >=24`. Muốn đúng yêu cầu thì thay bằng Node 24 cho cả hệ thống (NodeSource, như mục 7.1 của [tài liệu cloud](nang-v16-cloud.md)), rồi `sudo supervisorctl restart all`. Đừng gỡ khi chưa có bản thay |
| `/home/miyano/frappe-ref/erpnext-fork`, `hrms-fork`, và nhánh fork trong `apps/erpnext`, `apps/hrms` của bench cũ | Là bản đọc code fork (B.1). Hai worktree cần object của nhánh fork: không xoá nhánh fork |
| `~/v15_truoc_nang` (254 MB), `~/bench_cu_truoc_nang` (279 MB) | Là các bản v15 duy nhất còn lại: dump toàn bộ MariaDB 10.11, DB lúc còn fork (`backup_fork`), mốc v15 gốc (`backup_v15_goc`). Có dữ liệu thật và email nhân viên (`kiem_ke_cloud_hrms`): không commit, không chép lên mạng. Chỉ xoá khi chắc không còn cần quay về v15: giữ ít nhất tới hết 2 tuần theo dõi production (lên v16 ngày 11/12/2026, tức tới khoảng 25/12/2026), rồi dọn cùng đợt với production (mục 10 [tài liệu cloud](nang-v16-cloud.md)) |

### C.2 Lệnh

```bash
# Node 20, 22. nvm không gỡ bản đang dùng, nên chuyển sang 24 trước
source ~/.nvm/nvm.sh
nvm use 24
nvm uninstall 22
nvm uninstall 20

# Env Python 3.12 cũ
rm -rf /home/miyano/frappe-bench2/env-py312 /home/miyano/frappe-bench/env-py312

# Cache
yarn cache clean
uv cache clean
npm cache clean --force
rm -rf ~/.cache/pip

# Stash ở bench cũ
cd /home/miyano/frappe-bench
git -C apps/frappe stash drop
git -C apps/helpdesk stash drop
echo "docs/kiem_ke_cloud" >> apps/hrms/.git/info/exclude
git -C apps/hrms stash drop

# Không để apt autoremove gỡ plugin nén của MariaDB
sudo apt-mark manual mariadb-plugin-provider-bzip2 mariadb-plugin-provider-lz4 \
  mariadb-plugin-provider-lzma mariadb-plugin-provider-lzo mariadb-plugin-provider-snappy

# Tuỳ chọn: thư mục chromium không dùng của bench2
# rm -rf /home/miyano/frappe-bench2/chromium
```

### C.3 Kiểm sau khi dọn

```bash
nvm ls                                   # chỉ còn v24
node -v                                  # v24.x
for b in frappe-bench frappe-bench2; do (cd /home/miyano/$b && env/bin/python --version && bench version | head -3); done
apt-get -s autoremove | grep '^Remv'     # không còn dòng mariadb-plugin-provider
git -C /home/miyano/frappe-bench/apps/hrms status --porcelain   # không còn dòng docs/
df -h /home
```

Rồi mở lại hai site:
- `frappe-bench2`: chạy `bench start`, vào `http://localhost:8001/desk`.
- `frappe-bench`: vào `http://localhost/desk`.

### C.4 Quay về v15 sau khi dọn

Vẫn quay về được, chỉ lâu hơn:
- **Node:** `nvm install 22`, rồi mới `nvm use 22` như A.5 và B.6.
- **Python:** `bench setup env --python /usr/bin/python3.12`, thay cho `mv env-py312 env` ở A.5 và B.6.
- **Stash `hrms`** (B.6, về fork): đã xoá, bỏ bước `git stash pop`. Dòng che `docs/kiem_ke_cloud` đã nằm trong `apps/hrms/.git/info/exclude`.
- **Dữ liệu:** dùng các bản backup ở C.1. Đó là lý do chưa xoá chúng.

### C.5 Kết quả lần dọn 11/12/2026

Trước khi xoá đã kiểm: không tiến trình nào chạy Node 20, 22 (`bench start` của bench2 đã chạy bằng Node 24), không tiến trình nào dùng `env-py312` (supervisor của bench cũ gọi `env/bin/gunicorn`), ba stash đúng như C.1 ghi.

| Việc | Kết quả |
| --- | --- |
| Node 20, 22 (nvm) | Đã gỡ. `nvm ls` chỉ còn `v24.24.0` và `system` |
| `env-py312` của hai bench | Đã xoá. Đo lúc xoá: 779 MB (bench2), 1,2 GB (bench cũ) |
| Cache yarn, uv, npm, pip | Đã xoá (riêng uv 2,4 GiB). `~/.npm/_npx` (719 MB) để nguyên: đó là các gói `npx` tải về để chạy công cụ dòng lệnh, không phải cache của bench, và `npm cache clean` không đụng tới |
| Stash `frappe`, `helpdesk`, `hrms` ở bench cũ | Đã xoá. `git status` của `hrms` sạch: `docs/kiem_ke_cloud` được che bằng `.git/info/exclude` |
| `apt-mark manual` plugin nén MariaDB | **Chưa làm**: cần sudo có mật khẩu. `apt-get -s autoremove` vẫn liệt kê 5 gói `mariadb-plugin-provider-*`. Chạy tay lệnh `sudo apt-mark` ở C.2; tới lúc đó không chạy `apt autoremove` |
| `frappe-bench2/chromium/` | Giữ (tuỳ chọn) |

Kiểm theo C.3:

- `node -v` ra `v24.24.0`. Cả hai bench: `env/bin/python` là 3.14.3, `bench version` ra erpnext 16.63.0.
- `/desk` của cả hai site chuyển về trang đăng nhập, `/api/method/ping` trả 200.
- Đĩa `/home` trống từ 119 GB lên 131 GB (thêm khoảng 12 GB).

Còn lại sau lần dọn:

- Bước `apt-mark` ở trên.
- `~/v15_truoc_nang`, `~/bench_cu_truoc_nang`: giữ theo C.1, tới khi production qua 2 tuần theo dõi.
- Socketio của bench cũ vẫn chạy bằng `/usr/bin/node` 18 (C.1, mục giữ lại).
