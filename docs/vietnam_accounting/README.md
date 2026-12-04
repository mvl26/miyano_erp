# Vietnam Accounting (kế toán VN theo TT99)

Chuyển từ mvl26/erpnext, nhánh `feat/vn-accounting-tt99`; nhánh này đã vào `develop` và code được lấy tại commit `95890ea`. Không chuyển phần Đối chiếu công nợ, đổi thương hiệu và bản dịch `vi.csv`.

| Trước (trong erpnext) | Nay (trong miyano_erp) |
|---|---|
| `erpnext/regional/vietnam/` (thiết lập công ty, kết chuyển 911, TT45, go-live, số dư đầu kỳ, nhóm quyền) | `miyano_erp/vietnam_accounting/` |
| 15 báo cáo (B01, B02, B03, B09, sổ cái, nhật ký chung, sổ chi tiết, sổ quỹ, sổ ngân hàng, 01/GTGT, quyết toán TNDN/TNCN…) và 4 mẫu in (phiếu thu/chi, nhập/xuất kho) trong module "Regional" | `vietnam_accounting/report/`, `vietnam_accounting/print_format/`, module "Vietnam Accounting" |
| `verified/vn_chart_of_accounts.json` (hệ thống tài khoản TT99) | `vietnam_accounting/chart_of_accounts/` |
| Mục "Vietnam" trong `country_wise_tax.json` | `vietnam_accounting/data/country_wise_tax_vietnam.json` |
| `hooks.py`: jinja `so_thanh_chu` | `miyano_erp/hooks.py` |
| `company.py`: tiền tệ theo nước, TK mặc định 413/141/334, chọn TK theo số hiệu, dọn Asset Category Account | `override_doctype_class` → `miyano_erp/vietnam_accounting/overrides/company.py` |
| Lõi chỉ đọc hệ thống tài khoản, mẫu thuế và thiết lập theo nước trong thư mục erpnext; lỗi `AccountingPeriod` khi tạo từ server | Vá hàm tập trung `miyano_erp/vietnam_accounting/core_patches.py` (có lý do, test, mã băm hàm gốc) và `override_whitelisted_methods` cho danh sách hệ thống tài khoản |
| Patch `reconfigure_miyano_to_tt99` | Không chuyển: production đã chạy xong. Hàm `reconfigure_company_to_vn_chart` vẫn nằm trong module |

Một số phần trước đây gọi vào module khác của bản erpnext đã sửa:
- Hàm `get_party_accounts` của Đối chiếu công nợ được chép vào `vietnam_accounting/utils.py`.
- einvoice dùng `miyano_erp.miyano_einvoice`.
- Kiểm nhóm quyền RBAC lúc go-live sẽ bỏ qua nếu site không có `erpnext.access`.

Tài liệu: `docs/vietnam_accounting/`.

**Triển khai:** nhánh này đi cùng nhánh `feat/tach-accounting-tt99-sang-miyano-erp` của mvl26/erpnext và phải lên trong cùng một lần `bench migrate`. Nhánh đó làm 3 việc:
- gỡ kế toán VN khỏi erpnext;
- đổi chỗ gọi `so_thanh_chu`, `VN_ROLE_PROFILES`, `make_vn_company` sang miyano_erp;
- thêm `miyano_erp` vào phạm vi app của RBAC.

Patch `vietnam_accounting.patches.chuyen_module_ke_toan_vn` (pre_model_sync) tạo Module Def "Vietnam Accounting" và đổi module của 15 báo cáo và 4 mẫu in trong DB.
