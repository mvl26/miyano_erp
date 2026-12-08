# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Lô hàng sắp hết hạn — chuyển nguyên từ Script Report cùng tên của site chính."""

from miyano_erp.expiry_alert.lo_sap_het_han import get_expiry_rows


def execute(filters=None):
	filters = filters or {}
	rows = get_expiry_rows()
	if filters.get("warehouse"):
		rows = [r for r in rows if r["warehouse"] == filters.get("warehouse")]
	if filters.get("item_group"):
		rows = [r for r in rows if r["item_group"] == filters.get("item_group")]

	columns = [
		{"fieldname": "muc_do", "label": "Mức độ", "fieldtype": "Data", "width": 190},
		{"fieldname": "item_code", "label": "Mã hàng", "fieldtype": "Link", "options": "Item", "width": 130},
		{"fieldname": "item_name", "label": "Tên hàng", "fieldtype": "Data", "width": 260},
		{"fieldname": "batch_no", "label": "Số lô", "fieldtype": "Link", "options": "Batch", "width": 130},
		{"fieldname": "warehouse", "label": "Kho", "fieldtype": "Link", "options": "Warehouse", "width": 170},
		{"fieldname": "qty", "label": "Tồn", "fieldtype": "Float", "width": 80},
		{"fieldname": "uom", "label": "ĐVT", "fieldtype": "Data", "width": 70},
		{"fieldname": "expiry_date", "label": "Hạn dùng", "fieldtype": "Date", "width": 100},
		{"fieldname": "days_left", "label": "Còn (ngày)", "fieldtype": "Int", "width": 90},
		{"fieldname": "months_left", "label": "Còn (tháng)", "fieldtype": "Float", "width": 90},
		{"fieldname": "nguong", "label": "Ngưỡng (tháng)", "fieldtype": "Int", "width": 100},
		{"fieldname": "nguon_nguong", "label": "Ngưỡng theo", "fieldtype": "Data", "width": 100},
		{
			"fieldname": "item_group",
			"label": "Nhóm hàng",
			"fieldtype": "Link",
			"options": "Item Group",
			"width": 200,
		},
	]
	return columns, rows
