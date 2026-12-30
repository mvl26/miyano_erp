# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Chuẩn bị site trống để chạy test của miyano_erp (`bench run-tests --app miyano_erp`).

Test được viết cho site dev cũ, nên giả định có sẵn hai công ty Việt Nam (VND, hệ thống
tài khoản TT99):

- "Miyano" (viết tắt "M", kho "Stores - M"): test HĐĐT và phần lớn các module khác;
- "Miyano Việt Nam" (viết tắt "MYN"), kho "Kho Miyano - MYN" (có tồn, đã bật quản lý vị trí) và
  "Hàng trả về - MYN" (chưa bật), khách hàng, nhà cung cấp và tài khoản khách cổng của site
  cũ: test Warehouse Operations.

Site mới tạo không có chúng. `before_tests` của erpnext lại dựng công ty Mỹ "Wind Power LLC"
(nó chạy trước hook này khi gọi `run-tests --module` không kèm `--app`). Vì vậy hook này
dựng cái còn thiếu: chạy setup wizard với công ty "Miyano" nếu site chưa qua setup, tạo
thẳng công ty nếu site đã có công ty khác. Công ty, kho đã có thì để nguyên.

Tạo công ty TT99 cần các bản vá lõi của `vietnam_accounting` được áp, tức ERPNext đúng bản
mà mã băm trong `core_patches` nhắm tới (CI ghim bản đó, xem `.github/workflows/ci.yml`).
"""

from contextlib import contextmanager

import frappe
from frappe.utils import cint, now_datetime

COMPANY = "Miyano"
VN_CHART = "Vietnam - Chart of Accounts (Thông tư 99/2025/TT-BTC)"

# Test Warehouse Operations: công ty, viết tắt và các kho (ngoài kho ERPNext tự tạo cùng công ty).
CONG_TY_KHO = "Miyano Việt Nam"
VIET_TAT_KHO = "MYN"
KHO_CO_SAN = ("Kho Miyano", "Hàng trả về")
# Kho đã bật quản lý vị trí khi còn tồn (site cũ: 103 dòng sổ). "Hàng trả về" để CHƯA bật: test
# dùng nó làm "kho khác chưa bật vị trí".
KHO_BAT_VI_TRI = "Kho Miyano"
# Hàng tồn sẵn trước khi bật: bật xong nằm ở ô "Chưa xếp", như báo cáo hàng chưa xếp đòi.
HANG_TON_SAN = "_Test Ton San Kho Miyano"
# Đối tác và tài khoản khách cổng (`miyano_portal`) của site dev cũ mà test Warehouse Operations
# dùng theo tên. Khách hàng KHÔNG có Address: `test_quyen_thu_kho` tự gắn địa chỉ khi cần.
KHACH_HANG = "Bệnh viện DEMO Miyano E2E"
NHA_CUNG_CAP = "hoang nam"
KHACH_CONG = "bvminhduc@demo.miyano"


@contextmanager
def tieng_viet():
	"""Chạy với giao diện tiếng Việt: chuỗi gốc là tiếng Anh, site test cũng tiếng Anh, còn bài thử so
	câu người dùng Việt đọc (lấy từ translations/vi.csv)."""
	cu = frappe.local.lang
	frappe.local.lang = "vi"
	try:
		yield
	finally:
		frappe.local.lang = cu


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

	_dam_bao_cong_ty(COMPANY, "M")
	_dam_bao_cong_ty(CONG_TY_KHO, VIET_TAT_KHO)
	_dam_bao_kho(CONG_TY_KHO, VIET_TAT_KHO, KHO_CO_SAN)
	_dam_bao_doi_tac()

	# Như patch `erpnext.patches.v15_0.set_vnd_rounding_settings` của fork — patch không
	# chạy trên site tạo mới, mà HĐĐT tính tiền theo đúng hai cấu hình này.
	frappe.db.set_single_value("System Settings", "rounding_method", "Commercial Rounding")
	frappe.db.set_single_value("Accounts Settings", "round_row_wise_tax", 1)
	frappe.clear_cache()

	_ensure_outgoing_email_account()

	from erpnext.setup.utils import _enable_all_roles_for_admin, set_defaults_for_tests

	_enable_all_roles_for_admin()
	set_defaults_for_tests()
	# Sau khi Administrator có Stock Manager: `bat_kho.bat` đòi vai trò đó.
	_bat_quan_ly_vi_tri(CONG_TY_KHO, f"{KHO_BAT_VI_TRI} - {VIET_TAT_KHO}")
	frappe.db.commit()


def nguoi_duyet_bat_buoc() -> dict:
	"""Người duyệt nghỉ phép / chi phí cho fixture Employee.

	Trên site đã đồng bộ RBAC, ma trận đặt `leave_approver` và `expense_approver` của Employee là
	bắt buộc (Property Setter). Fixture không chủ định kiểm người duyệt thì điền Administrator
	(vốn bỏ qua mọi kiểm quyền). Trường không bắt buộc (RBAC tắt, site không có hrms) thì để trống.
	"""
	meta = frappe.get_meta("Employee")
	return {
		f: "Administrator"
		for f in ("leave_approver", "expense_approver")
		if (df := meta.get_field(f)) and df.reqd
	}


def _dam_bao_cong_ty(ten, viet_tat):
	"""Công ty VN theo TT99; đã có thì chỉ điền tài khoản mặc định còn trống."""
	if not frappe.db.exists("Company", ten):
		frappe.get_doc(
			{
				"doctype": "Company",
				"company_name": ten,
				"abbr": viet_tat,
				"default_currency": "VND",
				"country": "Vietnam",
				"create_chart_of_accounts_based_on": "Standard Template",
				"chart_of_accounts": _chart_of_accounts(),
			}
		).insert(ignore_permissions=True)
	_wire_company_defaults(ten)
	_dam_bao_tai_khoan_dau_ky(ten)


def _dam_bao_tai_khoan_dau_ky(cong_ty):
	"""Tài khoản loại Temporary, chỉ trên v16.

	ERPNext v16 ghi tồn đầu kỳ của mặt hàng qua tài khoản loại này và dừng khi công ty không có; dữ liệu
	mẫu của erpnext (`erpnext.tests.utils`) tạo mặt hàng có tồn đầu kỳ cho công ty mặc định. TT99 không có
	tài khoản như vậy. v15 ghi bằng phiếu nhập kho, không cần: giữ nguyên hệ tài khoản như production.
	"""
	if cint(frappe.__version__.split(".")[0]) < 16 or frappe.db.exists(
		"Account", {"company": cong_ty, "account_type": "Temporary", "is_group": 0}
	):
		return
	frappe.get_doc(
		{
			"doctype": "Account",
			"account_name": "Temporary Opening",
			"account_type": "Temporary",
			"company": cong_ty,
			"parent_account": frappe.db.get_value(
				"Account",
				{
					"company": cong_ty,
					"root_type": "Asset",
					"is_group": 1,
					"parent_account": ["is", "not set"],
				},
				order_by="lft asc",
			),
		}
	).insert(ignore_permissions=True)


def _dam_bao_kho(cong_ty, viet_tat, ten_kho):
	for ten in ten_kho:
		if not frappe.db.exists("Warehouse", f"{ten} - {viet_tat}"):
			frappe.get_doc(
				{
					"doctype": "Warehouse",
					"warehouse_name": ten,
					"company": cong_ty,
					"parent_warehouse": f"All Warehouses - {viet_tat}",
				}
			).insert(ignore_permissions=True)


def _nhom_la(doctype):
	"""Nhóm lá đầu tiên của cây `doctype`, None nếu chưa có.

	erpnext từ v15.128 chặn gắn Customer/Supplier vào nhóm cha, mà `set_defaults_for_tests` của
	erpnext (chạy trước hook này khi gọi `run-tests --module`) đặt nhóm khách mặc định là gốc cây.
	"""
	return frappe.db.get_value(doctype, {"is_group": 0}, "name", order_by="lft asc")


def _dam_bao_doi_tac():
	if not frappe.db.exists("Customer", KHACH_HANG):
		frappe.get_doc(
			{
				"doctype": "Customer",
				"customer_name": KHACH_HANG,
				"customer_type": "Company",
				"customer_group": _nhom_la("Customer Group"),
			}
		).insert(ignore_permissions=True)
	if not frappe.db.exists("Supplier", NHA_CUNG_CAP):
		frappe.get_doc(
			{
				"doctype": "Supplier",
				"supplier_name": NHA_CUNG_CAP,
				"supplier_type": "Company",
				"supplier_group": _nhom_la("Supplier Group"),
			}
		).insert(ignore_permissions=True)
	if not frappe.db.exists("User", KHACH_CONG):
		user = frappe.get_doc(
			{
				"doctype": "User",
				"email": KHACH_CONG,
				"first_name": "BV Minh Đức",
				"user_type": "Website User",
				"send_welcome_email": 0,
				"roles": [{"role": "Customer"}],
			}
		)
		user.insert(ignore_permissions=True)


def _bat_quan_ly_vi_tri(cong_ty, kho):
	"""Nhập tồn rồi bật quản lý vị trí, qua đúng API của màn hình Warehouse Location Setup."""
	from miyano_erp.warehouse_operations.vitri.bat_kho import bat

	if frappe.db.get_value("Warehouse", kho, "custom_quan_ly_vi_tri"):
		return
	if not frappe.db.exists("Item", HANG_TON_SAN):
		frappe.get_doc(
			{
				"doctype": "Item",
				"item_code": HANG_TON_SAN,
				"item_name": HANG_TON_SAN,
				"item_group": "All Item Groups",
				"stock_uom": "Nos",
				"is_stock_item": 1,
			}
		).insert(ignore_permissions=True)
	if not frappe.db.get_value("Bin", {"item_code": HANG_TON_SAN, "warehouse": kho}, "actual_qty"):
		se = frappe.get_doc(
			{
				"doctype": "Stock Entry",
				"stock_entry_type": "Material Receipt",
				"company": cong_ty,
				"items": [{"item_code": HANG_TON_SAN, "qty": 10, "t_warehouse": kho, "basic_rate": 1000}],
			}
		)
		se.insert(ignore_permissions=True)
		se.submit()
	bat(kho)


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
