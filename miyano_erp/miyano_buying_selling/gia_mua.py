# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Giá mua theo bảng giá mua — trước đây là ba Server Script của site chính:

- "Giá mua - MR bỏ giá bán từ đơn bán" (Material Request, Before Validate)
- "Giá mua - PO tra giá theo bảng giá mua" (Purchase Order, Before Validate)
- "Giá mua - API tra giá theo price list" (API `get_item_buying_rate`)

Logic chép nguyên từ script gốc; `tests/kich_ban.py` chạy cùng kịch bản trên site đối chứng
(chạy script gốc) và trên site cài app để khoá việc này.
"""

import frappe
from frappe import _
from frappe.utils import flt, nowdate


def _gia_theo_bang_gia(item_code, price_list, date, uom, stock_uom, conversion_factor):
	"""Giá theo đơn vị của dòng; không có thì lấy giá theo đơn vị tồn kho nhân hệ số quy đổi."""
	found = None
	for don_vi, mult in ((uom, 1), (stock_uom, conversion_factor)):
		if not don_vi or found is not None:
			continue
		prices = frappe.get_all(
			"Item Price",
			filters={"item_code": item_code, "price_list": price_list, "buying": 1, "uom": don_vi},
			or_filters=[["valid_from", "<=", date], ["valid_from", "is", "not set"]],
			fields=["price_list_rate", "valid_upto"],
			order_by="valid_from desc",
			limit_page_length=5,
		)
		for p in prices:
			if not p.valid_upto or str(p.valid_upto) >= str(date):
				found = p.price_list_rate * mult
				break
	return found


def mr_bo_gia_ban_tu_don_ban(doc, method=None):
	"""Dòng Yêu cầu mua sinh từ Sales Order không được mang giá bán sang (tránh PO lấy nhầm
	giá bán)."""
	if doc.material_request_type == "Purchase":
		for row in doc.items:
			if row.get("sales_order"):
				row.price_list_rate = 0
				row.rate = 0


def po_tra_gia_theo_bang_gia(doc, method=None):
	"""Tra giá theo bảng giá mua (`buying_price_list`) khi:

	- PO mới: chỉ các dòng sinh từ Yêu cầu mua
	- PO đã lưu mà đổi bảng giá: mọi dòng

	Bỏ qua dòng gắn thỏa thuận khung (giá do `contract_management.chung_tu.khoa_gia_khung_tren_don`
	quản lý).
	"""
	price_list_changed = (not doc.is_new()) and doc.has_value_changed("buying_price_list")
	if not (doc.docstatus == 0 and (doc.is_new() or price_list_changed) and doc.buying_price_list):
		return
	date = doc.transaction_date or nowdate()
	for row in doc.items:
		if not row.item_code or row.get("blanket_order"):
			continue
		if doc.is_new() and not price_list_changed and not row.get("material_request"):
			continue

		found = _gia_theo_bang_gia(
			row.item_code, doc.buying_price_list, date, row.uom, row.stock_uom, row.conversion_factor or 1
		)
		row.discount_percentage = 0
		row.discount_amount = 0
		row.margin_rate_or_amount = 0
		if found is not None:
			row.price_list_rate = found
			row.rate = found
		else:
			row.price_list_rate = 0
			row.rate = 0
			frappe.msgprint(
				_("No buying price for item {0} in Price List {1}. Please enter the rate.").format(
					row.item_code, doc.buying_price_list
				),
				indicator="orange",
				alert=True,
			)


@frappe.whitelist()
def get_item_buying_rate(
	price_list=None, item_code=None, date=None, conversion_factor=None, uom=None, stock_uom=None
):
	"""Đơn giá mua theo bảng giá cho một mã hàng (form Purchase Order gọi khi đổi bảng giá).

	Vẫn gọi được bằng tên cũ `get_item_buying_rate` nhờ `override_whitelisted_methods`.
	"""
	rate = _gia_theo_bang_gia(
		item_code, price_list, date or nowdate(), uom, stock_uom, flt(conversion_factor) or 1
	)
	return {"rate": rate}
