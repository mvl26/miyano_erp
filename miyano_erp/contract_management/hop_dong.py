# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Nghiệp vụ trên chính chứng từ Hợp đồng (DocType `Contract` của ERPNext).

Chuyển NGUYÊN logic từ các Server Script của site gốc sang code, mỗi hàm một script:

| Hàm                          | Server Script gốc                       | Sự kiện       |
|------------------------------|-----------------------------------------|---------------|
| `dat_ten`                    | (autoname `category_prefix.-.YYYY.-.###`) | autoname    |
| `truoc_khi_tao`              | Hợp đồng - Trước khi tạo                | before_insert |
| `gan_thoa_thuan_khung`       | Hợp đồng - Gắn thỏa thuận khung         | validate      |
| `kiem_tra_khi_luu`           | Hợp đồng - Kiểm tra khi lưu             | validate      |
| `quyen_sua_theo_nhom`        | Hợp đồng - Quyền sửa theo nhóm          | validate      |
| `loc_theo_nhom_va_vai_tro`   | Hợp đồng - Lọc theo nhóm và vai trò     | permission query |

Ba hàm `validate` khai trong hooks.py theo đúng thứ tự Frappe chạy ba script gốc (script
sửa sau cùng chạy trước). Đổi thứ tự là đổi thông báo lỗi người dùng nhìn thấy đầu tiên.
"""

import frappe
from frappe import _
from frappe.model.naming import make_autoname

AUTONAME = "category_prefix.-.YYYY.-.###"

VAI_TRO_XEM_TAT = {"System Manager", "Accounts Manager", "Accounts User"}


def _vai_tro(user: str) -> set:
	return set(frappe.get_all("Has Role", filters={"parent": user, "parenttype": "User"}, pluck="role"))


def dat_ten(doc, method=None):
	"""Số hợp đồng theo tiền tố của Loại hợp đồng: `HDK-M-2026-001`.

	Bản erpnext đã sửa bỏ hàm `Contract.autoname` (đặt tên theo đối tác) để Frappe dùng
	`autoname` của DocType. ERPNext gốc vẫn còn hàm đó và Frappe gọi nó TRƯỚC `autoname`
	của DocType, nên móc này chạy ngay sau và đặt lại tên theo đúng quy tắc của site gốc.
	Bản sửa đổi (amend) được Frappe đặt tên trước đó và không đi qua đây.
	"""
	if not doc.get("category_prefix"):
		return
	doc.name = make_autoname(AUTONAME, doc=doc)


def truoc_khi_tao(doc, method=None):
	"""Bắt buộc Loại hợp đồng, lấy tiền tố đánh số."""
	d = doc
	if not d.contract_category:
		frappe.throw(_("Please select a Contract Category before saving."))
	cat = frappe.db.get_value(
		"Contract Category",
		d.contract_category,
		["prefix", "contract_group", "reminder_days", "default_manager", "disabled"],
		as_dict=True,
	)
	if not cat or cat.disabled:
		frappe.throw(_("This contract category has been disabled."))
	d.category_prefix = cat.prefix
	d.contract_group = cat.contract_group
	if not d.reminder_days:
		d.reminder_days = cat.reminder_days or 30
	if not d.contract_manager and cat.default_manager:
		d.contract_manager = cat.default_manager


def gan_thoa_thuan_khung(doc, method=None):
	"""Thỏa thuận khung chọn trực tiếp trên hợp đồng: đã duyệt, đúng chiều, đúng đối tác,
	chưa thuộc hợp đồng khác; ghi ngược mã hợp đồng vào thỏa thuận khung."""
	d = doc
	if d.blanket_order and (
		d.is_new() or d.has_value_changed("blanket_order") or d.has_value_changed("party_name")
	):
		bo = frappe.db.get_value(
			"Blanket Order",
			d.blanket_order,
			["docstatus", "blanket_order_type", "supplier", "customer", "contract"],
			as_dict=True,
		)
		if not bo or bo.docstatus != 1:
			frappe.throw(
				_("Blanket Order {0} has not been approved or has been cancelled.").format(d.blanket_order)
			)
		if d.party_type == "Supplier":
			if bo.blanket_order_type != "Purchasing" or bo.supplier != d.party_name:
				frappe.throw(
					_("Blanket Order {0} is not a purchasing Blanket Order of supplier {1}.").format(
						d.blanket_order, d.party_name or ""
					)
				)
		elif d.party_type == "Customer":
			if bo.blanket_order_type != "Selling" or bo.customer != d.party_name:
				frappe.throw(
					_("Blanket Order {0} is not a selling Blanket Order of customer {1}.").format(
						d.blanket_order, d.party_name or ""
					)
				)
		if bo.contract and bo.contract != d.name:
			frappe.throw(
				_("Blanket Order {0} already belongs to contract {1}.").format(d.blanket_order, bo.contract)
			)
		frappe.db.set_value("Blanket Order", d.blanket_order, "contract", d.name, update_modified=False)
	if not d.is_new() and d.has_value_changed("blanket_order"):
		prev = frappe.db.get_value("Contract", d.name, "blanket_order")
		if (
			prev
			and prev != d.blanket_order
			and frappe.db.get_value("Blanket Order", prev, "contract") == d.name
		):
			frappe.db.set_value("Blanket Order", prev, "contract", None, update_modified=False)


def kiem_tra_khi_luu(doc, method=None):
	"""Tự tính hướng, kiểm tra phụ lục / file ký / thanh lý."""
	d = doc
	if d.party_type == "Supplier":
		d.contract_type = "Mua vào"
	elif d.party_type == "Customer":
		d.contract_type = "Bán ra"
	elif d.party_type == "Employee":
		d.contract_type = "Nội bộ"
	if d.contract_category:
		cat = frappe.db.get_value(
			"Contract Category",
			d.contract_category,
			["prefix", "contract_group", "reminder_days", "default_party_type"],
			as_dict=True,
		)
		if cat:
			d.category_prefix = cat.prefix
			d.contract_group = cat.contract_group
			if not d.reminder_days:
				d.reminder_days = cat.reminder_days or 30
			if (
				cat.default_party_type
				and d.party_type != cat.default_party_type
				and d.has_value_changed("contract_category")
			):
				frappe.msgprint(
					_(
						"This contract category is normally used for party type {0}, but you selected {1}"
					).format(cat.default_party_type, d.party_type or ""),
					indicator="orange",
					alert=True,
				)
	if (d.document_kind or "Hợp đồng") != "Hợp đồng" and not d.parent_contract:
		frappe.throw(_("An annex / record must have a Parent Contract / Original Contract selected."))
	if d.parent_contract and d.parent_contract == d.name:
		frappe.throw(_("The parent contract cannot be the contract itself."))
	if d.parent_contract:
		p = frappe.db.get_value("Contract", d.parent_contract, ["party_name", "is_group"], as_dict=True)
		if p and p.party_name and d.party_name and p.party_name != d.party_name:
			frappe.throw(
				_(
					"The parent contract belongs to party {0}, which differs from the party of this document."
				).format(p.party_name)
			)
		if p and not p.is_group:
			frappe.db.set_value("Contract", d.parent_contract, "is_group", 1, update_modified=False)
	if (
		d.is_signed
		and not d.signed_file
		and not d.legacy_import
		and (d.is_new() or d.has_value_changed("is_signed"))
	):
		frappe.throw(_("You must attach the Signed Scan before ticking Signed."))
	if d.start_date and d.end_date and frappe.utils.getdate(d.end_date) < frappe.utils.getdate(d.start_date):
		frappe.throw(_("The end date must be after the start date."))
	if d.termination_date and frappe.utils.getdate(d.termination_date) <= frappe.utils.getdate(
		frappe.utils.today()
	):
		d.status = "Inactive"
	if d.party_type == "Employee" and d.is_new():
		frappe.msgprint(
			_(
				"Employment contracts should be created under Employment Contract (HR) to keep salary information confidential."
			),
			indicator="orange",
			alert=True,
		)

	# R1: hợp đồng khung chỉ được đánh dấu Đã ký khi đã có thỏa thuận khung được duyệt
	if (
		d.contract_category
		and d.is_signed
		and not d.legacy_import
		and (d.is_new() or d.has_value_changed("is_signed"))
	):
		if frappe.db.get_value("Contract Category", d.contract_category, "is_framework"):
			bo = (
				frappe.get_all("Blanket Order", filters={"contract": d.name, "docstatus": 1}, pluck="name")
				if not d.is_new()
				else []
			)
			if not bo:
				frappe.throw(
					_(
						"A framework contract needs an approved Blanket Order before Signed can be ticked. Save the contract, click Create Blanket Order, approve it, then come back to sign."
					)
				)


def quyen_sua_theo_nhom(doc, method=None):
	"""Chặn sửa hợp đồng ngoài nhóm được phân quyền (mục 3.10 đặc tả)."""
	d = doc
	u = frappe.session.user
	roles = _vai_tro(u)
	if u == "Administrator" or roles & VAI_TRO_XEM_TAT:
		return
	ok = False
	g = d.contract_group or ""
	if roles & {"Purchase Manager", "Purchase User"} and (
		(g == "Thương mại" and d.party_type == "Supplier") or g == "Vận hành văn phòng"
	):
		ok = True
	if roles & {"Sales Manager", "Sales User"} and g == "Thương mại" and d.party_type == "Customer":
		ok = True
	if roles & {"HR Manager", "HR User"} and (
		g in ("Nhân sự", "Vận hành văn phòng") or d.party_type == "Employee"
	):
		ok = True
	if d.is_new() or d.owner == u:
		ok = True
	emp = frappe.db.get_value("Employee", {"user_id": u}, "name")
	if emp and d.contract_manager == emp:
		ok = True
	if not ok:
		frappe.throw(
			_("You do not have permission to edit contracts in group")
			+ " "
			+ g
			+ " ("
			+ (d.contract_type or "")
			+ ")."
		)


def loc_theo_nhom_va_vai_tro(user=None):
	"""Lọc danh sách hợp đồng theo nhóm hợp đồng và vai trò (mục 3.10 đặc tả)."""
	user = user or frappe.session.user
	roles = _vai_tro(user)
	if user == "Administrator" or roles & VAI_TRO_XEM_TAT:
		return ""
	parts = []
	if roles & {"Purchase Manager", "Purchase User"}:
		parts.append(
			"(`tabContract`.contract_group = 'Thương mại' and `tabContract`.party_type = 'Supplier')"
		)
		parts.append("(`tabContract`.contract_group = 'Vận hành văn phòng')")
	if roles & {"Sales Manager", "Sales User"}:
		parts.append(
			"(`tabContract`.contract_group = 'Thương mại' and `tabContract`.party_type = 'Customer')"
		)
	if roles & {"HR Manager", "HR User"}:
		parts.append("(`tabContract`.contract_group in ('Nhân sự', 'Vận hành văn phòng'))")
		parts.append("(`tabContract`.party_type = 'Employee')")
	emp = frappe.db.get_value("Employee", {"user_id": user}, "name")
	parts.append("(`tabContract`.owner = " + frappe.db.escape(user) + ")")
	if emp:
		parts.append("(`tabContract`.contract_manager = " + frappe.db.escape(emp) + ")")
	return "(" + " or ".join(parts) + ")"
