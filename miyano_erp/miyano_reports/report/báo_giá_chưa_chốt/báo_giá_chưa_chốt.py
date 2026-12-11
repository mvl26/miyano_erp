# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Báo giá chưa chốt — chuyển từ Query Report cùng tên của site chính.

Câu SQL, cột (nhãn, kiểu, độ rộng, thứ tự), bộ lọc và vai trò giữ nguyên như bản xuất. Khác duy
nhất: cột "Bước duyệt" đọc `Quotation.workflow_state`, trường chỉ có khi site có Workflow cho
Quotation. Trên site chính đó là Workflow "Quotation - Client Portal" của cổng khách hàng, tạo tay,
không thuộc app này. Site không có trường đó (site trắng, site không cài cổng) thì bỏ cột thay vì
lỗi `Unknown column 'q.workflow_state'`.

Cột trả về dạng chuỗi "Nhãn:Kiểu/Tuỳ chọn:Rộng" như Query Report, nên `fieldname` của từng cột
(Frappe lấy `scrub(nhãn)`) trùng với bản cũ: báo cáo tuỳ chỉnh, cột đã lưu của người dùng vẫn khớp.
"""

import frappe

# (biểu thức SQL, cột)
COT = (
	("q.name", "Báo giá:Link/Quotation:140"),
	("q.customer_name", "Khách hàng:Data:220"),
	("q.quotation_to", "Đối tượng:Data:90"),
	("q.transaction_date", "Ngày báo giá:Date:100"),
	("q.valid_till", "Hiệu lực đến:Date:100"),
	("datediff(curdate(), q.transaction_date)", "Số ngày chờ:Int:90"),
	("q.status", "Trạng thái:Data:110"),
	("q.workflow_state", "Bước duyệt:Data:140"),
	("q.base_grand_total", "Giá trị:Currency:140"),
	("q.owner", "Người lập:Link/User:160"),
)
BUOC_DUYET = "q.workflow_state"


def co_buoc_duyet() -> bool:
	return frappe.get_meta("Quotation").has_field("workflow_state")


def execute(filters=None):
	filters = filters or {}
	cot = [c for c in COT if c[0] != BUOC_DUYET or co_buoc_duyet()]
	# nosemgrep: frappe-semgrep-rules.rules.security.frappe-sql-format-injection -- chỉ ghép biểu thức cột là hằng `COT` trong code; bộ lọc đi qua tham số
	du_lieu = frappe.db.sql(
		f"""select {", ".join(bt for bt, _ in cot)}
		from `tabQuotation` q
		where q.docstatus in (0,1) and q.company = %(company)s
			and q.status not in ('Ordered','Lost','Cancelled','Expired')
		order by q.transaction_date desc""",
		{"company": filters.get("company")},
		as_list=True,
	)
	return [c for _, c in cot], du_lieu
