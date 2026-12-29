# Kiểm soát số lưu hành TBYT: kế hoạch thực hiện cả 4 đợt

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

| | |
|---|---|
| Ngày | 24/12/2026 |
| Trạng thái | Chờ duyệt. Chưa viết code |
| Spec | `docs/FEAT-KiemSoatLuuHanh-TBYT/FEAT-KiemSoatLuuHanh-TBYT-BRD_20261218_V0.1.md` (SRS). Mã FR, T, TC, QĐ trong file này là mã của SRS |
| Phương án đã duyệt | `BAO_CAO_PHUONG_AN_TRIEN_KHAI_2026-12-23.md` |
| Nhánh | `feat/tbyt-circulation-number-control`, mỗi đợt một PR vào `develop` |

**Goal:** Miyano chỉ mua, bán một thiết bị y tế khi số lưu hành của nó đã tra trên VIMDA, còn hiệu lực, khớp mặt hàng và có người duyệt; hệ thống tra lại 30 ngày một lần và tự tắt mua bán khi số mất hiệu lực.

**Architecture:** Phát triển tiếp module `miyano_erp/tbyt`. Trạng thái nằm trên Item và chỉ đổi qua một hàm có ghi lịch sử; cờ mua bán là giá trị tính ra từ trạng thái. Phần tra VIMDA tách ba lớp: kết nối, đọc trang (hàm thuần, thử bằng hồ sơ đã lưu), so khớp (hàm thuần). Email, yêu cầu NCC và kiểm tra nhập hàng móc vào các chuyển trạng thái và chứng từ có sẵn.

**Tech Stack:** Frappe/ERPNext v15.128.0 và v16.63.0, Python 3.12/3.14, MariaDB 11.8, JS form script và Desk Page; `requests`, `beautifulsoup4`, `pypdf`, `openpyxl` (đều có sẵn theo Frappe ở cả hai bản).

## Phần 0. Tổng quan để duyệt

### Bốn đợt

| Đợt | Task | Yêu cầu | Xong thì có | Phụ thuộc |
|---|---|---|---|---|
| 1. Nền kiểm soát | 1–12 | FR-01, 03, 04, 08, 10, 13, 14, 15, 23 | Phân loại, duyệt, tắt/bật mua bán, luật PO/SO | – |
| 2. VIMDA | 13–22 | FR-05, 06, 07, 11, 12 | Tra số thật, đối chiếu, tải hồ sơ, tra lại 30 ngày | Đợt 1 |
| 3. NCC và email | 23–30 | FR-09, 17, 18, 19 | Yêu cầu NCC, bản cam kết, số CBMB, email | Đợt 1; Task 28 cần đợt 2 |
| 4. Nhập hàng, hồ sơ, chuyển dữ liệu | 31–38 | FR-16, 20, 21, 22; SRS mục 10 | Đủ điều kiện để chị Anh ấn định Ngày chạy | Đợt 1–3 |

FR-02 đã bỏ. FR-20, FR-22 là mức "Should": nếu trễ thì lùi được Task 33, 35 mà không ảnh hưởng phần còn lại.

### Các điểm dừng cần người quyết

| Lúc | Ai | Việc |
|---|---|---|
| Trước Task 1 | Bạn | Duyệt file này; cho phép chạy test trên site `miyano` (test ghi thêm công ty, kho, đối tác thử) |
| Sau Task 13 | Bạn, Hiếu | Xem kết quả bản thử VIMDA. Cổng không đọc được ổn định thì dừng đợt 2 và tính lại cách làm |
| Trước Task 23 | Xuân | Bảng người phụ trách theo nhóm hàng |
| Trước Task 36 | Xuân | Master list đã điền quyết định |
| Trước Ngày chạy | Pháp chế | Điều 38, 40–42, 48, 76; bảng cờ tay; mẫu bản cam kết |
| Ngày chạy | Chị Anh | Ấn định ngày, sau khi báo cáo Task 37 cho thấy nhóm (a) và (b) đã duyệt 100% |

### Ba chỗ SRS chưa nói rõ, cần bạn chốt trước đợt liên quan

| # | Tình huống | Kế hoạch đang làm theo | Cần trước |
|---|---|---|---|
| 1 | Tra lại một số đang Đủ điều kiện mà VIMDA trả "không có dữ liệu" (khác với cổng lỗi) | Lần đầu giữ nguyên, đêm sau tra lại. Hai lần liên tiếp không thấy thì gắn cờ cần duyệt lại, vẫn mua bán. Riêng số dạng cũ (…NK/BYT-TB-CT, GPNK) thì Tạm ngưng theo FR-12 điểm 4 | Task 21 |
| 2 | Phụ lục là ảnh scan, hệ thống không thấy mã hàng trong phần đọc được | "Khớp một phần" kèm dòng "chưa đọc được phụ lục", người duyệt mở file gốc quyết. Nếu kết luận "Không khớp" thì không ai duyệt được mặt hàng đó | Task 17 |
| 3 | Thiết bị chưa bật quản lý serial, hoặc vật tư chưa bật quản lý lô, mà ERPNext không cho bật vì đã có giao dịch | Phiếu nhập chỉ cảnh báo "Thiếu", ghi lý do thì duyệt được. Mặt hàng đã bật thì bắt buộc như SRS | Task 32 |

### Trình tự lên production

1. Mỗi đợt merge xong có thể cài lên production mà việc mua bán không đổi, vì Ngày chạy còn trống. Thay đổi người dùng thấy ngay từ đợt 1: ô bắt buộc "Là thiết bị y tế?" khi tạo mặt hàng.
2. **Không đặt Ngày chạy trước khi xong cả 4 đợt.** Trước đó hàng y tế chưa có đủ đường để lên Đủ điều kiện.
3. Sau đợt 2 bật "Tra VIMDA", sau đợt 3 bật "Gửi email" trong TBYT Settings. Hai công tắc này mặc định tắt, nên cài lên không tự gọi ra ngoài và không tự gửi thư.
4. Người duyệt phân loại hàng cũ được từ khi có đợt 1; nhập Master list ở Task 36.
5. Có sự cố sau Ngày chạy: xóa trống Ngày chạy, cờ mua bán trở về như trước.

## Global Constraints

- Không sửa `apps/frappe`, `apps/erpnext`, `apps/hrms`. Không chạy lệnh hay ghi gì lên production.
- Code chạy được cả v15.128.0 và v16.63.0. Site thử duy nhất: `miyano` của máy dev. v15 chỉ kiểm được ở CI.
- `run-tests` ghi dữ liệu vào site `miyano`: chỉ chạy khi user đã đồng ý. Sửa Python xong, web và worker chỉ nhận code mới sau `sudo supervisorctl restart all` do user chạy.
- Test không bao giờ gọi mạng: VIMDA thử bằng hồ sơ đã lưu, email kiểm qua `Email Queue`.
- Không tạo vai trò mới. Người duyệt = có vai trò `Item Manager` **và** có tên trong `TBYT Settings.nguoi_duyet`; tài khoản Administrator cũng phải có tên trong danh sách.
- Chưa kích hoạt (`TBYT Settings.da_kich_hoat = 0`): không đổi cờ mua bán, không chặn, không cảnh báo, không ghi nhật ký trên bất kỳ chứng từ nào.
- Hệ thống không tự chuyển mặt hàng sang Đủ điều kiện hoặc Không phải TBYT, không tự gửi thư cho NCC, không tự hủy PO, SO, không gọi Claude.
- VIMDA lỗi: không đổi trạng thái, không đổi ngày tra. Tối đa 1 yêu cầu mỗi 2 giây, tuần tự. Không tắt kiểm chứng chỉ TLS.
- Tên hàm, file, chú thích, docstring: tiếng Việt, định danh không dấu. Chuỗi hiển thị: gốc tiếng Anh qua `_()` / `__()`, bản dịch thêm vào `translations/vi.csv` và `ja.csv` ngay trong task tạo ra chuỗi (từ đợt 2; đợt 1 gom ở Task 11). Giá trị trạng thái lưu tiếng Việt như các hằng trong `tbyt/constants.py`.
- Mỗi DocType một khoá trong `doc_events`, `doctype_js`: thêm vào khoá có sẵn. `access…sync.after_migrate` giữ ở cuối `after_migrate`.
- DocType mới (trừ bảng con), Page, Report mới phải có trong ma trận `access/permissions/matrix/`, thiếu là sync RBAC dừng.
- File JSON DocType chỉ cấp quyền cho vai trò ERPNext gốc; `MVL Item Creator` cấp qua ma trận (mã `IC`).
- Mọi hàm whitelist kiểm quyền ở máy chủ. Mọi giá trị chèn vào HTML đi qua `escape_html`.
- Commit `type(tbyt): mô tả`, không có dòng ghi công Claude.
- Đường dẫn file trong các task tính từ `miyano_erp/` (thư mục gói), trừ khi bắt đầu bằng `docs/`.
- Lệnh test dùng ở mọi task: `bench --site miyano run-tests --module miyano_erp.tbyt.tests.<ten_file>`. Mỗi task theo nhịp: viết test hỏng, chạy thấy hỏng, viết code, chạy thấy qua, commit.

## Review Focus

Đợt 1:

1. Nhân bản một mặt hàng đang bị tắt: bản sao phải còn "dùng để mua, bán" như bản gốc và phải chọn lại ô phân loại (Task 4).
2. Số lưu hành gõ bằng chữ "Ð" (U+00D0) hoặc "Đ" tổ hợp trông giống hệt "Đ": phải được chuẩn hóa, không báo lỗi oan (Task 2).
3. Mặt hàng đổi mã theo quy tắc sinh mã: lịch sử, kết quả tra phải đi theo mã mới (Task 4).
4. Form Item mở từ trước khi duyệt rồi bấm Lưu: không được ghi đè trạng thái cũ lên trạng thái vừa duyệt (Task 5).
5. Tạo nhầm một mặt hàng rồi xóa: vẫn xóa được dù đã có lịch sử trạng thái (Task 1).

Đợt 2–4:

6. VIMDA trả trang đăng nhập, trang bảo trì hoặc trang thiếu bảng kèm mã 200: phải coi là lỗi, không được hiểu là "không tìm thấy" (Task 15).
7. Người dùng sửa số lưu hành trong lúc tác vụ đang tra số cũ: kết quả của số cũ không được ghi vào mặt hàng (Task 20).
8. Số hết hạn do job đêm ghi thẳng cơ sở dữ liệu: mặt hàng vẫn phải sang Tạm ngưng (Task 21).
9. Mặt hàng qua lại Chờ NCC nhiều lần: chỉ có một nháp Yêu cầu NCC, không sinh ra hàng loạt nháp trùng (Task 26).
10. Một PO có 30 dòng cùng một mặt hàng bị tạm ngưng: email chỉ liệt kê PO đó một lần (Task 27).

---

# Đợt 1. Nền kiểm soát (Task 1–12)

Phạm vi: FR-01, 03, 04, 08, 10, 13, 14, 15, 23.

**Đợt 1 chưa có:** tra VIMDA thật (kết quả tra chỉ được tạo từ test hoặc `ghi_ket_qua_tra`); nháp Yêu cầu NCC (phần đó của TC-01, 08, 25, 44 kiểm ở Task 26); email; cảnh báo bản cam kết và CBMB (TC-41, 42); "Nhóm kiểm tra nhập hàng" (TC-50).

## Quyết định thiết kế đợt 1

| # | Quyết định | Lý do |
|---|---|---|
| 1 | Ô "Là thiết bị y tế?" bắt buộc bằng `mandatory_depends_on: eval:doc.__islocal` (chỉ chặn ở form); máy chủ nhận ô trống là "Chưa rõ" | FR-01 điểm 4: nhập file và API không được lỗi |
| 2 | Giữ ô cũ `la_thiet_bi_y_te`, thành giá trị suy ra: 1 khi đã phân loại TBYT, 0 khi Không phải TBYT. Chưa phân loại thì giữ giá trị cũ | Bộ chứng từ, báo cáo, job đêm đang đọc ô này |
| 3 | Mặt hàng mới không có lựa chọn nhưng có `la_thiet_bi_y_te = 1` thì coi là "Có" | Đường ghi cũ qua API |
| 4 | Ô lựa chọn trống trên mặt hàng cũ được đọc là "Chưa rõ"; trạng thái có `default` "Chưa phân loại" nên cột mới tự điền cho hàng cũ | Không cần patch sửa dữ liệu lúc migrate |
| 5 | Giá trị đã khai = `tbyt_dung_de_mua`, `tbyt_dung_de_ban`. Lúc kích hoạt chép từ cờ hiện có; mặt hàng mới: đã khai = ô đã khai **và** cờ gửi vào | Văn phòng phẩm giữ chỉ mua |
| 6 | Bản ghi đối chiếu gắn với một cặp (số lưu hành, mặt hàng), không chỉ với số | Nhiều cỡ chung một số nhưng kết luận khác nhau. SRS 5.2 ghi "nhiều dòng mỗi số", nay hẹp hơn |
| 7 | PO, SO được xét theo trạng thái lúc đó, không đọc cờ | Đúng cả khi job đêm chưa chạy |
| 8 | PO, SO sửa đổi (amend) sau Ngày chạy là đơn mới | Đơn cũ đã hủy; bản mới tạo từ Ngày chạy |
| 9 | Đơn nháp có hàng vừa bị tắt: lưu được kèm cảnh báo, duyệt thì chặn | FR-15 điểm 3 chỉ cấm submit |
| 10 | Xóa trống Ngày chạy = tắt kiểm soát, cờ trở về giá trị đã khai | Đường lùi khi có sự cố |
| 11 | "Người nhập số" = `owner` của bản ghi số lưu hành | Mục 2.2: không tự duyệt số mình nhập |

## Cấu trúc file đợt 1

| File | Việc |
|---|---|
| `tbyt/constants.py` (sửa) | Hằng trạng thái, lựa chọn, kết luận, mã chuyển |
| `tbyt/chi_them.py` | Lớp gốc cho bản ghi chỉ thêm |
| `tbyt/cai_dat.py` | Đọc cài đặt, kiểm người duyệt, kích hoạt, ảnh hưởng của Ngày chạy |
| `tbyt/so_luu_hanh.py` | Chuẩn hóa, nhận diện số lưu hành (hàm thuần) |
| `tbyt/co_mua_ban.py` | Tính và ghi cờ mua bán, cờ tay, job đêm |
| `tbyt/trang_thai.py` | Hàm chuyển trạng thái, móc lưu Item, số lưu hành đổi |
| `tbyt/duyet.py` | API của người duyệt |
| `tbyt/doi_chieu.py` | Ghi kết quả tra, xử lý tra lại |
| `tbyt/ngay_lam_viec.py` | Đếm, cộng ngày làm việc |
| `tbyt/don_hang.py` | Luật PO, SO, cảnh báo, nhật ký, lọc kiểm cờ |
| `tbyt/core_patches.py` | Vá `validate_item_type` |
| `tbyt/doctype/…` | 6 DocType mới và 1 bảng con (Task 1) |
| `tbyt/page/hang_cho_duyet_tbyt/` | Màn hình duyệt |
| `public/js/tbyt/item.js` (sửa), `public/js/tbyt/don_hang.js` | Form Item; dòng PO, SO, Báo giá |
| `tbyt/tests/test_*.py` | Mỗi file code một file test |

---

## Task 1: Dữ liệu nền

**Files:**
- Create: `tbyt/chi_them.py`, `tbyt/cai_dat.py`, `tbyt/doctype/{tbyt_settings,tbyt_approver,tbyt_classification,tbyt_vimda_check,tbyt_manual_flag,tbyt_status_log,tbyt_alert_log}/`, `tbyt/tests/test_du_lieu_nen.py`, `tbyt/tests/tien_ich.py`
- Modify: `tbyt/constants.py`, `tbyt/custom/item.json`, `hooks.py`, `access/permissions/matrix/doctypes_erpnext_scm.json`

**Interfaces — Produces:**
- `constants`: `TT_CHUA_PHAN_LOAI="Chưa phân loại"`, `TT_KHONG_PHAI="Không phải TBYT"`, `TT_CHO_TRA="TBYT, chờ tra VIMDA"`, `TT_CHO_NCC="TBYT, chờ NCC bổ sung"`, `TT_DU_DIEU_KIEN="Đủ điều kiện"`, `TT_TAM_NGUNG="Tạm ngưng"`, `TRANG_THAI_CHO_PHEP=(TT_KHONG_PHAI, TT_DU_DIEU_KIEN)`; `CHON_CO="Có"`, `CHON_KHONG="Không"`, `CHON_CHUA_RO="Chưa rõ"`; `KL_KHOP="Khớp"`, `KL_MOT_PHAN="Khớp một phần"`, `KL_KHONG_KHOP="Không khớp"`, `KL_KHONG_THAY="Không tìm thấy"`, `KL_HET_HIEU_LUC="Hết hiệu lực hoặc Đã thu hồi"`
- `chi_them.ChiThem(Document)`: `TRUONG_DUYET: tuple[str, ...] = ()`, `ghi_quyet_dinh(**gia_tri) -> None`
- `cai_dat.dang_kiem_soat() -> bool` (đọc `da_kich_hoat`, dùng `frappe.get_cached_doc`), `cai_dat.la_nguoi_duyet(user: str | None = None) -> bool`, `cai_dat.kiem_nguoi_duyet() -> None` (ném `frappe.PermissionError`)
- `tests/tien_ich.py`: `tao_nguoi(email, *roles) -> str`, `dat_nguoi_duyet(*users)`, `bat_kiem_soat(ngay_chay=None)`, `tat_kiem_soat()`, `dat_trang_thai(item_code, trang_thai)` (ghi thẳng DB để dựng tình huống)

**Trường Item thêm vào `custom/item.json`** (cùng tab `tbyt_tab`, `module: TBYT`; trường đánh dấu * có `no_copy: 1`):

| fieldname | Loại | Ghi chú |
|---|---|---|
| `tbyt_lua_chon`* | Select `\nCó\nKhông\nChưa rõ` | Sau `tbyt_tab`; `allow_in_quick_entry`, `mandatory_depends_on: eval:doc.__islocal` |
| `tbyt_ly_do`* | Small Text | Hiện khi chọn Không, Chưa rõ |
| `tbyt_trang_thai`* | Select 6 giá trị | `default` "Chưa phân loại", `read_only`, `in_standard_filter` |
| `tbyt_can_duyet_lai`* | Check | `read_only` |
| `tbyt_ngay_tra`* | Date | `read_only` |
| `tbyt_nhom` | Select `\nTBYT thường\nIVD\nPhụ kiện theo máy chủ\nRUO` | |
| `tbyt_may_chu` | Link Item | Hiện khi là phụ kiện |
| `tbyt_ruo`*, `tbyt_hang_hoa_thong_thuong`* | Check | `read_only`; người duyệt đặt |
| `tbyt_model`, `tbyt_co_so_san_xuat` | Data | |
| `tbyt_dung_de_mua`, `tbyt_dung_de_ban` | Check | `default` 1 |

Sửa trường cũ: `la_thiet_bi_y_te` thành `read_only`, `no_copy`, bỏ mô tả "Mặc định lấy theo nhóm hàng…"; `so_luu_hanh` bỏ `mandatory_depends_on`, `depends_on: eval:doc.tbyt_lua_chon!="Không"`. Thêm Property Setter `no_copy = 1` cho `is_purchase_item`, `is_sales_item`.

**DocType** (module TBYT; tên bản ghi `hash`, riêng Settings là Single):

| DocType | Trường |
|---|---|
| TBYT Settings | `ngay_chay` Date; `nguoi_duyet` Table → TBYT Approver; `da_kich_hoat` Check read_only. `track_changes: 1`; chỉ System Manager sửa |
| TBYT Approver (bảng con) | `user` Link User, reqd |
| TBYT Classification | `mat_hang` Link Item; `lua_chon`; `ket_luan` Select `\nKhông phải TBYT\nTBYT\nCần thêm thông tin`; `nhom`; `loai` A–D; `may_chu`; `ly_do`; `cau_hoi`; `nguoi`; `thoi_diem` |
| TBYT VIMDA Check | `mat_hang`; `so_luu_hanh` Link; `thoi_diem`; `url`; `trang_thai_vimda`; `bi_thu_hoi` Check; `ma_ho_so`; `ngay_cap`; `phan_loai_vimda`; `dong_phu_luc` Code JSON; `can_doc_file_goc` Check; `ket_luan` 5 mức; `truong_lech` Code JSON; `tep` Attach. Phần duyệt: `quyet_dinh` `\nĐồng ý\nKhông đồng ý\nTự động\nĐã hủy`, `nguoi_duyet`, `thoi_diem_duyet`, `ly_do_duyet` |
| TBYT Manual Flag | `mat_hang`; `co` mua/bán; `hanh_dong` Bật/Tắt/Bỏ; `truong_hop` 5 giá trị bảng FR-13; `ly_do` reqd; `chung_tu` Attach; `ngay_het_han`; `nguoi`; `thoi_diem` |
| TBYT Status Log | `mat_hang`; `tu`; `den`; `ma_chuyen`; `ly_do`; `nguoi`; `tac_vu`; `thoi_diem` |
| TBYT Alert Log | `loai_chung_tu`; `so_chung_tu` Dynamic Link; `dong` Int; `mat_hang`; `trang_thai`; `ngay_tra`; `loai_canh_bao`; `su_kien` lưu/submit; `nguoi`; `thoi_diem` |

Quyền: 5 bản ghi chỉ thêm cho `Item Manager`, `System Manager` đọc (không write, create, delete); máy chủ tạo bằng `ignore_permissions`. Ma trận: Settings `ref_master` `{"SYS": "RW"}` (nếu `cells.py` không nhận thì dùng đúng ký hiệu của một DocType Single đang có); 5 bản ghi `matrix`, `R` cho IM, IC, và thêm PU, PM, SU, SM cho Status Log, VIMDA Check.

`hooks.py`: `ignore_links_on_delete` = 5 DocType chỉ thêm.

- [ ] **Step 1: Viết test hỏng** `test_du_lieu_nen.py`

```python
def test_ban_ghi_chi_them_khong_sua_khong_xoa_ke_ca_administrator(self):
    log = tao_log(self.item)                      # insert ignore_permissions
    log.ly_do = "khác"
    self.assertRaises(frappe.PermissionError, log.save, ignore_permissions=True)
    self.assertRaises(frappe.PermissionError, frappe.delete_doc, "TBYT Status Log", log.name, force=True)

def test_phan_duyet_ghi_dung_mot_lan(self):
    kq = tao_ket_qua(self.item)
    kq.ghi_quyet_dinh(quyet_dinh="Đồng ý", nguoi_duyet="Administrator")
    self.assertRaises(frappe.PermissionError, kq.ghi_quyet_dinh, quyet_dinh="Không đồng ý")
    self.assertRaises(frappe.PermissionError, kq.ghi_quyet_dinh, ket_luan="Khớp")   # không thuộc phần duyệt

def test_nguoi_duyet_can_ca_vai_tro_va_ten(self):
    # chỉ vai trò: False; chỉ có tên: False; cả hai: True; Administrator không có tên: False

def test_mat_hang_co_lich_su_van_xoa_duoc(self):
    tao_log(self.item); frappe.delete_doc("Item", self.item)
    self.assertFalse(frappe.db.exists("Item", self.item))

def test_hang_cu_nhan_chua_phan_loai(self):
    self.assertEqual(frappe.get_meta("Item").get_field("tbyt_trang_thai").default, "Chưa phân loại")
```

- [ ] **Step 2:** Chạy test. Expected: FAIL, thiếu DocType.
- [ ] **Step 3:** Tạo hằng, DocType, trường Item, `chi_them.py`, `cai_dat.py`, ma trận, hook. `ChiThem.validate` ném `frappe.PermissionError` khi không phải bản mới; `on_trash` luôn ném; `ghi_quyet_dinh` khoá dòng (`for_update`), chỉ nhận khoá trong `TRUONG_DUYET`, từ chối khi `quyet_dinh` đã có.
- [ ] **Step 4:** `bench --site miyano migrate`, chạy lại test và `miyano_erp.access.tests.test_matrix_data`. Expected: PASS.
- [ ] **Step 5:** Commit `feat(tbyt): dữ liệu nền của kiểm soát số lưu hành`

---

## Task 2: Kiểm tra số lưu hành (FR-04)

**Files:** Create `tbyt/so_luu_hanh.py`, `tbyt/tests/test_so_luu_hanh.py`; Modify `tbyt_marketing_authorization.{py,json}` (thêm `chu_so_huu_so` Data "Chủ sở hữu số", `ncc_cung_cap` Link Supplier)

**Interfaces — Produces:** `chuan_hoa_so(so: str | None) -> str`; `kiem_dinh_dang(so: str) -> None` (ném `frappe.ValidationError`); `loai_theo_so(so: str) -> tuple[str, ...]` (`("A",)`, `("B",)`, `("C", "D")`, `()` khi không nhận ra); `co_so(item: dict) -> bool` (có liên kết và bản ghi có chữ số; bản ghi "Đang đăng ký" chưa có số thì là chưa có số)

- [ ] **Step 1: Viết test hỏng**

```python
def test_chuan_hoa(self):
    self.assertEqual(chuan_hoa_so(" 260002566/PCBB-HCM "), "260002566/PCBB-HCM")
    self.assertEqual(chuan_hoa_so("2602598\u00d0KLH/HTTB-\u00d0KKD"), "2602598ĐKLH/HTTB-ĐKKD")

def test_loai(self):
    self.assertEqual(loai_theo_so("220000596/PCBA-HCM"), ("A",))
    self.assertEqual(loai_theo_so("260002566/PCBB-HN"), ("B",))
    self.assertEqual(loai_theo_so("2402699ĐKLH/BYT-HTTB"), ("C", "D"))

def test_bao_loi(self):          # TC-09, TC-10
    for so in ("2602598DKLH/HTTB-ĐKKD", "2602598dklh/HTTB-ĐKKD", "123GPNK/BYT"):
        self.assertRaises(frappe.ValidationError, kiem_dinh_dang, so)

def test_luu_ban_ghi(self):
    # số …/PCBA-HCM khai loại B -> tự thành A; số …ĐKLH/… khai loại B -> ValidationError
    # số không nhận ra (_TEST-SLH-…) -> lưu bình thường, giữ loại đã khai
```

- [ ] **Step 2:** Chạy. Expected: FAIL, thiếu module.
- [ ] **Step 3:** Viết hàm (chuẩn hóa: NFC, `Ð`→`Đ`, bỏ mọi khoảng trắng), gọi ở đầu `TBYTMarketingAuthorization.validate`, trước `_derive_loai_hinh`.
- [ ] **Step 4:** Chạy test này và `…tbyt_marketing_authorization.test_tbyt_marketing_authorization`. Expected: PASS.
- [ ] **Step 5:** Commit `feat(tbyt): kiểm tra định dạng số lưu hành`

---

## Task 3: Cờ mua bán và cờ tay (FR-13)

**Files:** Create `tbyt/co_mua_ban.py`, `tbyt/tests/test_co_mua_ban.py`

**Interfaces — Consumes:** Task 1. **Produces:**
- `duoc_phep(item: dict | str, co: str, ngay=None) -> bool`, `co` là `"mua"` hoặc `"ban"`
- `tinh_co(item: dict, ngay=None) -> dict` trả `{"is_purchase_item": 0|1, "is_sales_item": 0|1}`
- `ghi_co(item_code: str) -> None` (chưa kích hoạt thì không làm gì; chỉ ghi khi khác)
- `co_tay_hien_hanh(item_code: str, co: str, ngay=None) -> frappe._dict | None`
- whitelist `dat_co_tay(item_code, co, hanh_dong, ly_do, truong_hop=None, chung_tu=None, ngay_het_han=None) -> str`

Luật `duoc_phep`: lấy dòng cờ tay mới nhất của cờ đó; nếu là Bật hoặc Tắt và `ngay <= ngay_het_han` thì theo cờ tay, trừ Bật khi số lưu hành "Bị thu hồi"; còn lại = trạng thái thuộc `TRANG_THAI_CHO_PHEP` **và** giá trị đã khai = 1.

`dat_co_tay`: chỉ người duyệt. Bật, Tắt cần đủ `truong_hop`, `chung_tu`, `ngay_het_han` ≥ hôm nay; hạn tối đa `add_months(today, 12)`, trừ trường hợp "Hàng nhập, sản xuất trước 01/01/2022". Bỏ chỉ cần `ly_do`.

- [ ] **Step 1: Viết test hỏng**

```python
def test_theo_trang_thai(self):
    # 6 trạng thái x 2 cờ: chỉ Không phải TBYT, Đủ điều kiện là True
def test_gia_tri_da_khai(self):       # TC-69
    # Không phải TBYT, dung_de_mua=1, dung_de_ban=0 -> mua 1, bán 0
def test_co_tay_het_han_cuoi_ngay(self):   # TC-37
    # Tạm ngưng (hết hiệu lực), cờ bán Bật hạn 2027-06-30
    self.assertTrue(duoc_phep(i, "ban", "2027-06-30")); self.assertFalse(duoc_phep(i, "ban", "2027-07-01"))
    self.assertFalse(duoc_phep(i, "mua", "2027-06-30"))
def test_thieu_han_khong_luu(self):   # ValidationError; quá 12 tháng: ValidationError; trường hợp tồn trước 2022: lưu được
def test_thu_hoi_thang_co_tay(self):  # TC-38
def test_bo_co_tay_can_ly_do_va_tra_ve_theo_trang_thai(self):
def test_khong_phai_nguoi_duyet(self):  # PermissionError
def test_chua_kich_hoat_khong_dung_co(self):  # ghi_co không đổi is_purchase_item
```

- [ ] **Step 2:** Chạy. Expected: FAIL. **Step 3:** Viết `co_mua_ban.py`. **Step 4:** Chạy. Expected: PASS.
- [ ] **Step 5:** Commit `feat(tbyt): cờ mua bán theo trạng thái và cờ tay`

---

## Task 4: Chuyển trạng thái khi lưu mặt hàng (FR-01, FR-10)

**Files:** Create `tbyt/trang_thai.py`, `tbyt/tests/test_trang_thai.py`; Modify `tbyt/item_hooks.py` (xoá `require_authorization_for_medical_item`), `hooks.py` (khoá `Item`), `tbyt/tests/test_item_fields.py`

**Interfaces — Consumes:** Task 1–3. **Produces:**
- `chuyen(item_code: str, ma: str, den: str, *, tu: tuple[str, ...], ly_do: str | None = None, tac_vu: str | None = None, **truong) -> None`: khoá dòng Item, ném `frappe.ValidationError` nếu trạng thái hiện tại không thuộc `tu`, ghi trạng thái (có cập nhật `modified`), ghi TBYT Status Log, gọi `ghi_co`
- `trang_thai_tbyt(item: dict) -> str`: `TT_CHO_TRA` nếu `co_so(item)`, không thì `TT_CHO_NCC`
- `lua_chon(item: dict) -> str`: ô trống đọc là "Chưa rõ"
- `huy_ket_luan_dang_cho(item_code: str) -> None`
- móc `khi_luu(doc, method=None)` (cuối danh sách `validate`), `sau_khi_luu(doc, method=None)` (**đầu** danh sách `on_update`, trước hook đổi mã)

Bảng xử lý trong `khi_luu`:

| Tình huống | Kết quả |
|---|---|
| Mới, "Có" | T03 hoặc T04; `la_thiet_bi_y_te = 1` |
| Mới, "Không" hoặc "Chưa rõ" | T01 |
| Mới, "Không", người tạo là người duyệt và có `tbyt_ly_do` | T01 rồi T02; thiếu lý do thì chỉ T01 |
| Chưa phân loại, đổi lựa chọn sang "Có" | T03 hoặc T04 |
| Đủ điều kiện, Tạm ngưng: đổi trường then chốt | T10 sang `trang_thai_tbyt(doc)`; gỡ cờ cần duyệt lại |
| Chờ NCC: đổi trường then chốt, có số | T08 nếu đổi số lưu hành, T10 nếu đổi trường khác. Chưa có số: giữ nguyên |
| Chờ tra: đổi trường then chốt | Hủy kết luận đang chờ; trạng thái = `trang_thai_tbyt(doc)` |
| Tạm ngưng: đổi số lưu hành | T13 thay cho T10 |
| Không phải TBYT: đổi `item_name`, `default_manufacturer_part_no`, `tbyt_model`, `item_group` | T14 |
| Người dùng tự đổi trường hệ thống | `frappe.ValidationError` |

Trường then chốt: `item_name`, `default_manufacturer_part_no`, `tbyt_model`, `item_group`, `so_luu_hanh`, và NCC mặc định (dòng `supplier_items` có `is_default`; site chưa có trường này thì `default_supplier` ở Item Defaults). Trường hệ thống: `tbyt_trang_thai`, `tbyt_can_duyet_lai`, `tbyt_ngay_tra`, `la_thiet_bi_y_te`, `tbyt_ruo`, `tbyt_hang_hoa_thong_thuong`; thêm `tbyt_lua_chon` khi đã phân loại; thêm `is_purchase_item`, `is_sales_item` khi đang kiểm soát. Bản mới: máy chủ đặt lại toàn bộ trường hệ thống, bỏ giá trị gửi vào.

- [ ] **Step 1: Viết test hỏng**

```python
def test_tao_moi(self):   # TC-01, 62, 63: (lựa chọn, có số) -> trạng thái
    for chon, so, tt in (("Có", None, TT_CHO_NCC), ("Có", self.so, TT_CHO_TRA),
                         ("Không", None, TT_CHUA_PHAN_LOAI), (None, None, TT_CHUA_PHAN_LOAI)): ...
def test_nguoi_duyet_tu_tao_chon_khong(self):   # có lý do -> Không phải TBYT; thiếu -> Chưa phân loại
def test_khong_tu_bat_co(self):       # TC-02: đang kiểm soát, is_purchase_item 0->1 -> ValidationError
def test_sua_then_chot(self):         # TC-28: item_name -> Chờ tra, cờ 0; description -> không đổi
def test_sua_khong_phai_tbyt(self):   # TC-29: item_group -> Chưa phân loại
def test_huy_ket_luan_cho(self):      # TC-65: quyet_dinh == "Đã hủy"; mặt hàng chưa có số giữ Chờ NCC
def test_them_ncc_phu_khong_tinh(self):
def test_lich_su(self):               # mỗi lần đổi đúng một dòng log, đủ tu, den, ma_chuyen, nguoi
def test_nhan_ban_hang_dang_tat(self):   # copy_doc: dung_de_mua == 1, tbyt_lua_chon rỗng, trạng thái tính lại
def test_doi_ma_keo_theo_lich_su(self):  # rename_doc: log.mat_hang == mã mới
def test_chua_kich_hoat_giu_co(self):    # tạo "Chưa rõ" khi chưa kích hoạt: is_purchase_item vẫn 1
```

- [ ] **Step 2:** Chạy. Expected: FAIL.
- [ ] **Step 3:** Viết `trang_thai.py`, nối hook. Trong `test_item_fields.py` đổi `test_medical_item_without_authorization_cannot_be_saved` thành kiểm lưu được và ở "TBYT, chờ NCC bổ sung" (SRS mục 3.1).
- [ ] **Step 4:** `bench --site miyano run-tests --module` lần lượt cho mọi file `miyano_erp.tbyt.tests.*` và `miyano_erp.miyano_material_code.tests.*`. Expected: PASS.
- [ ] **Step 5:** Commit `feat(tbyt): trạng thái kiểm soát khi tạo và sửa mặt hàng`

---

## Task 5: Người duyệt phân loại (FR-03)

**Files:** Create `tbyt/duyet.py`, `tbyt/tests/test_duyet_phan_loai.py`; Modify `trang_thai.py` (ghi Classification cho lựa chọn của người tạo)

**Interfaces — Produces** (whitelist, `methods=["POST"]`, đều gọi `kiem_nguoi_duyet`):
- `phan_loai(mat_hang: str | list, ket_luan: str, ly_do: str, nhom=None, loai=None, may_chu=None, cau_hoi=None, ruo=0, hang_hoa_thong_thuong=0) -> dict` trả `{"xong": [...], "loi": [{"mat_hang", "ly_do"}]}`; mỗi mặt hàng một savepoint, một mặt hàng lỗi không làm hỏng các mặt hàng khác
- `mo_lai_phan_loai(item_code: str, ly_do: str) -> None` (T16)

Luật: `ly_do` bắt buộc; TBYT cần `nhom`; phụ kiện cần `may_chu`; "Cần thêm thông tin" cần `cau_hoi`; nhóm RUO chỉ đi với Không phải TBYT và tự bật `tbyt_ruo`. Mã chuyển: Không phải TBYT → T02; TBYT → T03/T04; Cần thêm thông tin → T05 (trạng thái không đổi, vẫn ghi log).

- [ ] **Step 1: Viết test hỏng**

```python
def test_khong_phai_tbyt(self):      # TC-07, 62: thiếu lý do -> ValidationError; đủ -> trạng thái, cờ 1/1, 1 Classification
def test_nhieu_mat_hang(self):       # 5 mặt hàng -> 5 bản ghi; 1 mặt hàng đã phân loại -> nằm trong "loi", 4 cái kia xong
def test_ket_luan_khac_nguoi_tao(self):   # TC-08
def test_ruo_va_phu_kien(self):      # TC-05
def test_item_manager_khong_co_ten(self):   # TC-62: PermissionError
def test_mo_lai(self):               # TC-64: thiếu lý do -> lỗi; có -> T16, cờ 0, kết luận chờ bị hủy
def test_form_mo_san_khong_ghi_de(self):
    cu = frappe.get_doc("Item", self.item); phan_loai(self.item, "Không phải TBYT", "giấy in")
    cu.description = "x"
    self.assertRaises(frappe.TimestampMismatchError, cu.save)
```

- [ ] **Step 2:** Chạy. Expected: FAIL. **Step 3:** Viết `duyet.py`. **Step 4:** Chạy. Expected: PASS.
- [ ] **Step 5:** Commit `feat(tbyt): người duyệt phân loại mặt hàng`

---

## Task 6: Kết quả đối chiếu, duyệt và các chuyển của hệ thống (FR-08)

**Files:** Create `tbyt/doi_chieu.py`, `tbyt/tests/test_doi_chieu.py`; Modify `duyet.py`, `trang_thai.py`, `tbyt_marketing_authorization.py` (`on_update`)

**Interfaces — Produces:**
- `doi_chieu.ghi_ket_qua_tra(item_code: str, ket_luan: str, **truong) -> str`: chỉ gọi từ máy chủ, không whitelist; tạo TBYT VIMDA Check, ghi `tbyt_ngay_tra`; hủy kết luận chờ cũ. Mặt hàng Chờ tra và `KL_KHONG_THAY` → T07 ngay, `quyet_dinh="Tự động"`
- `doi_chieu.xu_ly_tra_lai(item_code: str, ket_qua: str, *, thay_doi: bool, con_trong_phu_luc: bool) -> str | None`: trả mã chuyển T09, T12, T11 hoặc `None`, xét đúng thứ tự đó
- `trang_thai.khi_so_luu_hanh_doi(doc, method=None)`: bản ghi số chuyển Hết hiệu lực hoặc Bị thu hồi → T09 cho mặt hàng Đủ điều kiện, thu hồi thì thêm dòng cờ tay "Bỏ" cho cờ đang Bật; chữ số đổi → T10; bản ghi vừa có số → T08 cho mặt hàng Chờ NCC
- whitelist `duyet.duyet_doi_chieu(ket_qua: str, dong_y: int, ly_do=None, nhom=None, may_chu=None, hang_hoa_thong_thuong=0)`, `duyet.xem_lai(item_code, van_dat: int, ly_do)` (gỡ cờ hoặc T15), `duyet.yeu_cau_tra_lai(item_code, ly_do)` (T17)

`duyet_doi_chieu` từ chối khi: đã có quyết định; trạng thái khác Chờ tra; số trên mặt hàng khác số của kết quả; người duyệt là `owner` của bản ghi số; và riêng Đồng ý khi `ket_luan` không phải Khớp, Khớp một phần, hoặc `bi_thu_hoi`, hoặc `trang_thai_vimda` khác "Còn hiệu lực", hoặc mặt hàng chưa có `tbyt_nhom`. Không đồng ý cần `ly_do` → T07. Đồng ý → T06, bản ghi số thành "Còn hiệu lực", lấy `phan_loai_vimda`, `ngay_cap` nếu có; việc ghi này không được kích lại T10.

- [ ] **Step 1: Viết test hỏng**

```python
def test_dong_y_khop(self):          # TC-24: Đủ điều kiện, cờ 1/1, bản ghi số "Còn hiệu lực"
def test_khop_mot_phan(self):        # TC-25: Đồng ý -> Đủ điều kiện; Không đồng ý -> Chờ NCC, T07
def test_khong_tu_duyet_so_minh_nhap(self):   # TC-26 phần 1: PermissionError
def test_bam_sau_bi_tu_choi(self):   # TC-26 phần 2: lần hai ValidationError, quyết định giữ nguyên
def test_khong_dong_y_duoc_so_khong_dat(self):   # Không khớp; bị thu hồi; hết hiệu lực -> ValidationError
def test_khong_tim_thay_tu_dong(self):           # T07, quyet_dinh "Tự động"
def test_tra_lai(self):              # TC-32, 33: T11 giữ cờ 1; T12 cờ 0; không đổi -> chỉ cập nhật ngày tra
def test_thu_hoi_moi_mat_hang_cung_so(self):     # 2 mặt hàng chung số -> cả hai Tạm ngưng, cờ tay bán bị bỏ
def test_xem_lai_va_tra_lai_so_cu(self):         # TC-32 "Vẫn đạt"; TC-66: T15, T17
```

- [ ] **Step 2:** Chạy. Expected: FAIL. **Step 3:** Viết code. **Step 4:** Chạy cả `test_expiry_job`, `test_refresh`. Expected: PASS.
- [ ] **Step 5:** Commit `feat(tbyt): duyệt kết luận đối chiếu và tạm ngưng khi số mất hiệu lực`

---

## Task 7: Ngày chạy (cài đặt, kích hoạt, tắt)

**Files:** Modify `tbyt/cai_dat.py`, `tbyt_settings.{py,js}`, `co_mua_ban.py`, `hooks.py` (`scheduler_events["daily"]`); Create `tbyt/tests/test_ngay_chay.py`

**Interfaces — Produces:** `cai_dat.kich_hoat() -> bool`, `cai_dat.tat() -> None`, `cai_dat.don_dang_mo(mat_hang: list[str]) -> dict` (`don_mua`, `don_ban`: mỗi đơn một dòng `name`, `doi_tac`, `ngay`, `trang_thai`; đơn nháp hoặc đã duyệt chưa đóng, chưa giao/nhận đủ), whitelist `cai_dat.anh_huong() -> dict` (`mat_hang`: số mặt hàng không disabled sẽ bị tắt; `don_mua`, `don_ban`: danh sách PO, SO nháp hoặc đang mở có mặt hàng đó), `co_mua_ban.tac_vu_hang_dem() -> None`

Luật khi lưu Settings: Ngày chạy ≥ hôm nay; phải có ít nhất một người đủ điều kiện duyệt; `tbyt.core_patches.da_va()` (Task 8) phải đúng, không thì ném lỗi nêu phiên bản ERPNext; đã kích hoạt thì chỉ được xóa trống, không đổi sang ngày khác. Ngày chạy = hôm nay thì kích hoạt ngay, ngày sau thì job đêm kích hoạt. `kich_hoat`: chép cờ hiện có vào giá trị đã khai, điền "Chưa rõ" cho ô lựa chọn trống, đặt `da_kich_hoat`, rồi `ghi_co` mọi mặt hàng. `tac_vu_hang_dem`: kích hoạt nếu đến ngày, rồi `ghi_co` mọi mặt hàng.

- [ ] **Step 1: Viết test hỏng**

```python
def test_kich_hoat(self):   # hàng 1/1 Chưa phân loại -> cờ 0/0, đã khai 1/1; hàng 1/0 Không phải TBYT -> cờ 1/0
def test_ngay_tuong_lai(self):   # lưu: chưa kích hoạt, cờ nguyên; job chạy vào ngày đó: kích hoạt
def test_kich_hoat_hai_lan_khong_mat_gia_tri_da_khai(self):
def test_tat(self):         # xóa trống -> cờ về đúng giá trị trước kích hoạt
def test_tu_choi(self):     # ngày quá khứ; chưa có người duyệt; chưa vá lõi (mock da_va False) -> ValidationError
def test_anh_huong(self):   # đếm đúng 1 mặt hàng, 1 PO nháp, bỏ PO đã đóng
def test_co_tay_het_han_qua_job(self):
```

- [ ] **Step 2:** Chạy. Expected: FAIL. **Step 3:** Viết code; `tbyt_settings.js` gọi `anh_huong` và `frappe.confirm` trước khi lưu Ngày chạy. Trong task này `core_patches.da_va` chưa có: tạo file với `da_va()` trả `False`, test khác mock `True`; Task 8 thay bằng bản thật. **Step 4:** Chạy. Expected: PASS.
- [ ] **Step 5:** Commit `feat(tbyt): ngày chạy của kiểm soát`

---

## Task 8: Luật PO, SO và phiếu ngoài phạm vi (FR-15)

**Files:** Create `tbyt/don_hang.py`, `tbyt/tests/test_don_hang.py`; Modify `tbyt/core_patches.py`, `hooks.py` (`before_request`, `before_job`, `before_tests`; `doc_events` của Purchase Order, Sales Order; khoá mới Purchase Order Item, Sales Order Item)

**Interfaces — Produces:**
- `core_patches.apply()`, `core_patches.da_va() -> bool`
- `don_hang.loc_mat_hang_kiem_co(items: list[str], fieldname: str) -> list[str]`
- `don_hang.thong_bao(item_code: str, co: str) -> str`
- móc `kiem_tra_don(doc, method=None)` (`validate`), `kiem_dong_them_sau_duyet(doc, method=None)` (`before_insert` của hai bảng con)

**Bản vá:** hàm `erpnext.controllers.buying_controller.validate_item_type`, theo khuôn `miyano_core/core_patches.py`. Đoạn neo `"\n\tif not items:\n\t\treturn\n"` có đúng một lần ở cả hai bản; chèn trước nó một dòng gán `items = loc_mat_hang_kiem_co(items, fieldname)`. Mã băm đã tính từ mã nguồn hai bản:
- v15.128.0: `90b8af2b74610e58f459749a07069441b59dfdd953af9d94b871c4b8c7593834`
- v16.63.0: `0bc54f33b9cabbcd7a15e4a489b905f631d1d40049885d1410a41ea7d7416c00`

`loc_mat_hang_kiem_co`: chưa kích hoạt trả nguyên danh sách; đang kiểm soát thì bỏ các mặt hàng có giá trị đã khai của cờ đó = 1 (cờ tắt là do kiểm soát), giữ mặt hàng khai 0. `fieldname` khác hai cờ mua, bán thì trả nguyên.

**Luật `kiem_tra_don`** (PO xét cờ mua, SO xét cờ bán), chỉ với mặt hàng có giá trị đã khai = 1 hoặc cờ tay:

| Đơn | Dòng | Lưu nháp | Submit |
|---|---|---|---|
| Tạo trước Ngày chạy (`creation` < Ngày chạy) | Đã có trong DB, cùng mã hàng | Được | Được, trừ Tạm ngưng vì số bị thu hồi |
| Tạo từ Ngày chạy | Đã có trong DB, cùng mã hàng | Được, cảnh báo cam | Chặn |
| Bất kỳ | Dòng mới, hoặc dòng cũ đổi mã hàng | Chặn | Chặn |

"Update Items" chèn thẳng dòng con bằng `insert()` nên bắt ở `before_insert` của bảng con; v15.128.0 không tự kiểm cờ ở đường này. Lưu đơn bình thường không chạy móc của bảng con.

Thông báo (gốc tiếng Anh, bản Việt đúng từng chữ): `Mặt hàng {0} đang ở trạng thái {1}; đang chờ {2}.` với `{2}`: Chưa phân loại → "người duyệt phân loại"; Chờ tra chưa có kết luận → "hệ thống tra VIMDA"; Chờ tra có kết luận → "người duyệt xem kết luận đối chiếu"; Chờ NCC → "NCC {NCC mặc định} cung cấp số lưu hành"; Tạm ngưng → "số lưu hành mới".

- [ ] **Step 1: Viết test hỏng**

```python
def test_va_khop_ban_dang_chay(self):   # apply(); da_va() is True
def test_khong_kiem_soat_thi_nhu_cu(self):   # chưa kích hoạt: PO lưu, duyệt bình thường; hàng is_sales_item=0 vẫn bị chặn trên SO
def test_dong_moi_bi_chan(self):        # TC-44: thông báo chứa mã và trạng thái
def test_don_truoc_ngay_chay(self):     # TC-45: duyệt được; thêm dòng bị chặn; hàng thu hồi không duyệt được
def test_don_tu_ngay_chay(self):        # TC-46: hàng chuyển Tạm ngưng -> lưu nháp được, submit bị chặn
def test_doi_ma_hang_tren_dong_cu(self):   # chặn
def test_sua_doi_don_cu_la_don_moi(self):  # amend sau Ngày chạy -> chặn
def test_update_items(self):            # TC-68: erpnext…update_child_qty_rate -> ValidationError, không có dòng nào được thêm
def test_phieu_ngoai_pham_vi(self):     # TC-67: Báo giá, PR từ PO cũ, DN, PI, SI, phiếu trả hàng của hàng đang tắt đều submit được
def test_hang_khai_khong_ban_van_bi_chan(self):   # TC-67: DN bị ERPNext chặn
def test_co_tay_mo_duoc_so(self):       # TC-37: SO nhận mặt hàng Tạm ngưng có cờ bán còn hạn
```

- [ ] **Step 2:** Chạy. Expected: FAIL. **Step 3:** Viết code. **Step 4:** Chạy; chạy lại `test_ngay_chay`, `miyano_erp.miyano_buying_selling.tests.*`, `miyano_erp.contract_management.tests.*`. Expected: PASS.
- [ ] **Step 5:** Commit `feat(tbyt): chặn mặt hàng chưa đủ điều kiện trên đơn mua, đơn bán`

---

## Task 9: Trạng thái, cảnh báo và nhật ký trên dòng đơn (FR-14)

**Files:** Modify `tbyt/don_hang.py`, `hooks.py` (`on_update` của PO, SO; `doctype_js` của PO, SO, thêm khoá Quotation); Create `public/js/tbyt/don_hang.js`, `tbyt/tests/test_canh_bao.py`

**Interfaces — Produces:**
- `canh_bao(item: dict, loai_don: str, ngay=None) -> list[str]`: `"qua_30_ngay"` khi `date_diff(ngay, tbyt_ngay_tra) > 30` hoặc chưa có ngày tra; `"can_duyet_lai"`; `"ruo"` (chỉ SO). Không phải TBYT và không RUO: `[]`
- móc `ghi_nhat_ky(doc, method=None)`: mỗi cảnh báo một dòng TBYT Alert Log; `su_kien` là `submit` khi `doc._action == "submit"`, còn lại là `lưu`
- whitelist `thong_tin_dong(doctype: str, mat_hang: list) -> dict` và `ly_do_khong_chon(doctype: str, txt: str) -> list[str]` (tối đa 5; `txt` từ 3 ký tự). Cả hai cần quyền đọc DocType đơn, không cần quyền đọc bản ghi TBYT; `doctype` chỉ nhận Purchase Order, Sales Order, Quotation

- [ ] **Step 1: Viết test hỏng**

```python
def test_30_va_31_ngay(self):     # TC-39: tra 2026-11-01; đơn 2026-12-01 -> []; 2026-12-02 -> ["qua_30_ngay"]
def test_luu_roi_submit(self):    # TC-40: cờ cần duyệt lại -> đúng 2 dòng nhật ký, submit được
def test_khong_phai_tbyt(self):   # TC-43: [] và không có nhật ký
def test_ruo_chi_tren_so(self):
def test_ly_do_khong_chon(self):  # gõ một phần mã hàng đang tắt -> có thông báo; hàng đang bật -> []
def test_quyen(self):             # user không đọc được PO -> PermissionError
def test_chua_kich_hoat(self):    # cả hai hàm trả rỗng, không ghi nhật ký
```

- [ ] **Step 2:** Chạy. Expected: FAIL. **Step 3:** Viết Python. **Step 4:** Chạy. Expected: PASS.
- [ ] **Step 5:** Viết `don_hang.js`: chấm xanh hoặc vàng ở ô mã hàng mỗi dòng (vẽ lại khi refresh, thêm dòng), bấm vào hiện trạng thái, ngày tra, link kết quả, nội dung cảnh báo; gõ mã trong lưới, chờ 600 ms, không có gợi ý thì gọi `ly_do_khong_chon` và `frappe.show_alert`. Báo giá: khi đang kiểm soát, `get_query` thay bộ lọc `is_sales_item: 1` bằng `tbyt_dung_de_ban: 1` và hiện nhãn trạng thái.
- [ ] **Step 6:** `bench build --app miyano_erp && bench --site miyano clear-cache`; mở PO, SO, Báo giá trên trình duyệt, kiểm ba việc trên. Expected: đúng mô tả, console không có lỗi.
- [ ] **Step 7:** Commit `feat(tbyt): trạng thái và cảnh báo trên dòng đơn`

---

## Task 10: Màn hình Hàng chờ duyệt TBYT (SRS 6.1)

**Files:** Create `tbyt/ngay_lam_viec.py`, `tbyt/page/hang_cho_duyet_tbyt/{__init__.py,hang_cho_duyet_tbyt.json,.py,.js}`, `tbyt/tests/test_hang_cho.py`; Modify `access/permissions/matrix/reports_ui.json` (`pages`: `"hang-cho-duyet-tbyt": ["IM"]`)

**Interfaces — Produces** (whitelist, cần `Item Manager`): `lay_danh_sach(loai_viec=None, item_group=None, supplier=None, qua_han=0, start=0) -> dict` (`rows`, `co_the_duyet`); `lay_chi_tiet(item_code) -> dict` (thông tin ERP, kết quả đối chiếu đang chờ, trường lệch, 20 dòng lịch sử). Trong `ngay_lam_viec.py`: `la_ngay_lam_viec(ngay) -> bool`, `so_ngay_lam_viec(tu, den) -> int`, `cong_ngay_lam_viec(ngay, n: int) -> date`

Loại việc: `xac_nhan` (chọn "Không"), `phan_loai` ("Chưa rõ", gồm ô trống), `doi_chieu` (kết quả chưa có quyết định), `xem_lai` (cờ cần duyệt lại). Mỗi dòng có ngày vào hàng chờ và số ngày chờ; `qua_han` là hơn 2 ngày làm việc (thứ Hai đến thứ Sáu, trừ Holiday List mặc định của công ty). Mặt hàng `disabled` không hiện.

- [ ] **Step 1: Viết test hỏng**: bốn loại việc đều xuất hiện đúng một lần; mặt hàng cũ ô trống vào `phan_loai`; hàng disabled không có; quá hạn tính thứ Sáu → thứ Tư là 3 ngày làm việc; Item Manager không có tên: xem được, `co_the_duyet` là False; Sales User: `PermissionError`.
- [ ] **Step 2:** Chạy. Expected: FAIL. **Step 3:** Viết Python và Page. **Step 4:** Chạy test này và `test_matrix_data`. Expected: PASS.
- [ ] **Step 5:** Viết JS theo phác thảo ở báo cáo mục 3.4: bộ lọc, chọn nhiều dòng để `phan_loai` cùng lúc, hai cột ERP và VIMDA với trường lệch tô màu, nút theo loại việc. Mọi giá trị chèn vào HTML đi qua `frappe.utils.escape_html`. Mặt hàng lỗi trong lô hiện lý do từng cái.
- [ ] **Step 6:** Build, mở `/app/hang-cho-duyet-tbyt`, phân loại một mặt hàng và ba mặt hàng cùng lúc. Expected: dòng biến mất khỏi danh sách, trạng thái trên Item đổi.
- [ ] **Step 7:** Commit `feat(tbyt): màn hình hàng chờ duyệt`

---

## Task 11: Form mặt hàng, bản dịch, tài liệu

**Files:** Modify `public/js/tbyt/item.js`, `translations/vi.csv`, `translations/ja.csv`, `docs/TONG_QUAN_SO_VOI_ERPNEXT.md`; Create `docs/tbyt/LUU_Y_QUAN_TRONG.md`, `tbyt/tests/test_ban_dich_kiem_soat.py`

**Interfaces — Consumes:** `duyet.*`, `co_mua_ban.dat_co_tay`, `cai_dat.la_nguoi_duyet`.

- [ ] **Step 1:** Test: mọi chuỗi trong `_()` và `__()` của các file mới, cùng nhãn trường, tên DocType mới, có trong `vi.csv` và `ja.csv`. Chạy. Expected: FAIL, in danh sách thiếu.
- [ ] **Step 2:** Thêm bản dịch theo bảng thuật ngữ đã chốt. Câu bắt buộc đúng chữ: `Sửa trường này sẽ tắt mua bán mặt hàng đến khi duyệt lại. Tiếp tục?` Chạy. Expected: PASS.
- [ ] **Step 3:** Sửa `item.js`: bỏ gợi ý cờ y tế theo nhóm hàng; nhãn trạng thái ở đầu form; hỏi xác nhận trước khi lưu khi mặt hàng đang Đủ điều kiện hoặc Không phải TBYT và trường then chốt đổi (chỉ khi đang kiểm soát); bảng lịch sử; nút cho người duyệt (Mở lại phân loại, Tra lại số cũ, Đặt cờ tay). `is_purchase_item`, `is_sales_item` chỉ đọc khi đang kiểm soát.
- [ ] **Step 4:** Build, thử trên trình duyệt: tạo mặt hàng ở form đầy đủ và ở form nhập nhanh khi chưa chọn ô phân loại. Expected: cả hai không cho lưu, chọn xong lưu được.
- [ ] **Step 5:** Viết `LUU_Y_QUAN_TRONG.md`: không đặt Ngày chạy trước khi xong 4 đợt; nâng ERPNext phải xem lại mã băm `validate_item_type`; việc chưa làm và thuộc đợt nào; cách tắt khẩn cấp (xóa trống Ngày chạy).
- [ ] **Step 6:** Commit `feat(tbyt): form mặt hàng, bản dịch và tài liệu kiểm soát`

---

## Task 12: Nghiệm thu đợt 1

- [ ] **Step 1:** `pre-commit run --all-files`. Expected: Passed.
- [ ] **Step 2:** `bench --site miyano run-tests --app miyano_erp`, so với kết quả trước Task 1. Expected: không có bài nào mới hỏng.
- [ ] **Step 3:** `bench --site miyano execute miyano_erp.module_defs.bao_cao`. Expected: không có mục mới ở `thieu`, `sai_app`, `trung`, `*_mat_file`.
- [ ] **Step 4:** Trên trình duyệt, đặt Ngày chạy = hôm nay rồi đi hết ví dụ ở báo cáo mục 3.2 (kết quả VIMDA tạo bằng `ghi_ket_qua_tra` trong `bench console`), cả nhánh "Không" và "Chưa rõ". Xong thì xóa trống Ngày chạy. Expected: cờ của mọi mặt hàng trở về như trước.
- [ ] **Step 5:** User đồng ý thì push và mở PR vào `develop`. Expected: `Server (cai-dat)`, `Server (toan-bo)`, `Server (rbac)` bản v15 và `Frappe Linter` xanh. Đây là chỗ duy nhất kiểm được v15.

---

# Đợt 2. VIMDA (Task 13–22)

Phạm vi: FR-05, 06, 07, 11, 12. Đợt này không gửi email và chưa tạo Yêu cầu NCC (đợt 3).

## Quyết định thiết kế đợt 2

| # | Quyết định | Lý do |
|---|---|---|
| 12 | Tra một lần cho mỗi **số**, rồi ghi kết quả riêng cho từng mặt hàng dùng số đó | Ít yêu cầu lên cổng; kết luận khác nhau theo mã hàng |
| 13 | Tác vụ tra chạy cả khi chưa đến Ngày chạy, điều khiển bằng công tắc `TBYT Settings.bat_tra_vimda` (mặc định tắt) | Phải tra và duyệt xong trước Ngày chạy; máy dev, CI không tự gọi cổng |
| 14 | Mọi tác vụ dùng chung một khoá `filelock("tbyt_vimda", is_global=False)`, không lấy được thì bỏ lượt | SRS mục 8: không chạy chồng; giữ đúng 1 yêu cầu mỗi 2 giây |
| 15 | Trang thiếu bảng kết quả là lỗi (`LoiVimda`), chỉ câu báo không có dữ liệu của cổng mới là "không thấy" | Tránh tắt nhầm mặt hàng khi cổng hỏng |
| 16 | Chứng từ người dùng đã nhập tay không bị tệp tải từ VIMDA thay thế. Bản do hệ thống tải mà nội dung đổi thì tạo bản mới, khai `thay_the_cho` | Không mất dữ liệu đã nhập; giữ được bản cũ |
| 17 | ERP để trống cơ sở sản xuất thì ghi chú "ERP chưa có", không hạ mức kết luận | Hàng cũ chưa có ô này; TC-17, TC-20 vẫn là Khớp |
| 18 | Kết quả tra lại không cần người duyệt lưu `quyet_dinh = "Tự động"`, không vào hàng chờ đối chiếu | T11 đã có cờ cần duyệt lại để người duyệt xem |
| 19 | Ô cũ `tinh_trang_ho_so` ẩn đi, giữ dữ liệu; thay bằng `tbyt_chi_bao_chung_tu` (Đủ / Thiếu) | SRS mục 5.1 |

## Cấu trúc file đợt 2

| File | Việc |
|---|---|
| `tbyt/vimda/ket_noi.py` | Phiên HTTP: chứng chỉ, giãn cách, thử lại |
| `tbyt/vimda/chung_chi/globalsign_gcc_r46_ov_tls_ca_2025.pem` | Chứng chỉ trung gian công khai |
| `tbyt/vimda/doc_trang.py` | HTML thành dữ liệu (hàm thuần) |
| `tbyt/vimda/phu_luc.py` | Tệp phụ lục thành các dòng (hàm thuần) |
| `tbyt/vimda/tra_so.py` | Tra trọn một số, trả `HoSo` |
| `tbyt/so_khop.py` | So mặt hàng với `HoSo` (hàm thuần) |
| `tbyt/luu_ho_so.py` | Lưu tệp, mã băm, chứng từ |
| `tbyt/tac_vu_vimda.py` | Tác vụ hàng giờ, hằng đêm |
| `tbyt/tests/vimda_mau/` | Hồ sơ mẫu đã lưu |

---

## Task 13: Bản thử với cổng VIMDA (điểm dừng)

Phần khó chắc chắn nhất của cả tính năng, vì cổng không có API. Kết quả của task này là dữ liệu mẫu và một báo cáo, không phải code sản phẩm. Cách gọi đã biết (tài liệu 04): GET trang Kết quả dịch vụ công với tham số portlet `tthcId`, `keyword`, `tenTTBYT`, `delta`, `cur` kèm session cookie; ô `keyword` chỉ tìm theo số và mã hồ sơ.

**Files:** Create `tbyt/tests/vimda_mau/<ma_mau>/{danh_sach.html,chi_tiet.html,mong_doi.json,…}`, `tbyt/tests/vimda_mau/{thu_hoi.html,thieu_bang.html,khong_co_du_lieu.html}`, `docs/tbyt/ket-qua-ban-thu-vimda.md`. Script thử để ngoài repo.

- [ ] **Step 1:** Tải chứng chỉ trung gian GlobalSign GCC R46 OV TLS CA 2025 từ địa chỉ phát hành ghi trong chứng chỉ của cổng (AIA), kiểm nó nối được tới gốc GlobalSign có trong `certifi`, ghi dấu vân tay SHA-256 vào báo cáo. Expected: gọi cổng thành công khi **không** tắt kiểm chứng chỉ.
- [ ] **Step 2:** Lấy và lưu 12 hồ sơ ở phụ lục tài liệu 04, giãn cách 2 giây: trang danh sách, trang chi tiết, tệp đính kèm; thêm 260002566/PCBB-HN (TC-12), một trang Văn bản thu hồi có mã hồ sơ thật, một lần tra không có dữ liệu, một trang thiếu bảng (cắt bảng khỏi trang thật nếu không gặp).
- [ ] **Step 3:** Tìm `tthcId` của thủ tục công bố đủ điều kiện mua bán (số CBMB), lưu một kết quả mẫu cho Task 28.
- [ ] **Step 4:** Trước khi đưa vào repo: xóa tên, điện thoại, email cá nhân trong HTML; tệp trên 200 KB chỉ lưu phần chữ đã trích. `mong_doi.json` ghi theo bảng phụ lục tài liệu 04: `so`, `loai`, `trang_thai`, `ten`, `chung_loai`, `ma`, `chu_so_huu`, `co_so_san_xuat`, `vi_tri_phu_luc`, `anh_scan`.
- [ ] **Step 5:** Thử `pypdf` trên các phụ lục có chữ. Đạt khi trích được đủ mã sản phẩm hoặc chủng loại của mọi mẫu không phải ảnh scan. Không đạt thì đề xuất thêm `pdfplumber` vào `pyproject.toml` (v16 có sẵn, v15 thì không) và nêu trong báo cáo.
- [ ] **Step 6:** Viết báo cáo: địa chỉ và tham số đúng, ô nào ở đâu trên trang, câu báo không có dữ liệu, vị trí phụ lục của 12 mẫu, tỷ lệ lỗi, thời gian một số. **Dừng, gửi user duyệt trước khi sang Task 14.**
- [ ] **Step 7:** Commit `test(tbyt): hồ sơ mẫu và kết quả bản thử VIMDA`

---

## Task 14: Kết nối VIMDA

**Files:** Create `tbyt/vimda/{__init__,ket_noi}.py`, `tbyt/vimda/chung_chi/…pem`, `tbyt/tests/test_vimda_ket_noi.py`

**Interfaces — Produces:** `class LoiVimda(Exception)`; `class PhienVimda` dùng với `with`: `lay_trang(url: str, tham_so: dict | None = None, *, kiem: Callable[[str], None] | None = None) -> str`, `lay_tep(url: str) -> bytes`. Hằng `GIAN_CACH = 2.0`, `SO_LAN_THU = 3`, `CHO_DAU = 1.0`.

Luật: chứng chỉ nạp qua `ssl.create_default_context(cafile=certifi.where())` rồi `load_verify_locations`, gắn vào `requests` bằng một `HTTPAdapter`; lần thử lại chờ 1, 2 giây (cộng với giãn cách); lỗi mạng, mã khác 200 hoặc `kiem` ném `LoiVimda` đều được thử lại; hết ba lần thì ném `LoiVimda`. `lay_tep` chỉ nhận địa chỉ cùng tên miền với cổng, tối đa 50 MB. User-Agent chung chung, không có tên hay email của ai.

- [ ] **Step 1: Viết test hỏng** (thay `requests` và `time.sleep` bằng bản giả)

```python
def test_gian_cach_hai_giay(self):      # 3 lần gọi liên tiếp -> hai lần chờ, mỗi lần đủ 2.0 giây
def test_thu_lai_roi_duoc(self):        # lỗi, lỗi, được -> trả nội dung; đúng 3 lần gọi
def test_ba_lan_loi(self):              # TC-16: LoiVimda, không gọi lần thứ tư
def test_trang_thieu_bang_cung_thu_lai(self):   # kiem ném LoiVimda 2 lần rồi thôi -> thành công
def test_khong_tat_kiem_chung_chi(self):        # verify không bao giờ là False
def test_tep_khac_ten_mien_bi_tu_choi(self):    # LoiVimda, không gọi mạng
```

- [ ] **Step 2:** Chạy. Expected: FAIL. **Step 3:** Viết code. **Step 4:** Chạy. Expected: PASS.
- [ ] **Step 5:** Commit `feat(tbyt): kết nối cổng VIMDA`

---

## Task 15: Đọc trang và tra trọn một số (FR-05)

**Files:** Create `tbyt/vimda/doc_trang.py`, `tbyt/vimda/tra_so.py`, `tbyt/tests/test_vimda_tra_so.py`

**Interfaces — Consumes:** `PhienVimda`; `so_luu_hanh.chuan_hoa_so`, `loai_theo_so`. **Produces** (dataclass):
- `DongHoSo(so, ma_ho_so, ten, doanh_nghiep, trang_thai, lan_cap_nhat: int, url_chi_tiet)`
- `ChiTiet(ten, chung_loai: list[str], ma: list[str], quy_cach, co_so_san_xuat, chu_so_huu, chu_so_huu_so, loai, ngay_cap, tep: list[TepVimda])`; `TepVimda(nhan, url)`
- `HoSo(so, tim_thay: bool, trang_thai, bi_thu_hoi: bool, ma_ho_so, url, chi_tiet: ChiTiet | None, ban_truoc: list[DongHoSo], goi_y: list[DongHoSo], html_chi_tiet)`
- `doc_trang.doc_danh_sach(html) -> list[DongHoSo]`, `doc_thu_hoi(html) -> set[str]`, `doc_chi_tiet(html) -> ChiTiet`: thiếu bảng thì ném `LoiVimda`; đúng câu báo không có dữ liệu thì trả rỗng
- `tra_so.phan_so(so: str) -> str` (9 chữ số đầu với A, B; 7 với C, D), `tra_so.tra(phien, so: str, *, ten: str | None = None, doanh_nghiep: str | None = None) -> HoSo`

Luật chọn dòng: `chuan_hoa_so(dong.so) == chuan_hoa_so(so)`, tức đúng cả hậu tố; nhiều bản "Đã cập nhật lần n" thì lấy `lan_cap_nhat` lớn nhất, các bản kia vào `ban_truoc`. Không thấy: tra lại đúng một lần bằng số đã chuẩn hóa, rồi tra theo tên và doanh nghiệp để điền `goi_y`. `goi_y` không bao giờ được dùng làm kết quả.

- [ ] **Step 1: Viết test hỏng** (phiên giả đọc `vimda_mau/`)

```python
def test_dung_hau_to(self):          # TC-12: 260002566/PCBB-HN -> hàm tháo lắp; -HCM -> banh vết mổ
def test_ban_cap_nhat_moi_nhat(self):  # TC-13: 2402699ĐKLH/BYT-HTTB: lan_cap_nhat 2, len(ban_truoc) >= 1, loai "D"
def test_so_dang_cu(self):           # TC-15: tim_thay False; ô keyword được gọi đúng hai lần
def test_trang_hong_khong_phai_khong_thay(self):   # thieu_bang.html, trang đăng nhập -> LoiVimda
def test_khong_co_du_lieu(self):     # khong_co_du_lieu.html -> []
def test_thu_hoi(self):              # mã hồ sơ có trong thu_hoi.html -> bi_thu_hoi True
def test_muoi_hai_ho_so(self):       # TC-61: cả 12 khớp mong_doi.json: trạng thái, loại, không thu hồi
```

- [ ] **Step 2:** Chạy. Expected: FAIL. **Step 3:** Viết code theo báo cáo Task 13. **Step 4:** Chạy. Expected: PASS.
- [ ] **Step 5:** Commit `feat(tbyt): tra số lưu hành trên VIMDA`

---

## Task 16: Đọc phụ lục

**Files:** Create `tbyt/vimda/phu_luc.py`, `tbyt/tests/test_vimda_phu_luc.py`

**Interfaces — Produces:** `DongPhuLuc(thu_tu: int, ten, chung_loai, ma, quy_cach, co_so_san_xuat, nguyen_van)`; `PhuLuc(dong: list[DongPhuLuc], vi_tri: str, can_doc_file_goc: bool)`; `doc_phu_luc(chi_tiet: ChiTiet, tep: dict[str, bytes]) -> PhuLuc`

`vi_tri` là một trong: `Văn bản đề nghị`, `File kết quả`, `File riêng`, `Ảnh scan`. Thứ tự tìm: file nhãn "Theo phụ lục", bảng kê trong file kết quả, văn bản đề nghị. Trang PDF có dưới 20 ký tự chữ là ảnh scan. File kết quả là ảnh scan, hoặc văn bản chỉ ghi "Theo phụ lục" mà không có file đọc được: lấy những gì có ở văn bản đề nghị và đặt `can_doc_file_goc = True`. Ô mã chứa nhiều mã tách bằng `;`, `,` hoặc xuống dòng thì tách thành nhiều dòng, dòng nào giữ cơ sở sản xuất của dòng đó.

- [ ] **Step 1: Viết test hỏng**

```python
def test_vi_tri_muoi_hai_mau(self):    # TC-61: vi_tri và can_doc_file_goc đúng mong_doi.json
def test_anh_scan(self):               # TC-14: 2602598ĐKLH: có dòng SP-8800 từ văn bản đề nghị, can_doc_file_goc True
def test_co_so_san_xuat_theo_dong(self):   # 260002566/PCBB-HCM: dòng ML-0051 -> Sunoptic; các dòng khác -> TeDan
def test_nhieu_ma_mot_o(self):         # 2402699: có đủ sáu mã 9-ITV…
def test_pdf_hong(self):               # tệp không mở được -> can_doc_file_goc True, không ném lỗi
```

- [ ] **Step 2:** Chạy. Expected: FAIL. **Step 3:** Viết code. **Step 4:** Chạy. Expected: PASS.
- [ ] **Step 5:** Commit `feat(tbyt): đọc phụ lục hồ sơ VIMDA`

---

## Task 17: So khớp mặt hàng (FR-06)

**Files:** Create `tbyt/so_khop.py`, `tbyt/tests/test_so_khop.py`

**Interfaces — Consumes:** `HoSo`, `PhuLuc`. **Produces:** `KetLuan(ket_luan: str, truong_lech: list[dict], dong: DongPhuLuc | None)`; `so_khop(mat_hang: dict, ho_so: HoSo, phu_luc: PhuLuc) -> KetLuan`; `khoa_dong(dong: dict) -> str` (mã đã bỏ ký tự phân cách, không có mã thì chủng loại, không có nữa thì tên). `mat_hang` có các khoá `ma`, `model`, `ten`, `chu_so_huu`, `co_so_san_xuat`, `loai`, `nhom`. Mỗi phần tử `truong_lech`: `{"truong", "erp", "vimda", "ghi_chu"}`.

Luật, dừng ở dòng đầu tiên đúng:

| # | Điều kiện | Kết luận |
|---|---|---|
| 1 | Không tìm thấy số | Không tìm thấy |
| 2 | Bị thu hồi, hoặc trạng thái khác "Còn hiệu lực" | Hết hiệu lực hoặc Đã thu hồi |
| 3 | Chủ sở hữu khác | Không khớp |
| 4 | Mã hoặc model trùng đúng một dòng (không phân biệt hoa thường, khoảng trắng), cơ sở sản xuất đúng hoặc ERP để trống | Khớp |
| 5 | Như 4 nhưng khác cơ sở sản xuất **của dòng đó** | Khớp một phần |
| 6 | Bỏ mọi ký tự không phải chữ, số thì trùng, hoặc chuỗi này chứa chuỗi kia với phần ngắn từ 5 ký tự | Khớp một phần |
| 7 | Hồ sơ không ghi mã; ít nhất 60% từ trong tên mặt hàng có trong tên và chủng loại của hồ sơ | Khớp một phần |
| 8 | `nhom` là "Phụ kiện theo máy chủ" | Khớp một phần |
| 9 | `can_doc_file_goc` | Khớp một phần, ghi chú "chưa đọc được phụ lục" |
| 10 | Còn lại | Không khớp |

Khi hồ sơ có mã mà mã mặt hàng khác, model trùng không cứu được (FR-06 điểm 4). Chủ sở hữu so sau khi bỏ dấu, tên nước trong ngoặc và đuôi pháp nhân (`Co., Ltd.`, `Inc.`, `GmbH`, `Corp.`…); tên này là tập con từ của tên kia thì coi là trùng. Lệch loại A/B/C/D chỉ ghi vào `truong_lech`, không đổi kết luận.

- [ ] **Step 1: Viết test hỏng** (dùng hồ sơ mẫu)

```python
def test_theo_srs(self):
    for ma, model, csh, so, mong_doi in (
        (None, "SP-8800", "AMPALL", "2602598ĐKLH/HTTB-ĐKKD", KL_KHOP),            # TC-17
        ("ITV05F180", None, "Abbott Medical", "2402699ĐKLH/BYT-HTTB", KL_MOT_PHAN),   # TC-18
        ("07P6001", None, "Abbott GmbH", "2503740ĐKLH/HTTB-ĐKKD", KL_KHOP),       # TC-20
        ("07P6099", None, "Abbott GmbH", "2503740ĐKLH/HTTB-ĐKKD", KL_KHONG_KHOP), # TC-20
    ): ...
def test_khac_co_so_san_xuat(self):    # TC-19: ML-0051, ERP ghi TeDan -> một phần; truong_lech có Sunoptic
def test_khong_ghi_ma(self):           # TC-21: giấy điện tim khổ 3 cần -> một phần
def test_chu_so_huu_khac(self):        # đúng mã, khác chủ -> Không khớp
def test_phu_kien_ngoai_phu_luc(self): # một phần, dong is None
def test_anh_scan_khong_thay_ma(self): # một phần, ghi chú chưa đọc được
def test_erp_trong_co_so_san_xuat(self):   # vẫn Khớp, có ghi chú
def test_lech_loai(self):              # ERP C, VIMDA D -> có trong truong_lech, kết luận không đổi
```

- [ ] **Step 2:** Chạy. Expected: FAIL. **Step 3:** Viết code. **Step 4:** Chạy. Expected: PASS.
- [ ] **Step 5:** Commit `feat(tbyt): so khớp mặt hàng với hồ sơ VIMDA`

---

## Task 18: Lưu bằng chứng và hồ sơ (FR-07 điểm 1, 4)

**Files:** Create `tbyt/luu_ho_so.py`, `tbyt/tests/test_luu_ho_so.py`; Modify `tbyt_regulatory_document.{json,py}` (thêm `url_nguon` Data, `sha256` Data, `tu_vimda` Check, đều read_only), `tbyt_vimda_check.json` (thêm `du_lieu` Code JSON, `vi_tri_phu_luc` Data, `goi_y` Code JSON), `tbyt/expiry.py`, `tbyt/constants.py`

**Interfaces — Produces:** `luu_ho_so.luu_tep(so_luu_hanh: str, ho_so: HoSo, tep: dict[str, bytes]) -> list[str]` (tên các TBYT Regulatory Document), `luu_ho_so.luu_trang(so_luu_hanh: str, ho_so: HoSo) -> str` (URL bản tải trang chi tiết, lưu riêng tư), `luu_ho_so.ma_chung_tu(nhan: str) -> str | None`

`ma_chung_tu` ánh xạ nhãn tệp trên cổng sang `document_key` của danh mục 23 loại theo bảng nhãn lập ở Task 13; nhãn không nhận ra thì tệp chỉ gắn vào bản ghi Số lưu hành. Tệp đi qua `folders.place_file` như hiện nay. Cùng SHA-256 với bản đang hiệu lực: không tạo thêm. Có bản nhập tay đang hiệu lực: gắn tệp vào bản ghi Số lưu hành, không tạo chứng từ. `ngay_cap` lấy của hồ sơ, không có thời hạn thì tích Vô thời hạn.

Năm loại không tính hạn (`KHONG_TINH_HAN` trong `constants.py`): `iso_13485_nha_san_xuat`, `cfs_giay_luu_hanh`, `giay_uy_quyen_csh`, `uy_quyen_nhap_khau`, `giay_xac_nhan_bao_hanh` [GIẢ ĐỊNH với loại cuối: cùng nhóm giấy tờ đi kèm]. `compute_document_status` nhận thêm `document_type=None`; thuộc nhóm này thì luôn "Còn hiệu lực" (trừ bản đã thay thế). CE, FDA không có trong danh mục 23 loại nên không cần xử lý.

- [ ] **Step 1: Viết test hỏng**

```python
def test_luu_dung_ten_va_ma_bam(self):   # TC-22: short_code đúng; sha256 == hashlib.sha256(noi_dung); is_private; url_nguon
def test_chay_hai_lan_khong_nhan_doi(self):
def test_noi_dung_doi_thi_thay_the(self):    # bản cũ is_active 0, còn nguyên tệp
def test_khong_de_ban_nhap_tay(self):
def test_iso_qua_han_khong_canh_bao(self):   # TC-23: trạng thái chứng từ và trạng thái kiểm soát không đổi
```

- [ ] **Step 2:** Chạy. Expected: FAIL. **Step 3:** Viết code. **Step 4:** `migrate`, chạy cùng `test_expiry`, `test_folders`, `test_duplicate`. Expected: PASS.
- [ ] **Step 5:** Commit `feat(tbyt): lưu hồ sơ và mã băm từ VIMDA`

---

## Task 19: Chỉ báo đủ, thiếu chứng từ (FR-07 điểm 2, 3)

**Files:** Modify `tbyt/setup.py`, `tbyt/resolver.py`, `tbyt/status.py`, `tbyt/refresh.py`, `tbyt/custom/item.json`, `tbyt/report/tinh_trang_ho_so_tbyt/*`, `public/js/tbyt/item.js`, `tbyt_marketing_authorization.py`, `patches.txt`; Create `tbyt/patches/{__init__,sua_ma_tran_chung_tu}.py`, `tbyt/tests/test_chi_bao_chung_tu.py`

**Interfaces — Produces:** Item: `tbyt_chi_bao_chung_tu` Select `\nĐủ\nThiếu` (read_only, no_copy); `status.chi_bao_chung_tu(item_code: str) -> str | None`; `get_condition_context(authorization, item=None)` thêm khoá `la_ivd`

Luật: CO, CQ từ BB xuống TH ở cả bốn loại; điều kiện mới `giay_phep_nhap_khau` và `uy_quyen_nhap_khau`: `hang_nhap_khau`; `danh_gia_chat_luong_ivd`: `la_ivd`. Dòng TH có điều kiện mà điều kiện sai thì không hiện. Patch chỉ sửa đúng năm loại này và chỉ khi mức, điều kiện còn nguyên giá trị cũ, vì site có thể đã chỉnh tay. Site cài mới lấy từ `setup.py`. Chỉ báo không ảnh hưởng trạng thái kiểm soát.

- [ ] **Step 1: Viết test hỏng**

```python
def test_co_cq_khong_tinh(self):         # TC-22: loại C đủ giấy bắt buộc, chưa có CO, CQ -> "Đủ"
def test_dieu_kien_hang_nhap_khau_va_ivd(self):   # GPNK, UQNK, IVD chỉ hiện khi đúng điều kiện
def test_patch_khong_de_chinh_sua_tay(self):
def test_thieu_giay_van_kich_hoat_duoc(self):     # thiếu HDSD, duyet_doi_chieu Đồng ý -> Đủ điều kiện
```

- [ ] **Step 2:** Chạy. Expected: FAIL. **Step 3:** Viết code; báo cáo cũ và bảng trên form đọc chỉ báo mới. **Step 4:** `migrate`, chạy `test_resolver`, `test_status`, `test_tbyt_setup`, test của báo cáo; sửa những bài khẳng định mức cũ của CO, CQ và nêu SRS QĐ-05 trong commit. Expected: PASS.
- [ ] **Step 5:** Commit `feat(tbyt): chỉ báo đủ thiếu chứng từ theo ma trận mới`

---

## Task 20: Tra mặt hàng mới (tác vụ mỗi giờ)

**Files:** Create `tbyt/tac_vu_vimda.py`, `tbyt/tests/test_tac_vu_vimda.py`; Modify `tbyt_settings.json` (`bat_tra_vimda` Check, mặc định 0), `doi_chieu.py`, `hooks.py` (cron `0 8-17 * * 1-5`)

**Interfaces — Consumes:** `tra_so.tra`, `doc_phu_luc`, `so_khop`, `luu_ho_so`, `doi_chieu.ghi_ket_qua_tra`. **Produces:** `tra_hang_moi() -> None` (điểm vào của cron, chỉ `enqueue` queue `long`), `chay_hang_moi() -> dict` (`da_tra`, `loi`), `tra_mot_so(phien, so_luu_hanh: str) -> tuple[HoSo, PhuLuc]`, `mat_hang_so_khop(item_code: str) -> dict`

Chọn mặt hàng: "TBYT, chờ tra VIMDA", không disabled, chưa có kết quả đang chờ duyệt cho đúng số hiện tại. Gom theo số. Ngày không làm việc thì bỏ lượt. Mỗi số một giao dịch: lỗi ở số nào thì rollback số đó, ghi Error Log, đi tiếp số sau. Trước khi ghi, khoá Item và so lại số lưu hành; đã đổi thì bỏ kết quả. Đã từ 17:30 thì dừng.

- [ ] **Step 1: Viết test hỏng** (phiên giả)

```python
def test_tra_va_vao_hang_cho(self):      # Chờ tra -> có 1 VIMDA Check đúng kết luận, vẫn Chờ tra, tbyt_ngay_tra hôm nay
def test_hai_mat_hang_mot_so(self):      # cổng được hỏi một lần, hai bản ghi với kết luận riêng
def test_khong_thay_ve_cho_ncc(self):    # TC-15, 36: T07
def test_so_nghi_dinh_36(self):          # TC-36: 2100277ĐKLH/BYT-TB-CT -> kết luận Khớp hoặc một phần, duyệt được
def test_vimda_loi(self):                # TC-16: không có bản ghi mới, trạng thái và ngày tra giữ nguyên, số khác vẫn được tra
def test_doi_so_giua_chung(self):        # đổi số trong lúc tra -> không ghi kết quả của số cũ
def test_tat_cong_tac_thi_khong_goi_mang(self):
def test_khong_chay_chong(self):         # khoá đang bị giữ -> bỏ lượt, không lỗi
```

- [ ] **Step 2:** Chạy. Expected: FAIL. **Step 3:** Viết code. **Step 4:** Chạy. Expected: PASS.
- [ ] **Step 5:** Commit `feat(tbyt): tác vụ tra VIMDA cho mặt hàng mới`

---

## Task 21: Tra lại 30 ngày và số có thời hạn (FR-11, FR-12)

**Files:** Modify `tac_vu_vimda.py`, `doi_chieu.py`, `tbyt/expiry.py`, `tbyt_marketing_authorization.{json,py}` (thêm `loai_co_thoi_han`), `hooks.py` (cron `0 22 * * *`); Create `tbyt/tests/test_tra_lai.py`

**Interfaces — Consumes:** `doi_chieu.xu_ly_tra_lai`, `khoa_dong`. **Produces:** `tra_lai_dinh_ky() -> None` (cron, `enqueue` queue `long`, `timeout=28800`), `chay_tra_lai(ngay=None) -> dict` (`so_da_tra`, `chuyen`: danh sách `(item_code, ma_chuyen)`, `loi`), `doi_chieu.khac_lan_truoc(cu: dict, moi: dict) -> list[str]`, `expiry.het_han_so_luu_hanh(ngay=None) -> list[str]`

Luật:
- Số đến hạn: có mặt hàng Đủ điều kiện với `tbyt_ngay_tra` + 30 ≤ hôm nay. Từ 06:00 thì dừng, phần còn lại để đêm sau.
- `con_trong_phu_luc`: `khoa_dong` của dòng đã duyệt (kết quả gần nhất có `quyet_dinh = "Đồng ý"` cho đúng mặt hàng và số) có trong phụ lục mới. Không có dòng đã duyệt (phụ kiện, hồ sơ không ghi mã), hoặc lần này `can_doc_file_goc`: coi là còn.
- `khac_lan_truoc` so chủ sở hữu số, chủ sở hữu thiết bị, cơ sở sản xuất, tên, tập khoá phụ lục với lần tra thành công trước, sau khi chuẩn hóa.
- Không tìm thấy: theo câu 1 ở Phần 0. Lần đầu không ghi ngày tra.
- `loai_co_thoi_han` Select: `\nSố cấp khẩn cấp\nGiấy chứng nhận sản xuất trong nước (cũ)\nSố IVD cấp từ 2020`. `khong_thoi_han` mặc định 1; bỏ tích thì bắt buộc chọn loại và ngày hết hạn. Bản ghi cũ chỉ bị kiểm khi hai ô này thay đổi.
- `het_han_so_luu_hanh`: số Còn hiệu lực có `ngay_het_han <= hôm nay` thì thành Hết hiệu lực **qua `doc.save()`**, để `khi_so_luu_hanh_doi` chạy T09. `update_document_status` hiện ghi thẳng DB và so `<`; thay đoạn đó bằng hàm này.

- [ ] **Step 1: Viết test hỏng**

```python
def test_dung_30_ngay(self):          # TC-30: tra 2026-11-01, đêm 2026-12-01 được tra lại; đêm 2026-11-30 thì không
def test_thu_hoi(self):               # TC-31: T09, cờ 0, PO và SO không đổi
def test_doi_chu_so_huu(self):        # TC-32: T11, cờ 1, cần duyệt lại 1
def test_mat_khoi_phu_luc(self):      # TC-33: T12, cờ 0
def test_khop_mot_phan_khong_bi_tat_lai(self):   # ITV05F180 duyệt với dòng 9-ITV05F180/60, hồ sơ không đổi -> None
def test_vimda_loi_31_ngay(self):     # TC-34: vẫn Đủ điều kiện; canh_bao PO 2027-01-01 có "qua_30_ngay"
def test_khong_thay_hai_lan(self):    # lần 1 không đổi; lần 2 cờ cần duyệt lại; số …NK/BYT-TB-CT -> T09 ngay
def test_so_co_thoi_han(self):        # TC-35 phần 2: hết hạn 2027-01-30 -> đêm 2027-01-30 Tạm ngưng, có dòng log T09
def test_bo_vo_thoi_han_phai_co_loai_va_ngay(self):
def test_scan_khong_lam_mat_dong(self):    # lần tra lại gặp ảnh scan -> không T12
```

- [ ] **Step 2:** Chạy. Expected: FAIL. **Step 3:** Viết code. **Step 4:** Chạy cùng `test_expiry_job`, `test_doi_chieu`. Expected: PASS.
- [ ] **Step 5:** Commit `feat(tbyt): tra lại VIMDA 30 ngày và số có thời hạn`

---

## Task 22: Màn hình duyệt với dữ liệu thật, nghiệm thu đợt 2

**Files:** Modify `page/hang_cho_duyet_tbyt/*`, `public/js/tbyt/item.js`, `docs/tbyt/LUU_Y_QUAN_TRONG.md`

- [ ] **Step 1:** Test `lay_chi_tiet` trả thêm: dòng phụ lục khớp, `vi_tri_phu_luc`, `can_doc_file_goc`, link cổng, link tệp phụ lục, `goi_y` khi không tìm thấy, và khác biệt so với lần trước khi có cờ cần duyệt lại. Chạy. Expected: FAIL.
- [ ] **Step 2:** Viết Python và JS: tô trường lệch, nhãn "Cần đọc file gốc", nút mở tệp; tab TBYT trên Item có lịch sử tra. Chạy. Expected: PASS.
- [ ] **Step 3:** User đồng ý thì bật `bat_tra_vimda` trên site `miyano`, tra thật 12 số của phụ lục tài liệu 04 bằng `chay_hang_moi`. Expected (TC-61): cả 12 Còn hiệu lực, không thu hồi, loại và vị trí phụ lục đúng bảng. Xong thì tắt công tắc.
- [ ] **Step 4:** Đo: 12 số mất bao lâu, suy ra 450 số (150 × 3, NFR-01) có xong trước 06:00 không. Ghi vào `LUU_Y_QUAN_TRONG.md`, cùng cách cập nhật hồ sơ mẫu khi cổng đổi giao diện.
- [ ] **Step 5:** `pre-commit run --all-files`, `run-tests --app miyano_erp`, `bao_cao`; user đồng ý thì mở PR vào `develop`. Expected: như Task 12.

---

# Đợt 3. NCC và email (Task 23–30)

Phạm vi: FR-09, 17, 18, 19 và phần NCC còn lại của FR-08, FR-14, FR-15.

## Quyết định thiết kế đợt 3

| # | Quyết định | Lý do |
|---|---|---|
| 20 | Người nhận mặc định là ô `TBYT Settings.nguoi_nhan_mac_dinh` (đặt là Xuân), không ghi cứng trong code | Đổi người không phải sửa code |
| 21 | Nhóm hàng chưa có người phụ trách thì lấy của nhóm cha gần nhất, hết cây mới đến người mặc định | Đỡ phải khai từng nhóm con [GIẢ ĐỊNH] |
| 22 | Công tắc `TBYT Settings.bat_email` (mặc định tắt) chặn mọi email nội bộ của tính năng; nút Gửi Yêu cầu NCC không phụ thuộc công tắc | Không dội thư khi đang phân loại hàng cũ |
| 23 | Mỗi mặt hàng có tối đa một Yêu cầu NCC ở Nháp; lý do mới được ghi thêm vào nháp đó | Tránh nháp trùng |
| 24 | Nháp tạo được khi mặt hàng chưa có NCC mặc định; bắt buộc có NCC và email lúc Gửi | T04 xảy ra ngay lúc tạo mặt hàng |
| 25 | "Đã có bản cam kết" = có tệp **và** ngày ký | QĐ-03 |
| 26 | Nhập Phụ lục NCC không tự tạo nhà sản xuất và không thay số đang gắn trên mặt hàng | QĐ-07; danh mục nhà sản xuất do người quản lý |

---

## Task 23: Người phụ trách và khung gửi email (FR-18)

**Files:** Create `tbyt/doctype/tbyt_item_group_owner/`, `tbyt/thu.py`, `tbyt/tests/test_nguoi_phu_trach.py`; Modify `tbyt_settings.json` (`nguoi_nhan_mac_dinh` Link User, `bat_email` Check mặc định 0), ma trận

**DocType TBYT Item Group Owner** (tên bản ghi = nhóm hàng): `item_group` Link, reqd, unique; `nguoi_chinh` Link User, reqd; `du_phong` Link User. `track_changes: 1`. Đọc: Item Manager; ghi: Item Manager **và** `la_nguoi_duyet()` (kiểm ở `validate`, `on_trash`).

**Interfaces — Produces:** `thu.nguoi_nhan(item_group: str) -> dict` (`{"to": str | None, "cc": list[str]}`), `thu.gui(to: list[str], tieu_de: str, noi_dung: str, *, cc=None, tham_chieu: tuple[str, str] | None = None) -> bool`, `thu.bang_html(cot: list[str], dong: list[list]) -> str`, `thu.email_nguoi_duyet() -> list[str]`

`gui` dùng `frappe.sendmail`, vào hàng đợi trong cùng giao dịch; `bat_email` tắt hoặc không còn người nhận thì trả False. Người dùng disabled bị bỏ; `nguoi_chinh` disabled thì gửi `du_phong`, không có thì người mặc định.

- [ ] **Step 1: Viết test hỏng**

```python
def test_nhom_chua_co_nguoi(self):    # TC-53: to == người mặc định
def test_du_phong_nhan_ban_sao(self): # TC-53: to chính, cc dự phòng
def test_lay_theo_nhom_cha(self):
def test_nguoi_chinh_da_nghi(self):
def test_tat_cong_tac(self):          # không có Email Queue mới
def test_quyen_sua(self):             # Item Manager không có tên -> PermissionError
def test_bang_html_thoat_ky_tu(self): # tên hàng có <script> -> được escape
```

- [ ] **Step 2:** Chạy. Expected: FAIL. **Step 3:** Viết code. **Step 4:** `migrate`, chạy cùng `test_matrix_data`. Expected: PASS.
- [ ] **Step 5:** Commit `feat(tbyt): người phụ trách theo nhóm hàng và khung email`

---

## Task 24: Hồ sơ NCC, hồ sơ Miyano, cảnh báo trên PO (FR-17 điểm 1, 4, 5; FR-14 điểm 2.3, 2.4)

**Files:** Create `tbyt/custom/{supplier,company}.json`, `tbyt/ho_so_ncc.py`, `tbyt/tests/test_ho_so_ncc.py`; Modify `don_hang.py`, `public/js/tbyt/don_hang.js`

**Trường Supplier** (tab "Hồ sơ TBYT"): `tbyt_cam_ket_tep` Attach, `tbyt_cam_ket_ngay_ky` Date, `tbyt_cam_ket_nguoi_ky` Data, `tbyt_cam_ket_phien_ban` Data; `tbyt_so_cbmb` Data, `tbyt_ngay_cbmb` Date, `tbyt_cbmb_trang_thai` Select `\nCòn hiệu lực\nKhông còn hiệu lực` read_only, `tbyt_cbmb_ngay_tra` Date read_only; `tbyt_lien_he_ten`, `tbyt_lien_he_dien_thoai`, `tbyt_lien_he_email` Data; `tbyt_chuoi_phan_phoi` Attach. **Company:** `tbyt_so_cbmb` Data, `tbyt_ngay_cbmb` Date, `tbyt_tep_cbmb` Attach. Không có ô nào để lưu mật khẩu NCC (NFR-09).

**Interfaces — Produces:** `ho_so_ncc.co_cam_ket(supplier: str) -> bool`, `ho_so_ncc.cbmb_dat(supplier: str) -> bool` (có số và trạng thái khác "Không còn hiệu lực"). `don_hang.canh_bao(item, loai_don, ngay=None, ncc=None)` thêm `"chua_cam_ket"`, `"cbmb"` (chỉ PO, chỉ mặt hàng TBYT); `thong_tin_dong` nhận thêm `supplier=None`

`"cbmb"` khi loại B, C, D, không có `tbyt_hang_hoa_thong_thuong`, và `cbmb_dat` sai. Đổi NCC trên PO thì vẽ lại chấm ở mọi dòng.

- [ ] **Step 1: Viết test hỏng**

```python
def test_chua_cam_ket(self):          # TC-41: có cảnh báo, submit được, có dòng nhật ký
def test_co_tep_thieu_ngay_ky(self):  # vẫn là chưa cam kết
def test_cbmb(self):                  # TC-42: loại C cảnh báo; loại B có cờ hàng hóa thông thường thì không; loại A thì không
def test_khong_xet_tren_so(self):
def test_khong_phai_tbyt_khong_canh_bao(self):
```

- [ ] **Step 2:** Chạy. Expected: FAIL. **Step 3:** Viết code. **Step 4:** `migrate`, build, chạy cùng `test_canh_bao`. Expected: PASS.
- [ ] **Step 5:** Commit `feat(tbyt): hồ sơ nhà cung cấp và cảnh báo trên đơn mua`

---

## Task 25: Nhập Phụ lục danh mục TBYT của NCC (FR-17 điểm 2)

**Files:** Create `tbyt/doctype/{tbyt_supplier_catalogue,tbyt_supplier_catalogue_item}/`, `tbyt/nhap_phu_luc.py`, `tbyt/tests/test_nhap_phu_luc.py`; Modify ma trận

**DocType TBYT Supplier Catalogue:** `supplier` Link reqd, `tep` Attach reqd, `ngay` Date, `dong` Table. **Bảng con:** 10 cột của mẫu tài liệu 03 (`stt`, `ten`, `model`, `ma_san_pham`, `quy_cach`, `chu_so_huu`, `co_so_san_xuat`, `loai`, `so_luu_hanh`, `chu_so_huu_so`) và `mat_hang` Link Item, `ket_qua` Select `Đã ghép\nCần xử lý\nĐã xử lý`, `ghi_chu`. Quyền: IM, IC tạo và sửa.

**Interfaces — Produces:** `doc_file(noi_dung: bytes) -> list[dict]` (hàm thuần; tìm dòng tiêu đề theo tên cột, thiếu cột thì `ValidationError` nêu tên cột), whitelist `ghep(catalogue: str) -> dict` (`da_ghep`, `can_xu_ly`)

Ghép theo mã sản phẩm: `Item.default_manufacturer_part_no` hoặc `Item Supplier.supplier_part_no` của đúng NCC. Đúng một mặt hàng mới ghép. Ghép được, mặt hàng là TBYT và chưa có số: tìm bản ghi số theo số đã chuẩn hóa, chưa có thì tạo ở "Đang đăng ký", gắn vào mặt hàng (T08). Thành "Cần xử lý" kèm lý do khi: không thấy mã; nhiều mặt hàng cùng mã; số sai định dạng; chưa có nhà sản xuất tên đó; mặt hàng đang gắn số khác; mặt hàng Chưa phân loại hoặc Không phải TBYT.

- [ ] **Step 1: Viết test hỏng**

```python
def test_ghep_va_dong_thieu(self):    # TC-51: 3 dòng, 1 mã lạ -> 2 "Đã ghép", 1 "Cần xử lý"
def test_gan_so_chuyen_cho_tra(self): # mặt hàng Chờ NCC -> Chờ tra, log T08
def test_hai_dong_chung_so(self):     # chỉ một bản ghi Số lưu hành
def test_khong_thay_so_dang_gan(self):
def test_file_thieu_cot(self):
def test_chay_lai_khong_nhan_doi(self):
```

- [ ] **Step 2:** Chạy. Expected: FAIL. **Step 3:** Viết code. **Step 4:** `migrate`, chạy cùng `test_matrix_data`. Expected: PASS.
- [ ] **Step 5:** Commit `feat(tbyt): nhập phụ lục danh mục thiết bị y tế của nhà cung cấp`

---

## Task 26: Yêu cầu NCC bổ sung (FR-09)

**Files:** Create `tbyt/doctype/tbyt_supplier_request/`, `tbyt/yeu_cau_ncc.py`, `tbyt/tests/test_yeu_cau_ncc.py`; Modify `trang_thai.py`, `don_hang.py`, `public/js/tbyt/item.js`, ma trận

**DocType TBYT Supplier Request** (`YC-NCC-.####`, `track_changes: 1`): `supplier` Link; `mat_hang` Link Item reqd; `so_khai` Data; `ket_luan`; `truong_lech` Code JSON; `link_bang_chung`; `viec_can_lam` Text; `cau_hoi`; `trang_thai` Select `Nháp\nĐã gửi\nĐã phản hồi\nĐóng\nHủy` read_only; `ngay_gui`, `han_phan_hoi` Date read_only; `email_nhan`; `nguoi_phu_trach` Link User. Quyền: IM, IC tạo, sửa; PU, PM đọc. Thêm vào `ignore_links_on_delete`.

**Interfaces — Produces:** `tao_nhap(item_code: str, ma_chuyen: str, *, ly_do=None, cau_hoi=None, ket_qua: str | None = None) -> str`, `noi_dung_goi_y(item_code, ket_qua) -> str`, whitelist `gui(name: str) -> None`, `dong(name, ly_do)`, `huy(name, ly_do)`, `khi_co_so_moi(item_code) -> None`, `dang_mo(item_code) -> dict | None`

`trang_thai.chuyen` gọi `tao_nhap` cho T04, T05, T07, T09, T12, T15 và `khi_co_so_moi` cho T08, T13. Chuyển trạng thái của yêu cầu: Nháp → Đã gửi, Hủy; Đã gửi → Đã phản hồi, Đóng, Hủy; Đã phản hồi → Đóng; đường khác ném `ValidationError`. `gui` cần `supplier` và email (`tbyt_lien_he_email`, sửa được trên yêu cầu), gửi `frappe.sendmail` từ hộp thư công ty, đặt `han_phan_hoi = cong_ngay_lam_viec(hôm nay, 5)`.

`noi_dung_goi_y` chọn theo bảng "Nguyên nhân thường gặp" của tài liệu 04, dừng ở dòng đầu đúng: số có dạng GPNK hoặc số CBMB → khai nhầm loại giấy; số dạng …NK/BYT-TB-CT → số cũ, cần số mới; không thấy nhưng `goi_y` có cùng phần số khác hậu tố → sai hậu tố, xin bản công bố gốc; không thấy → kiểm lại định dạng; lệch cơ sở sản xuất → xác nhận cơ sở sản xuất theo dòng phụ lục; mã, model không có trong phụ lục → cập nhật hồ sơ hoặc cung cấp số khác; bị thu hồi, hết hiệu lực → cung cấp số mới; chưa có số → cung cấp số lưu hành có phụ lục chứa mã sản phẩm.

Thông báo FR-15 cho Chờ NCC khi có yêu cầu đang mở, đúng chữ: `Mặt hàng {0} đang ở trạng thái TBYT, chờ NCC bổ sung; đang chờ NCC {1} cung cấp số lưu hành có phụ lục chứa mã sản phẩm (Yêu cầu {2}, hạn {3}).` Yêu cầu còn Nháp thì bỏ phần hạn.

- [ ] **Step 1: Viết test hỏng**

```python
def test_tao_mat_hang_co_chua_so(self):   # TC-01: có nháp
def test_can_them_thong_tin(self):        # TC-08: nháp có cau_hoi, trạng thái vẫn Chưa phân loại
def test_khong_dong_y(self):              # TC-25: truong_lech của nháp có mã sản phẩm
def test_vong_doi(self):                  # TC-27: gửi 2026-12-21 -> hạn 2026-12-28; nhập số mới -> Đã phản hồi, Chờ tra
def test_ngay_le(self):                   # có ngày nghỉ trong Holiday List -> hạn lùi một ngày
def test_khong_tu_gui(self):              # tạo nháp không sinh Email Queue
def test_thieu_email_khong_gui_duoc(self):
def test_mot_nhap_moi_mat_hang(self):     # ba lần T07 liên tiếp -> một Nháp
def test_thong_bao_tren_po(self):         # TC-44: có NCC, số yêu cầu, hạn
def test_noi_dung_theo_nguyen_nhan(self): # sáu nguyên nhân, mỗi cái một mẫu
```

- [ ] **Step 2:** Chạy. Expected: FAIL. **Step 3:** Viết code. **Step 4:** `migrate`, chạy lại toàn bộ `miyano_erp.tbyt.tests.*`. Expected: PASS.
- [ ] **Step 5:** Commit `feat(tbyt): yêu cầu nhà cung cấp bổ sung`

---

## Task 27: Email ngay và email gộp theo lượt tra (FR-19, SRS mục 7)

**Files:** Create `tbyt/thu_su_kien.py`, `tbyt/tests/test_thu_su_kien.py`; Modify `trang_thai.py`, `tac_vu_vimda.py`

**Interfaces — Consumes:** `thu.*`, `cai_dat.don_dang_mo`, `yeu_cau_ncc.dang_mo`, kết quả `chay_tra_lai`. **Produces:** `gui_mot_mat_hang(item_code: str, ma: str, tu: str, den: str, ly_do: str, link: str | None) -> bool` (T09, T12), `gui_tong_hop(ngay, dong: list[dict]) -> int` (số email đã gửi)

- Email một mặt hàng đủ 5 phần ở SRS mục 7; tiêu đề `[SLH-TBYT] <Sự kiện> – <Mã mặt hàng> – <Số lưu hành>`. Gọi từ `chuyen`, nên T09 do thu hồi, do hết hạn hay do sửa bản ghi số đều có thư.
- Email gộp cuối lượt đêm: tiêu đề `[SLH-TBYT] Tổng hợp lượt tra ngày <dd/mm/yyyy> – <Nhóm hàng>`, một email mỗi nhóm hàng; gồm T11, mặt hàng quá 30 ngày chưa tra được, số có thời hạn còn đúng 30 ngày, và số CBMB (Task 28). Có dòng T11 thì gửi thêm ba người duyệt. Không có gì thì không gửi.
- Một đơn chỉ liệt kê một lần dù nhiều dòng cùng mặt hàng.
- Mặt hàng quá 30 ngày chỉ báo ở đêm đầu tiên vượt hạn, sau đó mỗi thứ Hai [GIẢ ĐỊNH, tránh thư lặp mỗi đêm].

- [ ] **Step 1: Viết test hỏng**

```python
def test_tam_ngung_liet_ke_don(self):   # TC-31, 46: thư có số PO nháp và SO đang mở, mỗi đơn một lần
def test_t12_gui_ngay(self):            # TC-33
def test_gop_theo_nhom(self):           # TC-54: 1 Tạm ngưng + 3 T11 cùng nhóm -> đúng 2 email
def test_t11_gui_ca_nguoi_duyet(self):  # TC-32
def test_con_30_ngay(self):             # TC-35 phần 1: hết hạn 2027-01-30, lượt 2026-12-31 -> có; 2027-01-01 -> không
def test_du_nam_phan_noi_dung(self):
def test_tat_email_van_chuyen_trang_thai(self):
```

- [ ] **Step 2:** Chạy. Expected: FAIL. **Step 3:** Viết code. **Step 4:** Chạy cùng `test_tra_lai`. Expected: PASS.
- [ ] **Step 5:** Commit `feat(tbyt): email khi trạng thái thay đổi`

---

## Task 28: Tra số CBMB của NCC (FR-17 điểm 3)

**Files:** Modify `ho_so_ncc.py`, `tac_vu_vimda.py`, `vimda/tra_so.py`, `hooks.py` (khoá `Supplier`); Create `tbyt/tests/test_cbmb.py`

**Interfaces — Produces:** `tra_so.tra_cbmb(phien, so: str) -> DongHoSo | None`, `ho_so_ncc.tra_cbmb(phien, supplier: str) -> str | None`, `ho_so_ncc.den_han(ngay) -> list[str]`

Chạy trong lượt đêm, sau các số lưu hành: NCC có số mà chưa tra lần nào, hoặc `tbyt_cbmb_ngay_tra` + 30 ≤ hôm nay. Không tìm thấy hoặc không còn hiệu lực → "Không còn hiệu lực", vào email gộp của các nhóm hàng có mặt hàng TBYT nhận NCC này làm mặc định. Đổi số trên NCC thì xóa kết quả tra cũ. Cổng lỗi thì giữ nguyên.

- [ ] **Step 1: Viết test hỏng**

```python
def test_het_hieu_luc(self):       # TC-52: có dòng trong email gộp; trạng thái mặt hàng của NCC không đổi
def test_doi_so_xoa_ket_qua_cu(self):
def test_loi_cong_giu_nguyen(self):
def test_den_han_30_ngay(self):
```

- [ ] **Step 2:** Chạy. Expected: FAIL. **Step 3:** Viết code. **Step 4:** Chạy. Expected: PASS.
- [ ] **Step 5:** Commit `feat(tbyt): tra số công bố đủ điều kiện mua bán của nhà cung cấp`

---

## Task 29: Email tổng hợp 08:00

**Files:** Create `tbyt/thu_hang_ngay.py`, `tbyt/tests/test_thu_hang_ngay.py`; Modify `hooks.py` (thêm vào khoá cron `0 8 * * *` có sẵn)

**Interfaces — Consumes:** `lay_danh_sach` của Task 10 (tách phần truy vấn thành `hang_cho() -> list[dict]` không kiểm quyền để dùng chung), `so_ngay_lam_viec`. **Produces:** `gui_hang_ngay(ngay=None) -> None`

Ngày không làm việc thì thoát. Người duyệt nhận **một** email: số việc theo bốn loại, bảng việc quá 2 ngày làm việc đứng đầu, link tới Hàng chờ duyệt; bảng tối đa 50 dòng, còn lại ghi số lượng. Yêu cầu NCC Đã gửi có `han_phan_hoi` < hôm nay: một email cho mỗi `nguoi_phu_trach`, trống thì người tạo mặt hàng, không nữa thì người mặc định. Không có việc thì không gửi.

- [ ] **Step 1: Viết test hỏng**

```python
def test_qua_hai_ngay_lam_viec(self):   # TC-55
def test_nhac_yeu_cau_qua_han(self):    # TC-27: hạn 2026-12-28 -> 2026-12-28 không gửi, 2026-12-29 gửi
def test_thu_bay_va_ngay_le(self):      # không gửi
def test_khong_co_viec(self):           # không gửi
```

- [ ] **Step 2:** Chạy. Expected: FAIL. **Step 3:** Viết code. **Step 4:** Chạy. Expected: PASS.
- [ ] **Step 5:** Commit `feat(tbyt): email tổng hợp hằng ngày cho người duyệt`

---

## Task 30: Nghiệm thu đợt 3

- [ ] **Step 1:** Bản dịch: chạy `test_ban_dich_kiem_soat` trên toàn bộ file mới. Expected: PASS.
- [ ] **Step 2:** Trên trình duyệt (site đang `mute_emails`, thư chỉ nằm ở Email Queue): tạo mặt hàng "Có" chưa số → sửa nháp → Gửi → nhập số mới. Expected: đúng TC-27, thư đọc được, link mở đúng.
- [ ] **Step 3:** Cập nhật `LUU_Y_QUAN_TRONG.md`: hai công tắc, bảng người phụ trách, lịch các tác vụ.
- [ ] **Step 4:** `pre-commit run --all-files`, `run-tests --app miyano_erp`, `bao_cao`; user đồng ý thì mở PR vào `develop`. Expected: như Task 12.

---

# Đợt 4. Nhập hàng, hồ sơ, báo cáo, chuyển dữ liệu (Task 31–38)

Phạm vi: FR-16, 20, 21, 22; SRS mục 10.

## Quyết định thiết kế đợt 4

| # | Quyết định | Lý do |
|---|---|---|
| 27 | Ô "Nhóm kiểm tra nhập hàng" trống được coi là Vật tư tiêu hao | Tài liệu 04: mặc định khi không phải thiết bị |
| 28 | CO, CQ của lần nhập đính ở bảng chứng từ trên Phiếu nhập, có cột số lô/serial | Một nơi để kiểm; không bắt người giao nhận mở bản ghi khác |
| 29 | Dòng RUO chèn bằng sự kiện `before_print`, chỉ đổi tên hàng trong bộ nhớ lúc in | Chạy với mọi mẫu in đang dùng mà không sửa mẫu nào trên site; bốn mẫu đang bật đều in `item_name` |
| 30 | File ZIP tạo ở tác vụ nền, lưu riêng tư, gắn vào Item hoặc SO, tự xóa sau 7 ngày | Đơn nhiều mặt hàng có thể quá giới hạn thời gian và bộ nhớ của một lượt tải |
| 31 | Kết quả kiểm tra khi duyệt phiếu ghi thành một bản ghi chỉ thêm | FR-23 |
| 32 | Chỉ người duyệt chạy được công cụ nhập quyết định; người duyệt ghi trong file cũng phải có tên trong cài đặt | Không đi vòng quyền duyệt |

---

## Task 31: Nhóm kiểm tra nhập hàng và danh sách chứng từ trên PO

**Files:** Modify `tbyt/custom/{item,item_group}.json`, `trang_thai.py`, `duyet.py`, ma trận, `hooks.py`; Create `tbyt/custom/{purchase_order,purchase_receipt}.json`, `tbyt/doctype/tbyt_required_document/`, `tbyt/nhap_hang.py`, `tbyt/tests/test_nhom_nhap_hang.py`

**Trường:** Item và Item Group `tbyt_nhom_nhap_hang` Select `\nThiết bị\nVật tư tiêu hao`. PO và PR: Table `tbyt_chung_tu_can` → bảng con TBYT Required Document: `loai_chung_tu` Link TBYT Document Type reqd; `mat_hang` Link Item (trống = mọi mặt hàng TBYT trên phiếu); `so_lo_serial` Data; `tep` Attach.

**Interfaces — Produces:** whitelist `duyet.dat_nhom_nhap_hang(item_code: str, nhom: str)`; `phan_loai` nhận thêm `nhom_nhap_hang=None`; `nhap_hang.nhom(item: dict) -> str`; móc `nhap_hang.dien_chung_tu_can(doc, method=None)` (cuối `before_validate` của Purchase Receipt)

Tạo mặt hàng: trống thì lấy của nhóm hàng. Sau đó chỉ người duyệt sửa (trường hệ thống ở Task 4). `dien_chung_tu_can`: phiếu mới, bảng còn trống thì gộp danh sách của mọi PO nguồn, bỏ dòng trùng (loại, mặt hàng), không mang tệp sang; bảng đã có dòng thì không đụng.

- [ ] **Step 1: Viết test hỏng**

```python
def test_mac_dinh_theo_nhom_hang(self):    # TC-50: "Thiết bị"; is_fixed_asset == 0; is_stock_item == 1
def test_chi_nguoi_duyet_sua(self):
def test_po_sang_pr(self):                 # make_purchase_receipt rồi insert -> đủ danh sách
def test_pr_tu_hai_po_gop_va_bo_trung(self):
def test_giao_nhan_xoa_bot_khong_bi_dien_lai(self):   # xóa 1 dòng, lưu lại -> không quay lại
```

- [ ] **Step 2:** Chạy. Expected: FAIL. **Step 3:** Viết code. **Step 4:** `migrate`, chạy cùng `test_trang_thai`, `test_matrix_data`. Expected: PASS.
- [ ] **Step 5:** Commit `feat(tbyt): nhóm kiểm tra nhập hàng và chứng từ cần có`

---

## Task 32: Kiểm tra trên Phiếu nhập hàng (FR-16)

**Files:** Modify `tbyt/custom/purchase_receipt.json`, `nhap_hang.py`, `hooks.py`, ma trận; Create `tbyt/custom/purchase_receipt_item.json`, `tbyt/doctype/tbyt_receipt_check/`, `public/js/tbyt/purchase_receipt.js`, `tbyt/tests/test_nhap_hang.py`

**Trường:** Purchase Receipt Item `tbyt_model` Data; mã nhà sản xuất dùng `manufacturer_part_no` có sẵn. Purchase Receipt `tbyt_ket_qua_kiem` Select `\nĐủ\nThiếu – chấp nhận\nLệch – chấp nhận`, `tbyt_ly_do_kiem` Small Text. **TBYT Receipt Check** (chỉ thêm): `phieu_nhap`, `ket_qua`, `ly_do`, `chi_tiet` Code JSON, `nguoi`, `thoi_diem`.

**Interfaces — Produces:** `nhap_hang.kiem_phieu(doc) -> list[dict]` (`dong`, `mat_hang`, `muc`: `chan`/`thieu`/`lech`, `noi_dung`), `nhap_hang.serial_va_lo(dong) -> tuple[list[str], list[str]]` (đọc `serial_no`, `batch_no` và Serial and Batch Bundle), móc `canh_bao_phieu` (`validate`), `chan_khi_duyet` (**đầu** `before_submit`), `ghi_ket_qua` (`on_submit`)

| Nhóm | Kiểm | Mức |
|---|---|---|
| Thiết bị | Mặt hàng đã bật serial mà dòng thiếu serial | chặn |
| Thiết bị | Mặt hàng chưa bật serial (câu 3 ở Phần 0) | thiếu |
| Thiết bị | `tbyt_model`, `manufacturer_part_no` trống khi mặt hàng có giá trị / khác mặt hàng | thiếu / lệch |
| Vật tư | Mặt hàng đã bật lô mà dòng thiếu số lô, hoặc lô chưa có hạn dùng | chặn |
| Vật tư | Mặt hàng chưa bật lô | thiếu |
| Vật tư | `manufacturer_part_no` trống khi mặt hàng có giá trị / khác mặt hàng | thiếu / lệch |
| Cả hai | Chứng từ trong danh sách chưa có `tep` | thiếu |

Chỉ kiểm khi đang kiểm soát, chỉ dòng có mặt hàng TBYT, bỏ phiếu trả hàng. Có mục thiếu hoặc lệch thì kết quả "Đủ" hoặc trống không duyệt được; kết quả khác "Đủ" bắt buộc lý do. Không có mục nào thì tự điền "Đủ". So mã, model không phân biệt hoa thường và khoảng trắng. Kho có quản lý vị trí: số lô đến từ phiếu nhập lô (Batch Entry) như hiện nay, phần kiểm này không thêm đường nhập lô mới.

- [ ] **Step 1: Viết test hỏng**

```python
def test_thieu_serial(self):        # TC-47: không submit được
def test_lech_model(self):          # TC-48: thiếu lý do -> ValidationError; có lý do -> submit, 1 Receipt Check
def test_thieu_lo_va_thieu_co(self):   # TC-49
def test_lo_chua_co_han_dung(self):    # chặn
def test_mat_hang_chua_bat_serial(self):   # "thiếu", ghi lý do thì submit được
def test_serial_trong_bundle(self):    # dòng dùng Serial and Batch Bundle -> đọc được
def test_phieu_tra_hang_bo_qua(self):
def test_chua_kich_hoat_nhu_cu(self):
def test_ket_qua_khong_sua_duoc(self):   # ChiThem
```

- [ ] **Step 2:** Chạy. Expected: FAIL. **Step 3:** Viết code. **Step 4:** Chạy cùng `miyano_erp.warehouse_operations.tests.*`, `miyano_erp.contract_management.tests.*`. Expected: PASS.
- [ ] **Step 5:** Viết `purchase_receipt.js` theo SRS 6.5: bảng chứng từ, cảnh báo theo dòng, ô kết quả. Build, thử trên trình duyệt với TC-48, TC-49. Expected: đúng mô tả, console không lỗi.
- [ ] **Step 6:** Commit `feat(tbyt): kiểm tra chứng từ trên phiếu nhập hàng`

---

## Task 33: Dòng RUO khi in (FR-20)

**Files:** Create `tbyt/in_an.py`, `tbyt/tests/test_in_ruo.py`; Modify `hooks.py` (khoá Delivery Note, Sales Invoice: `before_print`)

**Interfaces — Produces:** móc `them_dong_ruo(doc, method=None, settings=None)`

Thêm `<br><i>Chỉ dùng cho nghiên cứu (RUO)</i>` vào `item_name` của dòng có mặt hàng `tbyt_ruo = 1`; gọi hai lần không thêm hai dòng. Cảnh báo trên SO đã có ở Task 9.

- [ ] **Step 1: Viết test hỏng**

```python
def test_hai_mau_in(self):       # TC-56: frappe.get_print của DN và SI, với mọi mẫu đang bật, có đúng một dòng RUO
def test_hang_thuong(self):      # không có dòng RUO
def test_khong_ghi_vao_db(self): # in xong, item_name trong DB không đổi
```

- [ ] **Step 2:** Chạy. Expected: FAIL. **Step 3:** Viết code. **Step 4:** Chạy cùng `test_mau_in_va_noi_day` và test hóa đơn điện tử. Expected: PASS; hóa đơn gửi sang Fast không mang dòng RUO.
- [ ] **Step 5:** Commit `feat(tbyt): in dòng RUO trên phiếu giao và hóa đơn`

---

## Task 34: Xuất hồ sơ truy vết (FR-21)

**Files:** Create `tbyt/xuat_ho_so.py`, `tbyt/templates/ho_so_truy_vet.html`, `tbyt/tests/test_xuat_ho_so.py`; Modify `public/js/tbyt/{item,don_hang}.js`, `co_mua_ban.tac_vu_hang_dem`

**Interfaces — Produces:** whitelist `xuat(doctype: str, name: str) -> str` (mã tác vụ; `doctype` chỉ nhận Item, Sales Order), `dong_goi(mat_hang: list[str], *, company: str | None = None) -> bytes`, `xoa_file_cu(ngay=None) -> int`

Cấu trúc ZIP: `<mã hàng>/tom_tat.pdf`, `<mã hàng>/<tên tệp gốc>`, `SHA256SUMS.txt` ở gốc; theo SO thêm `Miyano/` có số CBMB và tệp. PDF gồm: thông tin mặt hàng, số lưu hành, lịch sử phân loại, lịch sử tra, người duyệt và thời điểm, cờ tay, lịch sử trạng thái. Quyền: người duyệt, hoặc Sales User/Sales Manager có quyền đọc chứng từ đó; tệp lấy qua máy chủ nên Bán hàng không cần quyền đọc từng File. Tên tệp trong ZIP đi qua `slugify`. Tệp gốc bị mất trên đĩa thì ghi vào `SHA256SUMS.txt` là thiếu, không làm hỏng cả gói. Xong thì báo qua `Notification Log` kèm link.

- [ ] **Step 1: Viết test hỏng**

```python
def test_theo_mat_hang(self):    # TC-57: 2 lần tra đều có trong PDF; SHA-256 tính lại từ ZIP khớp danh sách
def test_theo_don_ban(self):     # TC-57: 3 thư mục mặt hàng, có CBMB Miyano; mặt hàng Không phải TBYT không có
def test_quyen(self):            # Stock User -> PermissionError; Sales User được
def test_tep_goc_mat(self):
def test_xoa_sau_7_ngay(self):   # chỉ xóa ZIP do tính năng tạo
```

- [ ] **Step 2:** Chạy (bài PDF cần wkhtmltopdf và web server). Expected: FAIL. **Step 3:** Viết code. **Step 4:** Chạy. Expected: PASS.
- [ ] **Step 5:** Commit `feat(tbyt): xuất hồ sơ truy vết`

---

## Task 35: Báo cáo (FR-22)

**Files:** Create `tbyt/report/{mat_hang_theo_trang_thai_tbyt,yeu_cau_ncc_bo_sung,ho_so_ncc_tbyt}/`, `tbyt/tests/test_bao_cao_kiem_soat.py`; Modify `reports_ui.json`

| Báo cáo | Cột chính | Lọc |
|---|---|---|
| Mặt hàng theo trạng thái kiểm soát | mã, tên, nhóm, trạng thái, số, ngày tra, số ngày, cần duyệt lại, cờ tay và hạn, chỉ báo chứng từ | trạng thái, nhóm hàng, quá 30 ngày, cần duyệt lại, cờ tay hết hạn trong 30 ngày |
| Yêu cầu NCC bổ sung | số, NCC, mặt hàng, trạng thái, ngày gửi, hạn, số ngày quá | trạng thái, NCC, quá hạn |
| Hồ sơ NCC | NCC, cam kết, ngày ký, số CBMB, trạng thái, ngày tra | chưa cam kết, CBMB không đạt |

Đủ, thiếu hồ sơ theo loại A–D đã có ở báo cáo "Tình trạng hồ sơ TBYT", sửa ở Task 19. Quyền: IM, IC, PM, SM; thêm PU cho hai báo cáo NCC.

- [ ] **Step 1:** Test: TC-58 (mặt hàng 31 ngày có, 30 ngày không); quá hạn tính theo ngày; NCC có tệp thiếu ngày ký là chưa cam kết; người không có quyền bị chặn. Chạy. Expected: FAIL.
- [ ] **Step 2:** Viết ba Script Report. Chạy cùng `test_matrix_data`. Expected: PASS.
- [ ] **Step 3:** Commit `feat(tbyt): báo cáo kiểm soát số lưu hành`

---

## Task 36: Nhập quyết định đã có và làm sạch dữ liệu (SRS mục 10, điểm 1–4)

**Files:** Create `tbyt/chuyen_du_lieu.py`, `tbyt/doctype/tbyt_decision_import/`, `tbyt/tests/test_chuyen_du_lieu.py`; Modify `tbyt_classification.json` (`nguon` Data, `nguoi_nhap` Link User), `duyet.py`, ma trận

**Interfaces — Produces:** `doc_bang(noi_dung: bytes) -> list[dict]`; whitelist `kiem_thu(name: str) -> dict` (không ghi gì), `nhap(name: str) -> dict` (`xong`, `bo_qua`, `loi`); `chay_tra_so_ton(gioi_han: int = 100) -> dict`

Cột file: Mã hàng, Kết luận, Nhóm, Loại, Máy chủ, Nhóm kiểm tra nhập hàng, Lý do, Người duyệt (email), Ngày duyệt. Khung file chốt với Xuân khi có Master list; ánh xạ tên cột nằm ở một hằng. `nhap` dùng lại luật của `phan_loai`, mỗi dòng một savepoint; `nguoi`, `thoi_diem` lấy từ file, `nguoi_nhap` là người chạy. Mặt hàng đã phân loại: bỏ qua, có ghi. Ngày duyệt ở tương lai: lỗi. Chạy lại cùng file không tạo bản ghi trùng. Trên 100 dòng thì chạy nền.

`chay_tra_so_ton`: tra các bản ghi số "Đang đăng ký" không còn mặt hàng nào Chờ tra, cập nhật trạng thái, loại, ngày cấp theo VIMDA; ghi báo cáo sửa gì, từ giá trị nào. Số có mặt hàng Chờ tra thì đi đường duyệt bình thường (T06), nên 97 bản ghi và 9 bản ghi sai loại được sửa theo một trong hai đường. 38 dòng cần NCC làm rõ (Vietmed 24, Á Châu 8, MPV 3, Thiên An 3) có nháp Yêu cầu NCC tự sinh khi nhập, vì kết luận là TBYT và chưa có số đạt.

- [ ] **Step 1: Viết test hỏng**

```python
def test_kiem_thu_khong_ghi(self):
def test_nhap(self):                 # Không phải TBYT -> T02; TBYT có số -> Chờ tra; TBYT chưa số -> Chờ NCC + nháp
def test_nguoi_duyet_trong_file_khong_hop_le(self):   # nằm trong "loi", dòng khác vẫn xong
def test_chay_lai(self):             # lần hai: xong 0, bo_qua đủ
def test_so_ton(self):               # "Đang đăng ký" -> "Còn hiệu lực"; loại B khai sai -> theo VIMDA; cổng lỗi -> giữ
```

- [ ] **Step 2:** Chạy. Expected: FAIL. **Step 3:** Viết code. **Step 4:** Chạy. Expected: PASS.
- [ ] **Step 5:** Commit `feat(tbyt): nhập quyết định phân loại và làm sạch số lưu hành`

---

## Task 37: Sẵn sàng cho Ngày chạy (SRS mục 10 điểm 2, 5, 6; FR-15 điểm 4; FR-16 điểm 7)

**Files:** Create `tbyt/report/san_sang_ngay_chay_tbyt/`, `tbyt/tests/test_san_sang.py`; Modify `cai_dat.py`, `tbyt_settings.js`, `reports_ui.json`

**Interfaces — Produces:** `cai_dat.nhom_uu_tien(item_code: str) -> str` (`a`: có PO, SO đang mở; `b`: có giao dịch kho hoặc PO, SO trong 6 tháng; `c`: còn lại), `cai_dat.san_sang(ngay=None) -> dict` (mỗi nhóm: `tong`, `da_xong`, `phan_tram`), `cai_dat.gui_danh_sach_don(ngay) -> int`

Báo cáo liệt kê mặt hàng chưa xong theo nhóm (a), (b), (c), và phần thứ hai: mặt hàng TBYT đã có giao dịch mà chưa bật serial hoặc lô. "Đã xong" = Không phải TBYT, Đủ điều kiện, hoặc có cờ tay còn hạn. Trước khi lưu Ngày chạy, `tbyt_settings.js` hiện thêm phần trăm nhóm (a), (b); dưới 100% thì cảnh báo rõ, không cấm. Kích hoạt xong thì gửi người phụ trách từng nhóm hàng danh sách PO, SO đang mở có mặt hàng chưa duyệt.

- [ ] **Step 1:** Test: ba nhóm chia đúng; mặt hàng Chờ NCC tính là chưa xong; danh sách serial/lô chỉ gồm mặt hàng đã có giao dịch; `kich_hoat` gửi mỗi người một email, tắt `bat_email` thì không gửi nhưng vẫn kích hoạt. Chạy. Expected: FAIL.
- [ ] **Step 2:** Viết code. Chạy cùng `test_ngay_chay`. Expected: PASS.
- [ ] **Step 3:** Commit `feat(tbyt): báo cáo sẵn sàng cho ngày chạy`

---

## Task 38: Nghiệm thu cả tính năng

- [ ] **Step 1:** Lập bảng 65 ca còn hiệu lực (TC-01 đến TC-69, trừ TC-03, 04, 06, 60) trong `docs/tbyt/nghiem-thu-kiem-soat-so-luu-hanh.md`: ca, bài test hoặc bước thử tay, kết quả. Expected: không ca nào trống.
- [ ] **Step 2:** `pre-commit run --all-files`, `run-tests --app miyano_erp`, `bao_cao`. Expected: không có lỗi mới.
- [ ] **Step 3:** Trên site `miyano`: đặt Ngày chạy = hôm nay, đi trọn vòng đời một thiết bị và một vật tư từ tạo mặt hàng đến PO, Phiếu nhập, SO, xuất hồ sơ; giả lập thu hồi; rồi xóa trống Ngày chạy. Expected: cờ mua bán trở về như trước.
- [ ] **Step 4:** Đo NFR-05 (chỉ báo trên dòng đơn dưới 1 giây với đơn 50 dòng) và NFR-03 (theo số đo ở Task 22). Ghi kết quả.
- [ ] **Step 5:** Viết `docs/tbyt/huong-dan-ngay-chay.md` cho người chạy production: thứ tự cài, đặt người duyệt và người nhận mặc định, bật hai công tắc, nhập Master list, đọc báo cáo sẵn sàng, đặt Ngày chạy, kiểm sau khi bật, cách lùi. Production có thêm việc diễn tập trên bản sao và chạy `bao_cao` trước/sau do user làm.
- [ ] **Step 6:** User đồng ý thì mở PR vào `develop`. Expected: như Task 12.

---

# Phụ lục. Yêu cầu nào làm ở task nào

| FR | Task | FR | Task |
|---|---|---|---|
| FR-01 | 1, 4, 11 | FR-13 | 3, 6, 7 |
| FR-02 | Đã bỏ | FR-14 | 9, 24 |
| FR-03 | 5, 10, 31 | FR-15 | 7, 8, 9, 26, 37 |
| FR-04 | 2, 21 | FR-16 | 31, 32, 37 |
| FR-05 | 13, 14, 15, 16, 20 | FR-17 | 24, 25, 28 |
| FR-06 | 17 | FR-18 | 23 |
| FR-07 | 18, 19 | FR-19 | 27, 29 |
| FR-08 | 6, 10, 22 | FR-20 | 9, 33 |
| FR-09 | 26, 29 | FR-21 | 34 |
| FR-10 | 4, 11 | FR-22 | 19, 35 |
| FR-11 | 6, 21, 28 | FR-23 | 1, 32 |
| FR-12 | 21, 27 | SRS mục 10 | 36, 37 |

| Ca kiểm thử | Task | Ca kiểm thử | Task |
|---|---|---|---|
| TC-01 | 4, 26 | TC-35 | 21, 27 |
| TC-02 | 4 | TC-36 | 20 |
| TC-05 | 5 | TC-37 | 3, 8 |
| TC-07 | 5 | TC-38 | 3, 6 |
| TC-08 | 5, 26 | TC-39, TC-40, TC-43 | 9 |
| TC-09, TC-10 | 2 | TC-41, TC-42 | 24 |
| TC-11 | 1 (một ô liên kết), 25 | TC-44 | 8, 26 |
| TC-12, TC-13 | 15 | TC-45 | 8 |
| TC-14 | 16 | TC-46 | 8, 27 |
| TC-15 | 15, 20 | TC-47, TC-48, TC-49 | 32 |
| TC-16 | 14, 20 | TC-50 | 31 |
| TC-17 đến TC-21 | 17 | TC-51 | 25 |
| TC-22, TC-23 | 18, 19 | TC-52 | 28 |
| TC-24 | 6 | TC-53 | 23 |
| TC-25 | 6, 26 | TC-54 | 27 |
| TC-26 | 6 | TC-55 | 29 |
| TC-27 | 26, 29 | TC-56 | 9, 33 |
| TC-28, TC-29 | 4, 11 | TC-57 | 34 |
| TC-30 | 21 | TC-58 | 35 |
| TC-31, TC-32, TC-33 | 6, 21, 27 | TC-59 | 1, 4 |
| TC-34 | 21 | TC-61 | 15, 16, 22 |
| TC-62 đến TC-65 | 4, 5 | TC-66 | 6 |
| TC-67, TC-68 | 8 | TC-69 | 3 |
