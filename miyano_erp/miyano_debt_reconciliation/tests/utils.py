# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Fixture dùng chung cho test Đối chiếu công nợ.

Site ``miyano`` không có ``_Test Company``: test tự tạo công ty VN (TT99) và đối tác có
hậu tố ngẫu nhiên — ``FrappeTestCase`` rollback theo class, không theo từng test.
Custom field của module đã được migrate tạo sẵn; KHÔNG gọi ``setup.run()`` trong test vì
DDL sẽ commit giao dịch test.
"""

import frappe

from miyano_erp.testing import VN_CHART, _chart_of_accounts

# erpnext gốc không có hệ TT99: dùng hệ "Standard" rồi gán số hiệu TT99 cho các tài
# khoản lá mà test cần, để ``account(company, "331")``… tìm được như trên site thật.
_STANDARD_NUMBERS = (
	("131", {"account_type": "Receivable"}),
	("331", {"account_type": "Payable"}),
	("4211", {"root_type": "Equity"}),
)


def make_vn_company(name, abbr):
	chart = _chart_of_accounts()
	company = frappe.get_doc(
		{
			"doctype": "Company",
			"company_name": name,
			"abbr": abbr,
			"default_currency": "VND",
			"country": "Vietnam",
			"chart_of_accounts": chart,
			"enable_perpetual_inventory": 1,
		}
	)
	company.flags.ignore_permissions = True
	company.insert()
	if chart != VN_CHART:
		_number_standard_accounts(company.name)
	return company.name


def _number_standard_accounts(company):
	for number, filters in _STANDARD_NUMBERS:
		if account(company, number):
			continue
		name = frappe.db.get_value(
			"Account", {"company": company, "is_group": 0, **filters}, "name", order_by="lft asc"
		)
		frappe.db.set_value("Account", name, "account_number", number)


def get_company(name, abbr):
	ensure_outgoing_email_account()
	if frappe.db.exists("Company", name):
		return name
	return make_vn_company(name, abbr)


def ensure_outgoing_email_account():
	"""Gửi biên bản cần tài khoản email gửi đi mặc định — site `miyano` có sẵn, site test
	trống thì không. Test chỉ xét email vào hàng đợi, không gửi thật nên SMTP để giả."""
	if frappe.db.exists("Email Account", {"enable_outgoing": 1, "default_outgoing": 1}):
		return
	frappe.get_doc(
		{
			"doctype": "Email Account",
			"email_account_name": "_Test DR Outgoing",
			"email_id": "dr-test@example.com",
			"enable_outgoing": 1,
			"default_outgoing": 1,
			"smtp_server": "smtp.example.com",
			"no_smtp_authentication": 1,
		}
	).insert(ignore_permissions=True)


def account(company, number):
	return frappe.db.get_value("Account", {"company": company, "account_number": number}, "name")


def _leaf_group(doctype):
	"""Nhóm lá đầu tiên (erpnext không cho chọn nhóm cha); site chưa có thì tạo một nhóm test."""
	name = frappe.db.get_value(doctype, {"is_group": 0}, "name", order_by="lft asc")
	if name:
		return name
	field = frappe.scrub(doctype)
	root = frappe.db.get_value(doctype, {"is_group": 1, f"parent_{field}": ("is", "not set")}, "name")
	return (
		frappe.get_doc({"doctype": doctype, f"{field}_name": f"_Test DR {doctype}", f"parent_{field}": root})
		.insert(ignore_permissions=True)
		.name
	)


def make_party(party_type, prefix="_Test DR", **fields):
	name = f"{prefix} {party_type} {frappe.generate_hash(length=6)}"
	if party_type == "Customer":
		doc = {
			"doctype": "Customer",
			"customer_name": name,
			"customer_group": _leaf_group("Customer Group"),
			"territory": "All Territories",
		}
	else:
		doc = {"doctype": "Supplier", "supplier_name": name, "supplier_group": _leaf_group("Supplier Group")}
	doc.update(fields)
	return frappe.get_doc(doc).insert(ignore_permissions=True).name


def post(company, party_type, party, dr, cr, posting_date, account_name=None):
	"""JE ghi Nợ/Có TK 331/131 (hoặc ``account_name``) của đối tác, đối ứng 4211."""
	party_account = account_name or account(company, "331" if party_type == "Supplier" else "131")
	je = frappe.new_doc("Journal Entry")
	je.company = company
	je.posting_date = posting_date
	je.append(
		"accounts",
		{
			"account": party_account,
			"party_type": party_type,
			"party": party,
			"debit_in_account_currency": dr,
			"credit_in_account_currency": cr,
		},
	)
	je.append(
		"accounts",
		{
			"account": account(company, "4211"),
			"debit_in_account_currency": cr,
			"credit_in_account_currency": dr,
		},
	)
	je.flags.ignore_permissions = True
	je.insert()
	je.submit()
	return je


def minimal_pdf_bytes(marker=""):
	"""PDF hợp lệ tối thiểu (có xref) — Frappe parse file PDF khi lưu nên byte giả bị từ chối."""
	objects = [
		b"<</Type/Catalog/Pages 2 0 R>>",
		b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
		b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 3 3]>>",
	]
	out = b"%PDF-1.4\n%" + marker.encode() + b"\n"
	offsets = []
	for i, body in enumerate(objects, 1):
		offsets.append(len(out))
		out += f"{i} 0 obj".encode() + body + b"endobj\n"
	xref = len(out)
	out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
	out += b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets)
	out += f"trailer<</Size {len(objects) + 1}/Root 1 0 R>>\nstartxref\n{xref}\n%%EOF".encode()
	return out
