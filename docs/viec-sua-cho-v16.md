# Việc sửa trong `miyano_erp` và `miyano_hrm` để lên v16

Danh sách lỗi còn lại sau lần thử nâng production ngày 10/12/2026 (dừng ở v15 gốc, `nang-v16-cloud.md` mục 6.5). Mỗi mục ghi: chỗ sửa, nguyên nhân, bằng chứng, cách sửa đề xuất. Cách kiểm sau khi sửa ở mục H.

Đo ngày 11/12/2026:

- Code: `miyano_erp` `bb1fdbf`, `miyano_hrm` `d9b9536`, cũng là bản đang chạy trên production.
- v16: bench cũ trên máy dev (`/home/miyano/frappe-bench`, site `miyano`, có dữ liệu): frappe 16.65.0, erpnext 16.63.0 (`316a03a`), hrms 16.60.3 (`5853ecb`).
- v15 của production hiện nay: erpnext v15.128.0, hrms v15.64.12. Kết quả so mã băm cho bản này là đo tĩnh trên mã nguồn tag. Cách đo tĩnh cho cùng kết quả với cách đo lúc chạy trên 29 hàm đã đối chiếu.

Liên quan: `chuan-bi-nang-cap-v16.md` (bảng 5.2, mục 6), `nang-v16-may-local.md` (A.4), `nang-v16-cloud.md` (mục 0).

## Tóm tắt

| #  | Việc                                                                                     | App          | Chặn lên v16              | Ảnh hưởng production v15 **hiện nay**                   |
| -- | ---------------------------------------------------------------------------------------- | ------------ | ------------------------- | ------------------------------------------------------- |
| A1 | Bản vá địa chỉ chứng từ bán không áp                                                     | `miyano_erp` | Có                        | **Có.** Lỗi Lấy hàng PDA ngày 24/09/2026 có thể đã quay lại |
| A2 | Bản vá TT99 (`vietnam_accounting`) không áp                                              | `miyano_erp` | Có                        | Có, chỉ khi tạo công ty mới                             |
| A3 | 3 bản vá RBAC (`access`) không áp                                                        | `miyano_erp` | Có                        | Chưa: RBAC đang tắt                                     |
| A4 | Property Setter `in_list_view` trên trường ảnh (N3)                                      | `miyano_hrm` | Không                     | Có: lỗi khi cài app và khi lưu Customize Form           |
| A5 | CI `miyano_erp` còn ghim erpnext v15.83.2                                                | `miyano_erp` | Không                     | CI không kiểm bản production đang chạy                  |
| B1 | Hook `has_permission` trả `None`, v16 coi là từ chối                                     | `miyano_erp` | **Có**: khoá 36 DocType   | Không                                                   |
| B2 | Bản vá lõi trên v16: `access` 5, `miyano_core` 3, `miyano_material_code` 2, `vietnam_accounting` 2 | `miyano_erp` | Có              | (xem A1–A3)                                             |
| B3 | `MiyanoCompany.create_default_departments` chép hàm gốc đã đổi                           | `miyano_erp` | Nên làm                   | Không                                                   |
| C1 | Hai phương thức ghi đè sai tham số: phiếu lương, chấm công tự động                       | `miyano_hrm` | **Có**: TypeError         | Không                                                   |
| C2 | Bản vá lõi trên v16: 6 hàm đổi, 2 hàm bị xoá                                             | `miyano_hrm` | Có                        | Không: cả 16 bản khớp hrms v15.64.12                    |
| D  | Dữ liệu trỏ tới DocType, trường, Report, Page v16 đã bỏ                                  | cả hai       | Không chặn migrate        | Không                                                   |
| E  | Rà theo bảng 5.2 (commit, thứ tự, `/app/`, mẫu in…)                                      | cả hai       | Một phần                  | Không                                                   |
| F  | `pyproject.toml`, CI v16, `CLAUDE.md`                                                    | cả hai       | Có (CI)                   | Không                                                   |

Thứ tự đề xuất:

1. **Ngay, trên v15**, PR vào `develop`, lên production như một bản phát hành v15: A1, A2, A4, A5. A3 làm cùng lúc nếu tiện.
2. **Nhánh v16:** B1, C1 trước (khoá người dùng, hỏng lương), rồi B2, C2, B3, D, E, F.

**Một nhánh hay hai.** Bản vá lõi hiện chỉ nhận một bộ đoạn neo cho mọi mã băm, mà trên v16 nhiều đoạn neo đã đổi. Có hai cách:

- (đề xuất) Nhánh `version-16` riêng, như `chuan-bi-nang-cap-v16.md` mục 5.3. Mỗi nhánh có bộ mã băm và đoạn neo riêng. Hook `has_permission` trên nhánh v16 trả thẳng `True`. Bước 7.2 của `nang-v16-cloud.md` khi đó lấy nhánh `version-16` của hai app thay cho `develop`.
- Giữ một nhánh chạy cả v15 và v16. Mỗi bản vá phải nhận nhiều cặp (mã băm, đoạn neo), và B1 dùng hằng theo phiên bản (mục B1).

---

## A. Làm ngay trên v15

### A1. Bản vá địa chỉ chứng từ bán không áp trên erpnext v15.128.0

- **Chỗ sửa:** `miyano_erp/miyano_core/core_patches.py`, bản vá `dia_chi_set_address_details` (dòng 79–83).
- **Nguyên nhân:**
  - Mã băm chỉ có bản v15.83 / v15.127.
  - Hàm `erpnext.accounts.party.set_address_details` đổi ở v15.128: dòng dựng `company_address_display` nay gọi `render_address(..., check_permissions=not ignore_permissions and not is_company_address(...))`.
  - Ba bản vá của `miyano_core` là "đủ cả ba hoặc không bản nào", nên cả ba đều không áp.
  - `apply` của `miyano_core` và `access` chạy ở `before_request` / `before_job`, không chạy lúc migrate. Vì vậy log migrate ngày 10/12 không có dòng báo, chỉ `logs/web.error.log` và `logs/worker.error.log` có.
- **Hậu quả:** quay lại lỗi ghi ở `miyano_core/dia_chi.py`:
  - Thủ kho chỉ có `Stock User` / `Stock Manager`, không đọc được `Address` của khách.
  - Khi lưu phiếu giao trên trang Lấy hàng PDA, thủ kho gặp `PermissionError`.
  - Trước 10/12, fork erpnext có sẵn đoạn sửa này nên không gặp.
  - Chưa thử trên production. Kiểm log theo H5.
- **Sửa:** ba đoạn neo của hàm này vẫn có đúng một lần trên v15.128, và phần đổi nằm ngoài cả ba. Đọc lại hàm, rồi thêm mã băm v15.128 vào bộ mã băm:
  `a6bb41bd174daaebfca45e06504cb315a689c189b7b9d7fdf1cad3137501ba33`
  Hàm này trên v16 giống hệt v15.128. Hai hàm còn lại của bộ ba vẫn khớp trên v15.128.
- **Test:** test Lấy hàng PDA của Warehouse Operations (cần bản vá). Chạy với erpnext v15.128.0 (A5).

### A2. Bản vá TT99 không áp trên v15.128

- **Chỗ sửa:** `miyano_erp/vietnam_accounting/core_patches.py`: `tt99_get_chart`, `vn_tax_templates`.
- **Nguyên nhân:**
  - `get_chart`: v15.128 thêm `frappe.has_permission("Company", doc=existing_company, throw=True)` ở nhánh `existing_company` và một dòng chú thích `nosemgrep`.
  - `setup_taxes_and_charges`: chỉ thêm dòng chú thích.
- **Hậu quả:** không tạo được công ty mới theo TT99 với mẫu thuế VN. Công ty đang có không bị ảnh hưởng.
- **Sửa:** hai bản vá này bọc hàm gốc (`_wrap_get_chart` vẫn gọi hàm gốc ở nhánh `existing_company`, nên giữ được kiểm quyền mới). Đổi kiểu `sha256` sang tuple, như `miyano_core`, rồi thêm mã băm. Cả hai hàm trên v16 giống hệt v15.128:
  - `tt99_get_chart`: `92140a64a37246c0e10f7ff3b5e37be820c67aca82e5c02b684672ac5c7856c0`
  - `vn_tax_templates`: `727dc78777022f988afe7281af187e10569e132d95ab4ab7bbee6d8d6e77818f`
  - `_wrap_setup_taxes_and_charges` chép các bước của hàm gốc cho nhánh Vietnam. So lại với hàm gốc khi thêm mã băm.

### A3. Ba bản vá RBAC không áp trên v15.128

Chỉ có tác dụng khi bật RBAC. Hiện chưa ảnh hưởng gì, nhưng phải xong trước khi bật RBAC trên production.

| Bản vá                         | Thay đổi ở v15.128                                                                                        | Đoạn neo | Mã băm v15.128 (= v16) |
| ------------------------------ | -------------------------------------------------------------------------------------------------------- | -------- | ----------------------- |
| `je_he_thong_doi_tru_cong_no`  | Thêm kiểm `outstanding_amount` ở đầu vòng lặp. Tham chiếu bút toán đổi từ `inv.against_voucher_type, inv.against_voucher` thành `jv.doctype, jv.name` | còn      | `c86d15615aa8af0aa3f6fbb811bc981a4cd932f62d5bee96e0a03e6dddff3bfc` |
| `je_he_thong_chenh_lech_ty_gia` | Thêm tham số `project`                                                                                   | còn      | `9d6d5f60235d3f495f9b1d1d7b18d29337f30d5c1fc46a717a5cafe8db23ac7e` |
| `h2_kiem_gia_update_items`     | Sau dòng `parent = frappe.get_doc(...)` nay là `had_mapped_discount = parent.has_mapped_discount`, không còn dòng trống | **neo 1 mất** | v15.128 `e04987d10c87be79771865f943b8d76f9f7c1ef34ea9aa037793ab64760727f0`, v16 khác (B2) |

`access` dùng `sha256: str`: đổi sang tuple. Neo 1 của `h2_kiem_gia_update_items` (`"\tparent = frappe.get_doc(parent_doctype, parent_doctype_name)\n\n"`) phải viết lại để khớp được cả v15.83 lẫn v15.128, ví dụ bỏ `\n` thứ hai.

### A4. Property Setter `in_list_view` trên trường ảnh (N3)

- **Chỗ sửa:** `miyano_hrm/miyano_hrm/seed_data/hr_customizations.json` (khoảng dòng 438–444): Property Setter `Employee Checkin` / `verification_image` / `in_list_view` = 1. Trường này là `Attach Image` (`fixtures/custom_field.json`).
- **Nguyên nhân:** Frappe cấm `In List View` với kiểu `Attach Image`.
- **Bằng chứng:**
  - Production 10/12/2026: `install-app miyano_hrm` báo `'In List View' not allowed for type Attach Image in row 5` ở bước `sync_fixtures`.
  - Lưu Customize Form hay Custom Field của Employee Checkin cũng báo lỗi này (`miyano_hrm/docs/cho-nguoi-dung.md` N3).
- **Sửa:** bỏ Property Setter đó khỏi dữ liệu gieo, hoặc đặt về 0. Bản ghi đang có trên production thì gỡ qua một patch của app, không sửa tay trên site. Danh sách List View Settings ở dòng 592 cùng file có cột `verification_image`: giữ hay bỏ là quyết định của người phụ trách HR.

### A5. CI `miyano_erp` ghim bản khác production

- **Chỗ sửa:** `.github/workflows/ci.yml` dòng 36–38: `FRAPPE_REF v15.120.1`, `ERPNEXT_REF v15.83.2`, `HRMS_REF v15.51.0`.
- **Nguyên nhân:**
  - Production đã chọn erpnext v15.128.0 + hrms v15.64.12, đúng bộ CI của `miyano_hrm` đang ghim (frappe v15.129.0).
  - hrms ≥ v15.64.11 cần erpnext ≥ v15.128.0, nên hai bộ cũ không ghép được.
- **Sửa:**
  - Đổi sang erpnext v15.128.0, hrms v15.64.12, và frappe đúng bản production. Production đang ở nhánh `version-15`, commit `9f8ae9c`; ghi theo tag gần nhất.
  - Sau khi đổi, các bài bỏ qua vì "bản vá RBAC không được áp" sẽ chạy lại khi A3 xong.
  - Ma trận RBAC sinh theo DocType của hrms v15.51.0: chạy job `rbac` để xem có DocType nào lệch.

---

## B. `miyano_erp`: chặn lên v16

### B1. Hook `has_permission` trả `None`

- **Chỗ sửa:**
  - `miyano_erp/access/scope.py:277-293`: hàm `has_permission`, 5 chỗ `return None`.
  - Hàm này khai cho 36 DocType ở `miyano_erp/hooks.py:469-506`.
- **Nguyên nhân:** frappe v16, `frappe/permissions.py:483` `has_controller_permissions`:

  ```python
  for method in reversed(methods):
      controller_permission = frappe.call(method, doc=doc, ptype=ptype, user=user, debug=debug)
      if not controller_permission:
          return bool(controller_permission)
  return True
  ```

  `None` là falsy nên bị coi là từ chối. Trên v15, hook trả `None` thì bị bỏ qua. Hook trả giá trị khác `None` thì dừng luôn, không xét các hook sau (kể cả hook của `hrms`), nên **không được** trả `True` trên v15 (`chuan-bi-nang-cap-v16.md` mục 6). Docstring v16 ghi rõ hook chỉ từ chối được, không cấp thêm quyền ngoài DocPerm, nên trả `True` trên v16 không mở thêm quyền.
- **Bằng chứng:** trên bench cũ v16, RBAC tắt:
  - Một người dùng thường mở Employee, Attendance, Leave Application, Salary Slip bằng `getdoc` đều gặp `PermissionError`. Thay hook bằng bản trả `True` thì mở được cả bốn.
  - Đếm theo vai trò có quyền đọc: 37 cặp (người dùng, DocType) bị chặn, trên 11 DocType.
- **Sửa:**
  - Nhánh v16 riêng: đổi 5 chỗ `return None` thành `return True`.
  - Một nhánh chung:

    ```python
    # v16: hook trả giá trị falsy là từ chối. v15: hook trả khác None thì Frappe dừng, không xét hook sau.
    KHONG_Y_KIEN = True if int(frappe.__version__.split(".")[0]) >= 16 else None
    ```

  - Đổi theo: docstring `scope.py:280`, chú thích `hooks.py:417` ("chỉ trả False hoặc None, không bao giờ True (R-2)"), dòng tương ứng trong `CLAUDE.md` (mục `hooks.py`), quy tắc R-2 nếu có trong `docs/access/`.
- **Test:**
  - `access/tests/test_scope.py` có nhiều `assertIsNone(has_permission(...))` (dòng 122, 126, 147, 159, 162, 173, 177, 193, 196, 207…). Tìm hết bằng `grep -rn "assertIsNone(has_permission\|assertIsNone(\s*$" miyano_erp/access/tests/`.
  - Thêm một bài gọi qua Frappe thật, không gọi thẳng hook: `frappe.has_permission("Employee", "read", doc=<tên>, user=<người dùng có DocPerm>)` phải là `True` khi RBAC tắt. Bài này đỏ trên v16 trước khi sửa.
- `miyano_hrm` không khai `has_permission`.

### B2. Bản vá lõi của `miyano_erp` trên v16

"Neo" là số lần mỗi đoạn neo xuất hiện trong hàm v16, cần đúng 1. Mã băm v16 chỉ dùng **sau khi** đã đọc lại hàm và sửa đoạn neo (`CLAUDE.md`, mục Phiên bản).

| Module                 | Bản vá                          | Hàm gốc                                                       | Neo trên v16 | Mã băm v16 |
| ---------------------- | ------------------------------- | ------------------------------------------------------------- | ------------ | ---------- |
| `access`               | `je_he_thong_doanh_thu_phan_bo` | `accounts/deferred_revenue.py` `book_revenue_via_journal_entry` | [1]          | `da11297ed40f73e713f6e0ab16245a943c34699262054089b5ef77919e0ccb9d` |
| `access`               | `je_he_thong_doi_tru_cong_no`   | `payment_reconciliation.py` `reconcile_dr_cr_note`           | [1]          | = v15.128 (A3) |
| `access`               | `je_he_thong_chenh_lech_ty_gia` | `accounts/utils.py` `create_gain_loss_journal`               | [1]          | = v15.128 (A3) |
| `access`               | `je_he_thong_phan_bo_tam_ung`   | `AccountsController.create_advance_and_reconcile`             | [1]          | `fa1c55dc0bcfb4c3acc78c8ed60c96537f49a9fc8acf12b16f20f64bca3ef437` |
| `access`               | `h2_kiem_gia_update_items`      | `accounts_controller.py` `update_child_qty_rate`             | [0,1,1,1]    | `3b8acf416730669235f95cec7c524313b6bc7ac5e4b6f18c19bb1b205d606d84` |
| `miyano_core`          | `dia_chi_get_party_details`     | `accounts/party.py` `_get_party_details`                     | [0,1]        | `eaac3af06d2d5dc5c2bd50ad5a0ab89a6f53188a5be05a4020fe60ed76d343ab` |
| `miyano_core`          | `dia_chi_set_address_details`   | `accounts/party.py` `set_address_details`                    | [1,1,1]      | = v15.128 (A1) |
| `miyano_core`          | `dia_chi_selling_controller`    | `SellingController.set_missing_lead_customer_details`         | [1,0]        | `410414f0c1e94f271a8ff17edcd418232b86be0a48c14a1d9651b7286612dccb` |
| `miyano_material_code` | `ncc_mr_items_of_supplier`      | `material_request.py` `get_items_based_on_default_supplier`  | [0]          | `466b4b9967b59dc713494b3f036fea584255acc97ff3657d9ca310f72bfc973b` |
| `miyano_material_code` | `ncc_mr_supplier_query`         | `material_request.py` `get_default_supplier_query`           | —            | **hàm bị xoá** |
| `vietnam_accounting`   | `tt99_get_chart`                | `chart_of_accounts.py` `get_chart`                           | (bọc hàm)    | = v15.128 (A2) |
| `vietnam_accounting`   | `vn_tax_templates`              | `taxes_setup.py` `setup_taxes_and_charges`                   | (bọc hàm)    | = v15.128 (A2) |

- Khớp sẵn trên v16, không phải làm gì: `ncc_get_item_defaults`, `ncc_buying_controller`, `ncc_production_plan`, `ncc_quotation_comparison`, `vn_country_fixtures`, `accounting_period_bootstrap`.
- `ncc_mr_supplier_query`: erpnext v16 không còn `get_default_supplier_query`. Tìm xem ô chọn NCC trên Material Request v16 gọi query nào, rồi vá hàm đó hoặc dùng hook `standard_queries` / `set_query` phía client. Hoặc bỏ bản vá nếu v16 đã lọc theo Supplier Items.
- `miyano_core`: neo 1 của `_get_party_details` (`"\tpos_profile=None,\n):\n"`) và neo 2 của `set_missing_lead_customer_details` (`"\t\t\t\tcompany_address=self.get("company_address"),\n\t\t\t)\n"`) không còn. Vì "đủ cả ba hoặc không", hỏng một là mất cả lỗi A1.
- Trong log của bench thử có 9 dòng "KHÔNG vá accounting_period_bootstrap". Cả 9 đều trước lúc đổi sang v16, không phải lỗi v16.

### B3. `MiyanoCompany` chép một hàm gốc đã đổi

- **Chỗ sửa:** `miyano_erp/vietnam_accounting/overrides/company.py`.
- **Nguyên nhân:** so `Company` của erpnext v15.128 với v16, 4 phương thức lớp Miyano ghi đè có hàm gốc đổi:
  - `validate`, `set_default_accounts`, `on_trash` gọi `super()`, nên chỉ cần chạy lại test.
  - `create_default_departments` (dòng 101, 17 dòng) **chép** hàm gốc, không gọi `super()`. Phải so lại với bản v16 để không mất phần v16 thêm.

---

## C. `miyano_hrm`: chặn lên v16

### C1. Hai phương thức ghi đè sai tham số

| Lớp Miyano (`miyano_hrm/overrides/`)                  | v16 gọi                                                                                                                                                                         | Lỗi trên v16                                                                                    | Hậu quả                                                                                                     |
| ----------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ----------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------- |
| `salary_slip.py:45` `get_working_days_details(self, lwp=None, for_preview=0)` | `SalarySlip.process_salary_structure` (hrms `salary_slip.py:2367`) gọi `get_working_days_details(for_preview=..., lwp_days_corrected=...)`. `make_salary_slip` gọi hàm này (`salary_structure.py:390`) | `TypeError: MiyanoSalarySlip.get_working_days_details() got an unexpected keyword argument 'lwp_days_corrected'` | Không tạo được phiếu lương: Payroll Entry, tạo từ Salary Structure, báo cáo Income Tax Computation |
| `shift_type.py:55` `get_attendance(self, logs)`       | `ShiftType.process_auto_attendance` (hrms `shift_type.py:173`) gọi `self.get_attendance(logs, working_hours_threshold_for_absent, working_hours_threshold_for_half_day)`   | `TypeError: MiyanoShiftType.get_attendance() takes 2 positional arguments but 4 were given`      | Chấm công tự động theo ca hỏng                                                                               |

- **Bằng chứng:** hai lỗi trên là thông báo thật, khi gọi phương thức trên một chứng từ chưa lưu (`frappe.new_doc`) trên bench v16. Script ở H2.
- **Sửa:**
  - `get_attendance`: hàm này gọi `super()`. Nhận thêm tham số và chuyển xuống:

    ```python
    def get_attendance(self, logs, *args, **kwargs):
        result = super().get_attendance(logs, *args, **kwargs)
    ```

    Cách này chạy được cả v15 lẫn v16. Ở v16, ca nửa ngày lễ chia đôi hai ngưỡng (`shift_type.py:160-162`). Luật miễn chấm công của Miyano chạy sau `super()` nên không vướng, nhưng phải test.
  - `get_working_days_details`: 91 dòng **chép** hàm gốc, không gọi `super()`. Phải nhận `lwp_days_corrected=None`, và đọc hàm gốc v16 để đưa phần xử lý `lwp_days_corrected` vào bản Miyano. Chỉ thêm tham số mà bỏ qua nó thì hết lỗi nhưng sai số ngày nghỉ không lương đã chỉnh.

**Các phương thức chép hàm gốc mà hàm gốc đã đổi ở v16** (so hrms v15.64.12 với v16.60.3). Chạy không lỗi nhưng thiếu phần v16 thêm, phải so lại từng hàm:

| Lớp                      | Phương thức                                                   | Gọi `super()`                    |
| ------------------------ | ------------------------------------------------------------- | -------------------------------- |
| `MiyanoSalarySlip`       | `get_working_days_details` (C1), `get_holidays_for_employee`, `add_additional_salary_components` | không                            |
| `MiyanoShiftType`        | `get_dates_for_attendance`, `should_mark_attendance`          | không                            |
| `MiyanoShiftType`        | `get_attendance` (C1)                                         | có                               |
| `MiyanoLeaveApplication` | `validate_attendance`                                         | không                            |

Không có phương thức ghi đè nào mà v16 đã bỏ hẳn khỏi lớp gốc. Các lớp còn lại (`Attendance`, `Employee Checkin`, `Shift Location`, `Attendance Request`, `Payroll Entry`, `Payroll Settings`, `Employee Onboarding`, `Employee Separation`) có hàm gốc không đổi ở v16.

### C2. Bản vá lõi của `miyano_hrm` trên v16

Cả 16 bản khớp hrms v15.64.12 (production hiện nay). Trên v16:

| Bản vá                                            | Hàm gốc (hrms)                                                   | Neo trên v16 | Mã băm v16 |
| ------------------------------------------------- | ---------------------------------------------------------------- | ------------ | ---------- |
| `api_get_holidays_for_calendar`                   | `api/__init__.py` `get_holidays_for_calendar`                    | [0]          | `b102d87ef0fff09f0f47b7e357c50448fad645d4cb866c130c8acba8f1d2599d` |
| `leave_application_get_holidays`                  | `leave_application.py` `get_holidays`                            | [0]          | `22ccfc2343bce50655f8c36724d879a43d6cefaa4f0a7e899067917c65106262` |
| `leave_application_add_holidays`                  | `leave_application.py` `add_holidays`                            | [0]          | `d09dc14b0acbe6db23f7989064a3ee16f0d3dcc1bb37b2c478fe19a6ab9ba993` |
| `employees_working_on_a_holiday_get_data`         | report `employees_working_on_a_holiday` `get_data`               | [0]          | `27f6decc793eb579250f4e21267f3fe406b419d36a95d8fca12780ab353749ee` |
| `employee_checkin_mark_attendance_and_link_log`   | `employee_checkin.py` `mark_attendance_and_link_log`             | [0,0]        | `8ff6b6599e1763798817fe4299a5624f3907b8ea39a11e5c7636253ba75ff188` |
| `payroll_entry_create_salary_slips_for_employees` | `payroll_entry.py` `create_salary_slips_for_employees`           | [0]          | `0a0e39a261d1bf7e49e9d5f611c444f201251a514da4f097dadcd4ea34d3eadb` |
| `upload_attendance_get_data`                      | `upload_attendance.py` `get_data`                                | —            | **module bị xoá** |
| `upload_attendance_get_holidays_for_employees`    | `upload_attendance.py` `get_holidays_for_employees`              | —            | **module bị xoá** |

- Khớp sẵn trên v16: `attendance_add_holidays`, `employees_working_on_a_holiday_get_columns`, `employee_checkin_get_existing_half_day_attendance`, `monthly_attendance_sheet_get_columns`, `monthly_attendance_sheet_execute`, `payroll_entry_get_filtered_employees`, `payroll_entry_remove_payrolled_employees`, `income_tax_deductions_execute`.
- hrms v16 bỏ Upload Attendance: bỏ hai bản vá, cùng link Upload Attendance trong `hr_workspaces.json` (mục D4). Nếu người dùng còn cần nhập chấm công từ file, dùng Data Import của Attendance.
- `miyano_hrm` dùng `sha256: str`: muốn một nhánh chạy cả hai bản thì đổi sang tuple, kèm đoạn neo theo từng bản.
- Bản vá hỏng thì `check_after_migrate` ghi Error Log "miyano_hrm: bản vá lõi không áp được trên hrms đang cài". `miyano_erp` chỉ in ra stderr.

---

## D. Dữ liệu trỏ tới thứ v16 đã bỏ

Không chặn migrate. Hậu quả: Property Setter mồ côi, link chết trên workspace, và có thể lỗi sync khi bật RBAC.

### D1. `miyano_buying_selling/du_lieu/lam_tron.json` (`miyano_erp`)

Đo trên DB của hai site v16 sau migrate (`miyano`, `miyano2`), Property Setter của module Miyano Buying Selling:

| Trỏ tới                                                                                               | Ở v16                                                         | Việc                                                         |
| ----------------------------------------------------------------------------------------------------- | ------------------------------------------------------------- | ------------------------------------------------------------ |
| DocType `Advance Tax`, `Tax Withheld Vouchers`                                                        | Bỏ. Khấu trừ thuế chuyển sang bảng con `Tax Withholding Entry` | Bỏ dòng. Xem có cần làm tròn trường của bảng mới không       |
| DocType `BOM Scrap Item`, `Job Card Scrap Item`                                                       | Đổi thành `BOM Secondary Item`, `Job Card Secondary Item` (patch `co_by_product_patch`) | Chuyển Property Setter sang DocType mới nếu trường tương ứng còn |
| Trường `tax_withholding_net_total`, `base_tax_withholding_net_total` của Purchase Invoice, Purchase Order, Purchase Receipt | Bỏ                                       | Bỏ dòng                                                      |
| Trường `party_balance`, `paid_from_account_balance`, `paid_to_account_balance` của Payment Entry      | Bỏ                                                            | Bỏ dòng                                                      |
| Trường `allocated_amount` của Advance Taxes and Charges                                               | Bỏ                                                            | Bỏ dòng                                                      |

Hàm `dam_bao_*` đọc file này phải bỏ qua DocType hay trường không có, không được báo lỗi. Nếu giữ một nhánh chung thì bắt buộc như vậy.

### D2. `miyano_crm/du_lieu/tuy_bien.json` (`miyano_erp`)

Custom Field `Lead.custom_sec_mkt` có `insert_after: campaign_name`. v16 đổi các trường nguồn của Lead sang UTM (`utm_source`, `utm_medium`, `utm_campaign`, `utm_content`). Lead Source thay bằng DocType `UTM Source` của frappe. Không sửa thì nhóm "Nguồn chiến dịch & Marketing" rơi xuống cuối form. Đổi `insert_after` sang `utm_campaign` trên nhánh v16.

### D3. Ma trận RBAC (`miyano_erp/access/permissions/matrix/`)

| File                            | DocType / Report / Page không còn ở v16                                                                                                   |
| ------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------- |
| `doctypes_frappe.json`          | Blog Category, Blog Post, Blog Settings, Blogger, Changelog Feed, Dropbox Settings, Energy Point Log, Energy Point Rule, Energy Point Settings, Google Drive, Marketing Campaign, Newsletter, S3 Backup Settings, Transaction Log |
| `doctypes_erpnext_finance.json` | Lead Source, Repost Accounting Ledger Settings                                                                                            |
| `doctypes_erpnext_scm.json`     | Closing Stock Balance (cùng các dòng Advance Tax, Tax Withheld Vouchers ở D1)                                                             |
| `doctypes_erpnext_setup.json`   | Homepage, Homepage Section                                                                                                                |
| `doctypes_hrms.json`            | Daily Work Summary, Daily Work Summary Group, Identification Document Type, Interview Round, Upload Attendance                             |
| `reports_ui.json`               | Report: Employee Billing Summary, Professional Tax Deductions, Project Billing Summary, Provident Fund Deductions, Supplier-Wise Sales Analytics, Transaction Log Report. Page: team-updates |

Bỏ các dòng đó trên nhánh v16, hoặc cho sync bỏ qua DocType không có. Chạy job `rbac` của CI trên v16 để xác nhận.

### D4. Workspace

| File                                                | Link chết trên v16                                                                                                   |
| --------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------- |
| `miyano_erp/miyano_workspace/du_lieu/workspaces.json` | DocType: Blog Category, Blog Post, Blogger, Dropbox Settings, Google Drive, Lead Source, Newsletter, S3 Backup Settings. Report: BOM Stock Report, Project Billing Summary, Supplier-Wise Sales Analytics. Page: user-profile |
| `miyano_hrm/seed_data/hr_workspaces.json`           | DocType: Daily Work Summary, Daily Work Summary Group, Energy Point Log, Energy Point Rule, Energy Point Settings, Interview Round, Upload Attendance. Report: Daily Work Summary Replies, Professional Tax Deductions, Provident Fund Deductions. Page: team-updates |

v16 có sidebar và màn hình desktop mới. Ngoài việc bỏ link chết, cần mở thử từng workspace trên v16.

### D5. `bao_cao` (`miyano_erp/module_defs.py`)

Sau migrate v16, `bao_cao` báo hai mục do chính v16 tạo, không phải ai tạo tay:

- `tao_tay`: Module Def `Custom Workspaces`, do patch `frappe/patches/v16_0/backfill_workspace_module.py` tạo.
- `mo_coi`: Module Def `Social`. v16 bỏ module này, còn sót dòng Module Def.

Dạy `bao_cao` biết hai tên này, để mục 6.4 / 7.4 của `nang-v16-cloud.md` không phải loại tay.

### Phát hiện phụ, không do v16

- `miyano_buying_selling/du_lieu/form_dot_2.json:130`: `Customer.custom_ten_viet_tat` có `insert_after: custom_ma_ngan`, mà `custom_ma_ngan` chỉ có trên production (tạo tay), app không có. Trên site trắng, trường này rơi xuống cuối form.
- `doctypes_hrms.json` còn `MVL Payroll Settings`: DocType của fork, sau khi tách hrms đã thành tab trên Payroll Settings.

---

## E. Rà theo bảng 5.2 của `chuan-bi-nang-cap-v16.md`

Số đo lại trên `bb1fdbf` / `d9b9536`, cùng lệnh ở Phụ lục A của tài liệu đó (không tính `tests/`, trừ dòng ghi "kể cả test"):

| # (5.2) | Việc                                                   | `miyano_erp`                                                                                                     | `miyano_hrm`                                                                 |
| ------- | ------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------- |
| 2       | `frappe.db.commit()`: v16 cấm trong doc hook            | 6 chỗ: `miyano_einvoice/gateway.py:157` (`_commit`, ghi log trước khi gọi HĐĐT), `miyano_jira/jira_issue.py:161` (job `sync_jira_statuses`), `jira_settings.py:119` (`test_connection`), `item_code_rule.py:700` (`rename_items`), `access/permissions/sync.py:141` (`after_migrate`), `testing.py:90`. Không chỗ nào nằm trực tiếp trong `doc_events` | 2 chỗ: `miyano_hrm/db_utils.py:19` (`commit_unless_test`, cho công cụ chạy ngoài request), `attendance_exempt.py:345` (job `process_exempt_employees`). Không nằm trong doc hook |
| 3       | Thứ tự mặc định đổi từ `modified` sang `creation`       | 257 lệnh `get_all` / `get_list`                                                                                  | 142                                                                           |
| 5       | URL `/app/` ghi cứng (desk chuyển sang `/desk`)         | 42                                                                                                               | 6                                                                             |
| 6       | Mẫu in: class CSS đổi, PDF in bằng Chromium             | 1 chỗ `.print-format` / `.section-break`, 2 chỗ `get_pdf`                                                        | 0                                                                             |
| 7       | Khấu trừ thuế tái cấu trúc                              | 27 chỗ (`lam_tron.json`, `doctypes_erpnext_scm.json`, một file test) → D1, D3                                    | 0                                                                             |
| 8       | `override_doctype_class`                                | 1 lớp → B3                                                                                                       | 10 lớp → C1                                                                   |
| 9, 10   | `item_wise_tax_detail`, `default_warehouse`             | 1 (chú thích), 3                                                                                                 | 0, 0                                                                          |
| 11      | `frappe.flags.in_test` → `frappe.in_test` (kể cả test)  | 25                                                                                                               | 11                                                                            |
| 12      | `FrappeTestCase` (kể cả test)                           | 669                                                                                                              | 324                                                                           |
| 13      | Bản dịch `.csv` → `.po`                                 | `translations/vi.csv`                                                                                            | `translations/vi.csv`                                                         |
| 15      | `make_pricing_rule`, `make_bank_account`                | chỉ trong test (`test_cutover.py` tự định nghĩa `make_bank_account`), không phải API ERPNext                     | 0                                                                             |

Dòng 2, 3, 5 và `migrate-csv-to-po` làm được ngay trên v15 (mục 6 của tài liệu chuẩn bị). `frappe.in_test` và `IntegrationTestCase` chưa có trên v15.

---

## F. `pyproject.toml`, CI, `CLAUDE.md`

Cho cả hai app, trên nhánh v16:

- `pyproject.toml`:
  - Hiện là `requires-python = ">=3.10"`, đổi thành `>=3.14`.
  - Khai `[tool.bench.frappe-dependencies]`: frappe `>=16.60.0,<17.0.0`, erpnext `>=16.50.0,<17.0.0`; `miyano_hrm` thêm hrms dải v16.
- CI:
  - Hiện cả hai chạy Python 3.12. `miyano_erp` dùng MariaDB 10.11, `miyano_hrm` dùng MariaDB 10.6 và Node 18.
  - Đổi sang Python 3.14, Node 24, MariaDB 11.8, có Chromium cho bài in PDF. Giữ đủ ba job của `miyano_erp`.
- `CLAUDE.md` của hai repo:
  - Bảng phiên bản.
  - Đường dẫn production: `/home/mvl/frappe-bench`, user `mvl`, không phải `/home/miyano/frappe-bench`.
  - Quy tắc `has_permission` (B1).
  - Bench2 và bench cũ trên máy dev đều đã lên v16.

---

## G. Ngoài hai app (ghi để biết)

- `miyano_portal`: report `Demand pipeline yêu cầu hàng hoá` không còn file. Migrate v16 sẽ xoá định nghĩa report này (`nang-v16-cloud.md` 0.5).
- `helpdesk` v16:
  - Worker trên bench thử ghi 108 lần `redis.exceptions.ResponseError: unknown command 'FT.CREATE'` (`helpdesk_idx`). Helpdesk v16 cần Redis có module tìm kiếm (RediSearch / Redis Stack).
  - Kiểm Redis trên VPS trước khi lên v16.
- `erp_ai`, `assetcore`: ghi `frappe <16` trong `pyproject.toml`.
- `miyano_erp/hooks.py`:
  - `doctype_js` / `doctype_list_js` trỏ tới Course Enrollment, Course Schedule, Monthly Training Plan, Program, Student Group.
  - Bench thử không cài `education` nên không kiểm được. Kiểm lại trên site có education v16.

---

## H. Cách kiểm sau khi sửa

Chạy trên bench v16 (hoặc v15 cho mục A). Không chạy test trên `miyano2` khi chưa đồng ý: `before_tests` ghi dữ liệu vào site. `bench console` không qua `before_request`, nên hàm lõi trong console là bản gốc. Gọi `apply()` như dưới đây để thử vá.

### H1. Bản vá lõi

```python
# bench --site <site> console < h1.py
import importlib
for m in ["miyano_erp.access.core_patches", "miyano_erp.miyano_core.core_patches",
          "miyano_erp.miyano_material_code.core_patches", "miyano_erp.vietnam_accounting.core_patches",
          "miyano_hrm.core_patches"]:
    cp = importlib.import_module(m)
    cp.apply()
    print("KQ", m, "không vá:", sorted(cp.FAILED) or "không có")
```

Đạt khi mọi dòng `KQ` ghi "không có".

Muốn lấy mã băm của một hàm gốc để đối chiếu, chạy trong console mới, **trước** khi gọi `apply()` và trước khi import bất cứ gì trong `miyano_erp.vietnam_accounting` (package này tự vá khi được import):

```python
import hashlib, inspect
from erpnext.accounts import party
print(hashlib.sha256(inspect.getsource(party.set_address_details).encode()).hexdigest())
```

### H2. Ghi đè lớp

```python
# bench --site <site> console < h2.py   (không ghi gì vào DB)
import frappe
for dt, m, args, kw in [("Salary Slip", "get_working_days_details", (), {"for_preview": 0, "lwp_days_corrected": None}),
                        ("Shift Type", "get_attendance", ([], 0, 0), {})]:
    d = frappe.new_doc(dt)
    try:
        getattr(d, m)(*args, **kw); print("KQ", dt, m, "chạy được")
    except TypeError as e:
        print("KQ", dt, m, "TypeError:", e)
    except Exception as e:
        print("KQ", dt, m, "qua bước nhận tham số, lỗi sau đó:", type(e).__name__)
frappe.db.rollback()
```

Đạt khi không còn dòng `TypeError`. Lỗi khác sau bước nhận tham số là bình thường, vì chứng từ rỗng. Sau đó tạo thử phiếu lương và chạy chấm công tự động trên dữ liệu thật của site thử.

### H3. `has_permission`

```python
import frappe
user = "<người dùng thường có quyền đọc Employee>"
name = frappe.get_all("Employee", limit=1, pluck="name")[0]
print(frappe.has_permission("Employee", "read", doc=name, user=user))   # phải là True khi RBAC tắt
```

Thử thêm Attendance, Leave Application, Salary Slip, Contract.

### H4. Property Setter, Custom Field mồ côi

```sql
-- bench --site <site> mariadb
select 'PS_dt_mat', name, doc_type, property from `tabProperty Setter` ps
 where not exists (select 1 from tabDocType d where d.name = ps.doc_type)
union all
select 'PS_truong_mat', name, doc_type, concat(field_name, ' / ', property) from `tabProperty Setter` ps
 where ps.doctype_or_field = 'DocField'
   and exists (select 1 from tabDocType d where d.name = ps.doc_type)
   and not exists (select 1 from tabDocField f where f.parent = ps.doc_type and f.fieldname = ps.field_name)
   and not exists (select 1 from `tabCustom Field` c where c.dt = ps.doc_type and c.fieldname = ps.field_name)
union all
select 'CF_insert_after_mat', name, dt, insert_after from `tabCustom Field` cf
 where ifnull(cf.insert_after, '') != ''
   and not exists (select 1 from tabDocField f where f.parent = cf.dt and f.fieldname = cf.insert_after)
   and not exists (select 1 from `tabCustom Field` c2 where c2.dt = cf.dt and c2.fieldname = cf.insert_after);
```

Đạt khi không còn dòng nào của module Miyano.

### H5. Production: bản vá nào đang không áp

User tự chạy trên VPS:

```bash
cd ~/frappe-bench
grep -h "KHÔNG vá" logs/web.error.log logs/worker.error.log | sed -E 's/\(sha256 [0-9a-f]+\)//' | sort | uniq -c
```

Trên erpnext v15.128.0 / hrms v15.64.12, dự kiến thấy:

- `KHÔNG vá địa chỉ chứng từ bán` (A1);
- `je_he_thong_doi_tru_cong_no`, `je_he_thong_chenh_lech_ty_gia`, `h2_kiem_gia_update_items` (A3);
- `tt99_get_chart`, `vn_tax_templates` (A2). `vietnam_accounting` vá ngay khi package được import (`vietnam_accounting/__init__.py`), không qua hook, nên hai dòng này có trong cả log migrate ngày 10/12 lẫn log web.

Sau khi A1–A3 lên production, lệnh này không được ra dòng mới.
