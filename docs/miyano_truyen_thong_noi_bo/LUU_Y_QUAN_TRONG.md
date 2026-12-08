# Truyền thông nội bộ (thông báo nội bộ, Mạng nội bộ) — lưu ý khi triển khai

## Module này khác các module đã tách ở chỗ nào

Truyền thông nội bộ trên site gốc **không nằm trong git**. Nó được dựng tay và chỉ sống trong
database, trong Module Def tạo tay "Truyền thông nội bộ" (app frappe, cờ `custom`):

- 8 DocType tạo tay: `Internal Announcement` (có 3 bảng con `Internal Announcement Department`,
  `Internal Announcement Employee`, `Internal Announcement Recipient`), `Intranet Post`,
  `Intranet Bookmark`, `Intranet Poll Vote`, `Intranet Reaction`;
- 3 Server Script, 1 Client Script, 3 Number Card, 2 Dashboard Chart;
- Web Page `/mang-noi-bo` (ứng dụng một trang "Mạng nội bộ Miyano"), workspace "Mạng nội bộ" và
  "Truyền thông nội bộ", khối HTML "Mạng nội bộ - chuyển trang".

Vì vậy module không có nhánh tương ứng bên erpnext. Định nghĩa được lấy bằng KIT_04 V1.2 (bộ từ khóa
`truyen_thong`), chạy chỉ đọc trên site gốc ngày 07/12/2026.

Logic được chuyển **nguyên văn**, không cải tiến, không sửa lỗi: cài app xong thì chạy như site gốc.

| Trên site gốc | Trong module |
|---|---|
| Server Script "Thông báo nội bộ - Tính người nhận" (Before Save) | `thong_bao.tinh_nguoi_nhan`, gọi từ `InternalAnnouncement.validate` |
| Server Script "Thông báo nội bộ - Phát hành & gửi email" (After Submit) | `thong_bao.phat_hanh`, gọi từ `InternalAnnouncement.on_submit` |
| Server Script "Mạng nội bộ - API" (API `mnb_api`) | `api.mnb_api`; `override_whitelisted_methods` giữ đường dẫn `/api/method/mnb_api` |
| Client Script "Mạng nội bộ - mở bài trên giao diện web" (Intranet Post, Form) | form script `doctype/intranet_post/intranet_post.js` |

Thân ba hàm Python giống thân script gốc từng nút cú pháp (so bằng `ast`); form script giống Client
Script gốc (so bằng acorn, chỉ định dạng lại bằng prettier).

## Tên module: "Miyano Truyen Thong Noi Bo", không phải "Truyen Thong Noi Bo"

Database của Frappe dùng collation `utf8mb4_unicode_ci`: so chuỗi **không phân biệt dấu, hoa/thường**.
"Truyen Thong Noi Bo" và "Truyền thông nội bộ" vì thế là **cùng một khoá** của bảng Module Def:

- install-app dừng ở `DuplicateEntryError: ('Module Def', 'Truyen Thong Noi Bo', ...)`;
- migrate còn tệ hơn: `frappe.db.exists("Module Def", "Truyen Thong Noi Bo")` thấy Module Def cũ và
  patch sẽ gán nó sang miyano_erp.

Tên module mới phải khác tên cũ ngay cả khi bỏ dấu. `chuyen_sang_app.dam_bao_module_def` dừng hẳn nếu
gặp một Module Def "bằng" tên mới trong database mà khác tên trong Python;
`test_noi_day.test_ten_module_khong_trung_module_cu_trong_database` hỏi thẳng database.

## Triển khai trên site gốc

Site gốc (07/12/2026) **chưa cài** miyano_erp, nên đường lên là:

```bash
# cập nhật code app (git pull, KHÔNG bench update), rồi:
bench --site <site> install-app miyano_erp
```

Nếu miyano_erp đã được cài từ trước (do module khác lên trước), đường lên là `bench --site <site> migrate`:
patch `chuyen_sang_app` (pre_model_sync), `tat_script_cu` và `gieo_lan_dau` (post_model_sync) làm đúng
những việc mà `setup.before_install` / `setup.after_install` làm khi install-app (install-app không chạy
patch, và tự tạo Module Def ngay sau `before_install`).

Cả hai đường đều làm:

1. 8 DocType thành DocType của app (bỏ cờ `custom`, module "Miyano Truyen Thong Noi Bo"). **Bảng dữ
   liệu không đổi.**
2. Thẻ số, biểu đồ thành bản ghi chuẩn (`is_standard`) của module; web page và hai workspace đổi
   module. Đường dẫn `/mang-noi-bo` giữ nguyên.
3. Người dùng (và Module Profile) đang chặn module cũ "Truyền thông nội bộ" thì được chặn thêm module
   mới: ai trước đây không thấy hai workspace, thẻ số, biểu đồ thì sau khi lên vẫn không thấy.
4. **Tắt** (không xoá) 3 Server Script và Client Script cũ. Riêng script API: Frappe đổi tên lệnh
   theo `override_whitelisted_methods` trước khi tìm Server Script, nên dù còn bật nó cũng không chạy
   nữa; tắt để trên site không còn hai bản trông như cùng hiệu lực.
5. Khối HTML "Mạng nội bộ - chuyển trang" được gieo nếu thiếu (có rồi thì giữ nguyên). Custom HTML
   Block không đồng bộ theo module nên module tự gieo từ `du_lieu/custom_html_block.json`.
6. 5 bản dịch tiếng Việt của tên DocType ("Internal Announcement" -> "Thông báo nội bộ", "New Internal
   Announcement", "Internal Announcement Department / Employee / Recipient") được gieo nếu thiếu từ
   `du_lieu/translation.json`. Trên site gốc chúng là bản ghi Translation (tạo ngày 24 và 25/10/2026,
   không có trong KIT_04; lấy từ bản sao lưu cấu hình site gốc ngày 04/12/2026). Site gốc đã có nên
   giữ nguyên, kể cả khi người dùng đã sửa câu dịch; site mới thì có đúng 5 bản ghi như site gốc, nếu
   không tên DocType hiện tiếng Anh. Gieo bản ghi (không đưa vào `translations/vi.csv`) vì bản ghi
   Translation là thứ site gốc đang dùng và thắng bản dịch trong file của app.

Module Def cũ "Truyền thông nội bộ" được **giữ lại, rỗng**: xoá nó là việc của quản trị, không cần cho
module chạy (dòng chặn module cũ của người dùng vẫn trỏ vào nó).

Đã thử cả hai đường trên site đối chứng có dữ liệu mẫu (3 thông báo: toàn công ty, theo phòng ban, đích
danh nháp; 3 bài đăng: thảo luận, tin công ty ghim, thăm dò; cảm xúc, bình chọn, lưu bài, bình luận,
chia sẻ, thông báo chuông; một người dùng chặn module cũ):

- install-app lên site chưa có miyano_erp;
- cài miyano_erp bản develop trước, rồi chuyển sang nhánh này và `migrate`.

Cả hai lần, mọi dòng của 8 bảng của module và Comment, DocShare, Notification Log, Version liên quan
trước và sau **giống hệt**; nội dung thẻ số, biểu đồ, web page, workspace, khối HTML giữ nguyên, kể cả
`modified`; quyền (DocPerm) giống hệt; ba file test đạt. Site cài mới hoàn toàn (ERPNext + hrms +
miyano_erp, có công ty "Miyano") cũng đạt cả ba file test.

Ngoài bộ kịch bản (gọi trong tiến trình), đã so qua HTTP thật giữa site gốc (Server Script bật) và
site cài app: trang `/mang-noi-bo` cho khách / quản trị / nhân viên, và `mnb_api` (boot, feed,
notifications, new_count, thao tác lạ; POST kèm CSRF token như trình duyệt, và GET) cho khách,
quản trị, nhân viên. Mã HTTP, loại lỗi, thông báo, dữ liệu trả về trùng nhau, trừ `server_time` và mã
lỗi ngẫu nhiên `__frappe_exc_id`.

Sau khi lên: Truyền thông nội bộ **không còn cần** `server_script_enabled`. Nếu ai đó bật lại một script
cũ, nó chạy song song với code (danh sách người nhận tính hai lần; email, chuông gửi hai lần; form bài
đăng chạy mã mở bài hai lần). Sửa nghiệp vụ thì sửa trong module.

### Site thử dùng ERPNext gốc: Stock Settings có 11 DocField trùng

Không thuộc module này. ERPNext gốc 15.83 khai hai lần 11 trường trong `field_order` của Stock
Settings; install-app miyano_erp dừng ở `UniqueFieldnameError` khi erpnext **không có**
`erpnext/stock/item_code_rule.py` (ERPNext gốc). Site gốc còn tệp đó (kiểm 06/12/2026) nên không gặp.
Trên site thử, các dòng trùng đã được xoá (giữ dòng `idx` nhỏ nhất) trước khi cài — bước chuẩn bị site
thử, không phải bước của module.

### Xuất lại trước ngày lên

File JSON của DocType trong module chép từ site gốc ngày 07/12/2026. Khi cài, Frappe **ghi đè** định
nghĩa DocType trong database bằng file của module (DocType tạo tay không có mã băm đồng bộ). Nếu sau
07/12 có ai sửa form trên site gốc (thêm trường, đổi nhãn...), phần sửa đó sẽ mất khỏi form (dữ liệu
trong cột vẫn còn). Trước ngày lên: chạy lại KIT_04 (bộ từ khóa `truyen_thong`), so `modified` của 8
DocType, 4 script, thẻ số, biểu đồ, web page, workspace với `tests/goc/`; có khác thì chép lại và sinh
lại file của module.

Thẻ số, biểu đồ, web page, workspace thì ngược lại: Frappe giữ bản trong database nếu nó mới hơn hoặc
bằng file.

## Khách (chưa đăng nhập) gọi `/api/method/mnb_api`

Trên site gốc, Frappe chặn khách trước khi chạy script API (`allow_guest = 0`) bằng một
`PermissionError` **không có thông điệp** (HTTP 403). Trang `/mang-noi-bo` gặp 403 thì chỉ chuyển sang
trang đăng nhập nếu nội dung phản hồi có chữ "login" hoặc "Guest"; với phản hồi trơn đó, trang không
chuyển mà báo lỗi.

Nếu hàm của app khai `@frappe.whitelist()` thường, Frappe chặn khách bằng thông điệp "You are not
permitted to access this resource. Login to access" — có chữ "Login", nên trang sẽ đẩy khách sang
trang đăng nhập: hành vi khác site gốc. Vì vậy hàm khai `allow_guest=True` để khách vào được tới hàm,
rồi câu đầu tiên ném `frappe.PermissionError` trơn — phản hồi như site gốc (chỉ thêm khoá
`_exc_source: "miyano_erp (app)"` mà Frappe gắn cho lỗi từ app; trang không đọc khoá này). Không có
đường nào khác cho khách đi qua câu đó (`test_noi_day.test_api_chan_khach`).

## Hằng số viết cứng trong code gốc (giữ nguyên)

- Người gửi email thông báo nội bộ: một địa chỉ cố định trong `thong_bao.phat_hanh`.
- Phòng ban: API bỏ đuôi `" - M"` (viết tắt công ty "Miyano") khi hiển thị tên phòng.
- Công ty mặc định "Miyano" khi Global Defaults chưa đặt (lấy danh sách ngày nghỉ của công ty).
- Đường dẫn liên kết trong email, chuông: lấy theo `frappe.utils.get_url()` của site.
- Trang `/mang-noi-bo` dùng ảnh `/files/artboard_11cxvu.png` có sẵn trên site gốc. Site mới không có
  tệp đó thì ảnh không hiện; module không mang theo tệp.

## Ma trận phân quyền RBAC

Trên site gốc 8 DocType là DocType tạo tay: RBAC (module Access) chỉ cảnh báo và giữ quyền đang có.
Thành DocType của app thì RBAC đòi chúng có trong ma trận; thiếu là lỗi 9.3.1, và trên site bật
`mvl_rbac_enabled` cả lượt đồng bộ quyền sau migrate bị bỏ qua.

Vì vậy module thêm `miyano_erp/access/permissions/matrix/doctypes_miyano_erp_truyen_thong_noi_bo.json`:
5 DocType chính ở trạng thái `keep_standard`, tức giữ đúng quyền khai trong JSON của DocType — chính là
quyền trên site gốc (site gốc không có Custom DocPerm nào cho chúng). Ba bảng con không cần khai.
`test_noi_day` kiểm 5 DocType có mặt.

## Phụ thuộc ngoài module

- **hrms**: Employee (trạng thái, phòng ban, email công ty, user), cây Department (`lft`, `rgt`: chọn
  một khối là lấy cả phòng con), Leave Application (người đang nghỉ), Holiday List của công ty mặc định.
- **Email**: thông báo có chọn "gửi email" được xếp vào hàng đợi email; cần worker gửi.
- **Frappe**: DocShare (chia sẻ quyền xem thông báo), Notification Log (chuông), Comment (bình luận
  bài), File (tệp đính kèm bài và thông báo).

## Khác biệt đã biết

- **Thẻ "Custom Documents" trong dữ liệu trang workspace.** Frappe tự thêm thẻ này vào dữ liệu trang
  workspace mà `frappe.desk.desktop.get_desktop_page` trả về, liệt kê các DocType **tạo tay** của module
  của workspace (`get_custom_reports_and_doctypes`, khi workspace không bật "Hide Custom DocTypes and
  Reports"). Trên site gốc, dữ liệu của cả hai workspace có thẻ đó với 5 DocType; thành DocType chuẩn
  thì thẻ không còn. **Người dùng không thấy khác gì:** desk chỉ chèn thẻ tự sinh vào ngay sau khối thẻ
  cuối cùng trong nội dung workspace (`add_custom_cards_in_content` trong
  `frappe/public/js/frappe/views/workspace/workspace.js`), mà nội dung hai workspace này (chép nguyên
  từ site gốc) không có khối thẻ nào, nên trên site gốc thẻ đó cũng chưa từng hiện.
  `test_doi_chieu_site_goc` loại đúng thẻ tự sinh này khỏi kết quả gốc (đếm đủ 4 trang có nó) và
  kiểm bên app không có.
- **Notification Log có cột `app`.** Frappe 15.120 tự điền `app` theo DocType của chứng từ: trên site
  gốc là rỗng (DocType tạo tay không thuộc app nào), sau khi lên là `miyano_erp`. Chuông trên desk
  không lọc theo `app` nên người dùng thấy như cũ.
- Server Script không chạy khi Frappe đang cài app hay migrate (`in_install`, `in_migrate`); controller
  thì luôn chạy. Không patch nào của Frappe, ERPNext, hrms, miyano_erp lưu thông báo nội bộ, nên không
  có khác biệt thực tế.

## Kiểm chứng tương đương với site gốc

`miyano_truyen_thong_noi_bo/tests/`:

- `goc/`: **nguyên bản** của site gốc (KIT_04 V1.2, 07/12/2026; chỉ định nghĩa, dữ liệu nghiệp vụ chỉ
  được đếm): `doctypes.json`, `server_scripts.json`, `client_scripts.json`, `ban_ghi.json` (thẻ số,
  biểu đồ, web page, workspace), `custom_html_block.json`, `module_def.json`, `meta_site_goc.json`.
- `site_doi_chung.py`: dựng site đối chứng = ERPNext + hrms + nguyên bản đó (không cài miyano_erp).
- `kich_ban.py`: 123 bước đi qua đường người dùng đi, dưới tài khoản có vai trò thật (HCNS, nhân viên,
  người chưa gắn hồ sơ nhân viên, quản trị, khách): soạn / phát hành / huỷ / sửa đổi thông báo theo ba
  phạm vi, email và chuông; mọi thao tác của API `mnb_api` mà trang `/mang-noi-bo` gọi (bảng tin, đăng
  bài đủ 7 loại và loại lạ, sửa, ghim, xoá, cảm xúc, bình luận, bình chọn, lưu bài, tệp, thông báo, sinh nhật,
  người mới, ngày nghỉ, người đang nghỉ); thẻ số, biểu đồ, workspace, thanh bên; ma trận quyền; trang
  web. Đồng hồ bị "đóng băng", mọi thay đổi bị rollback; dữ liệu Truyền thông nội bộ và nhân viên có
  sẵn trên site được gỡ / cho nghỉ tạm trong lúc chạy.
- `goc/ket_qua_goc.json`: kết quả của bộ kịch bản trên site đối chứng, ghi bằng Python 3.12 như máy
  ERP (Python 3.10 cho kết quả giống hệt).
- `test_doi_chieu_site_goc.py`: chạy bộ kịch bản trên site cài app, so từng bước với kết quả gốc.
- `test_cau_truc.py`: file JSON của module và bản có hiệu lực trên site (trường, thứ tự, thuộc tính,
  quyền; nội dung thẻ số, biểu đồ, web page, workspace, khối HTML) so với `goc/`; 5 bản dịch có trên
  site, có hiệu lực và gieo lại không ghi đè; patch không bỏ sót bản ghi nào; chạy lại patch không ghi
  gì.
- `test_noi_day.py`: bảng "script gốc -> chỗ thay thế", controller gọi đúng hàm, API giữ đường dẫn cũ
  và chặn khách, form script, patch và hook cài đặt, tên module không trùng module cũ trong database,
  script cũ đã tắt, chép dòng chặn module, DocType có trong ma trận RBAC.

Ngày 08/12/2026 (thêm bản dịch): nhân bản site đối chứng (chưa cài miyano_erp), `install-app` nhánh
này: DocType thành của app, 5 bản dịch được gieo; ba file test đạt (9 + 12 + 1).

Ghi lại kết quả chuẩn khi nghiệp vụ trên site gốc đổi trước ngày lên: chép lại vào `goc/`, chạy hai
lệnh ở đầu `site_doi_chung.py` bằng Python 3.12, rồi sửa code cho test xanh trở lại.
