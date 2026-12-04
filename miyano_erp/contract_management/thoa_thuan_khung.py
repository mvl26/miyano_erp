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
		frappe.throw("Hợp đồng " + d.contract + " không tồn tại hoặc đã hủy.")
	party = d.supplier if d.blanket_order_type == "Purchasing" else d.customer
	if c.party_name != party:
		frappe.throw(
			"Hợp đồng "
			+ d.contract
			+ " thuộc đối tác "
			+ (c.party_name or "")
			+ ", khác với đối tác của thỏa thuận khung."
		)
	if (d.blanket_order_type == "Purchasing" and c.party_type != "Supplier") or (
		d.blanket_order_type == "Selling" and c.party_type != "Customer"
	):
		frappe.throw(
			"Loại thỏa thuận khung (" + d.blanket_order_type + ") không khớp với hướng của hợp đồng."
		)
	if c.termination_date:
		frappe.throw("Hợp đồng " + d.contract + " đã thanh lý.")
	if (
		c.start_date
		and d.from_date
		and frappe.utils.getdate(d.from_date) < frappe.utils.getdate(c.start_date)
	):
		frappe.throw(
			"Ngày bắt đầu thỏa thuận khung phải từ ngày hiệu lực hợp đồng ("
			+ frappe.utils.formatdate(c.start_date)
			+ ")."
		)
	if c.end_date and d.to_date and frappe.utils.getdate(d.to_date) > frappe.utils.getdate(c.end_date):
		frappe.throw(
			"Ngày kết thúc thỏa thuận khung không được sau ngày hết hạn hợp đồng ("
			+ frappe.utils.formatdate(c.end_date)
			+ ")."
		)
	if c.contract_category and not frappe.db.get_value(
		"Contract Category", c.contract_category, "is_framework"
	):
		frappe.msgprint(
			"Hợp đồng " + d.contract + " không thuộc loại hợp đồng khung.", indicator="orange", alert=True
		)
	other = frappe.get_all(
		"Blanket Order",
		filters={"contract": d.contract, "docstatus": 1, "name": ["!=", d.name]},
		pluck="name",
	)
	if other:
		frappe.throw(
			"Hợp đồng "
			+ d.contract
			+ " đã gắn thỏa thuận khung "
			+ other[0]
			+ " đang hiệu lực. Mỗi hợp đồng khung chỉ gắn một thỏa thuận khung."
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
			frappe.throw("Dòng " + str(it.idx) + ": chưa chọn mặt hàng.")
		if it.item_code in seen:
			frappe.throw("Mặt hàng " + it.item_code + " bị lặp trong hợp đồng khung.")
		seen.append(it.item_code)
		if flt(it.rate) <= 0:
			frappe.throw("Mặt hàng " + it.item_code + ": đơn giá phải lớn hơn 0.")
		o = old.get(it.name)
		if o:
			kept.append(it.name)
			ordered = flt(o.ordered_qty)
			if o.item_code != it.item_code:
				if ordered > 0:
					frappe.throw(
						"Dòng "
						+ str(it.idx)
						+ ": mặt hàng "
						+ o.item_code
						+ " đã có đơn đặt ("
						+ str(ordered)
						+ "), không được đổi sang mã khác. Hãy thêm dòng mới."
					)
				changes.append("Đổi mã " + o.item_code + " → " + it.item_code)
			if flt(it.qty) and flt(it.qty) < ordered:
				frappe.throw(
					"Mặt hàng "
					+ it.item_code
					+ ": số lượng "
					+ str(flt(it.qty))
					+ " nhỏ hơn số lượng đã đặt "
					+ str(ordered)
					+ "."
				)
			if flt(o.qty) != flt(it.qty):
				changes.append(it.item_code + ": số lượng " + str(flt(o.qty)) + " → " + str(flt(it.qty)))
			if flt(o.rate) != flt(it.rate):
				changes.append(
					it.item_code
					+ ": đơn giá "
					+ frappe.utils.fmt_money(o.rate)
					+ " → "
					+ frappe.utils.fmt_money(it.rate)
				)
		else:
			changes.append(
				"Thêm "
				+ it.item_code
				+ " (SL "
				+ str(flt(it.qty))
				+ ", giá "
				+ frappe.utils.fmt_money(it.rate)
				+ ")"
			)
	for n in old:
		if n not in kept:
			o = old[n]
			if flt(o.ordered_qty) > 0:
				frappe.throw(
					"Không được bỏ mặt hàng "
					+ o.item_code
					+ " vì đã có đơn đặt "
					+ str(flt(o.ordered_qty))
					+ "."
				)
			changes.append("Bỏ " + o.item_code)
	if str(old_to or "") != str(d.to_date or ""):
		changes.append(
			"Ngày hết hạn " + frappe.utils.formatdate(old_to) + " → " + frappe.utils.formatdate(d.to_date)
		)
	if changes:
		if u != "Administrator" and VAI_TRO_DUYET not in roles:
			frappe.throw(
				"Chỉ Ban lãnh đạo hoặc Trưởng bộ phận mua hàng (vai trò "
				+ VAI_TRO_DUYET
				+ ") mới được điều chỉnh hợp đồng khung đã duyệt."
			)
		reason = (d.get("ly_do_dieu_chinh") or "").strip()
		if not reason:
			frappe.throw("Vui lòng nhập Lý do điều chỉnh trước khi lưu thay đổi hợp đồng khung.")
		text = (
			"<b>Điều chỉnh hợp đồng khung</b> — lý do: "
			+ frappe.utils.escape_html(reason)
			+ "<br>"
			+ "<br>".join(["• " + frappe.utils.escape_html(c) for c in changes])
		)
		d.add_comment("Comment", text)
		d.ly_do_dieu_chinh = ""
