# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Chuẩn bị site trống để chạy test của miyano_erp (`bench run-tests --app miyano_erp`).

Test HĐĐT được viết cho site `miyano`: công ty "Miyano" (viết tắt "M", Việt Nam,
VND, hệ thống tài khoản TT99 có tài khoản 33311), kho "Stores - M". Site mới tạo
không có những thứ đó, và `before_tests` của erpnext lại dựng công ty Mỹ
"Wind Power LLC" — nên app tự dựng công ty Miyano khi site chưa có công ty nào.
Site đã có công ty thì để nguyên.
"""

import frappe
from frappe.utils import now_datetime

COMPANY = "Miyano"
VN_CHART = "Vietnam - Chart of Accounts (Thông tư 99/2025/TT-BTC)"


def before_tests():
	frappe.clear_cache()

	if not frappe.db.a_row_exists("Company"):
		from frappe.desk.page.setup_wizard.setup_wizard import setup_complete

		year = now_datetime().year
		setup_complete(
			{
				"currency": "VND",
				"full_name": "Test User",
				"company_name": COMPANY,
				"company_abbr": "M",
				"timezone": "Asia/Ho_Chi_Minh",
				"industry": "Healthcare",
				"country": "Vietnam",
				"fy_start_date": f"{year}-01-01",
				"fy_end_date": f"{year}-12-31",
				# Tiếng Anh để tên kho mặc định là "Stores - M" như site `miyano`.
				"language": "english",
				"company_tagline": "Testing",
				"email": "test@miyano.com.vn",
				"password": "test",
				"chart_of_accounts": _chart_of_accounts(),
			}
		)

	if frappe.db.exists("Company", COMPANY):
		_wire_company_defaults(COMPANY)

	# Như patch `erpnext.patches.v15_0.set_vnd_rounding_settings` của fork — patch không
	# chạy trên site tạo mới, mà HĐĐT tính tiền theo đúng hai cấu hình này.
	frappe.db.set_single_value("System Settings", "rounding_method", "Commercial Rounding")
	frappe.db.set_single_value("Accounts Settings", "round_row_wise_tax", 1)
	frappe.clear_cache()

	_ensure_outgoing_email_account()

	from erpnext.setup.utils import _enable_all_roles_for_admin, set_defaults_for_tests

	_enable_all_roles_for_admin()
	set_defaults_for_tests()
	frappe.db.commit()


def _ensure_outgoing_email_account():
	"""Tài khoản email gửi đi mặc định cho site trống.

	Thông báo chuỗi cung ứng xếp thư vào Email Queue; không có tài khoản gửi đi mặc định
	thì `frappe.sendmail` ném `OutgoingEmailError` và mọi bài test gửi thư đều đỏ. Trong
	test không có thư nào ra khỏi máy. Site đã có tài khoản gửi đi mặc định thì để nguyên.
	"""
	if frappe.db.exists("Email Account", {"default_outgoing": 1, "enable_outgoing": 1}):
		return
	account = frappe.get_doc(
		{
			"doctype": "Email Account",
			"email_account_name": "_Test Miyano ERP",
			"email_id": "test-outgoing@example.com",
			"enable_outgoing": 1,
			"default_outgoing": 1,
			"enable_incoming": 0,
			"smtp_server": "localhost",
			"smtp_port": 2525,
			"awaiting_password": 1,
		}
	)
	account.flags.ignore_validate = True
	account.insert(ignore_permissions=True, ignore_mandatory=True)


def _chart_of_accounts():
	"""Hệ tài khoản TT99 nếu có, không thì hệ "Standard" của erpnext gốc.

	TT99 nay nằm trong miyano_erp (`vietnam_accounting`), không còn trong erpnext. Hàm
	của app trả danh sách của lõi cộng TT99 của app, nên đúng cả khi erpnext trên bench
	còn hay đã gỡ hệ TT99.
	"""
	from miyano_erp.vietnam_accounting.chart import get_charts_for_country

	return VN_CHART if VN_CHART in get_charts_for_country("Vietnam") else "Standard"


# Tài khoản mặc định của công ty theo số TT99 — cùng bộ số mà kiểm tra go-live của
# erpnext (`regional/vietnam/go_live._check_company_defaults`) đòi.
_DEFAULTS_BY_NUMBER = {
	"default_receivable_account": "131",
	"default_payable_account": "331",
	"default_inventory_account": "156",
	"default_expense_account": "632",
	"default_income_account": "511",
	"stock_adjustment_account": "632",
}


def _leaf_account(company, number):
	"""Tài khoản chi tiết có đúng số đó, hoặc tài khoản chi tiết đầu tiên dưới số đó."""
	exact = frappe.db.get_value(
		"Account", {"company": company, "account_number": number, "is_group": 0}, "name"
	)
	if exact:
		return exact
	return frappe.db.get_value(
		"Account",
		{"company": company, "account_number": ["like", f"{number}%"], "is_group": 0},
		"name",
		order_by="account_number asc",
	)


def _wire_company_defaults(company):
	"""Chỉ điền ô còn trống; ô đã có giá trị thì giữ nguyên."""
	comp = frappe.get_doc("Company", company)
	values = {}
	for field, number in _DEFAULTS_BY_NUMBER.items():
		if comp.get(field):
			continue
		account = _leaf_account(company, number)
		if account:
			values[field] = account
	if values:
		frappe.db.set_value("Company", company, values)
