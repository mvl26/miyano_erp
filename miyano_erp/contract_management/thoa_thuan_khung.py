# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Nghiệp vụ hợp đồng trên Thỏa thuận khung (DocType `Blanket Order` của ERPNext).

| Hàm                           | Server Script gốc                                   | Sự kiện |
|-------------------------------|-----------------------------------------------------|---------|
| `kiem_tra_hop_dong`           | Thỏa thuận khung - Kiểm tra hợp đồng                | validate |
| `duyet_gan_vao_hop_dong`      | Thỏa thuận khung - Duyệt - gắn vào hợp đồng         | on_submit |
| `huy_go_khoi_hop_dong`        | Thỏa thuận khung - Hủy - gỡ khỏi hợp đồng           | on_cancel |
| `kiem_soat_dieu_chinh_sau_duyet` | Hợp đồng khung - Kiểm soát điều chỉnh sau duyệt  | before_update_after_submit |
"""

import frappe
from frappe import _
from frappe.utils import flt

VAI_TRO_DUYET = "Duyệt hợp đồng khung"


def kiem_tra_hop_dong(doc, method=None):
	"""Liên kết hợp đồng khung (R2, R3)."""
	d = doc
	if not d.get("contract"):
		return
	c = frappe.db.get_value(
		"Contract",
		d.contract,
		[
			"party_type",
			"party_name",
			"start_date",
			"end_date",
			"contract_category",
			"docstatus",
			"termination_date",
		],
		as_dict=True,
	)
	if not c or c.docstatus == 2:
		frappe.throw(_("Contract {0} does not exist or has been cancelled.").format(d.contract))
	party = d.supplier if d.blanket_order_type == "Purchasing" else d.customer
	if c.party_name != party:
		frappe.throw(
			_("Contract {0} belongs to party {1}, which differs from the party of the Blanket Order.").format(
				d.contract, c.party_name or ""
			)
		)
	if (d.blanket_order_type == "Purchasing" and c.party_type != "Supplier") or (
		d.blanket_order_type == "Selling" and c.party_type != "Customer"
	):
		frappe.throw(
			_("The Blanket Order type ({0}) does not match the direction of the contract.").format(
				d.blanket_order_type
			)
		)
	if c.termination_date:
		frappe.throw(_("Contract {0} has been terminated.").format(d.contract))
	if (
		c.start_date
		and d.from_date
		and frappe.utils.getdate(d.from_date) < frappe.utils.getdate(c.start_date)
	):
		frappe.throw(
			_("The Blanket Order start date must be on or after the contract effective date ({0}).").format(
				frappe.utils.formatdate(c.start_date)
			)
		)
	if c.end_date and d.to_date and frappe.utils.getdate(d.to_date) > frappe.utils.getdate(c.end_date):
		frappe.throw(
			_("The Blanket Order end date cannot be after the contract expiry date ({0}).").format(
				frappe.utils.formatdate(c.end_date)
			)
		)
	if c.contract_category and not frappe.db.get_value(
		"Contract Category", c.contract_category, "is_framework"
	):
		frappe.msgprint(
			_("Contract {0} is not a framework contract.").format(d.contract), indicator="orange", alert=True
		)
	other = frappe.get_all(
		"Blanket Order",
		filters={"contract": d.contract, "docstatus": 1, "name": ["!=", d.name]},
		pluck="name",
	)
	if other:
		frappe.throw(
			_(
				"Contract {0} is already linked to Blanket Order {1}, which is in effect. Each framework contract can be linked to only one Blanket Order."
			).format(d.contract, other[0])
		)


def duyet_gan_vao_hop_dong(doc, method=None):
	"""Thỏa thuận khung duyệt -> liên kết ngược vào hợp đồng khung."""
	if doc.get("contract"):
		frappe.db.set_value("Contract", doc.contract, "blanket_order", doc.name, update_modified=False)


def huy_go_khoi_hop_dong(doc, method=None):
	"""Thỏa thuận khung hủy -> gỡ liên kết trên hợp đồng khung."""
	if doc.get("contract") and frappe.db.get_value("Contract", doc.contract, "blanket_order") == doc.name:
		frappe.db.set_value("Contract", doc.contract, "blanket_order", None, update_modified=False)


def kiem_soat_dieu_chinh_sau_duyet(doc, method=None):
	"""Chỉ vai trò "Duyệt hợp đồng khung" (Ban lãnh đạo, Trưởng bộ phận mua hàng) được thêm/bớt
	mặt hàng, đổi giá, số lượng, ngày hết hạn của thỏa thuận khung đã duyệt."""
	d = doc
	u = frappe.session.user
	roles = set(frappe.get_all("Has Role", filters={"parent": u, "parenttype": "User"}, pluck="role"))
	old_rows = frappe.get_all(
		"Blanket Order Item",
		filters={"parent": d.name, "parenttype": "Blanket Order"},
		fields=["name", "item_code", "qty", "rate", "ordered_qty"],
	)
	old = {}
	for r in old_rows:
		old[r.name] = r
	old_to = frappe.db.get_value("Blanket Order", d.name, "to_date")
	changes = []
	seen = []
	kept = []
	for it in d.items:
		if not it.item_code:
			frappe.throw(_("Row {0}: no item selected.").format(it.idx))
		if it.item_code in seen:
			frappe.throw(_("Item {0} is duplicated in the framework contract.").format(it.item_code))
		seen.append(it.item_code)
		if flt(it.rate) <= 0:
			frappe.throw(_("Item {0}: rate must be greater than 0.").format(it.item_code))
		o = old.get(it.name)
		if o:
			kept.append(it.name)
			ordered = flt(o.ordered_qty)
			if o.item_code != it.item_code:
				if ordered > 0:
					frappe.throw(
						_(
							"Row {0}: item {1} already has orders ({2}), so it cannot be changed to another item code. Add a new row instead."
						).format(it.idx, o.item_code, ordered)
					)
				changes.append(_("Changed item code {0} → {1}").format(o.item_code, it.item_code))
			if flt(it.qty) and flt(it.qty) < ordered:
				frappe.throw(
					_("Item {0}: quantity {1} is less than the ordered quantity {2}.").format(
						it.item_code, flt(it.qty), ordered
					)
				)
			if flt(o.qty) != flt(it.qty):
				changes.append(_("{0}: quantity {1} → {2}").format(it.item_code, flt(o.qty), flt(it.qty)))
			if flt(o.rate) != flt(it.rate):
				changes.append(
					_("{0}: rate {1} → {2}").format(
						it.item_code, frappe.utils.fmt_money(o.rate), frappe.utils.fmt_money(it.rate)
					)
				)
		else:
			changes.append(
				_("Added {0} (Qty {1}, rate {2})").format(
					it.item_code, flt(it.qty), frappe.utils.fmt_money(it.rate)
				)
			)
	for n in old:
		if n not in kept:
			o = old[n]
			if flt(o.ordered_qty) > 0:
				frappe.throw(
					_("Cannot remove item {0} because it already has an ordered quantity of {1}.").format(
						o.item_code, flt(o.ordered_qty)
					)
				)
			changes.append(_("Removed {0}").format(o.item_code))
	if str(old_to or "") != str(d.to_date or ""):
		changes.append(
			_("Expiry date {0} → {1}").format(
				frappe.utils.formatdate(old_to), frappe.utils.formatdate(d.to_date)
			)
		)
	if changes:
		if u != "Administrator" and VAI_TRO_DUYET not in roles:
			frappe.throw(
				_(
					"Only Management or the Head of Purchasing (role {0}) can adjust an approved framework contract."
				).format(VAI_TRO_DUYET)
			)
		reason = (d.get("ly_do_dieu_chinh") or "").strip()
		if not reason:
			frappe.throw(
				_("Please enter the Adjustment Reason before saving changes to the framework contract.")
			)
		text = (
			_("<b>Framework contract adjustment</b> — reason:")
			+ " "
			+ frappe.utils.escape_html(reason)
			+ "<br>"
			+ "<br>".join(["• " + frappe.utils.escape_html(c) for c in changes])
		)
		d.add_comment("Comment", text)
		d.ly_do_dieu_chinh = ""
