# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Báo giá chưa chốt — chuyển từ Query Report cùng tên của site chính.

Câu SQL, cột (nhãn, kiểu, độ rộng, thứ tự), bộ lọc và vai trò giữ nguyên như bản xuất. Khác duy
nhất: cột "Bước duyệt" đọc `Quotation.workflow_state`, trường chỉ có khi site có Workflow cho
Quotation. Trên site chính đó là Workflow "Quotation - Client Portal" của cổng khách hàng, tạo tay,
không thuộc app này. Site không có trường đó (site trắng, site không cài cổng) thì bỏ cột thay vì
lỗi `Unknown column 'q.workflow_state'`.

Cột trả về dạng dict: nhãn là chuỗi gốc tiếng Anh dịch lúc chạy, `fieldname` giữ đúng `scrub(nhãn tiếng
Việt)` mà bản Query Report cũ sinh ra, nên báo cáo tuỳ chỉnh, cột đã lưu của người dùng vẫn khớp.
"""

import frappe
from frappe import _

from miyano_erp.dich import N_

# (biểu thức SQL, nhãn, kiểu, tuỳ chọn, độ rộng, fieldname)
# fieldname giữ đúng scrub(nhãn tiếng Việt) của bản Query Report cũ: báo cáo tuỳ chỉnh, cột đã lưu của
# người dùng vẫn khớp khi nhãn đổi sang chuỗi gốc tiếng Anh (dịch lúc chạy).
COT = (
	("q.name", N_("Quotation"), "Link", "Quotation", 140, "báo_giá"),
	("q.customer_name", N_("Customer"), "Data", None, 220, "khách_hàng"),
	("q.quotation_to", N_("Counterparty"), "Data", None, 90, "đối_tượng"),
	("q.transaction_date", N_("Quotation Date"), "Date", None, 100, "ngày_báo_giá"),
	("q.valid_till", N_("Valid Till"), "Date", None, 100, "hiệu_lực_đến"),
	("datediff(curdate(), q.transaction_date)", N_("Days Waiting"), "Int", None, 90, "số_ngày_chờ"),
	("q.status", N_("Status"), "Data", None, 110, "trạng_thái"),
	("q.workflow_state", N_("Approval Step"), "Data", None, 140, "bước_duyệt"),
	("q.base_grand_total", N_("Value"), "Currency", None, 140, "giá_trị"),
	("q.owner", N_("Prepared By"), "Link", "User", 160, "người_lập"),
)
BUOC_DUYET = "q.workflow_state"


def _cot(nhan, kieu, tuy_chon, rong, ten):
	cot = {"label": _(nhan), "fieldtype": kieu, "width": rong, "fieldname": ten}
	if tuy_chon:
		cot["options"] = tuy_chon
	return cot


def co_buoc_duyet() -> bool:
	return frappe.get_meta("Quotation").has_field("workflow_state")


def execute(filters=None):
	filters = filters or {}
	cot = [c for c in COT if c[0] != BUOC_DUYET or co_buoc_duyet()]
	# nosemgrep: frappe-semgrep-rules.rules.security.frappe-sql-format-injection -- chỉ ghép biểu thức cột là hằng `COT` trong code; bộ lọc đi qua tham số
	du_lieu = frappe.db.sql(
		f"""select {", ".join(c[0] for c in cot)}
		from `tabQuotation` q
		where q.docstatus in (0,1) and q.company = %(company)s
			and q.status not in ('Ordered','Lost','Cancelled','Expired')
		order by q.transaction_date desc""",
		{"company": filters.get("company")},
		as_list=True,
	)
	return [_cot(*c[1:]) for c in cot], du_lieu
