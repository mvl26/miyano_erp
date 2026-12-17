# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Lô hàng sắp hết hạn — chuyển nguyên từ Script Report cùng tên của site chính."""

from miyano_erp.expiry_alert.lo_sap_het_han import get_expiry_rows


def _(text, *args, **kwargs):
	"""Dịch theo ngôn ngữ người dùng khi chạy trong Frappe; ngoài Frappe (test thuần, app khác chép tệp) trả nguyên chữ."""
	try:
		from frappe import _ as dich

		return dich(text, *args, **kwargs)
	except (ImportError, AttributeError, RuntimeError):
		return text


def execute(filters=None):
	filters = filters or {}
	rows = get_expiry_rows()
	if filters.get("warehouse"):
		rows = [r for r in rows if r["warehouse"] == filters.get("warehouse")]
	if filters.get("item_group"):
		rows = [r for r in rows if r["item_group"] == filters.get("item_group")]

	columns = [
		{"fieldname": "muc_do", "label": _("Severity"), "fieldtype": "Data", "width": 190},
		{
			"fieldname": "item_code",
			"label": _("Item No."),
			"fieldtype": "Link",
			"options": "Item",
			"width": 130,
		},
		{"fieldname": "item_name", "label": _("Goods Name"), "fieldtype": "Data", "width": 260},
		{
			"fieldname": "batch_no",
			"label": _("Batch No"),
			"fieldtype": "Link",
			"options": "Batch",
			"width": 130,
		},
		{
			"fieldname": "warehouse",
			"label": _("Warehouse"),
			"fieldtype": "Link",
			"options": "Warehouse",
			"width": 170,
		},
		{"fieldname": "qty", "label": _("Qty on Hand"), "fieldtype": "Float", "width": 80},
		{"fieldname": "uom", "label": _("Measurement Unit"), "fieldtype": "Data", "width": 70},
		{"fieldname": "expiry_date", "label": _("Expiration Date"), "fieldtype": "Date", "width": 100},
		{"fieldname": "days_left", "label": _("Days Left"), "fieldtype": "Int", "width": 90},
		{"fieldname": "months_left", "label": _("Months Left"), "fieldtype": "Float", "width": 90},
		{"fieldname": "nguong", "label": _("Threshold (Months)"), "fieldtype": "Int", "width": 100},
		{"fieldname": "nguon_nguong", "label": _("Threshold Source"), "fieldtype": "Data", "width": 100},
		{
			"fieldname": "item_group",
			"label": _("Product Group"),
			"fieldtype": "Link",
			"options": "Item Group",
			"width": 200,
		},
	]
	return columns, rows
