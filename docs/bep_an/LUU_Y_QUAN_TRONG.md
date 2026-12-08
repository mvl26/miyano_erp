# Bếp ăn (suất ăn trưa, quỹ bếp ăn) — lưu ý khi triển khai

## Module này khác các module đã tách ở chỗ nào

Bếp ăn trên site gốc **không nằm trong git**, kể cả bản erpnext đã sửa. Nó được dựng tay ngày
26/10/2026 và chỉ sống trong database:

- 6 DocType tạo tay (module HR, cờ `custom`): `Daily Lunch Count`, `Daily Lunch Count Item`,
  `Lunch Adjustment`, `Lunch Fund Entry`, `Lunch Fund Excluded Employee`, `Lunch Settings`;
- 10 Server Script, 3 Query Report, 6 Number Card, 1 Dashboard Chart;
- Web Form `/bao-an-trua`, Web Page `/bep-an` (ứng dụng một trang cho bếp), workspace "Bếp ăn".

Vì vậy module không có nhánh tương ứng bên erpnext. Định nghĩa được lấy bằng KIT_04
(`KIT_04_XuatModule_BepAn_DoDungVanPhong_20261205_V1.1.py`, chạy chỉ-đọc trên site gốc 05/12/2026).

Logic được chuyển **nguyên văn**, không cải tiến, không sửa lỗi: cài app xong thì chạy như site gốc.
Hàm nào thay script nào: bảng ở đầu `bep_an/suat_an.py`, `bep_an/quy.py`, `bep_an/api.py`.

## Triển khai trên site gốc

Site gốc (05/12/2026) **chưa cài** miyano_erp, nên đường lên là:

```bash
# cập nhật code app (git pull, KHÔNG bench update), rồi:
bench --site <site> install-app miyano_erp
```

Nếu miyano_erp đã được cài từ trước (do module khác lên trước), đường lên là `bench --site <site> migrate`:
hai patch `bep_an.patches.v1_0.chuyen_sang_app` (pre_model_sync) và `tat_script_cu` (post_model_sync)
làm đúng những việc mà `setup.before_install` / `setup.after_install` làm khi install-app
(install-app không chạy patch).

Cả hai đường đều làm:

1. 6 DocType thành DocType của app (bỏ cờ `custom`, module "Bep An"). **Bảng dữ liệu không đổi.**
2. Báo cáo, thẻ số, biểu đồ, web form thành bản ghi chuẩn (`is_standard`) của module; web page và
   workspace đổi module. Đường dẫn `/bep-an`, `/bao-an-trua` giữ nguyên.
3. **Tắt** (không xoá) 10 Server Script cũ và dừng việc chạy nền 9:30 của script. Việc 9:30 của app
   (`suat_an.chot_suat_an_hang_ngay`, cron `30 9 * * *`) thay chỗ.
4. `/api/method/bep_an_ngay` mà trang `/bep-an` gọi vẫn chạy: `override_whitelisted_methods` trỏ
   tên cũ sang `bep_an.api.bep_an_ngay`.
5. Người dùng / Module Profile đang **chặn module HR** được chặn thêm module Bep An (mục "Chặn module"
   dưới đây).

Đã thử cả hai đường trên site đối chứng có dữ liệu mẫu (phiếu suất ăn có dòng con, báo ăn, phiếu
quỹ đã gửi / nháp, Lunch Settings có bảng con):

- install-app lên site chưa có miyano_erp;
- cài miyano_erp bản develop trước, gieo dữ liệu, rồi chuyển sang nhánh này và `migrate`.

Cả hai lần, ảnh chụp mọi dòng của 5 bảng dữ liệu và Lunch Settings trước và sau **giống từng
byte**, kể cả cột `modified`; ba file test đạt. Site cài mới hoàn toàn (ERPNext + hrms + miyano_erp)
cũng đạt bài đối chiếu.

Sau khi lên: Bếp ăn **không còn cần** `server_script_enabled`. Nếu ai đó bật lại một script cũ, nó
chạy song song với code (thông báo gửi hai lần, phiếu 9:30 lưu hai lần). Sửa nghiệp vụ thì sửa trong module.

### Stock Settings có 11 dòng DocField trùng (không thuộc Bếp ăn)

`field_order` của Stock Settings trong ERPNext 15.83 (và bản erpnext đã sửa) khai hai lần 11 trường
(khối Stock Reservation và khối Quality Inspection). Mỗi lần đồng bộ DocType từ JSON,
`DocType.prepare_for_import` của Frappe tạo dòng DocField cho cả hai lần. Site gốc có đúng 11 dòng
trùng đó (kiểm ngày 06/12/2026). Hệ quả: thêm Custom Field vào Stock Settings đều bị chặn với
`UniqueFieldnameError: ... appears multiple times`.

Trong miyano_erp, chỉ phần sinh mã vật tư (`miyano_material_code.setup.after_migrate`) thêm Custom
Field vào Stock Settings, và chỉ khi erpnext **không còn** `erpnext/stock/item_code_rule.py`:

- erpnext đã sửa, nhánh develop hiện nay, và erpnext trên site gốc (còn tệp đó, kiểm ngày
  06/12/2026): phần này bỏ qua, install-app / migrate không gặp lỗi. Không cần sửa database site gốc;
- ERPNext gốc (site thử): install-app dừng ở lỗi trên. Trên site thử, các dòng trùng đã được xoá
  (giữ dòng `idx` nhỏ nhất) trước khi cài — bước chuẩn bị site thử, không phải bước của module.

Kiểm (chỉ đọc, trong thư mục bench):

```bash
ls apps/erpnext/erpnext/stock/item_code_rule.py
bench --site <site> mariadb -e "select fieldname, count(*) from tabDocField where parent='Stock Settings' group by fieldname having count(*) > 1"
```

Ngày bỏ quy tắc sinh mã vật tư khỏi erpnext đã sửa: xoá dòng trùng bằng tay trước khi migrate
**không đủ**, vì JSON của Stock Settings đổi nên migrate đồng bộ lại DocType và tạo lại dòng trùng
ngay trước `after_migrate`. Phải bỏ 11 tên trùng khỏi `field_order` trong `stock_settings.json` cùng
lần đó, giữ lần xuất hiện thứ hai (tab Stock Reservation sau tab Serial & Batch, mục Quality
Inspection trong tab Quality): đó là thứ tự ERPNext version-15 mới hơn đã sửa.

### Xuất lại trước ngày lên

File JSON của DocType trong module chép từ site gốc ngày 05/12/2026. Khi cài, Frappe **ghi đè**
định nghĩa DocType trong database bằng file của module (DocType tạo tay không có mã băm đồng bộ).
Nếu sau 05/12 có ai sửa form trên site gốc (thêm trường, đổi nhãn...), phần sửa đó sẽ mất khỏi
form (dữ liệu trong cột vẫn còn). Trước ngày lên: chạy lại KIT_04, so `modified` của 6 DocType, 10
script, báo cáo... với `tests/goc/`; có khác thì chép lại và sinh lại file của module.

Báo cáo, thẻ số, biểu đồ, web form, web page, workspace thì ngược lại: Frappe giữ bản trong
database nếu nó mới hơn hoặc bằng file.

## Chặn module (Block Module) và thanh bên

Frappe ẩn workspace trên thanh bên (và thẻ số, biểu đồ trong danh sách) theo **module của bản ghi**:
module nằm trong danh sách chặn của người dùng thì không hiện. Trên site gốc mọi thứ của Bếp ăn mang
module HR, nên ai bị chặn HR thì không thấy workspace "Bếp ăn". Sau khi đổi sang module Bep An, danh
sách chặn cũ không còn tác dụng với chúng nữa.

Vì vậy `chuyen_sang_app.chep_chan_module` (patch khi migrate, `after_install` khi install-app) thêm
dòng chặn "Bep An" cho mọi người dùng và Module Profile đang chặn "HR". Ghi thẳng dòng con, không lưu
người dùng / hồ sơ (lưu Module Profile sẽ ghi đè danh sách chặn riêng của từng người). Chạy lại không
thêm dòng.

Bản sao lưu cấu hình site gốc ngày 04/12/2026 có 4 Module Profile chặn HR: "User project", "MVL PDA",
"Sale-Classic-crmOnly", "Customer". Người dùng có thể bị chặn trực tiếp mà không qua hồ sơ, nên patch
đọc bảng Block Module chứ không dựa vào danh sách này.

Đã thử trên site nhân bản từ site đối chứng (chưa cài app, Bếp ăn thuộc HR), thêm một Module Profile
và một người dùng chặn HR (vai trò "Bếp ăn"), rồi `install-app`: trước và sau, người bị chặn không
thấy workspace "Bếp ăn", người không bị chặn thì thấy. Chỉ chặn HR mà không chép thì sau khi lên app
người bị chặn **thấy** workspace (đã kiểm). `test_noi_day.test_chep_chan_module` giữ phép thử này.

Từ nay chặn HR **không** còn kéo theo Bếp ăn: muốn ẩn Bếp ăn với một người mới thì chặn cả "Bep An".

Khác biệt còn lại, không chép được: Frappe chỉ cho người dùng mở workspace của module mà họ đọc được
ít nhất một DocType (không phải bảng con), Page hoặc Report thuộc module đó. Trên site gốc module HR
có DocType mà mọi người dùng desk đọc được, nên ai không bị chặn HR cũng thấy workspace "Bếp ăn". Sau
khi lên app, chỉ người có quyền đọc một DocType / báo cáo của Bep An thấy nó: vai trò Employee (người
dùng gắn hồ sơ nhân viên), Bếp ăn, HR Manager, Accounts Manager, System Manager. Người dùng không có
vai trò nào trong số đó mất lối vào workspace, nhưng trên site gốc họ cũng không mở được lối tắt nào
trong đó (mọi lối tắt, kể cả `/bao-an-trua/new`, cần quyền trên DocType Bếp ăn).

## Hai script đang TẮT trên site gốc

Cài app không được làm thay đổi cách site gốc đang chạy, nên hai script này vẫn "tắt" sau khi lên:
code giữ lại, không nối vào đâu.

| Script gốc | Tắt từ | Hàm trong module | Bật lại thì |
|---|---|---|---|
| Suất ăn trưa - Tính suất & chi phí (Before Save) | 10/11/2026 17:24 | `suat_an.tinh_suat_va_chi_phi` | thêm `def validate(self): suat_an.tinh_suat_va_chi_phi(self)` vào `DailyLunchCount` |
| Quỹ bếp ăn - Lập phiếu thu đầu tháng (cron `5 8 1 * *`) | 26/10/2026 15:27 (lần sửa cuối) | `quy.lap_phieu_thu_dau_thang` | thêm vào `scheduler_events["cron"]["5 8 1 * *"]` trong hooks.py |

Hệ quả của script tính suất đang tắt (đúng như site gốc hôm nay): phiếu suất ăn không tự tính
số suất, định mức chi; `budget_total` = 0 nên thẻ "Định mức chi tháng này" = 0 và chênh lệch =
chi thực tế. Người dùng xác nhận ngày 06/12/2026: tắt script tính suất ngày 10/11 là **cố ý**, nên
khi lên app vẫn để tắt.

## Phiên bản Python của máy ERP

Script "Quỹ bếp ăn - Kiểm tra & tính thu tháng (Before Save)" có list comprehension dùng biến
đặt ở đầu script (`managers`, `excluded`). Server Script chạy bằng `exec` với globals / locals
tách nhau, nên:

- Python 3.10 / 3.11: `NameError: name 'managers' is not defined` mỗi khi người lưu phiếu quỹ
  không phải Administrator;
- Python 3.12 trở lên (PEP 709): chạy bình thường.

Env bench trên máy ERP chạy **Python 3.12** (người dùng xác nhận ngày 06/12/2026), nên trên site gốc
script chạy bình thường và lưu được phiếu quỹ. Kết quả chuẩn `tests/goc/ket_qua_goc.json` được ghi
bằng Python 3.12, cùng bản với production, nên lên app không đổi hành vi. Script "Tính suất & chi
phí" có cùng dạng (`excl_emps`, `first`).

Code của module là hàm Python thường nên chạy như nhau trên 3.10 – 3.12 (bài đối chiếu đạt trên cả
hai). Nếu sau này dựng site gốc trên bench Python 3.10 / 3.11 để đối chiếu thì script gốc sẽ lỗi
`NameError`, còn module thì không: đó là khác biệt của môi trường thử, không phải lỗi tách.

## Vai trò "Bếp ăn"

Site gốc có sẵn vai trò "Bếp ăn" (có quyền trên Daily Lunch Count, Lunch Adjustment, Lunch Fund Entry). Module không tạo vai trò. Trên
site mới, Frappe tự tạo vai trò còn thiếu khi đồng bộ DocType (`make_module_and_roles`).

## Ma trận phân quyền RBAC

Trên site gốc 6 DocType là DocType tạo tay: RBAC (module Access) chỉ cảnh báo và giữ quyền đang có.
Thành DocType của app thì RBAC đòi chúng có trong ma trận; thiếu là lỗi 9.3.1, và trên site bật
`mvl_rbac_enabled` cả lượt đồng bộ quyền sau migrate bị bỏ qua (test
`access.tests.test_matrix_data.test_real_matrix_has_no_errors` cũng hỏng).

Vì vậy module thêm `miyano_erp/access/permissions/matrix/doctypes_miyano_erp_bep_an.json`: 4 DocType
chính (Daily Lunch Count, Lunch Adjustment, Lunch Fund Entry, Lunch Settings) ở trạng thái
`keep_standard`, tức giữ đúng quyền khai trong JSON của DocType — chính là quyền trên site gốc (site
gốc không có Custom DocPerm nào cho chúng). Hai bảng con không cần khai. Muốn đưa Bếp ăn vào ma
trận theo mã vai trò (trạng thái `matrix`) thì sửa tệp này; `test_noi_day` kiểm 4 DocType có mặt.

## Site mới: đặt Lunch Settings trước khi dùng

Trên site chưa từng có Bếp ăn, Lunch Settings được tạo với giá trị mặc định, trừ "Giờ chốt": Frappe
gán **giờ hiện tại** cho mọi trường Time của bản ghi mới (`create_new.set_dynamic_default_values`),
bỏ qua mặc định `09:30:00` khai trong DocType. Đơn giá thực phẩm / hoa quả bằng 0. Vào Lunch
Settings đặt giờ chốt, đơn giá, người nhận thông báo trước khi bật việc 9:30. Site gốc đã có
Lunch Settings nên không bị ảnh hưởng.

## Phụ thuộc ngoài module

- **hrms**: Employee, Employee Checkin (script tính suất — đang tắt), ngày nghỉ lấy theo
  `default_holiday_list` của công ty mặc định.
- **Email**: `notify_emails` trong Lunch Settings; email nhắc 9:30 cần scheduler và worker.
- **Zalo**: gọi `https://bot-api.zaloplatforms.com/bot<token>/sendMessage`, token trong Lunch
  Settings (trường Password). Lỗi mạng chỉ ghi vào `notify_log`, không chặn lưu phiếu.
- **Raven**: gửi vào kênh `raven_channel` nếu có app Raven; không có thì ghi "chưa cài app Raven".
- Trường `reminder_*`, `fund_receiver`, VietQR của Lunch Settings / Lunch Fund Entry: không script
  nào trong 10 script dùng. App khác trên máy ERP cũng không dùng: ngày 06/12/2026 lệnh
  `grep -rln "Lunch Fund Entry\|Lunch Settings\|reminder_sent_at" ~/frappe-bench/apps/*/` không trả
  về tệp nào. Các trường này chỉ là dữ liệu, không có code đọc.
- Trường `custom_lunch*` trên Attendance, Shift Type, Salary Slip, Salary Structure Assignment,
  Employee (tạo 29/07 và 03/12/2026) thuộc chấm công / tính lương, **không** thuộc module này.

## Khác biệt đã biết, không ảnh hưởng nghiệp vụ

- Khách (chưa đăng nhập) gọi `/api/method/bep_an_ngay`: cả hai đều trả `PermissionError` (HTTP 403),
  nhưng thông điệp khác (script API của Frappe không có thông điệp). Bài đối chiếu chỉ so loại lỗi.
- Báo cáo "Sổ quỹ bếp ăn" hiện cùng một "Tồn quỹ" cho mọi dòng trong một ngày — đúng như site gốc,
  giữ nguyên.
- **Thẻ tự sinh "Custom Documents" / "Custom Reports" trên workspace module HR.** Frappe tự thêm hai
  thẻ này vào workspace, liệt kê DocType **tạo tay** và báo cáo **không chuẩn** thuộc module của
  workspace (`frappe.desk.desktop.get_custom_reports_and_doctypes`, khi workspace không bật "Hide Custom
  DocTypes and Reports"). Desk chỉ hiện chúng ngay sau khối thẻ cuối cùng trong nội dung workspace
  (`add_custom_cards_in_content` trong `frappe/public/js/frappe/views/workspace/workspace.js`).
  - Workspace "Bếp ăn" (trên site gốc thuộc module HR, nay thuộc Bep An) không có khối thẻ nào trong
    nội dung, nên trên site gốc hai thẻ này cũng chưa từng hiện: người dùng không thấy khác gì.
  - Các workspace module HR của hrms có khối thẻ và không bật cờ đó ("HR", "Leaves", "Employee
    Lifecycle", "Recruitment", "Performance" theo hrms trên bench thử) thì có hiện. Trên site gốc (truy
    vấn chỉ đọc ngày 07/12/2026), module HR có 8 DocType tạo tay: 4 của Bếp ăn (Daily Lunch Count,
    Lunch Adjustment, Lunch Fund Entry, Lunch Settings) và 4 khác (Clinical Procedure Template, Daily
    Uniform 5S Check, Document Record, Employment Contract); 3 báo cáo của Bếp ăn (Suất ăn hôm nay, Sổ
    quỹ bếp ăn, Thống kê suất ăn trưa theo tháng) là báo cáo không chuẩn thuộc HR. Sau khi lên, chúng là
    DocType / báo cáo chuẩn của module Bep An nên rời hai thẻ đó; 4 DocType kia (và báo cáo không chuẩn
    khác của HR, nếu có) vẫn ở lại.

  Các DocType và hai trong ba báo cáo vẫn có lối tắt trên workspace "Bếp ăn"; "Suất ăn hôm nay" mở qua
  ô tìm kiếm hoặc danh sách báo cáo. Module không tự thêm liên kết vào workspace HR; muốn giữ thì thêm
  trên giao diện sau khi lên. Bộ kịch bản không so trang workspace nên không bắt được khác biệt này
  (module Truyền thông nội bộ có so, và gặp đúng khác biệt đó).
- **Notification Log có cột `app`.** Frappe 15.120 tự điền `app` theo DocType của chứng từ: trên site
  gốc là rỗng (DocType tạo tay), sau khi lên là `miyano_erp`. Chuông trên desk không lọc theo `app`
  nên người dùng thấy như cũ.

## Kiểm chứng tương đương với site gốc

`bep_an/tests/`:

- `goc/`: **nguyên bản** của site gốc (KIT_04, 05/12/2026, đã bỏ dữ liệu cá nhân): `doctypes.json`,
  `server_scripts.json`, `ban_ghi.json` (báo cáo, thẻ số, biểu đồ, web form, web page, workspace).
- `site_doi_chung.py`: dựng site đối chứng = ERPNext + hrms + nguyên bản đó (không cài miyano_erp).
- `kich_ban.py`: 58 bước đi qua đường người dùng đi, dưới tài khoản có vai trò thật (nhân viên,
  bếp, HCNS, kế toán): báo ăn qua form, việc 9:30, phiếu quỹ (lưu / gửi / hủy), thông báo cho bếp
  (email, chuông, Zalo), API của `/bep-an`, 3 báo cáo, thẻ số, biểu đồ, ma trận quyền, trang web.
  Đồng hồ bị "đóng băng", mọi thay đổi bị rollback. Nhân viên đang làm có sẵn trên site (vd
  "_Test Employee" do test của app khác tạo) được cho tạm nghỉ trong lúc chạy, để phiếu thu bổ sung
  đếm đúng 6 nhân viên của kịch bản như trên site đối chứng; chạy xong thì rollback trả lại.
- `goc/ket_qua_goc.json`: kết quả của bộ kịch bản trên site đối chứng (Python 3.12).
- `test_doi_chieu_site_goc.py`: chạy bộ kịch bản trên site cài app, so từng bước với kết quả gốc.
- `test_cau_truc.py`: file JSON của module và bản có hiệu lực trên site (trường, thứ tự, thuộc
  tính, quyền; nội dung báo cáo, thẻ số, biểu đồ, web form, web page, workspace) so với `goc/`.
- `test_noi_day.py`: bảng "script gốc -> chỗ thay thế", controller gọi đúng hàm, lịch chạy, API,
  patch, script cũ đã tắt, DocType có trong ma trận RBAC.

Ghi lại kết quả chuẩn khi nghiệp vụ trên site gốc đổi trước ngày lên: chép lại vào `goc/`, chạy hai
lệnh ở đầu `site_doi_chung.py` bằng Python 3.12, rồi sửa code cho test xanh trở lại.
