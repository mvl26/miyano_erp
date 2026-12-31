# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Đơn mua hàng — trước đây là bảy Server Script của site chính:

- "PO - Tính giá gồm VAT dòng hàng (lưu)" / "(ghi sổ)" / "(cập nhật sau ghi sổ)": ba script
  cùng một nội dung, khác sự kiện → `tinh_gia_gom_vat`
- "Mua hàng - PO chặn trùng từ Yêu cầu vật tư" → `chan_trung_tu_yeu_cau_vat_tu`
- "Mua hàng - Ghi nhận NCC phản hồi PO" → `ghi_nhan_ncc_phan_hoi`
- "Mua hàng - Nhắc NCC chưa phản hồi PO sau 2 giờ" (cron) → `nhac_ncc_chua_phan_hoi`
- "Mua hàng - API trạng thái PO theo NCC của MR" (API `miyano_mr_po_status`)

Logic chép nguyên từ script gốc, kể cả các giá trị viết cứng (mốc triển khai 09/11/2026, giờ làm
việc 08:00–17:30); riêng công ty "Miyano" nay là công ty mặc định của site.
"""

import json

import frappe
from frappe import _
from frappe.utils import add_days, flt, get_datetime, getdate, now_datetime, time_diff_in_seconds, today

from miyano_erp.miyano_core.cong_ty import cong_ty_mac_dinh

# Nhắc khi NCC chưa phản hồi sau bấy nhiêu phút LÀM VIỆC kể từ lúc gửi email PO.
GIOI_HAN_PHUT = 120
# Chỉ áp dụng cho PO gửi email từ ngày triển khai.
AP_DUNG_TU = "2026-11-09 00:00:00"


def tinh_gia_gom_vat(doc, method=None):
	"""Thuế suất, đơn giá và thành tiền gồm VAT cho từng dòng PO (dùng cho email gửi NCC).

	Thuế suất lấy từ mẫu thuế của mặt hàng (`item_tax_rate`); không có thì lấy tổng thuế
	"On Net Total" của PO.
	"""
	po_rate = 0
	for t in doc.get("taxes") or []:
		if t.charge_type == "On Net Total" and t.add_deduct_tax != "Deduct" and t.category != "Valuation":
			po_rate += flt(t.rate)

	prec = 0 if doc.currency == "VND" else 2

	for it in doc.get("items") or []:
		pct = None
		if it.item_tax_rate:
			m = json.loads(it.item_tax_rate) or {}
			if m:
				pct = sum([flt(v) for v in m.values()])
		if pct is None:
			pct = po_rate
		it.custom_thue_suat = pct
		it.custom_don_gia_gom_vat = flt(flt(it.rate) * (1 + pct / 100.0), prec)
		it.custom_thanh_tien_gom_vat = flt(flt(it.amount) * (1 + pct / 100.0), prec)


def chan_trung_tu_yeu_cau_vat_tu(doc, method=None):
	"""Chặn tạo trùng Đơn mua hàng từ cùng một dòng Yêu cầu vật tư (tính cả PO Nháp)."""
	dups = {}
	for it in doc.items:
		if not it.material_request_item:
			continue
		others = frappe.get_all(
			"Purchase Order Item",
			filters={
				"material_request_item": it.material_request_item,
				"docstatus": ["<", 2],
				"parent": ["!=", doc.name or ""],
			},
			fields=["parent", "stock_qty"],
		)
		if not others:
			continue
		mr_qty = frappe.db.get_value("Material Request Item", it.material_request_item, "stock_qty") or 0
		used = sum([(o.stock_qty or 0) for o in others])
		if used + (it.stock_qty or 0) > mr_qty + 0.0001:
			for o in others:
				dups.setdefault(o.parent, []).append(it.item_code)

	if dups:
		lines = []
		for po in dups:
			info = frappe.db.get_value("Purchase Order", po, ["supplier_name", "docstatus"], as_dict=True)
			st = (
				_("Draft", context="Duplicate Purchase Order notice")
				if info.docstatus == 0
				else _("Approved", context="Duplicate Purchase Order notice")
			)
			codes = ", ".join(sorted(set(dups[po])))
			lines.append(
				"<li>"
				+ _(
					"Purchase Order already created for supplier <b>{0}</b>: <a href='/app/purchase-order/{1}'>{1}</a> ({2}) - items: {3}"
				).format(info.supplier_name or "", po, st, codes)
				+ "</li>"
			)
		frappe.throw(
			_(
				"Cannot create a duplicate Purchase Order from the Material Request:<ul>{0}</ul>Open the existing Purchase Order to edit it, or reduce the quantity to match the remaining quantity."
			).format("".join(lines)),
			title=_("Duplicate Purchase Order"),
		)


def ghi_nhan_ncc_phan_hoi(doc, method=None):
	"""Khi người phụ trách tích "NCC đã phản hồi" (điện thoại/Zalo/khác): ghi thời gian và đóng
	việc nhắc."""
	if doc.custom_ncc_da_phan_hoi:
		if not doc.custom_thoi_gian_phan_hoi:
			doc.custom_thoi_gian_phan_hoi = now_datetime()
		todos = frappe.get_all(
			"ToDo",
			filters={
				"reference_type": "Purchase Order",
				"reference_name": doc.name,
				"status": "Open",
				"description": ["like", "%[Nhắc NCC]%"],
			},
			pluck="name",
		)
		for t in todos:
			frappe.db.set_value("ToDo", t, "status", "Closed")


def nhac_ncc_chua_phan_hoi():
	"""Nhắc người phụ trách khi NCC chưa phản hồi email PO sau 2 giờ làm việc.

	Giờ làm việc: T2–T6, 08:00–17:30, trừ ngày nghỉ trong Holiday List của công ty mặc định.
	Lịch chạy: 15 phút một lần, 8h–17h, T2–T6 (`hooks.py`).
	"""
	now = now_datetime()
	cong_ty = cong_ty_mac_dinh()
	hl = frappe.db.get_value("Company", cong_ty, "default_holiday_list") if cong_ty else None
	holidays = []
	if hl:
		holidays = [
			str(h.holiday_date)
			for h in frappe.get_all(
				"Holiday", filters={"parent": hl}, fields=["holiday_date"], limit_page_length=0
			)
		]

	pos = frappe.get_all(
		"Purchase Order",
		filters={
			"docstatus": 1,
			"custom_ncc_da_phan_hoi": 0,
			"custom_da_nhac_ncc": 0,
			"status": ["not in", ["Closed", "Completed", "Delivered"]],
		},
		fields=["name", "supplier_name", "owner"],
		limit_page_length=0,
	)

	for po in pos:
		sent = frappe.get_all(
			"Communication",
			filters={
				"reference_doctype": "Purchase Order",
				"reference_name": po.name,
				"communication_medium": "Email",
				"sent_or_received": "Sent",
				"communication_date": [">=", AP_DUNG_TU],
			},
			fields=["communication_date"],
			order_by="communication_date asc",
			limit_page_length=1,
		)
		if not sent:
			continue
		sent_at = get_datetime(sent[0].communication_date)

		# NCC đã trả lời email -> tự ghi nhận, không nhắc
		rep = frappe.get_all(
			"Communication",
			filters={
				"reference_doctype": "Purchase Order",
				"reference_name": po.name,
				"sent_or_received": "Received",
				"communication_date": [">", sent_at],
			},
			fields=["communication_date"],
			order_by="communication_date asc",
			limit_page_length=1,
		)
		if rep:
			frappe.db.set_value(
				"Purchase Order",
				po.name,
				{
					"custom_ncc_da_phan_hoi": 1,
					"custom_kenh_phan_hoi": "Email",
					"custom_thoi_gian_phan_hoi": rep[0].communication_date,
				},
				update_modified=False,
			)
			continue

		# Tính số phút làm việc đã trôi qua kể từ lúc gửi email
		mins = 0
		d = getdate(sent_at)
		last = getdate(now)
		while d <= last:
			ds = str(d)
			if d.weekday() < 5 and ds not in holidays:
				ws = get_datetime(ds + " 08:00:00")
				we = get_datetime(ds + " 17:30:00")
				s = sent_at if sent_at > ws else ws
				e = now if now < we else we
				if e > s:
					mins += time_diff_in_seconds(e, s) / 60
			d = add_days(d, 1)
		if mins < GIOI_HAN_PHUT:
			continue

		msg = (
			f"[Nhắc NCC] {po.supplier_name} chưa phản hồi PO {po.name} sau 2 giờ làm việc. Vui lòng liên hệ "
			"nhắc NCC; nếu NCC đã phản hồi qua điện thoại/Zalo thì tích 'NCC đã phản hồi' trên PO."
		)
		frappe.get_doc(
			{
				"doctype": "Notification Log",
				"for_user": po.owner,
				"type": "Alert",
				"subject": msg,
				"document_type": "Purchase Order",
				"document_name": po.name,
			}
		).insert(ignore_permissions=True)
		frappe.get_doc(
			{
				"doctype": "ToDo",
				"allocated_to": po.owner,
				"description": msg,
				"reference_type": "Purchase Order",
				"reference_name": po.name,
				"priority": "High",
				"date": today(),
			}
		).insert(ignore_permissions=True)
		frappe.db.set_value("Purchase Order", po.name, "custom_da_nhac_ncc", 1, update_modified=False)


@frappe.whitelist()
def miyano_mr_po_status(mr=None):
	"""Trạng thái Đơn mua hàng theo NCC của một Yêu cầu vật tư (form Material Request gọi).

	NCC của mặt hàng lấy theo bảng Nhà cung cấp (Item Supplier) – giống cách ERPNext lọc
	"For Default Supplier". Vẫn gọi được bằng tên cũ `miyano_mr_po_status` nhờ
	`override_whitelisted_methods`.
	"""
	if not mr or not frappe.get_list("Material Request", filters={"name": mr}, pluck="name"):
		frappe.throw(_("You do not have permission to view this Material Request"))

	items = frappe.get_all(
		"Material Request Item",
		filters={"parent": mr, "parenttype": "Material Request"},
		fields=["name", "item_code", "stock_qty"],
		order_by="idx asc",
	)
	codes = list(set([i.item_code for i in items]))
	sup_map = {}
	if codes:
		for d in frappe.get_all(
			"Item Supplier",
			filters={"parent": ["in", codes], "parenttype": "Item"},
			fields=["parent", "supplier"],
			order_by="idx asc",
		):
			if d.supplier:
				sup_map.setdefault(d.parent, []).append(d.supplier)

	groups = {}
	po_cache = {}
	for it in items:
		rows = frappe.get_all(
			"Purchase Order Item",
			filters={"material_request_item": it.name, "docstatus": ["<", 2]},
			fields=["parent", "stock_qty"],
		)
		is_done = bool(rows) and sum([(r.stock_qty or 0) for r in rows]) + 0.0001 >= (it.stock_qty or 0)
		for r in rows:
			if r.parent not in po_cache:
				po_cache[r.parent] = frappe.db.get_value(
					"Purchase Order", r.parent, ["name", "supplier_name", "docstatus"], as_dict=True
				)
		for sup in sup_map.get(it.item_code) or [""]:
			if sup not in groups:
				groups[sup] = {"supplier": sup, "total": 0, "done": 0, "pos": []}
			g = groups[sup]
			g["total"] = g["total"] + 1
			if is_done:
				g["done"] = g["done"] + 1
			for r in rows:
				if r.parent not in [p["name"] for p in g["pos"]]:
					g["pos"].append(po_cache[r.parent])

	out = []
	for sup, g in groups.items():
		g["supplier_name"] = (frappe.db.get_value("Supplier", sup, "supplier_name") or sup) if sup else ""
		out.append(g)
	return sorted(out, key=lambda x: (x["supplier"] == "", x["supplier_name"]))
