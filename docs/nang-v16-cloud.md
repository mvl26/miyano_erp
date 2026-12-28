 

# Nâng production (cloud, site `miyano`) lên v16 tại chỗ

> Ngày 10/12/2026. Runbook cho VPS production: user `mvl`, bench `~/frappe-bench`, site `miyano`. Người có quyền trên VPS tự chạy từng lệnh. Claude không chạy lệnh, không ssh lên production.
>
> **Quyết định ngày 10/12/2026.** Ba điểm này khác đề xuất của [chuẩn bị nâng cấp v16](chuan-bi-nang-cap-v16.md) và [kế hoạch](ke-hoach-nang-cap-v16-tach-app-miyano.md):
>
> - **Nâng tại chỗ** trên VPS đang chạy, không dựng máy mới. Vì vậy quay về phải dựa vào snapshot VPS và backup.
> - **Làm ngay, không hẹn khung bảo trì, không diễn tập trước** (quyết định chiều 10/12/2026). Thứ tự: fork → v15 gốc + cài `miyano_hrm`, `miyano_erp` → v16, nhưng chỉ lên v16 khi đủ điều kiện ở 6.5. Không cho production chạy 1–2 tuần ở v15 gốc như cổng G1b.
> - App `chat`: bỏ khỏi site nhưng giữ bảng dữ liệu.
>
> Các bước giống [Phần B của tài liệu máy local](nang-v16-may-local.md), đã chạy được trên bench cũ ở local. Nhưng DB local không phải bản sao production (95 Server Script, 85 Client Script, 161 Custom Field tạo tay chỉ có trên cloud). Không diễn tập thì lần chạy trên production là lần đầu trên dữ liệu này. Chỗ dựa khi hỏng là hai snapshot VPS (5.2, 6.4) và backup.
>
> **Thứ tự làm:** 2.1 → 2.2 → 3.1 → 3.4 (hệ thống vẫn chạy) → 3.5 → 5 → 6 → dừng ở 6.5, hoặc đi tiếp 7 → 8 nếu đủ điều kiện. Đọc kết quả từng bước trước khi chạy bước sau.

---

## 0. Những việc phải xong trước khi lên v16

Chưa xong mục 0.1 và 0.2 thì **không** chạy mục 7 trên production.

**Tới 10/12/2026 cả hai mục đều chưa xong.** Vì vậy lần này chạy tới hết mục 6 rồi dừng ở v15 gốc (6.5), đúng là cổng G1b. Mục 7, 8 để lần sau, khi `develop` của `miyano_erp`, `miyano_hrm` đã có bản sửa.

Nếu vẫn đi tiếp lên v16 khi 0.1 chưa sửa: từ lúc mở cho người dùng, mọi người trừ Administrator **không mở được** hồ sơ nhân viên, chấm công, đơn nghỉ phép, phiếu lương, Timesheet, Contract… cho tới khi có bản sửa.

### 0.1 Chặn: hook `has_permission` của `miyano_erp` khoá quyền trên v16

Đã thử ngày 10/12/2026 trên bench cũ ở local (frappe 16.65.0, `miyano_erp` develop, RBAC tắt). Người dùng có quyền đọc theo vai trò vẫn **bị từ chối** mở Attendance, Employee, Leave Application, Salary Slip, Shift Assignment…

- `miyano_erp.access.scope.has_permission` trả `None` khi không chặn (quy tắc R-2, đúng cho v15).
- frappe v16 `has_controller_permissions` (`frappe/permissions.py`): `if not controller_permission: return bool(controller_permission)`. Vì vậy `None` thành **từ chối**. Còn v15 thì bỏ qua `None`.
- Bị ảnh hưởng: 36 DocType khai trong `has_permission` của `hooks.py`. Gồm gần hết DocType nhân sự (Employee, Attendance, Employee Checkin, Leave Application, Leave Allocation, Salary Slip, Expense Claim, Shift Assignment, Monthly Attendance Sheet, Business Trip…), cùng Timesheet và Contract.
- Administrator không bị, nên thử bằng Administrator không thấy lỗi. Script kiểm ở mục 3.4.

Việc cần làm: sửa `miyano_erp` để hook trả `True` khi chạy trên v16 và vẫn trả `None` trên v15. Trên v15, trả `True` là mở quyền, vì các hook sau, kể cả của `hrms`, sẽ không được xét nữa (dòng 1 bảng 5.2 và mục 6 của tài liệu chuẩn bị). Sửa qua PR, có test, rồi đổi quy tắc R-2 trong `CLAUDE.md`.

### 0.2 Chặn: bản vá lõi không áp được trên v16

Các bản vá này kiểm mã băm của hàm gốc. Mã băm chỉ khớp v15, nên trên v16 chúng **không được áp** và hành vi Miyano trở về hành vi gốc. Đo ngày 10/12/2026 (mục A.4 tài liệu local):

| App, module              | Số bản vá | Hành vi mất trên v16                                                                                                                                                                                                                           | Ảnh hưởng production                                              |
| ------------------------ | -----------: | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------- |
| `miyano_hrm`           |            8 | Ngày nghỉ theo lịch làm việc Miyano khi tính nghỉ phép, chấm công. Chấm công tự động từ check-in, kể cả nửa ngày. Lịch nghỉ. Báo cáo làm ngày lễ. Hai bản vá của Upload Attendance thì v16 đã bỏ hẳn hàm gốc | **Cao**: sai số ngày phép, sai công, kéo theo sai lương |
| `miyano_material_code` |            2 | Gợi ý NCC mặc định trên Material Request (v16 không còn `get_default_supplier_query`), mặc định của mặt hàng                                                                                                                      | Trung bình                                                          |
| `miyano_core`          |            1 | Một trong ba bản vá về thông tin đối tác, địa chỉ, khách hàng từ Lead                                                                                                                                                               | Trung bình                                                          |
| `access`               |            5 | Chốt chặn RBAC ở Update Items, đối trừ công nợ…                                                                                                                                                                                          | Thấp, vì RBAC đang tắt trên production                          |
| `vietnam_accounting`   |            2 | Hệ thống tài khoản TT99, mẫu thuế VN khi **tạo công ty mới**                                                                                                                                                                       | Thấp, vì công ty Miyano đã có                                  |

Với mỗi bản vá: đọc lại hàm gốc trên v16, sửa đoạn neo rồi mới thêm mã băm, hoặc bỏ nếu v16 đã có cách khác. Mục nào chưa sửa thì người phụ trách nghiệp vụ phải chấp nhận bằng văn bản trước khi chạy mục 7.

### 0.3 Code chỉ nằm trên VPS

| App                | Vấn đề                                                                                                                                                                                                                                                                                                |
| ------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `omni_crm`       | Production chạy nhánh `yhct-20261207`, nhánh này **không có** trên `mvl26/omni_crm` (kiểm 10/12/2026). Remote `origin` trên VPS là file bundle `/home/mvl/goi-omni-crm-yhct-20261207/ma/omni_crm-yhct-20261207.bundle`, nên `git push` báo lỗi `failed to push some refs` |
| `miyano_pda`     | Không có repo trên `mvl26`                                                                                                                                                                                                                                                                          |
| `miyano_kho_tep` | Remote là một file bundle trên server (Q11)                                                                                                                                                                                                                                                           |

Lên v16 phải dựng lại env Python, và có thể phải sửa code mấy app này. Phải đẩy code lên GitHub, hoặc ít nhất nén ra khỏi VPS (mục 2.2), trước khi đụng tới bất cứ thứ gì.

### 0.4 Không diễn tập trước (quyết định 10/12/2026)

Mẫu PR và `CLAUDE.md` yêu cầu diễn tập trên bản sao production và chạy `bao_cao` trước, sau khi thêm module hoặc đổi hook cài đặt. Lần lên v15 gốc này bỏ bước đó. Bù lại:

- chạy từng bước, đọc kết quả rồi mới chạy bước sau;
- gặp lỗi không có trong tài liệu thì dừng, quay về snapshot (mục 9), đừng sửa chồng lên;
- `bao_cao` vẫn chạy ở 6.3 và 7.4.

Trước lần lên v16 nên diễn tập theo mục 4, vì v16 đổi nhiều hơn.

### 0.5 App chưa thử trên v16

`erp_ai` (ghi `frappe <16`), `miyano_portal` (có report chuẩn `Demand pipeline yêu cầu hàng hoá` không có file: migrate v16 sẽ xoá, xem 6.4), `miyano_pda`, `miyano_kho_tep`, `omni_crm`, `education` nhánh `version-16`, `payments` nhánh `version-16`. Mục 7.3, 7.4 sẽ cho biết app nào chạy được. App nào hỏng thì bỏ tạm theo mục 9.3, hoặc quay về theo 9.2.

---

## 1. Hiện trạng và đích

### 1.1 App

Cột "Đang chạy" lấy từ `bench list-apps` trên VPS ngày 10/12/2026. Bộ v16 của `frappe`, `erpnext`, `hrms`, `helpdesk`, `raven`, `telephony` là **đúng bộ commit đã chạy được** trên bench cũ ở local.

| App                                                                        | Đang chạy                    | Mốc v15 gốc (mục 6)                                       | v16 (mục 7)                                  | Ghi chú                                                                                                                                   |
| -------------------------------------------------------------------------- | ------------------------------ | ------------------------------------------------------------ | --------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------ |
| frappe                                                                     | 15.120.1, `version-15`       | giữ                                                         | tag `v16.65.0`                              | `erpnext v15.128.0` cần `frappe >=15.111`                                                                                             |
| erpnext                                                                    | fork `develop` (`95890ea`) | tag gốc `v15.128.0`                                       | tag `v16.63.0`                              | Lý do chọn `v15.128.0`: B.0 tài liệu local                                                                                           |
| hrms                                                                       | fork `develop` (15.51.0)     | tag gốc `v15.64.12`                                       | tag `v16.60.3`                              |                                                                                                                                            |
| miyano_hrm, miyano_erp                                                     | chưa có                      | cài mới: `develop`, `d9b9536` / `bb1fdbf` (mục 3.2) | commit có bản sửa của mục 0              |                                                                                                                                            |
| helpdesk                                                                   | `main` (1.30.1)              | giữ                                                         | tag `v16.3.0`                               | `v1.30.1` cũng ghi `frappe <17`: nếu `erp_ai` hay tuỳ biến HD Ticket hỏng với 16.3.0 thì thử giữ 1.30.1                     |
| telephony                                                                  | `develop`                    | giữ                                                         | `develop` `99c0c3b`                       | `helpdesk` cần app này                                                                                                                 |
| raven                                                                      | `main` (3.2.0)               | giữ                                                         | `main` `1771d07`                          |                                                                                                                                            |
| crm                                                                        | `HEAD` (1.73.0)              | giữ                                                         | **giữ**                                | `v1.73.0` ghi `frappe >=15,<17`. `omni_crm` cần `crm`: không đổi để khỏi làm hỏng `omni_crm`                            |
| education                                                                  | `version-15.2`               | giữ                                                         | tag `v16.1.0` (mới nhất ngày 10/12/2026) | chưa thử                                                                                                                                 |
| payments                                                                   | `version-15`                 | giữ                                                         | tag `v16.0.2` (mới nhất ngày 10/12/2026) | cần Python 3.14; chưa thử                                                                                                               |
| chat                                                                       | `main`                       | **bỏ khỏi site**                                     | không có                                    | `frappe/chat` bị lưu trữ từ 11/2023                                                                                                  |
| erp_ai                                                                     | `develop`                    | giữ                                                         | giữ, thử                                    | `develop` trên GitHub ghi `frappe >=15.126.1,<16`. Ở local, bench không chặn khi chạy trên v16, nhưng chưa ai thử chức năng |
| miyano_portal, miyano_pda (bỏ ngày 10/12/2026, mục 6.5), miyano_kho_tep | `main`                       | giữ                                                         | giữ, thử                                    |                                                                                                                                            |
| omni_crm                                                                   | `yhct-20261207`              | giữ                                                         | giữ, thử                                    |                                                                                                                                            |

Dùng đúng bộ commit trong bảng. Đổi commit nào thì ghi lại lý do vào `~/nang_v16`.

### 1.2 Hệ thống

| Thành phần       | Đang chạy             | Sau                                                      | Ghi chú                                                                                                                                                                                                                                                          |
| ------------------ | ----------------------- | -------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Ubuntu             | 24.04 (kiểm kê 30/11) | giữ                                                     | v16 cần Ubuntu 24.04 trở lên                                                                                                                                                                                                                                   |
| MariaDB            | 10.11.14 của Ubuntu    | 11.8, từ kho của MariaDB                               | Không hạ cấp tại chỗ được: quay về 10.11 phải dùng snapshot                                                                                                                                                                                            |
| Python của bench  | 3.12.3                  | 3.14, cài bằng `uv`                                  | Env cũ giữ lại thành `env-py312`                                                                                                                                                                                                                            |
| Node               | chưa biết (mục 2.1)  | 24, cài cho **cả hệ thống** (NodeSource)       | Supervisor chạy `bench socketio`, lệnh này lấy `node` theo `PATH` của supervisor, tức `/usr/bin/node`, không theo nvm. Ở bench cũ local, socketio vẫn chạy bằng Node 18 của Ubuntu dù nvm đã là 24. frappe v16 ghi `engines.node >=24` |
| `libmariadb-dev` |                         | cài thêm                                               | Để biên dịch `mysqlclient` của frappe v16                                                                                                                                                                                                                  |
| In PDF             | wkhtmltopdf             | Chromium (`bench setup-chrome`), vẫn giữ wkhtmltopdf | Mẫu in đặt `pdf_generator = wkhtmltopdf` vẫn chạy trên v16                                                                                                                                                                                                |

---

## 2. Kiểm kê VPS (chỉ đọc) và cất code

Làm trước tiên, chạy từ `~/frappe-bench`. Không lệnh nào ở mục này đổi hệ thống.

### 2.1 Kiểm kê

```bash
cd ~/frappe-bench
mkdir -p ~/nang_v16 && L=~/nang_v16
{
  lsb_release -ds; uname -r; nproc; free -h; df -h ~ /var/lib/mysql
  mariadb --version; python3 --version
  echo "node:"; which -a node; node -v; /usr/bin/node -v; ls -d ~/.nvm 2>/dev/null
  echo "bench:"; which bench; bench --version; which uv pipx
  ls sites; cat sites/apps.txt
  sudo supervisorctl status
  ls /etc/nginx/conf.d/ /etc/supervisor/conf.d/
  crontab -l
} > $L/he_thong.txt 2>&1
bench --site miyano list-apps > $L/site_apps.txt 2>&1
for a in apps/*/; do a=$(basename "$a")
  echo "$a | $(git -C apps/$a rev-parse --abbrev-ref HEAD) | $(git -C apps/$a rev-parse HEAD) | shallow=$(git -C apps/$a rev-parse --is-shallow-repository) | sua=$(git -C apps/$a status --porcelain | wc -l) | $(git -C apps/$a remote -v | awk '/fetch/{print $1"="$2}' | sed -E 's#://[^/@]*@#://***@#g' | tr '\n' ' ')"
done > $L/commits.txt
```

Ba file `he_thong.txt`, `site_apps.txt`, `commits.txt` gửi cho Claude được. Lệnh đã che phần mật khẩu, token trong URL của remote. Nhưng vẫn đọc lại trước khi gửi, và **không** gửi `site_config.json`.

Đọc kết quả:

- **RAM:** `bench build` của v16 dựng frontend cho `helpdesk`, `crm`, `raven`, `education`, `payments`. Dưới 4 GB thì thêm swap trước khi bắt đầu mục 5, không thì build có thể bị hệ thống giết giữa chừng.
- **Đĩa:** cần chỗ cho ba bộ backup, một env Python mới (khoảng 1 GB) và Chromium (khoảng 250 MB).
- **`sudo supervisorctl status`:** tên nhóm phải là `frappe-bench-web:`, `frappe-bench-workers:`, `frappe-bench-redis:`. Tên khác thì sửa các lệnh `supervisorctl` trong tài liệu này cho khớp.
- **`site_apps.txt`:** phải khớp `sites/apps.txt`, trừ `chat`. Site có cài app mà bench không có thì xử lý trước.
- **Cột `sua`:** app nào khác 0 là có file sửa chưa commit. Xem đó là gì trước khi đổi nhánh.
- **Cột `shallow`:** dùng ở mục 3.2.
- **`crontab -l`:** việc chạy theo lịch. Mục 5.1 tạm tắt chúng trong lúc nâng, 8.3 bật lại.

### 2.2 Cất code chỉ có trên VPS

`git push` không đi được, vì remote của các app này là file bundle trên chính VPS (thử ngày 10/12/2026 với `omni_crm`). Cách làm: đóng gói toàn bộ lịch sử git thành bundle mới, chép về máy local, rồi đẩy lên GitHub từ máy local.

**Trên VPS** (chỉ đọc code, chỉ ghi vào `~/nang_v16`):

```bash
cd ~/frappe-bench
mkdir -p ~/nang_v16
for a in omni_crm miyano_pda miyano_kho_tep; do
  echo "== $a"; git -C apps/$a remote -v; git -C apps/$a branch -a
  echo "file sua chua commit:"; git -C apps/$a status --porcelain | head -20
  git -C apps/$a log -1 --format='%h %ci %s'
done > ~/nang_v16/code_chi_tren_vps.txt 2>&1
for a in omni_crm miyano_pda miyano_kho_tep; do
  git -C apps/$a bundle create ~/nang_v16/$a.bundle --all && git -C apps/$a bundle verify ~/nang_v16/$a.bundle
done
tar czf ~/nang_v16/code_chi_tren_vps.tar.gz -C apps miyano_pda miyano_kho_tep omni_crm
ls -lh ~/nang_v16/*.bundle ~/nang_v16/code_chi_tren_vps.tar.gz
```

- `bundle verify` phải in `is okay` và `The bundle records a complete history`.
- Bundle chỉ chứa phần **đã commit**. App nào có dòng ở mục "file sua chua commit" thì phần sửa đó chỉ nằm trong file `.tar.gz`. Người phụ trách app phải xem rồi commit, hoặc ghi lại là bỏ.

**Trên máy local** (không đặt trong thư mục git nào):

```bash
mkdir -p ~/code_cloud && cd ~/code_cloud
scp 'mvl@<IP VPS>:nang_v16/*.bundle' 'mvl@<IP VPS>:nang_v16/code_chi_tren_vps.tar.gz' .

# omni_crm: repo đã có trên GitHub, chỉ đẩy thêm nhánh
git clone https://github.com/mvl26/omni_crm.git && cd omni_crm
git fetch ../omni_crm.bundle 'refs/heads/*:refs/remotes/vps/*'
git log --oneline -3 vps/yhct-20261207
git push origin vps/yhct-20261207:refs/heads/yhct-20261207
cd ..

# miyano_pda, miyano_kho_tep: chưa có repo, tạo repo riêng tư rồi đẩy mọi nhánh
for a in miyano_pda miyano_kho_tep; do
  gh repo create mvl26/$a --private
  git clone --bare $a.bundle $a.git
  git -C $a.git push https://github.com/mvl26/$a.git --all
done
```

- Trước khi đẩy, xem nhanh repo có file chứa mật khẩu, token không (`.env`, file cấu hình). Có thì gỡ khỏi lịch sử trước khi đẩy.
- `git clone --bare` từ bundle lấy đủ mọi nhánh thành nhánh cục bộ, nên `push --all` đẩy hết. Đã thử trên repo nháp.
- Đẩy xong thì không cần đổi remote trên VPS ngay. Lên v16 vẫn giữ nguyên commit của các app này (mục 1.1).

---

## 3. Chuẩn bị trên production (không dừng hệ thống)

Các bước ở mục này chỉ thêm công cụ, tải code về `.git` và tạo file trong `~/nang_v16`. Bench đang chạy không bị đổi.

### 3.1 Python 3.14

```bash
command -v uv || curl -LsSf https://astral.sh/uv/install.sh | sh
uv python install 3.14
uv python find 3.14
```

### 3.2 Tải sẵn code

Lệnh chỉ tải về `.git` rồi tạo nhánh cục bộ `nang-v15` / `nang-v16`, **không checkout**. Lúc hệ thống đã dừng chỉ còn `git checkout`, không cần mạng.

Remote tên `goc` trỏ về repo gốc của Frappe. Dùng tên riêng để khỏi đụng các remote có sẵn: `upstream` của bench có thể đang trỏ tới fork `mvl26`. App là clone nông (`shallow=true` ở 2.1) thì fetch nông. Clone đầy đủ thì fetch đủ, vì fetch nông vào clone đầy đủ sẽ cắt lịch sử của fork.

```bash
cd ~/frappe-bench
lay_ve() {  # lay_ve <app> <url gốc> <tag hoặc commit đầy đủ> <nhánh cục bộ>
  local a=$1 url=$2 ref=$3 br=$4 depth=""
  git -C apps/$a remote get-url goc >/dev/null 2>&1 || git -C apps/$a remote add goc "$url"
  [ "$(git -C apps/$a rev-parse --is-shallow-repository)" = true ] && depth="--depth 1"
  git -C apps/$a fetch $depth goc "$ref" && git -C apps/$a branch -f "$br" FETCH_HEAD \
    && echo "$a $br -> $(git -C apps/$a rev-parse --short "$br")"
}
# Mốc v15 gốc
lay_ve erpnext   https://github.com/frappe/erpnext.git   v15.128.0 nang-v15
lay_ve hrms      https://github.com/frappe/hrms.git      v15.64.12 nang-v15
# v16
lay_ve frappe    https://github.com/frappe/frappe.git    v16.65.0  nang-v16
lay_ve erpnext   https://github.com/frappe/erpnext.git   v16.63.0  nang-v16
lay_ve hrms      https://github.com/frappe/hrms.git      v16.60.3  nang-v16
lay_ve helpdesk  https://github.com/frappe/helpdesk.git  v16.3.0   nang-v16
lay_ve telephony https://github.com/frappe/telephony.git 99c0c3b2cbd70246ed33295ebe8548e2ddded17d nang-v16
lay_ve raven     https://github.com/The-Commit-Company/raven.git 1771d07e04337d083973f518a938b1c60afa25c6 nang-v16
lay_ve education https://github.com/frappe/education.git v16.1.0  nang-v16
lay_ve payments  https://github.com/frappe/payments.git  v16.0.2   nang-v16
```

Kết quả mong đợi: `frappe 314dec4`, `erpnext 316a03a`, `hrms 5853ecb`, `helpdesk 937f42f` (đúng bộ đã chạy ở local).

**`miyano_hrm` và `miyano_erp`** chưa có trên bench; `bench get-app` ở 6.1 sẽ tải nhánh `develop`. Dùng đúng commit đã chạy ở bench cũ local, cũng là đầu `develop` trên GitHub lúc 10/12/2026:

| App            | Commit                                       |
| -------------- | -------------------------------------------- |
| `miyano_hrm` | `d9b9536ef324c640e83f4ef8d1b1b43b3c7b1d76` |
| `miyano_erp` | `bb1fdbf70ced98510566c38ddd1aaecbca5c3db8` |

6.1 kiểm lại commit sau khi tải. Bản sửa của mục 0.1 vào `develop` thì `develop` sẽ khác: chỉ lấy bản mới ở lần lên v16 (7.2).

### 3.3 File số liệu kiểm soát

Truy vấn chỉ đọc. Chạy ở mỗi mốc rồi so bằng `diff`: số chứng từ, số phát sinh theo tài khoản, tồn kho theo kho, công nợ theo đối tượng, lương theo tháng.

```bash
cat > ~/nang_v16/kiem_soat.sql <<'EOF'
SELECT '== 1. Chung tu theo loai va trang thai' AS muc;
SELECT * FROM (
  SELECT 'Quotation' dt, docstatus, COUNT(*) n FROM `tabQuotation` GROUP BY docstatus
  UNION ALL SELECT 'Sales Order', docstatus, COUNT(*) FROM `tabSales Order` GROUP BY docstatus
  UNION ALL SELECT 'Delivery Note', docstatus, COUNT(*) FROM `tabDelivery Note` GROUP BY docstatus
  UNION ALL SELECT 'Sales Invoice', docstatus, COUNT(*) FROM `tabSales Invoice` GROUP BY docstatus
  UNION ALL SELECT 'Material Request', docstatus, COUNT(*) FROM `tabMaterial Request` GROUP BY docstatus
  UNION ALL SELECT 'Purchase Order', docstatus, COUNT(*) FROM `tabPurchase Order` GROUP BY docstatus
  UNION ALL SELECT 'Purchase Receipt', docstatus, COUNT(*) FROM `tabPurchase Receipt` GROUP BY docstatus
  UNION ALL SELECT 'Purchase Invoice', docstatus, COUNT(*) FROM `tabPurchase Invoice` GROUP BY docstatus
  UNION ALL SELECT 'Payment Entry', docstatus, COUNT(*) FROM `tabPayment Entry` GROUP BY docstatus
  UNION ALL SELECT 'Journal Entry', docstatus, COUNT(*) FROM `tabJournal Entry` GROUP BY docstatus
  UNION ALL SELECT 'Stock Entry', docstatus, COUNT(*) FROM `tabStock Entry` GROUP BY docstatus
  UNION ALL SELECT 'Salary Slip', docstatus, COUNT(*) FROM `tabSalary Slip` GROUP BY docstatus
  UNION ALL SELECT 'Attendance', docstatus, COUNT(*) FROM `tabAttendance` GROUP BY docstatus
  UNION ALL SELECT 'Leave Application', docstatus, COUNT(*) FROM `tabLeave Application` GROUP BY docstatus
  UNION ALL SELECT 'Item', 0, COUNT(*) FROM `tabItem`
  UNION ALL SELECT 'Customer', 0, COUNT(*) FROM `tabCustomer`
  UNION ALL SELECT 'Supplier', 0, COUNT(*) FROM `tabSupplier`
  UNION ALL SELECT 'Employee', 0, COUNT(*) FROM `tabEmployee`
  UNION ALL SELECT 'HD Ticket', 0, COUNT(*) FROM `tabHD Ticket`
  UNION ALL SELECT 'File', 0, COUNT(*) FROM `tabFile`
) t ORDER BY dt, docstatus;

SELECT '== 2. So phat sinh theo tai khoan' AS muc;
SELECT company, account, ROUND(SUM(debit), 2) no, ROUND(SUM(credit), 2) co
FROM `tabGL Entry` WHERE is_cancelled = 0 GROUP BY company, account ORDER BY company, account;

SELECT '== 3. Ton kho theo kho' AS muc;
SELECT warehouse, ROUND(SUM(actual_qty), 3) so_luong, ROUND(SUM(stock_value_difference), 2) gia_tri
FROM `tabStock Ledger Entry` WHERE is_cancelled = 0 GROUP BY warehouse ORDER BY warehouse;

SELECT '== 4. Cong no theo doi tuong' AS muc;
SELECT party_type, party, ROUND(SUM(debit) - SUM(credit), 2) so_du
FROM `tabGL Entry` WHERE is_cancelled = 0 AND IFNULL(party, '') != ''
GROUP BY party_type, party HAVING so_du != 0 ORDER BY party_type, party;

SELECT '== 5. Luong theo thang' AS muc;
SELECT DATE_FORMAT(start_date, '%Y-%m') thang, docstatus, COUNT(*) n, ROUND(SUM(net_pay), 2) thuc_linh
FROM `tabSalary Slip` GROUP BY thang, docstatus ORDER BY thang, docstatus;

SELECT '== 6. Script cu dang bat (duoc phep giam sau khi cai app Miyano)' AS muc;
SELECT 'Server Script' loai, COUNT(*) n FROM `tabServer Script` WHERE disabled = 0
UNION ALL SELECT 'Client Script', COUNT(*) FROM `tabClient Script` WHERE enabled = 1;
EOF
bench --site miyano mariadb < ~/nang_v16/kiem_soat.sql > ~/nang_v16/kiem_soat_thu.txt && head ~/nang_v16/kiem_soat_thu.txt
```

Đã chạy thử trên site v16 ở local. Lệnh `bench --site miyano mariadb < file` có trên cả v15 lẫn v16.

### 3.4 Script kiểm lỗi quyền của mục 0.1

Script gọi thẳng hook `has_permission` của `miyano_erp` trên một bản ghi của từng DocType, với mọi người dùng có quyền đọc theo vai trò. Nó chỉ xét hook của `miyano_erp`, nên User Permission hay hook của `hrms` không làm sai kết quả.

Một người được tính là "bị chặn" khi hook trả `False`, hoặc trả `None` trên v16. RBAC đang tắt nên hook không được chặn ai: kết quả phải là `TONG BI CHAN: 0`.

```bash
cat > ~/nang_v16/kiem_quyen.py <<'EOF'
import frappe
from frappe.permissions import get_role_permissions
v16 = int(frappe.__version__.split(".")[0]) >= 16
users = frappe.get_all("User", filters={"enabled": 1, "user_type": "System User",
    "name": ["not in", ["Administrator", "Guest"]]}, pluck="name")
tong = 0
for dt, methods in frappe.get_hooks("has_permission").items():
    hooks = [m for m in methods if m.startswith("miyano_erp.")]
    if not hooks or not frappe.db.table_exists(dt):
        continue
    name = frappe.db.get_value(dt, {}, "name")
    if not name:
        continue
    doc = frappe.get_doc(dt, name)
    co_quyen = [u for u in users if get_role_permissions(frappe.get_meta(dt), user=u).get("read")]
    bi_chan = 0
    for u in co_quyen:
        kq = [frappe.call(m, doc=doc, ptype="read", user=u) for m in hooks]
        bi_chan += any(k is False or (v16 and k is None) for k in kq)
    tong += bi_chan
    print(f"KQ {dt}: {len(co_quyen)} co quyen doc, {bi_chan} bi chan")
print(f"KQ frappe {frappe.__version__} TONG BI CHAN: {tong}")
EOF
```

Chạy sau khi đã cài `miyano_erp`: `bench --site miyano console < ~/nang_v16/kiem_quyen.py | grep "KQ "`. Script chỉ đọc. Chạy thử ngày 10/12/2026 trên bench cũ ở local (frappe 16.65.0, `miyano_erp` `develop`): `TONG BI CHAN: 37`, trên 11 DocType có dữ liệu.

### 3.5 Người và thông báo

- Báo người dùng: hệ thống tạm dừng từ lúc bắt đầu mục 5 tới khi có thông báo mở lại. Ai đang nhập dở thì lưu trước. Trong lúc dừng, ai vào được chỉ đọc được (maintenance mode).
- Cần một người có `sudo` trên VPS và quyền tạo snapshot trong trang quản trị của nhà cung cấp VPS.
- Cất `sites/miyano/site_config.json` (có `encryption_key`) và `sites/common_site_config.json` ra chỗ an toàn ngoài VPS. Không commit, không dán vào chat hay tài liệu.

---

## 4. Diễn tập trên VPS nhân bản (lần này bỏ qua)

> Theo quyết định 10/12/2026, lần lên v15 gốc không diễn tập (mục 0.4). Giữ mục này cho lần lên v16.

Dùng tính năng của nhà cung cấp VPS: chụp snapshot production rồi **tạo một VPS tạm từ snapshot đó**. Máy tạm giống hệt production: hệ điều hành, bench, DB, cấu hình. Không trỏ tên miền về máy tạm, chỉ vào bằng IP.

**Máy tạm khởi động là supervisor chạy luôn worker và scheduler.** Nó có thể gửi email, tin Zalo/Facebook (`omni_crm`), Telegram, gọi HĐĐT, đồng bộ Jira, gọi dịch vụ AI (`erp_ai`), kéo thư từ hộp mail thật. Vì vậy:

1. Nếu nhà cung cấp cho gắn tường lửa lúc tạo máy, chặn mọi kết nối ra ngoài trừ SSH vào.
2. Vào máy là chạy ngay. **Khối lệnh này chỉ dành cho máy tạm**: xem `hostname` và IP trước khi chạy, vì `crontab -r` và `purge-jobs` mà chạy nhầm trên production là mất lịch chạy và mất job đang chờ.

   ```bash
   sudo supervisorctl stop frappe-bench-web: frappe-bench-workers:
   cd ~/frappe-bench
   bench --site miyano scheduler disable
   bench --site miyano set-config --parse mute_emails 1
   bench --site miyano purge-jobs
   crontab -r      # chỉ trên máy tạm: bỏ các việc chạy theo lịch (đã ghi ở he_thong.txt)
   ```
3. Mở lại kết nối ra ngoài, vì `git fetch`, `pip`, `yarn` cần mạng. Worker và scheduler vẫn tắt.
4. Trước khi bật worker để thử: tắt HĐĐT (xoá thông tin đăng nhập hoặc trỏ sang môi trường thử), Telegram, Jira, kênh của `omni_crm`, và đẩy thông báo Raven. Người thử không phát hành hoá đơn, không gửi tin cho khách.

Rồi chạy **đúng** mục 3.1 → 8 trên máy tạm, với `L=~/nang_v16/dien_tap1`. Bỏ qua lệnh snapshot và lệnh báo người dùng. Ghi lại:

- thời gian từng bước (đặt `time` trước lệnh, hoặc ghi giờ bắt đầu, kết thúc);
- lỗi gặp phải và cách sửa;
- kết quả `kiem_quyen.py`, các file `diff` số liệu kiểm soát, `bao_cao` trước và sau.

Gửi log cho Claude đọc được, trừ file backup và `site_config.json`. Xong thì **xoá VPS tạm**: nó chứa dữ liệu thật và mọi khoá bí mật.

Nhà cung cấp không tạo được máy từ snapshot thì dựng một VPS Ubuntu 24.04 mới, cài như production rồi restore backup. Cách này lâu hơn và lệch production nhiều hơn.

---

## 5. Dừng hệ thống, backup, số liệu, MariaDB

Chạy mọi bước từ đây trong `tmux` (`tmux new -s nang`; rớt SSH thì vào lại bằng `tmux attach -t nang`). Một lệnh `migrate` bị ngắt giữa chừng là phải quay về.

```bash
tmux new -s nang
cd ~/frappe-bench
L=~/nang_v16/golive; mkdir -p $L
```

### 5.1 Dừng

```bash
bench --site miyano set-maintenance-mode on      # người dùng chỉ còn đọc được
bench --site miyano scheduler disable
bench --site miyano show-pending-jobs            # chạy lại tới khi hàng đợi rỗng; worker vẫn chạy để xả
sudo supervisorctl stop frappe-bench-web: frappe-bench-workers:
crontab -l > $L/crontab_truoc.txt && crontab -r   # tạm tắt việc theo lịch; 8.3 bật lại
```

Phải xả hết hàng đợi, vì job cũ mang đường dẫn hàm của code fork. Chờ quá lâu mà vẫn còn thì ghi lại tên job (`show-pending-jobs > $L/job_con_lai.txt`), rồi `bench --site miyano purge-jobs`.

Redis vẫn chạy, `migrate` cần nó.

### 5.2 Backup: đủ cả bốn thứ

```bash
bench version > $L/version_truoc.txt
for a in apps/*/; do a=$(basename "$a"); echo "$a $(git -C apps/$a rev-parse --abbrev-ref HEAD) $(git -C apps/$a rev-parse HEAD)"; done > $L/commits_truoc.txt
bench --site miyano backup --with-files --backup-path $L/backup_fork
sudo mariadb-dump --all-databases --routines --events --single-transaction | gzip > $L/all-db-10.11.sql.gz
ls -lh $L/backup_fork $L/all-db-10.11.sql.gz
```

1. Bộ backup của bench (DB, file public, file private, bản sao `site_config`).
2. Bản dump toàn bộ MariaDB, độc lập với bench. Root MariaDB dùng mật khẩu thì thêm `-uroot -p`.
3. **Snapshot VPS số 1** trong trang quản trị nhà cung cấp. Làm lúc này, khi web và worker đã dừng.
4. Chép `$L/backup_fork` và `all-db-10.11.sql.gz` ra khỏi VPS (scp về máy khác).

Thiếu bất kỳ thứ nào thì chưa đi tiếp.

### 5.3 Số liệu kiểm soát mốc 0

```bash
bench --site miyano mariadb < ~/nang_v16/kiem_soat.sql > $L/ks_0_fork.txt
```

### 5.4 MariaDB 10.11 → 11.8

```bash
curl -LsS https://r.mariadb.com/downloads/mariadb_repo_setup | sudo bash -s -- --mariadb-server-version="mariadb-11.8" --skip-maxscale
sudo apt-get update
sudo apt-get install mariadb-server mariadb-client    # hỏi file cấu hình: chọn N (giữ bản đang dùng)
sudo systemctl restart mariadb
sudo mariadb-upgrade
sudo apt-get install -y libmariadb-dev
mariadb --version                                     # 11.8.x
bench --site miyano list-apps                         # code fork v15 chạy trên 11.8
bench --site miyano mariadb < ~/nang_v16/kiem_soat.sql > $L/ks_1_mariadb118.txt
diff $L/ks_0_fork.txt $L/ks_1_mariadb118.txt && echo KHOP
```

`diff` phải in `KHOP`. Ở local, bench v15 fork đã chạy được trên MariaDB 11.8.

Hỏng ở bước này thì quay về bằng snapshot số 1 (mục 9.1). MariaDB không hạ cấp tại chỗ được.

---

## 6. Fork → v15 gốc, bỏ `chat`, cài app Miyano

Node chưa đổi ở chặng này: chặng này không build frontend.

### 6.1 Đổi code

```bash
git -C apps/erpnext status --porcelain; git -C apps/hrms status --porcelain    # có dòng nào thì xem rồi `git stash`
git -C apps/erpnext checkout nang-v15
git -C apps/hrms checkout nang-v15
bench get-app --skip-assets --branch develop https://github.com/mvl26/miyano_hrm.git
bench get-app --skip-assets --branch develop https://github.com/mvl26/miyano_erp.git
git -C apps/miyano_hrm rev-parse --short HEAD     # phải là d9b9536
git -C apps/miyano_erp rev-parse --short HEAD     # phải là bb1fdbf
bench setup requirements --python
bench version | grep -E "^(erpnext|hrms|miyano)"
```

Commit của hai app Miyano khác bảng ở 3.2 nghĩa là `develop` đã có commit mới. Dừng lại xem commit mới là gì. Muốn cài đúng commit trong bảng thì chạy `git -C apps/<app> fetch --depth 1 upstream <commit đầy đủ> && git -C apps/<app> checkout -B develop FETCH_HEAD`, rồi đi tiếp.

### 6.2 Bỏ `chat` khỏi site, giữ bảng

```bash
bench --site miyano remove-from-installed-apps chat
sed -i '/^chat$/d' sites/apps.txt
```

**Không** dùng `bench uninstall-app chat`: lệnh đó xoá bảng dữ liệu. Thư mục `apps/chat` để nguyên tới mục 7.2. Phần chat trên giao diện biến mất từ đây: người dùng chuyển sang Raven.

### 6.3 Migrate, cài app

Thứ tự đúng như [quy tắc cài đặt](QUY_TAC_CAI_DAT_VA_MIGRATE.md) và B.2 tài liệu local: đổi code, migrate, rồi mới `install-app`.

```bash
bench --site miyano migrate 2>&1 | tee $L/migrate_v15_lan1.log
grep -n "Orphaned DocType" $L/migrate_v15_lan1.log > $L/orphaned_v15.txt
bench --site miyano install-app miyano_hrm 2>&1 | tee $L/install_miyano_hrm.log
bench --site miyano execute miyano_hrm.patches.v1_0.move_miyano_modules.execute
bench --site miyano install-app miyano_erp 2>&1 | tee $L/install_miyano_erp.log
bench --site miyano migrate 2>&1 | tee $L/migrate_v15_lan2.log
bench --site miyano execute miyano_erp.module_defs.bao_cao > $L/bao_cao_v15.txt
```

- **Lỗi biết trước:** `install-app miyano_hrm` báo `'In List View' not allowed for type Attach Image in row 5`.
  - Production có đúng Property Setter `Employee Checkin-verification_image-in_list_view` gây lỗi này (bản xuất 04/12/2026).
  - Lỗi nằm ở `sync_fixtures`, sau khi mọi `after_install` đã chạy xong. Cứ đi tiếp: lần migrate 2 đồng bộ lại fixture.
- **Lỗi khác** ở `install-app` hay migrate: app có thể đã bị ghi là "đã cài" dù `after_install` dở dang. Không chạy chồng lên. Quay về snapshot số 1 (mục 9.1).
- `App erpnext already installed` là bình thường.
- `orphaned_v15.txt` là các DocType fork thêm vào module của erpnext/hrms. Mỗi DocType trong đó phải được `miyano_hrm` hay `miyano_erp` tạo lại. Kiểm ở 6.4.

### 6.4 Kiểm mốc v15

```bash
grep -nE "Traceback|Orphaned" $L/install_*.log $L/migrate_v15_lan2.log
grep -nE "KHÔNG vá|không áp được" $L/migrate_v15_lan2.log
cat $L/bao_cao_v15.txt
bench --site miyano mariadb < ~/nang_v16/kiem_soat.sql > $L/ks_2_v15.txt
diff $L/ks_0_fork.txt $L/ks_2_v15.txt
bench --site miyano console < ~/nang_v16/kiem_quyen.py | grep "KQ "
```

Đạt khi:

- Lần migrate 2 không có `Traceback`, không có `Orphaned DocType`.
- `bao_cao` không có dòng nào ở `thieu`, `sai_app`, `trung`, hay ở `*_mat_file` của module thuộc `miyano_erp` / `miyano_hrm` (`modules.txt` của hai app). Có dòng như vậy là dừng, quay về 9.1.
- Các dòng sau của `bao_cao` là đã biết (lần chạy trên production 10/12/2026). Chỉ ghi lại, không xử lý lần này:
  - `mo_coi`: Debt Reconciliation, Einvoice (có từ trước); ISO Process Engine, Project CRMCore (Module Def thừa có từ trước trên production); Frappe Chat (do 6.2 bỏ `chat`);
  - `tao_tay`: 3 Module Def tạo tay trên production: Truyền thông nội bộ, Dự án và công việc, CRM for sales;
  - `doctype_mat_file`: 6 DocType Chat của module Frappe Chat, do 6.2. Migrate không xoá chúng, vì module không thuộc app nào đang cài. Bảng dữ liệu còn nguyên;
  - `report_mat_file`:
    - `Accrued Earnings Report` (Payroll): fork `hrms` có report này, hrms v15.64.12 không có, hrms v16 có lại. Ở v15 gốc mở report này sẽ lỗi;
    - `Demand pipeline yêu cầu hàng hoá` (module Miyano Portal): report chuẩn mà app `miyano_portal` không có file. **Migrate v16 sẽ xoá định nghĩa của nó.** Trước khi lên v16 phải đưa file report vào repo `miyano_portal`.
- Bỏ sót 3.3 hay 3.4 nên không có `ks_0_fork.txt`: dựng mốc 0 từ `backup_fork` vào một DB tạm, như mục 6.4a.
- `diff` chỉ khác ở **mục 6** (số script cũ đang bật giảm, vì app Miyano tắt script cũ khi logic đã vào code). Mục 1 → 5 phải giống hệt.
- Dòng cuối của `kiem_quyen.py` là `TONG BI CHAN: 0`.
- `KHÔNG vá` của `access`, `vietnam_accounting` là đã biết (B.0 tài liệu local). Bản khác thì ghi lại.

**6.4a Thiếu mốc 0.** Dựng lại số liệu lúc còn fork từ `backup_fork`, trong một DB tạm trên cùng MariaDB. Truy vấn trong `kiem_soat.sql` là SQL thuần nên không cần bench:

```bash
sudo mariadb -e "CREATE DATABASE ks_fork_tam"
zcat $L/backup_fork/*-database.sql.gz | sudo mariadb ks_fork_tam
sudo mariadb ks_fork_tam < ~/nang_v16/kiem_soat.sql > $L/ks_0_fork.txt
sudo mariadb -e "DROP DATABASE ks_fork_tam"
diff $L/ks_0_fork.txt $L/ks_2_v15.txt
```

Root MariaDB dùng mật khẩu thì thêm `-uroot -p` vào các lệnh `mariadb`.

Rồi chốt mốc:

```bash
bench --site miyano backup --with-files --backup-path $L/backup_v15_goc
```

Chụp **snapshot VPS số 2**.

### 6.5 Điểm dừng

Chỉ lên v16 (mục 7) khi cả ba điều kiện đều đúng:

- `develop` của `miyano_erp` đã có bản sửa mục 0.1, và mục 0.2 đã sửa hoặc đã được chấp nhận;
- 6.4 đạt;
- người phụ trách đồng ý đi tiếp.

**Lần này (10/12/2026) điều kiện đầu chưa có, nên dừng ở v15 gốc.** Build bằng Node đang có, rồi mở lại:

```bash
bench build
bench --site miyano clear-cache
sudo supervisorctl start all
```

**Lỗi đã gặp ngày 10/12/2026: `bench build` dừng ở `miyano_pda`.**

```
✘ [ERROR] Could not resolve "erpnext/public/js/warehouse_operations/luong/tra_cuu.js"
    ../miyano_pda/miyano_pda/public/js/kho_pda.bundle.js:39:7
```

- **Nguyên nhân:** `kho_pda.bundle.js` của `miyano_pda` `import` bốn file luồng dùng chung (`tra_cuu`, `xep_hang`, `lay_hang`, `dat_o`) từ erpnext fork. erpnext gốc không có các file này. Chúng đã chuyển sang `miyano_erp/public/js/warehouse_operations/luong/`, và đổi luôn hai thứ:

  - tên chung (namespace) từ `erpnext.warehouse_operations.luong` thành `miyano_erp.warehouse_operations.luong`;
  - đường dẫn API từ `erpnext.warehouse_operations.vitri.*` thành `miyano_erp.warehouse_operations.vitri.*`.

  Vì vậy chỉ sửa đường dẫn `import` thì chưa đủ.
- **Đã chọn (10/12/2026): bỏ app `miyano_pda` khỏi site và bench, giữ bảng dữ liệu.** Thủ kho dùng các trang PDA có sẵn trong `miyano_erp` (module Warehouse Operations, vai trò Stock User, Stock Manager, MVL Kho PDA):

  - `lay-hang-pda`: Lấy hàng;
  - `xep-hang-pda`: Xếp hàng vào ô;
  - `quet-ma-tra-cuu`: Quét mã tra cứu;
  - `dat-o-hang-loat`: Đặt ô trên tem hàng loạt.

  Trên v15 các trang này ở `/app/<tên>`, trên v16 ở `/desk/<tên>`.

  ```bash
  cd ~/frappe-bench
  L=~/nang_v16
  grep -n "miyano_pda" apps/*/*/hooks.py | grep -v "^apps/miyano_pda/"   # phải không ra dòng nào
  git -C apps/miyano_pda bundle create $L/miyano_pda.bundle --all          # cất code, nếu 2.2 chưa làm
  tar czf $L/miyano_pda_code.tar.gz -C apps miyano_pda
  bench --site miyano remove-from-installed-apps miyano_pda
  sed -i '/^miyano_pda$/d' sites/apps.txt
  env/bin/pip uninstall -y miyano_pda
  mv apps/miyano_pda $L/app_miyano_pda
  rm -f sites/assets/miyano_pda                                             # chỉ là symlink tới thư mục vừa dời
  bench build
  bench --site miyano clear-cache
  sudo supervisorctl restart all
  bench --site miyano list-apps
  ```

  - **Không** dùng `bench uninstall-app miyano_pda`: lệnh đó xoá bảng dữ liệu của mọi DocType trong app. Muốn xoá hẳn dữ liệu thì làm thành việc riêng, có backup.
  - Custom Field, Page, Workspace mà `miyano_pda` đã tạo vẫn nằm trong DB. `bao_cao` sẽ báo chúng ở `mo_coi` / `*_mat_file`. Chỉ ghi lại.
  - **Lấy lại app:** dời thư mục về `apps/`, thêm dòng `miyano_pda` vào `sites/apps.txt`, `bench setup requirements --python`, rồi `bench --site miyano console` và chạy `from frappe.installer import add_to_installed_apps; add_to_installed_apps("miyano_pda")`. Sau đó vẫn phải sửa lỗi `import` ở trên mới build được.

Rồi smoke test như mục 8 và mở cho người dùng như 8.3.

**Lần lên v16 sau:**

- chạy lại 3.2 nếu bộ commit đổi;
- 5.1 → 5.3, có snapshot mới. Bỏ 5.4 (MariaDB đã là 11.8) và bỏ mục 6;
- rồi mục 7, 8. Nên diễn tập theo mục 4 trước.

---

## 7. Lên v16

Từ đây tới hết 7.4, site không dùng được.

### 7.1 Node 24 cho cả hệ thống, bench CLI

```bash
curl -fsSL https://deb.nodesource.com/setup_24.x | sudo -E bash -
sudo apt-get install -y nodejs        # báo xung đột với gói npm của Ubuntu thì: sudo apt-get remove npm, rồi chạy lại
sudo npm install -g yarn
/usr/bin/node -v; node -v; yarn -v    # node phải ra v24
```

- Nếu ở 2.1 `which node` ra `~/.nvm/...`: chạy thêm `nvm install 24 && nvm alias default 24 && npm install -g yarn`. Như vậy cả shell lẫn supervisor đều dùng Node 24.
- Nâng bench CLI theo cách đang cài (xem `which bench` ở 2.1): `pipx upgrade frappe-bench`, `uv tool upgrade frappe-bench`, hoặc `sudo pip3 install -U frappe-bench`.

### 7.2 Đổi code

```bash
cd ~/frappe-bench
for a in frappe erpnext hrms helpdesk telephony raven education payments; do
  git -C apps/$a status --porcelain | grep -q . && git -C apps/$a stash
  git -C apps/$a checkout nang-v16 || echo "LOI $a"
done
# Hai app Miyano: lấy đầu develop, phải đã có bản sửa của mục 0.1
for a in miyano_hrm miyano_erp; do
  git -C apps/$a fetch --depth 1 upstream develop && git -C apps/$a checkout -B develop FETCH_HEAD
  echo "$a $(git -C apps/$a rev-parse HEAD)" >> $L/commits_v16.txt
done
mv apps/chat ~/nang_v16/app_chat_v15
for a in frappe erpnext hrms helpdesk telephony raven education payments miyano_hrm miyano_erp; do echo "$a $(git -C apps/$a rev-parse --abbrev-ref HEAD) $(git -C apps/$a rev-parse --short HEAD)"; done
```

- Mọi app trong vòng lặp đầu phải ở nhánh `nang-v16`. Có dòng `LOI` thì dừng, xem vì sao:
  - `pathspec 'nang-v16' did not match`: chưa chạy `lay_ve` cho app đó ở 3.2. Chạy dòng `lay_ve` tương ứng rồi `checkout` lại.
- **Chưa chạy `bench version` ở đây.** Env vẫn là Python 3.12 của v15, nên frappe v16 báo `ModuleNotFoundError: No module named 'orjson'` (gặp ngày 10/12/2026). Đây không phải lỗi: 7.3 dựng env mới rồi mới kiểm phiên bản.
- `stash` cất các file `yarn.lock` và file build bị sửa. Ở local, `hrms` có `yarn.lock` bị sửa và chặn checkout.
- `crm`, `erp_ai`, `miyano_portal`, `miyano_pda`, `miyano_kho_tep`, `omni_crm` giữ nguyên commit.
- `apps/chat` dời ra ngoài, để `bench setup requirements` và `bench build` không đụng tới app không còn hỗ trợ.

### 7.3 Env Python 3.14, Chromium

```bash
mv env env-py312
bench setup env --python "$(uv python find 3.14)"
bench setup requirements
env/bin/python -c "import MySQLdb, frappe; print(frappe.__version__)"
bench setup-chrome
bench version          # frappe, erpnext, hrms, helpdesk, education, payments phải là 16.x
```

- `bench setup env` chỉ tạo env khi thư mục `env` chưa có, nên phải đổi tên env cũ trước.
- `Failed to build mysqlclient` nghĩa là thiếu `libmariadb-dev` (5.4).
- Có app nào không cài được trên Python 3.14 thì dừng, xem mục 9.3.
- `bench setup-chrome` là lệnh của frappe v16, tải Chromium vào thư mục bench. In thử ở mục 8. Chromium báo thiếu thư viện `.so` thì cài gói hệ thống tương ứng.

### 7.4 Migrate, build, mở dịch vụ

```bash
bench --site miyano migrate 2>&1 | tee $L/migrate_v16.log
bench build 2>&1 | tee $L/build_v16.log
bench --site miyano clear-cache
sudo supervisorctl restart all
sudo supervisorctl status
grep -nE "Traceback|Orphaned|KHÔNG vá" $L/migrate_v16.log
bench --site miyano execute miyano_erp.module_defs.bao_cao > $L/bao_cao_v16.txt
bench --site miyano mariadb < ~/nang_v16/kiem_soat.sql > $L/ks_3_v16.txt
diff $L/ks_2_v15.txt $L/ks_3_v16.txt
bench --site miyano console < ~/nang_v16/kiem_quyen.py | grep "KQ "
bench version > $L/version_v16.txt
```

Đạt khi:

- Migrate không có `Traceback`.
- `Orphaned` chỉ gồm DocType mà hrms v16 bỏ: Interview Round, Appointment Letter content, Daily Work Summary Group, Daily Work Summary Group User, Daily Work Summary. Bảng dữ liệu của chúng vẫn còn.
- `bao_cao` có thêm hai mục do v16 sinh ra, đã biết: `tao_tay` Custom Workspaces và `mo_coi` Social (A.4 tài liệu local).
- `diff` số liệu: mục 1 → 5 giống hệt. Chỗ nào lệch phải giải thích được, ví dụ bằng một thay đổi v16 đã báo trước.
- Dòng cuối của `kiem_quyen.py` là `TONG BI CHAN: 0`. Khác 0 là bản sửa của mục 0.1 chưa có trong tag đã cài: **không mở cho người dùng**, quay về mục 9.2.
- `sudo supervisorctl status`: mọi tiến trình đều `RUNNING`, kể cả `node-socketio`.
- `KHÔNG vá`: không được còn bản vá nào mà mục 0.2 chưa xử lý hoặc chưa được chấp nhận.

Thiếu `bench build` thì desk báo "Page desk not found" (B.4 tài liệu local).

---

## 8. Smoke test, mở cho người dùng

### 8.1 Mở cho nhóm thử

Maintenance mode cho đọc nhưng chặn ghi, nên phải tắt nó để thử lưu chứng từ. Từ lúc này tới lúc báo người dùng, chỉ nhóm thử được vào.

```bash
bench --site miyano set-maintenance-mode off
```

Scheduler vẫn tắt.

### 8.2 Thử

Theo mục 8 tài liệu chuẩn bị, rút gọn:

- **Quyền:** đăng nhập bằng tài khoản thật của vài vai trò (nhân viên, kế toán, kho, quản lý). Mở hồ sơ nhân viên, đơn nghỉ phép, phiếu lương, chấm công.
- **Chứng từ:** mở, lưu nháp Sales Order, Purchase Order, Material Request, Payment Entry, Stock Entry. **Không submit** chứng từ gọi HĐĐT.
- **Nhân sự:** tạo nháp một đơn nghỉ phép rơi vào thứ Bảy hoặc ngày lễ, xem số ngày nghỉ có đúng lịch Miyano không (mục 0.2).
- **In:** in PDF phiếu VN, biên bản đối chiếu công nợ, một mẫu `pdf_generator = wkhtmltopdf` và một mẫu Chrome.
- **Report:** TT99, đối chiếu công nợ.
- **App khác:** Helpdesk (ticket, `erp_ai`), Raven, CRM và `omni_crm`, Portal, PDA, kho tệp, Education.
- **Realtime:** thông báo hiện ngay, không phải tải lại trang (khi đã lên v16: kiểm socketio chạy Node 24).

### 8.3 Mở cho người dùng

Chỉ mở khi 8.2 đạt, và 7.4 đạt nếu đã lên v16. Người dùng nhập liệu rồi mà phải quay về thì mất phần dữ liệu đó.

```bash
bench --site miyano scheduler enable
crontab $L/crontab_truoc.txt        # bật lại việc theo lịch đã tắt ở 5.1 (bỏ qua nếu file không có)
```

Báo người dùng, nhắc bỏ cache trình duyệt (Ctrl+Shift+R). Khi đã lên v16: địa chỉ desk đổi từ `/app` sang `/desk`. Link cũ vẫn tự chuyển, nhưng bookmark nên sửa.

Hai giờ đầu, theo dõi:

```bash
tail -f logs/web.error.log logs/worker.error.log logs/scheduler.log
```

Song song, xem Error Log và Scheduled Job Log trên desk. Lỗi đã có từ trước, không do lần nâng này: job `process_auto_shift_creation`, đẩy thông báo Raven thiếu `push_notification_api_secret` (kiểm kê 30/11).

---

## 9. Quay về

| Hỏng ở                                          | Cách quay về                                                    | Mất                                      |
| ------------------------------------------------- | ----------------------------------------------------------------- | ----------------------------------------- |
| 5.4 hoặc mục 6                                  | 9.1                                                               | Không mất gì: người dùng chưa vào |
| Mục 7, hoặc 8 trước khi mở cho người dùng | 9.2 (về v15 gốc) hoặc 9.1 (về fork)                           | Dữ liệu nhóm thử nhập ở 8.2         |
| Sau khi mở cho người dùng                     | Sửa tại chỗ. Quay về thì mất mọi dữ liệu nhập trên v16 |                                           |

### 9.1 Về trạng thái trước khi nâng

Restore **snapshot VPS số 1** trong trang quản trị nhà cung cấp. Máy trở về fork, MariaDB 10.11, Node và Python cũ. Rồi:

```bash
cd ~/frappe-bench
bench --site miyano set-maintenance-mode off
bench --site miyano scheduler enable
sudo supervisorctl start all
```

Snapshot không dùng được thì cài lại MariaDB 10.11, nạp `all-db-10.11.sql.gz`, rồi trả code về theo `commits_truoc.txt`. Cách này lâu hơn nhiều.

### 9.2 Về mốc v15 gốc

Restore **snapshot VPS số 2**. Máy trở về v15 gốc, đã cài app Miyano, MariaDB 11.8. Rồi làm như 6.5: `bench build`, `clear-cache`, `sudo supervisorctl start all`, smoke test, mở cho người dùng.

Không dùng snapshot thì:

- trả code các app về nhánh cũ theo `commits_truoc.txt`, riêng `erpnext`, `hrms` về `nang-v15`;
- `rm -rf env && mv env-py312 env`;
- `mv ~/nang_v16/app_chat_v15 apps/chat`;
- `bench --site miyano restore` từ `$L/backup_v15_goc`, có `--with-public-files` và `--with-private-files`;
- `bench build`.

Node lúc này đã là 24, và chưa ai thử `bench build` của v15 trên Node 24. Lỗi thì dùng snapshot số 2.

### 9.2a Về v15 gốc khi mới đổi code ở 7.2

Dùng khi đã chạy 7.2 nhưng **chưa** chạy 7.3 (`env` vẫn là Python 3.12) và chưa migrate. DB chưa bị đụng, nên chỉ cần trả code về rồi build. Đã dùng ngày 10/12/2026.

```bash
cd ~/frappe-bench
L=~/nang_v16
sudo supervisorctl stop frappe-bench-web: frappe-bench-workers:   # tiến trình mới sẽ nạp code v16 bằng env v15 và hỏng
git -C apps/frappe checkout version-15
git -C apps/erpnext checkout nang-v15
git -C apps/hrms checkout nang-v15
git -C apps/helpdesk checkout main && git -C apps/helpdesk stash pop
git -C apps/telephony checkout develop
git -C apps/raven checkout main
git -C apps/education checkout version-15.2 && git -C apps/education stash pop
git -C apps/payments checkout version-15
[ -d ~/nang_v16/app_chat_v15 ] && mv ~/nang_v16/app_chat_v15 apps/chat
for a in frappe erpnext hrms helpdesk telephony raven education payments miyano_hrm miyano_erp; do echo "$a $(git -C apps/$a rev-parse --abbrev-ref HEAD) $(git -C apps/$a rev-parse --short HEAD)"; done
bench version
```

- Tên nhánh cũ lấy theo `commits_truoc.txt` (5.2). Lệnh trên theo `bench list-apps` ngày 10/12/2026.
- `stash pop` chỉ chạy cho app đã `stash` ở 7.2 (lúc đó in `Saved working directory`). App không có stash thì báo `No stash entries found`: bỏ qua.
- `bench version` phải ra frappe 15.120.1, erpnext 15.128.0, hrms 15.64.12. `miyano_hrm`, `miyano_erp` giữ nguyên commit.

Rồi build và mở lại như 6.5. `node -v` đã là 24 (đã chạy 7.1) mà `bench build` của v15 lỗi thì dùng snapshot số 2.

### 9.3 Một app không chạy được trên v16

Bỏ tạm khỏi site mà **giữ bảng dữ liệu**:

```bash
bench --site miyano remove-from-installed-apps <app>
sed -i "/^<app>$/d" sites/apps.txt
```

Không dùng `bench uninstall-app`. Một app trong `required_apps` của app khác thì không bỏ riêng được: `helpdesk` cần `telephony`, `erp_ai` cần `helpdesk`, `omni_crm` cần `crm`. Chỉ bỏ tạm app mà nghiệp vụ chấp nhận thiếu trong vài ngày.

---

## 10. Sau khi nâng

- **Theo dõi 2 tuần.** Giữ `~/nang_v16` và các snapshot ít nhất tới hết thời gian này. Nếu đã lên v16 thì giữ cả `env-py312`.
- **Sửa tài liệu**, vì production đã đổi phiên bản:
  - bảng phiên bản trong `CLAUDE.md` của `miyano_erp` và `miyano_hrm` ("CI và production chạy Frappe v15.120.1, ERPNext v15.83.2, hrms v15.51.0…"). Dừng ở v15 gốc thì production là frappe 15.120.1, erpnext 15.128.0, hrms 15.64.12. CI của `miyano_erp` (erpnext 15.83.2) phải theo bộ này;
  - đường dẫn bench production trong `CLAUDE.md` là `/home/mvl/frappe-bench`, không phải `/home/miyano/frappe-bench`;
  - khi đã lên v16: CI hai app thêm cấu hình v16, ghi bộ tag v16 vào bảng ở mục 10 tài liệu chuẩn bị.
- **Dọn**, sau 2 tuần theo dõi, theo kiểu Phần C tài liệu local: `env-py312`, `~/nang_v16/app_chat_v15`, cache. Giữ `wkhtmltox` tới khi mọi mẫu in đã chuyển sang Chrome.
- **Bảng dữ liệu của `chat`** vẫn còn trong DB. Muốn xoá hẳn thì làm thành một việc riêng, có backup.
- Từ nay cập nhật `miyano_erp` bằng `bash apps/miyano_erp/scripts/cap_nhat.sh` (lấy code, cài thư viện Python còn thiếu, migrate, build, khởi động lại). App khác: `git pull` hay `git checkout` tag, `bench setup requirements --python <app>`, rồi `bench migrate`, `bench build`. Không chạy `bench update`.
