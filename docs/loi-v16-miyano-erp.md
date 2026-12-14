# Lỗi của `miyano_erp` khi lên v16

Gộp các lỗi thuộc code `miyano_erp` từ hai nguồn:

- `docs/Bao_cao_loi_miyano2_v16_2026-12-10.md`: kiểm trên web site `miyano2` ngày 10/12/2026. Ghi là **[Web A-xx]**.
- `docs/viec-sua-cho-v16.md`: rà code, so hàm lõi, chạy thử trên bench v16 ngày 11/12/2026. Ghi là **[Rà mục]**.

Lỗi của `miyano_hrm` nằm ở `docs/loi-v16-miyano-hrm.md`.

Không đưa vào file này: lỗi của chính Frappe/ERPNext/HRMS (Web, nhóm B), dữ liệu riêng của `miyano2` (Web, nhóm C), dữ liệu thử cần dọn (Web, nhóm E), các app ngoài như `helpdesk`, `miyano_portal`, `erp_ai` (Rà, mục G). Những phần đó vẫn ở hai file gốc.

**Nền đo:**

- Code `miyano_erp` `bb1fdbf` (develop), cũng là bản đang chạy trên production.
- v16: frappe 16.65.0, erpnext 16.63.0, hrms 16.60.3.
- Production hiện nay: frappe nhánh `version-15` (`9f8ae9c`), erpnext v15.128.0, hrms v15.64.12. Bảng môi trường trong báo cáo web còn ghi site chính là ERPNext 15.83 bản fork: đó là trạng thái trước tối 10/12.

## Tiến độ sửa (nhánh `fix/loi-v16`, 11/12/2026)

Một nhánh, code chạy được cả v15 lẫn v16 (`CLAUDE.md`, mục Phiên bản): bản vá lõi nhận nhiều mã băm, `has_permission` trả hằng theo phiên bản, các chỗ khác rẽ theo việc site có DocType/trường hay không.

| Mã     | Trạng thái | Commit | Ghi chú |
| ------ | ---------- | ------ | ------- |
| ERP-01, 02, 06 | Đã sửa | `729f2c3` | Mỗi bản vá nhận mã băm v15.83.2, v15.128.0, v16.63.0. `ncc_mr_supplier_query` bỏ qua từ erpnext 16 (hàm gốc không còn, luồng mới đã qua `ncc_get_item_defaults`) |
| ERP-03 | Đã sửa | `7d56d1b` | frappe `9f8ae9c` của production chính là tag v15.120.1 |
| ERP-04 | Đã sửa | `8af8afe` | `scope.KHONG_Y_KIEN`: `None` trên v15, `True` trên v16 |
| ERP-05 | Đã sửa | `c0cb5f9` | v16 gán `utm_campaign` (UTM Campaign gương của Campaign). Chờ chủ CRM chọn giữ `custom_utm_*` hay dùng trường UTM chuẩn |
| ERP-07 | Đã sửa | `771e2b3` | JS rẽ theo `frappe.boot.versions.frappe`; Python dùng `frappe.qb`; khối HTML hợp đồng sửa bằng patch `sua_khoi_html_v16` |
| ERP-08 | Đã sửa | `59aa648` | **Đang xảy ra trên production v15** (xác nhận 11/12 bằng cách chỉ đọc: frappe v15.120 không có `frm.dashboard.wrapper`, site chính đang chạy đúng file JS này). Chứng từ có dòng cảnh báo/chặn ở phần kiểm tra dữ liệu mất toàn bộ nút, kể cả "Tải lại"; khoảng 96 chứng từ. Nên đưa bản sửa lên production sớm, không chờ v16 |
| ERP-09 | Đã sửa | `a42e4ac` | Script Report chuẩn, cột "Bước duyệt" chỉ khi Quotation có `workflow_state`. Workflow "Quotation - Client Portal" nên vào `miyano_portal` (việc riêng) |
| ERP-10 | Đã sửa | `f222b53` | Kèm `rebuild_tree("Storage Location")` của vị trí kho (cùng lỗi, try/except nuốt mất) |
| ERP-11 | Đã sửa | `04e8072` | Ánh xạ DocType, trường đổi tên theo đúng patch erpnext. Property Setter mồ côi trên site đã nâng chưa xoá |
| ERP-12 | Đã sửa | `9ac4282`, `303c8cf` | `frozen_accounts_modifier` chuyển sang Company. Ma trận thêm 29 DocType mới, khai trường mức quyền cao theo quyết định ở mục ERP-12; validate: v16 (`miyano2`) 0 lỗi, v15 (kiểm tĩnh mã nguồn v15.120.1/v15.128.0/v15.64.12) 0 lỗi. Bước schema bỏ qua trường site không có. **Cần thử khi bật RBAC** (mục 7) |
| ERP-13 | Đã sửa | `7a7d936` | Không gieo, và gỡ dòng app đã gieo mà đích không còn; dòng người dùng tự thêm giữ nguyên |
| ERP-14 | Đã sửa | `70f590a` | Nhóm mới `cua_frappe`, không đếm là lỗi |
| ERP-15 | Chưa làm | | Cần site thử có education v16 |
| ERP-16 | Đã rà | `02fc1df` | Chỉ một chỗ cần sửa (thứ tự Item Tax). Mẫu in chưa in thử trên v16 |
| ERP-17 | Đã sửa, khác đề xuất | `9382461` | CI chạy cả v15 lẫn v16 (job v16 chưa chặn merge); `requires-python` giữ `>=3.10` vì còn v15 |

Chưa chạy: `run-tests` (cần site thử), `migrate` trên `miyano2`, kiểm v15 lúc chạy (chỉ CI kiểm; ma trận RBAC đã kiểm tĩnh với mã nguồn v15). Những gì ghi "đã sửa" mới được kiểm tĩnh và chạy thử chỉ đọc trên `miyano2`.

## Tóm tắt

| Mã     | Lỗi                                                                            | Mức                     | Production v15 hiện nay  | Nguồn            |
| ------ | ------------------------------------------------------------------------------ | ----------------------- | ------------------------ | ---------------- |
| ERP-01 | Bản vá địa chỉ chứng từ bán không áp                                            | Nghiêm trọng            | **Có**                   | Rà A1            |
| ERP-02 | Bản vá TT99 và 3 bản vá RBAC không áp trên erpnext v15.128                      | Trung bình              | Có, tác động nhỏ         | Rà A2, A3        |
| ERP-03 | CI còn ghim erpnext v15.83.2                                                    | Trung bình              | CI không kiểm bản đang chạy | Rà A5         |
| ERP-04 | Hook `has_permission` trả `None`, v16 coi là từ chối                            | **Nghiêm trọng, chặn v16** | Không                 | Rà B1            |
| ERP-05 | Không tạo được Lead                                                             | **Nghiêm trọng, chặn v16** | Không                 | Web A-04, Rà D2  |
| ERP-06 | Bản vá lõi trên v16: 12 bản không áp                                            | **Chặn v16**            | (xem ERP-01, ERP-02)     | Rà B2            |
| ERP-07 | 6 chỗ dùng hàm SQL dạng chuỗi                                                   | Cao                     | Không                    | Web A-05         |
| ERP-08 | Form Fast EInvoice Document không hiện nút                                      | Cao                     | **Có** (xác nhận 11/12)  | Web A-06         |
| ERP-09 | Report "Báo giá chưa chốt" lỗi `q.workflow_state`                               | Trung bình              | Không (site chính có Workflow) | Web A-08   |
| ERP-10 | `MiyanoCompany.create_default_departments` chép hàm gốc đã đổi                  | Trung bình              | Không                    | Rà B3            |
| ERP-11 | `lam_tron.json` trỏ tới DocType, trường v16 đã bỏ                               | Trung bình              | Không                    | Rà D1            |
| ERP-12 | Ma trận RBAC trỏ tới DocType, Report, Page v16 đã bỏ                            | Trung bình (khi bật RBAC) | Không                  | Rà D3            |
| ERP-13 | Workspace còn link chết                                                         | Thấp                    | Không                    | Web A-10, Rà D4  |
| ERP-14 | `bao_cao` chưa biết hai mục do v16 tạo                                          | Thấp                    | Không                    | Rà D5            |
| ERP-15 | `doctype_js` cho DocType của `education`                                        | Thấp, cần kiểm          | Không                    | Web C-04, Rà G   |
| ERP-16 | Rà rộng theo bảng 5.2                                                           | Tuỳ mục                 | Không                    | Rà E             |
| ERP-17 | `pyproject.toml`, CI v16, `CLAUDE.md`                                            | Chặn CI v16             | Không                    | Rà F             |

### Thứ tự sửa

1. **Ngay, bản phát hành v15** (PR vào `develop`): ERP-01, ERP-02, ERP-03.
2. **Chặn v16:** ERP-04, ERP-05, ERP-06.
3. **Cao:** ERP-07, ERP-08.
4. Phần còn lại, rồi ERP-16, ERP-17.

**Một nhánh hay hai.** Bản vá lõi hiện chỉ nhận một bộ đoạn neo, mà trên v16 nhiều đoạn neo đã đổi. Đề xuất nhánh `version-16` riêng (`chuan-bi-nang-cap-v16.md` mục 5.3): mỗi nhánh có bộ mã băm, đoạn neo riêng, và `has_permission` trên nhánh v16 trả thẳng `True`. Nếu giữ một nhánh chạy cả v15 lẫn v16 thì mỗi bản vá phải nhận nhiều cặp (mã băm, đoạn neo), còn ERP-04 dùng hằng theo phiên bản. Các mục ERP-05, ERP-07, ERP-08 có cách sửa chạy được trên cả hai bản.

### Quy tắc v16: không viết hàm SQL dạng chuỗi

Frappe v16 (`frappe/database/query.py`, `_validate_select_field`) chặn hàm SQL viết thành chuỗi trong `fields` và trong `get_value`:

```python
fields=["sum(base_grand_total) as total", "count(name) as cnt"]   # lỗi trên v16
```

Thông báo: `SQL functions are not allowed as strings in SELECT: ... Use dict syntax like {'COUNT': '*'} instead.`

- Chỉ chạy trên v16: `fields=[{"SUM": "base_grand_total", "as": "total"}, {"COUNT": "name", "as": "cnt"}]`.
- Chạy cả v15 lẫn v16 (Python): dùng `frappe.qb` với `frappe.query_builder.functions` (`Sum`, `Count`, `Min`).
- Chạy cả hai (JS): chọn theo phiên bản:

  ```js
  const v16 = parseInt(((frappe.boot.versions || {}).frappe || "15").split(".")[0]) >= 16;
  const fields = v16
  	? [{ SUM: cfg.amount, as: "total" }, { COUNT: "name", as: "cnt" }, "docstatus"]
  	: [`sum(${cfg.amount}) as total`, "count(name) as cnt", "docstatus"];
  ```

---

## 1. Đang ảnh hưởng production v15

### ERP-01. Bản vá địa chỉ chứng từ bán không áp trên erpnext v15.128.0

- **File:** `miyano_erp/miyano_core/core_patches.py`, bản vá `dia_chi_set_address_details` (dòng 79–83).
- **Lỗi:**
  - Mã băm chỉ có bản v15.83 / v15.127.
  - Hàm `erpnext.accounts.party.set_address_details` đổi ở v15.128: dòng dựng `company_address_display` nay gọi `render_address(..., check_permissions=not ignore_permissions and not is_company_address(...))`.
  - Ba bản vá của `miyano_core` là "đủ cả ba hoặc không bản nào", nên cả ba đều không áp.
- **Ảnh hưởng:**
  - Quay lại lỗi ghi ở `miyano_core/dia_chi.py`: thủ kho chỉ có `Stock User` / `Stock Manager` không đọc được `Address` của khách, nên lưu phiếu giao trên trang Lấy hàng PDA gặp `PermissionError`.
  - Trước tối 10/12, fork erpnext có sẵn đoạn sửa này.
  - Chưa thử trên production. Bản vá chạy ở `before_request` / `before_job`, nên log migrate không ghi gì; kiểm log web theo mục 7.
- **Cách sửa:** ba đoạn neo vẫn có đúng một lần trên v15.128, và phần đổi nằm ngoài cả ba. Đọc lại hàm, rồi thêm mã băm v15.128 vào bộ mã băm:
  `a6bb41bd174daaebfca45e06504cb315a689c189b7b9d7fdf1cad3137501ba33`
  Hàm này trên v16 giống hệt v15.128.
- **Kiểm:** test Lấy hàng PDA của Warehouse Operations, chạy với erpnext v15.128.0 (cần ERP-03).

### ERP-02. Bản vá TT99 và 3 bản vá RBAC không áp trên erpnext v15.128

**`vietnam_accounting/core_patches.py`**: tác động chỉ khi tạo công ty mới.

| Bản vá             | Thay đổi ở v15.128                                                                                                          | Mã băm v15.128 (= v16) |
| ------------------ | --------------------------------------------------------------------------------------------------------------------------- | ---------------------- |
| `tt99_get_chart`   | Thêm `frappe.has_permission("Company", doc=existing_company, throw=True)` ở nhánh `existing_company`, thêm chú thích `nosemgrep` | `92140a64a37246c0e10f7ff3b5e37be820c67aca82e5c02b684672ac5c7856c0` |
| `vn_tax_templates` | Chỉ thêm chú thích                                                                                                          | `727dc78777022f988afe7281af187e10569e132d95ab4ab7bbee6d8d6e77818f` |

- Hai bản vá này bọc hàm gốc. `_wrap_get_chart` gọi hàm gốc ở nhánh `existing_company`, nên giữ được kiểm quyền mới.
- `_wrap_setup_taxes_and_charges` chép các bước của hàm gốc cho nhánh Vietnam: so lại khi thêm mã băm.
- Đổi kiểu `sha256` từ `str` sang tuple, như `miyano_core`.
- Package này tự vá khi được import (`vietnam_accounting/__init__.py`), nên dòng "KHÔNG vá" có cả trong log migrate.

**`access/core_patches.py`**: chỉ có tác dụng khi bật RBAC. Hiện chưa ảnh hưởng, nhưng phải xong trước khi bật RBAC trên production.

| Bản vá                          | Thay đổi ở v15.128                                                                                                  | Đoạn neo      | Mã băm v15.128 |
| ------------------------------- | ------------------------------------------------------------------------------------------------------------------- | ------------- | -------------- |
| `je_he_thong_doi_tru_cong_no`   | Thêm kiểm `outstanding_amount` đầu vòng lặp. Tham chiếu đổi từ `inv.against_voucher_type, inv.against_voucher` thành `jv.doctype, jv.name` | còn           | `c86d15615aa8af0aa3f6fbb811bc981a4cd932f62d5bee96e0a03e6dddff3bfc` (= v16) |
| `je_he_thong_chenh_lech_ty_gia` | Thêm tham số `project`                                                                                              | còn           | `9d6d5f60235d3f495f9b1d1d7b18d29337f30d5c1fc46a717a5cafe8db23ac7e` (= v16) |
| `h2_kiem_gia_update_items`      | Sau `parent = frappe.get_doc(...)` là `had_mapped_discount = parent.has_mapped_discount`, không còn dòng trống       | **neo 1 mất** | `e04987d10c87be79771865f943b8d76f9f7c1ef34ea9aa037793ab64760727f0` |

- Đổi `sha256` sang tuple.
- Viết lại neo 1 của `h2_kiem_gia_update_items` (`"\tparent = frappe.get_doc(parent_doctype, parent_doctype_name)\n\n"`) để khớp cả v15.83 lẫn v15.128, ví dụ bỏ `\n` thứ hai.

### ERP-03. CI ghim bản khác production

- **File:** `.github/workflows/ci.yml` dòng 36–38: `FRAPPE_REF v15.120.1`, `ERPNEXT_REF v15.83.2`, `HRMS_REF v15.51.0`.
- **Lỗi:**
  - Production đã chạy erpnext v15.128.0 + hrms v15.64.12, đúng bộ CI của `miyano_hrm` (frappe v15.129.0).
  - hrms ≥ v15.64.11 cần erpnext ≥ v15.128.0, nên bộ cũ không ghép được với `miyano_hrm`.
- **Cách sửa:**
  - Đổi sang erpnext v15.128.0, hrms v15.64.12, frappe theo bản production.
  - Ma trận RBAC sinh theo hrms v15.51.0: chạy job `rbac` để xem DocType nào lệch.

---

## 2. Chặn lên v16

### ERP-04. Hook `has_permission` trả `None`: v16 khoá người dùng trên 36 DocType

- **File:** `miyano_erp/access/scope.py:277-293`, hàm `has_permission`, 5 chỗ `return None`. Khai cho 36 DocType ở `miyano_erp/hooks.py:469-506`: Employee, Attendance, Leave Application, Salary Slip, Expense Claim, Timesheet, Contract…
- **Lỗi:** frappe v16, `frappe/permissions.py:483` `has_controller_permissions`:

  ```python
  for method in reversed(methods):
      controller_permission = frappe.call(method, doc=doc, ptype=ptype, user=user, debug=debug)
      if not controller_permission:
          return bool(controller_permission)
  return True
  ```

  `None` là falsy nên bị coi là từ chối. Trên v15, hook trả `None` thì bị bỏ qua; hook trả giá trị khác `None` thì Frappe dừng, không xét hook sau (kể cả của `hrms`). Vì vậy **không được** trả `True` trên v15. Trên v16, hook chỉ từ chối được, không cấp thêm quyền ngoài DocPerm, nên trả `True` an toàn.
- **Ảnh hưởng:**
  - Bench v16, RBAC tắt: một người dùng thường mở Employee, Attendance, Leave Application, Salary Slip đều gặp `PermissionError`. Thay hook bằng bản trả `True` thì mở được.
  - Đếm theo vai trò có quyền đọc: 37 cặp (người dùng, DocType) bị chặn, trên 11 DocType.
  - Báo cáo web không gặp lỗi này, có lẽ vì quét bằng tài khoản Administrator.
- **Cách sửa:**
  - Nhánh v16 riêng: đổi 5 chỗ `return None` thành `return True`.
  - Một nhánh chung: `KHONG_Y_KIEN = True if int(frappe.__version__.split(".")[0]) >= 16 else None`, rồi trả `KHONG_Y_KIEN`.
  - Sửa theo: docstring `scope.py:280`, chú thích `hooks.py:417` ("chỉ trả False hoặc None, không bao giờ True (R-2)"), quy tắc tương ứng trong `CLAUDE.md`.
- **Test:**
  - Các `assertIsNone(has_permission(...))` trong `access/tests/test_scope.py` (dòng 122, 126, 147, 159, 162, 173, 177, 193, 196, 207…) phải đổi theo.
  - Thêm một bài gọi qua Frappe thật: `frappe.has_permission("Employee", "read", doc=<tên>, user=<người dùng thường>)` phải là `True` khi RBAC tắt.

### ERP-05. Không tạo được Lead

- **File:**
  - `miyano_erp/miyano_crm/lead.py`, hàm `truoc_khi_tao`, dòng 27 và 42–43;
  - `miyano_erp/miyano_crm/du_lieu/tuy_bien.json` dòng 7.
- **Lỗi:**
  - v16 bỏ trường `Lead.campaign_name`, thay bằng các trường UTM: `utm_source` (Link UTM Source), `utm_medium`, `utm_campaign` (Link **UTM Campaign**), `utm_content`. DocType `Lead Source` bị xoá.
  - Dòng 42 đọc `doc.campaign_name` nên báo `AttributeError: 'Lead' object has no attribute 'campaign_name'`.
  - Dòng 27 gán `doc.campaign_name = c.name`: trên v16 giá trị này không được lưu.
  - Custom Field `Lead.custom_sec_mkt` (nhóm "Nguồn chiến dịch & Marketing") có `insert_after: campaign_name`, nên trên v16 rơi xuống cuối form.
- **Ảnh hưởng:** mọi Lead mới đều không lưu được: tạo tay trên form, từ landing page, từ bot tư vấn, từ Meta Lead Ads.
- **Cách sửa:**
  - Trước mắt: đổi dòng 42–43 sang `doc.get("campaign_name")` để không vỡ.
  - Đầy đủ:
    - Patch v16 `erpnext/patches/v15_0/migrate_to_utm_analytics.py` tạo cho mỗi `Campaign` một `UTM Campaign` cùng tên, nối ngược bằng trường `crm_campaign`.
    - Dòng 27 trên v16: gán `doc.utm_campaign = frappe.db.get_value("UTM Campaign", {"crm_campaign": c.name})`.
    - Dòng 42: lấy Campaign qua `UTM Campaign.crm_campaign`.
    - `tuy_bien.json`: đổi `insert_after` sang `utm_campaign` trên nhánh v16.
  - Cần người phụ trách CRM quyết định: Lead đang có Custom Field riêng `custom_utm_campaign`, `custom_utm_source`, trùng việc với trường UTM chuẩn của v16. Giữ, hay chuyển sang trường chuẩn.
- **Kiểm:** tạo Lead trên form, có và không có UTM chiến dịch.

### ERP-06. Bản vá lõi trên v16

"Neo" là số lần mỗi đoạn neo có trong hàm v16, cần đúng 1. Chỉ dùng mã băm v16 **sau khi** đã đọc lại hàm và sửa đoạn neo (`CLAUDE.md`, mục Phiên bản).

| Module                 | Bản vá                          | Hàm gốc (erpnext)                                             | Neo v16   | Mã băm v16 |
| ---------------------- | ------------------------------- | ------------------------------------------------------------- | --------- | ---------- |
| `access`               | `je_he_thong_doanh_thu_phan_bo` | `accounts/deferred_revenue.py` `book_revenue_via_journal_entry` | [1]     | `da11297ed40f73e713f6e0ab16245a943c34699262054089b5ef77919e0ccb9d` |
| `access`               | `je_he_thong_doi_tru_cong_no`   | `payment_reconciliation.py` `reconcile_dr_cr_note`           | [1]       | = v15.128 (ERP-02) |
| `access`               | `je_he_thong_chenh_lech_ty_gia` | `accounts/utils.py` `create_gain_loss_journal`               | [1]       | = v15.128 (ERP-02) |
| `access`               | `je_he_thong_phan_bo_tam_ung`   | `AccountsController.create_advance_and_reconcile`             | [1]       | `fa1c55dc0bcfb4c3acc78c8ed60c96537f49a9fc8acf12b16f20f64bca3ef437` |
| `access`               | `h2_kiem_gia_update_items`      | `accounts_controller.py` `update_child_qty_rate`             | [0,1,1,1] | `3b8acf416730669235f95cec7c524313b6bc7ac5e4b6f18c19bb1b205d606d84` |
| `miyano_core`          | `dia_chi_get_party_details`     | `accounts/party.py` `_get_party_details`                     | [0,1]     | `eaac3af06d2d5dc5c2bd50ad5a0ab89a6f53188a5be05a4020fe60ed76d343ab` |
| `miyano_core`          | `dia_chi_set_address_details`   | `accounts/party.py` `set_address_details`                    | [1,1,1]   | = v15.128 (ERP-01) |
| `miyano_core`          | `dia_chi_selling_controller`    | `SellingController.set_missing_lead_customer_details`         | [1,0]     | `410414f0c1e94f271a8ff17edcd418232b86be0a48c14a1d9651b7286612dccb` |
| `miyano_material_code` | `ncc_mr_items_of_supplier`      | `material_request.py` `get_items_based_on_default_supplier`  | [0]       | `466b4b9967b59dc713494b3f036fea584255acc97ff3657d9ca310f72bfc973b` |
| `miyano_material_code` | `ncc_mr_supplier_query`         | `material_request.py` `get_default_supplier_query`           | —         | **hàm bị xoá** |
| `vietnam_accounting`   | `tt99_get_chart`                | `chart_of_accounts.py` `get_chart`                           | (bọc hàm) | = v15.128 (ERP-02) |
| `vietnam_accounting`   | `vn_tax_templates`              | `taxes_setup.py` `setup_taxes_and_charges`                   | (bọc hàm) | = v15.128 (ERP-02) |

- Khớp sẵn trên v16, không phải làm gì: `ncc_get_item_defaults`, `ncc_buying_controller`, `ncc_production_plan`, `ncc_quotation_comparison`, `vn_country_fixtures`, `accounting_period_bootstrap`.
- `miyano_core`: neo 1 của `_get_party_details` (`"\tpos_profile=None,\n):\n"`) và neo 2 của `set_missing_lead_customer_details` (`"\t\t\t\tcompany_address=self.get("company_address"),\n\t\t\t)\n"`) không còn. Hỏng một là mất cả ba, tức là lỗi ERP-01 quay lại.
- `ncc_mr_supplier_query`: erpnext v16 không còn `get_default_supplier_query`. Tìm query mà ô chọn NCC trên Material Request v16 đang gọi, rồi vá hàm đó hoặc dùng `standard_queries` / `set_query` phía client. Hoặc bỏ bản vá nếu v16 đã lọc theo Supplier Items.

---

## 3. Mức cao

### ERP-07. 6 chỗ dùng hàm SQL dạng chuỗi

| # | File                                                           | Dòng                           | Đoạn lỗi                                                  | Ảnh hưởng                                                    |
| - | -------------------------------------------------------------- | ------------------------------ | --------------------------------------------------------- | ------------------------------------------------------------ |
| 1 | `miyano_erp/public/js/miyano_buying_selling/sales_order_list.js`   | 39                             | `` `sum(${cfg.amount}) as total` ``, `"count(name) as cnt"` | Danh sách Sales Order lỗi ở dòng tổng tiền                   |
| 2 | `miyano_erp/public/js/miyano_buying_selling/purchase_order_list.js` | 69                             | như trên                                                  | Danh sách Purchase Order                                     |
| 3 | `miyano_erp/public/js/miyano_buying_selling/payment_entry_list.js`  | 39                             | như trên                                                  | Danh sách Payment Entry (đã thấy lỗi trên giao diện)         |
| 4 | `miyano_erp/contract_management/du_lieu/custom_html_block.json`     | 6, block "Dashboard quản trị hợp đồng" | `"sum(base_grand_total) as g"`, `"sum(outstanding_amount) as o"`, ở hai lời gọi: Purchase Invoice và Sales Invoice | Mở workspace **Hợp đồng** hiện popup lỗi |
| 5 | `miyano_erp/supply_notification/preview.py`                         | 250 (`point_stats`)            | `"count(name) as total"`                                  | Thống kê điểm nhận thông báo cung ứng                        |
| 6 | `miyano_erp/supply_notification/department_catalog.py`              | 150                            | `"count(name) as total"`                                  | Danh mục theo khoa/phòng                                     |

- Cách sửa: xem "Quy tắc v16" ở đầu file.
- Đã quét lại cả `.py`, `.js`, `.json` của app ngày 11/12: ngoài 6 chỗ trên không còn chỗ nào (không tính chú thích và SQL thô).
- Block số 4 là dữ liệu do app đẩy vào site. Sửa JSON rồi cho bước cài đặt dữ liệu cập nhật lại block, không sửa tay trên site.

### ERP-08. Form Fast EInvoice Document không hiện nút thao tác

- **File:** `miyano_erp/miyano_einvoice/doctype/fast_einvoice_document/fast_einvoice_document.js:231`, hàm `render_validation`.
- **Lỗi:** `frm.dashboard.wrapper.find(...)` báo `TypeError: Cannot read properties of undefined (reading 'find')`, vì v16 không còn `frm.dashboard.wrapper`. Đây là chỗ duy nhất trong hai app dùng `frm.dashboard.wrapper`.
- **Ảnh hưởng:** `render_buttons` chạy sau nên không chạy. Form không có nút nghiệp vụ, chỉ còn Save, nên không gửi hay kiểm tra được với Fast. Đã thấy trên FEI-2026-00003, trạng thái "01 - Nháp".
- **Cách sửa (chạy cả v15 lẫn v16):** `frm.$wrapper.find("[data-fei-field]").on("click", ...)`.

---

## 4. Mức trung bình

### ERP-09. Report "Báo giá chưa chốt" lỗi `Unknown column 'q.workflow_state'`

- **File:** `miyano_erp/miyano_reports/du_lieu/reports.json:634`.
- **Lỗi:**
  - Truy vấn đọc `q.workflow_state` của Quotation. Cột này chỉ có khi site có Workflow cho Quotation.
  - `miyano_erp` không tạo Workflow này; `miyano_reports/tests/test_bao_cao.py:16` cũng ghi chú điều đó.
  - Site chính có Workflow nên không lỗi; site trắng hay `miyano2` thì lỗi.
- **Cách sửa (chọn một):**
  - Đóng gói Workflow Báo giá vào app.
  - Bỏ cột "Bước duyệt".
  - Chuyển sang Script Report, chỉ lấy cột này khi Quotation có `workflow_state`.
- **Đã chọn (11/12/2026): Script Report.** Workflow của Báo giá trên site chính là "Quotation - Client Portal" của cổng khách hàng, tạo tay, không có trong app này, trong bản fork hay trong `miyano_portal`: đóng gói vào app này là áp quy trình cổng lên mọi site. Không bỏ cột vì cả 5 báo giá đang mở trên site chính đều có bước của cổng. Workflow nên vào `miyano_portal`, cạnh `setup/install_workflow.py` (kế hoạch nâng cấp mục 6.5). Chi tiết: `docs/miyano_reports/LUU_Y_QUAN_TRONG.md`.

### ERP-10. `MiyanoCompany` chép một hàm gốc đã đổi

- **File:** `miyano_erp/vietnam_accounting/overrides/company.py`.
- **Lỗi:** so `Company` của erpnext v15.128 với v16, 4 phương thức lớp Miyano ghi đè có hàm gốc đổi:
  - `validate`, `set_default_accounts`, `on_trash` gọi `super()`: chỉ cần chạy lại test.
  - `create_default_departments` (dòng 101) **chép** hàm gốc, không gọi `super()`: phải so với bản v16 để không mất phần v16 thêm.

### ERP-11. `lam_tron.json` trỏ tới thứ v16 đã bỏ

- **File:** `miyano_erp/miyano_buying_selling/du_lieu/lam_tron.json`. Đo trên DB của hai site v16 sau migrate: Property Setter mồ côi của module Miyano Buying Selling.

| Trỏ tới                                                                                     | Ở v16                                                                          | Việc                                                        |
| ------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------ | ----------------------------------------------------------- |
| DocType `Advance Tax`, `Tax Withheld Vouchers`                                              | Bỏ. Khấu trừ thuế chuyển sang bảng con `Tax Withholding Entry`                 | Bỏ dòng. Xem có cần làm tròn trường của bảng mới không      |
| DocType `BOM Scrap Item`, `Job Card Scrap Item`                                             | Đổi thành `BOM Secondary Item`, `Job Card Secondary Item` (patch `co_by_product_patch`) | Chuyển sang DocType mới nếu trường tương ứng còn      |
| `tax_withholding_net_total`, `base_tax_withholding_net_total` của Purchase Invoice, Purchase Order, Purchase Receipt | Bỏ                                                       | Bỏ dòng                                                     |
| `party_balance`, `paid_from_account_balance`, `paid_to_account_balance` của Payment Entry    | Bỏ                                                                             | Bỏ dòng                                                     |
| `allocated_amount` của Advance Taxes and Charges                                            | Bỏ                                                                             | Bỏ dòng                                                     |

Hàm `dam_bao_*` đọc file này phải bỏ qua DocType, trường không có, không được báo lỗi.

### ERP-12. Ma trận RBAC trỏ tới thứ v16 đã bỏ

- **File:** `miyano_erp/access/permissions/matrix/`. Hậu quả khi bật RBAC: sync có thể lỗi.

| File                            | Không còn ở v16                                                                                                    |
| ------------------------------- | ------------------------------------------------------------------------------------------------------------------ |
| `doctypes_frappe.json`          | Blog Category, Blog Post, Blog Settings, Blogger, Changelog Feed, Dropbox Settings, Energy Point Log, Energy Point Rule, Energy Point Settings, Google Drive, Marketing Campaign, Newsletter, S3 Backup Settings, Transaction Log |
| `doctypes_erpnext_finance.json` | Lead Source, Repost Accounting Ledger Settings                                                                     |
| `doctypes_erpnext_scm.json`     | Closing Stock Balance, Advance Tax, Tax Withheld Vouchers                                                          |
| `doctypes_erpnext_setup.json`   | Homepage, Homepage Section                                                                                         |
| `doctypes_hrms.json`            | Daily Work Summary, Daily Work Summary Group, Identification Document Type, Interview Round, Upload Attendance     |
| `reports_ui.json`               | Report: Employee Billing Summary, Professional Tax Deductions, Project Billing Summary, Provident Fund Deductions, Supplier-Wise Sales Analytics, Transaction Log Report. Page: team-updates |

Bỏ các dòng đó trên nhánh v16, hoặc cho sync bỏ qua DocType không có. Chạy job `rbac` của CI trên v16 để xác nhận.

**Đo lại 11/12/2026:** DocType, Report, Page v16 bỏ thì validate và sync vốn đã bỏ qua (chỉ cảnh báo). Lỗi thật trên v16 là 49 lỗi validate: 29 DocType mới của erpnext/hrms v16 chưa có trong ma trận, 20 trường v16 đặt permlevel > 0 chưa khai. Còn lỗi thì sync dừng.

**Quyết định (11/12/2026).** Nguyên tắc: DocType đổi tên thì chép quyền cũ; code v16 tự tạo bản ghi theo quyền người dùng (không bỏ qua kiểm tra quyền) thì cấp quyền, nếu không chức năng đang dùng hỏng; còn lại `g1_only`, có quy trình thì mở thêm.

| DocType | Lý do | Quyền |
| --- | --- | --- |
| Stock Closing Entry | Tên mới của Closing Stock Balance | AM: CRWSXA |
| Stock Closing Balance | Stock Closing Entry sinh ra, không kiểm quyền | AM: R |
| Employee Document Type | Tên mới của Identification Document Type | `ref_master`, HU: CRW, HM: CRWD |
| Process Period Closing Voucher | Submit Period Closing Voucher tạo và submit bản ghi này theo quyền người dùng | AU: R, AM: CRWSXA |
| Bank Account Balance | Cập nhật số dư theo sao kê tạo bản ghi này theo quyền người dùng | AU: CRW, AM: CRW |
| Bank Statement Import Log | Người dùng tạo khi nhập sao kê | AU: CRW, AM: CRW |
| Employee Benefit Ledger | Submit Salary Slip có khoản phúc lợi ghi bản ghi này | HM: CR, AM: R; thêm vào `salary_doctypes` |
| Holiday List Assignment | v16 lấy lịch nghỉ của nhân viên từ đây | `ref_master`, HU: CRW, HM: CRWSXA |
| Delivery Schedule Item | Sales Order sinh ra, người dùng chỉ xem | R cho SU, SM, STU, STM, AU, AM, PU |
| Financial Report Template, Account Category, Tax Withholding Group, Bank Transaction Rule | Cấu hình kế toán mới của v16 | AU: R, AM: CRW |

`g1_only` (16): Proforma Invoice, Item Lead Time, Item Standard Cost, Master Production Schedule, Sales Forecast, Workstation Operating Component, Subcontracting Inward Order, Overtime Type, Overtime Slip, Leave Adjustment, Arrear, Payroll Correction, Asset Request, Bank Details Change Request, Job Opening Template, HR Telemetry Milestone. Tăng ca (Overtime) để `g1_only` là cố ý, để không chạy song song với cách tính OT riêng của Miyano.

Trường mức quyền cao:

- User `role_profiles`; Customer, Item `allowed_companies`, `company_restrictions_section`, `restrict_to_companies`: thêm vào mức 1 đang có, quyền thực tế không đổi.
- Supplier, 3 trường giới hạn theo công ty: mức 1 cho PM đọc và ghi (ô PM thêm W1), như mặc định ERPNext.
- Project `users`, `copied_from`: mức 1, PJU và AM đọc, PJM ghi (PJU: R R1, PJM: CRW O W1, AM: R R1).
- Address `is_your_company_address`: mức 1, chỉ AM đọc và ghi (thêm ô AM: R W1), như mặc định ERPNext v16. Trên v16 người không có quyền ghi mức 1 này không gắn được địa chỉ vào Company.
- Cheque Print Template (2 trường), Appointment Booking Settings (4), CRM Settings (2): mức 1 chỉ System Manager (thêm ô SYS: W1).

**Khác với quyết định, có lý do:**

- **Chưa xoá** Closing Stock Balance và Identification Document Type khỏi ma trận: hai DocType này còn trên erpnext v15.128.0 và hrms v15.64.12 (production, CI). Xoá thì validate trên v15 báo "DocType trên site chưa có trong ma trận" và sync dừng. Trên v16 chúng chỉ là cảnh báo. Xoá sau khi production lên v16. `access/tests/test_matrix_data.py::test_doctype_doi_ten_o_v16_mang_quyen_cua_ten_cu` giữ quyền tên mới khớp tên cũ.
- Employee `custom_ghi_chu_noi_bo`: không có trên `miyano2` (không có Custom Field này, Employee không có trường permlevel > 0), nên không khai, không xoá gì.

**Sửa thêm cho v15.** Các trường chỉ v16 có (`allowed_companies`… của Customer, Item, Supplier; `role_profiles` của User) mà bước schema của sync gặp trên v15 thì `frappe.throw` và cả lần sync dừng. Nay bước schema bỏ qua trường site không có, validate báo cảnh báo "khai trong permlevel nhưng không có trên site". Process Period Closing Voucher và Job Opening Template có cả trên erpnext v15.128.0 / hrms v15.64.12: thiếu trong ma trận thì job `rbac` v15 của CI (đã ghim v15.128.0 ở ERP-03) cũng lỗi; nay đã có.

**Lưu ý v15:** khi bật RBAC trên v15, bước schema đặt permlevel 1 cho Project `users`, `copied_from`, Address `is_your_company_address`, Cheque Print Template, Appointment Booking Settings, CRM Settings (v15 để mức 0), tức là theo mặc định của v16.

---

## 5. Mức thấp

### ERP-13. Workspace còn link chết

- **File:** `miyano_erp/miyano_workspace/du_lieu/workspaces.json`. Bấm vào link báo "Not found". Workspace **Website** và **Calendar** báo lỗi ngay khi mở.

| Workspace     | Link lỗi                                                            |
| ------------- | ------------------------------------------------------------------- |
| Buying        | Report: Supplier-Wise Sales Analytics                               |
| CRM           | DocType: Lead Source, Newsletter                                    |
| Selling       | DocType: Lead Source                                                |
| Manufacturing | Report: BOM Stock Report                                            |
| Projects      | Report: Project Billing Summary                                     |
| Tools         | DocType: Newsletter                                                 |
| Users         | Page: user-profile                                                  |
| Integrations  | DocType: Dropbox Settings, S3 Backup Settings, Google Drive         |
| Website       | DocType: Blog Post, Blogger, Blog Category                          |
| Calendar, Education | DocType của `education`: Course Schedule, Program Enrollment, Student Attendance… (`miyano2` không cài education, xem ERP-15) |

- Cách sửa: bỏ các link trên khỏi file, hoặc thay bằng chức năng tương đương trên v16. Ví dụ Lead Source → UTM Source.
- v16 có sidebar và màn hình desktop mới, nên ngoài link chết, cần mở thử từng workspace.

### ERP-14. `bao_cao` chưa biết hai mục do v16 tạo

- **File:** `miyano_erp/module_defs.py`.
- **Lỗi:** sau migrate v16, `bao_cao` báo hai mục do chính v16 tạo, không phải ai tạo tay:
  - `tao_tay`: Module Def `Custom Workspaces`, do patch `frappe/patches/v16_0/backfill_workspace_module.py` tạo.
  - `mo_coi`: Module Def `Social`. v16 bỏ module này, còn sót dòng Module Def.
- **Cách sửa:** dạy `bao_cao` biết hai tên này.

### ERP-15. `doctype_js` cho DocType của `education`

- **File:** `miyano_erp/hooks.py`. `doctype_js` / `doctype_list_js` trỏ tới Course Enrollment, Course Schedule, Monthly Training Plan, Program, Student Group (dòng 128 cho Course Schedule).
- **Lỗi:** cả bench v16 thử lẫn `miyano2` đều không cài `education`, nên chưa kiểm được trên v16. Production có education.
- **Việc:** nếu site chính dùng education cho "Đào tạo nội bộ", cài education v16 trên site thử rồi kiểm phần này.

---

## 6. Rà rộng và hạ tầng

### ERP-16. Rà theo bảng 5.2 của `chuan-bi-nang-cap-v16.md`

Số đo lại trên `bb1fdbf`, không tính `tests/` trừ dòng ghi "kể cả test":

| Việc                                                       | Đo được                                                                                                          | Ghi chú                                                                 |
| ---------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------- |
| `frappe.db.commit()`: v16 cấm trong doc hook                | 6 chỗ: `miyano_einvoice/gateway.py:157`, `miyano_jira/jira_issue.py:161`, `jira_settings.py:119`, `item_code_rule.py:700`, `access/permissions/sync.py:141`, `testing.py:90` | Không chỗ nào nằm trực tiếp trong `doc_events`. Dò thêm đường gọi gián tiếp |
| Thứ tự mặc định đổi từ `modified` sang `creation`          | 257 lệnh `get_all` / `get_list`                                                                                  | Chỗ cần "bản ghi mới nhất" phải ghi rõ `order_by`. Sai mà không báo lỗi |
| URL `/app/` ghi cứng                                        | 42 chỗ                                                                                                           | Báo cáo web xác nhận `/app/...` tự chuyển sang `/desk/...`: ưu tiên thấp |
| Mẫu in: class CSS đổi, PDF in bằng Chromium                 | 1 chỗ `.print-format` / `.section-break`, 2 chỗ `get_pdf`                                                        | In thử mọi mẫu in ra PDF trên v16                                       |
| `item_wise_tax_detail` thành bảng con                       | 1 (chú thích)                                                                                                    | Đối chiếu thuế theo dòng ở HĐĐT trên số liệu thật                       |
| `default_warehouse` chuyển từ Stock Settings sang Company   | 3                                                                                                                | Rà ở Warehouse Operations, mã vật tư                                    |
| `frappe.flags.in_test` → `frappe.in_test` (kể cả test)      | 25                                                                                                               | Chỉ làm trên nhánh v16                                                  |
| `FrappeTestCase` (kể cả test)                               | 669                                                                                                              | Còn chạy ở v16, bỏ ở v17                                                |
| Bản dịch `.csv` → `.po`                                     | `translations/vi.csv`                                                                                            | `bench migrate-csv-to-po`, làm được trên v15                            |

### ERP-17. `pyproject.toml`, CI v16, `CLAUDE.md`

- `pyproject.toml`:
  - Hiện là `requires-python = ">=3.10"`, đổi thành `>=3.14`.
  - Khai `[tool.bench.frappe-dependencies]`: frappe `>=16.60.0,<17.0.0`, erpnext `>=16.50.0,<17.0.0`.
- CI: đang chạy Python 3.12, MariaDB 10.11. Đổi sang Python 3.14, Node 24, MariaDB 11.8, có Chromium cho bài in PDF. Giữ đủ ba job.
- `CLAUDE.md`:
  - Bảng phiên bản.
  - Đường dẫn production là `/home/mvl/frappe-bench`, user `mvl`.
  - Quy tắc `has_permission` (ERP-04).
  - Hai bench trên máy dev đã lên v16.

---

## Phụ lục. Phát hiện phụ, không do v16

- `miyano_buying_selling/du_lieu/form_dot_2.json:130`: `Customer.custom_ten_viet_tat` có `insert_after: custom_ma_ngan`, mà `custom_ma_ngan` chỉ có trên production (tạo tay), app không có. Trên site trắng, trường này rơi xuống cuối form.
- `doctypes_hrms.json` của ma trận RBAC còn `MVL Payroll Settings`, DocType của fork. Sau khi tách hrms, nó đã thành tab trên Payroll Settings.

---

## 7. Kiểm sau khi sửa

Chạy trên site thử, không chạy test trên `miyano2` khi chưa đồng ý. `bench console` không qua `before_request`: gọi `apply()` như dưới đây.

**Bản vá lõi** (ERP-01, ERP-02, ERP-06):

```python
# bench --site <site> console < kiem.py
import importlib
for m in ["miyano_erp.access.core_patches", "miyano_erp.miyano_core.core_patches",
          "miyano_erp.miyano_material_code.core_patches", "miyano_erp.vietnam_accounting.core_patches"]:
    cp = importlib.import_module(m)
    cp.apply()
    print("KQ", m, "không vá:", sorted(cp.FAILED) or "không có")
```

**Quyền** (ERP-04): `frappe.has_permission("Employee", "read", doc=<tên>, user=<người dùng thường>)` phải là `True` khi RBAC tắt. Thử thêm Attendance, Leave Application, Salary Slip, Contract.

**Property Setter mồ côi** (ERP-11): trong `bench --site <site> mariadb`:

```sql
select name, doc_type, field_name, property from `tabProperty Setter` ps
where ps.module = 'Miyano Buying Selling'
  and (not exists (select 1 from tabDocType d where d.name = ps.doc_type)
       or (ps.doctype_or_field = 'DocField'
           and not exists (select 1 from tabDocField f where f.parent = ps.doc_type and f.fieldname = ps.field_name)
           and not exists (select 1 from `tabCustom Field` c where c.dt = ps.doc_type and c.fieldname = ps.field_name)));
```

**Production, bản vá đang không áp** (ERP-01, ERP-02). User chạy trên VPS:

```bash
cd ~/frappe-bench
grep -h "KHÔNG vá" logs/web.error.log logs/worker.error.log | sed -E 's/\(sha256 [0-9a-f]+\)//' | sort | uniq -c
```

Sau khi ERP-01, ERP-02 lên production, lệnh này không được ra dòng mới.

**Danh sách bấm thử trên giao diện:**

- [ ] Thủ kho (chỉ có Stock User / Stock Manager) ghi lượt lấy trên trang Lấy hàng PDA (ERP-01)
- [ ] Người dùng thường mở Employee, Attendance, Leave Application, Salary Slip, Contract (ERP-04)
- [ ] Tạo Lead trên form, có và không có UTM chiến dịch; nhóm "Nguồn chiến dịch & Marketing" đúng chỗ (ERP-05)
- [ ] Danh sách Sales Order, Purchase Order, Payment Entry hiện dòng tổng tiền; mở workspace Hợp đồng (ERP-07)
- [ ] Mở Fast EInvoice Document nháp: hiện đủ nút thao tác (ERP-08)
- [ ] Mở report "Báo giá chưa chốt" trên site không có Workflow Báo giá (ERP-09)
- [ ] Tạo công ty VN mới theo TT99 trên site thử (ERP-02, ERP-10)
- [ ] Mở các workspace ở ERP-13: không còn link "Not found"
- [ ] `bao_cao` sau migrate không còn `Custom Workspaces`, `Social` (ERP-14)

**Sau khi bật RBAC trên v16 (ERP-12).** v16 có bản vá tự thêm quyền mới vào Custom DocPerm (ví dụ quyền "select" để chọn được ô liên kết); bước sync xoá các dòng đó của role được quản lý. Đăng nhập bằng đúng vai trò:

- [ ] SU, PU, STU: chọn được các ô liên kết Bank Account, Batch, Account
- [ ] AM: submit Period Closing Voucher
- [ ] AU: cập nhật số dư ngân hàng theo sao kê
- [ ] HM: submit Salary Slip có khoản phúc lợi
- [ ] AM: tạo Stock Closing Entry
