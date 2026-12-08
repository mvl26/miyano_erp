# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Tiến độ hợp đồng khung — chuyển nguyên từ Script Report cùng tên của site gốc."""

import frappe


def execute(filters=None):
	filters = filters or {}
	columns = [
		{
			"label": "Hợp đồng",
			"fieldname": "contract",
			"fieldtype": "Link",
			"options": "Contract",
			"width": 160,
		},
		{"label": "Tiêu đề", "fieldname": "title", "fieldtype": "Data", "width": 220},
		{"label": "Đối tác", "fieldname": "party", "fieldtype": "Data", "width": 200},
		{
			"label": "Thỏa thuận khung",
			"fieldname": "bo",
			"fieldtype": "Link",
			"options": "Blanket Order",
			"width": 150,
		},
		{"label": "Hết hạn khung", "fieldname": "to_date", "fieldtype": "Date", "width": 100},
		{"label": "Mặt hàng", "fieldname": "item", "fieldtype": "Link", "options": "Item", "width": 140},
		{"label": "Tên hàng", "fieldname": "item_name", "fieldtype": "Data", "width": 200},
		{"label": "SL khung", "fieldname": "qty", "fieldtype": "Float", "width": 90},
		{"label": "Đơn giá", "fieldname": "rate", "fieldtype": "Currency", "width": 110},
		{"label": "Đã đặt", "fieldname": "ordered", "fieldtype": "Float", "width": 90},
		{"label": "Còn lại", "fieldname": "remaining", "fieldtype": "Float", "width": 90},
		{"label": "% SL", "fieldname": "pct", "fieldtype": "Percent", "width": 80},
		{"label": "Giá trị khung", "fieldname": "value", "fieldtype": "Currency", "width": 130},
		{"label": "Giá trị đã đặt", "fieldname": "used_value", "fieldtype": "Currency", "width": 130},
	]
	f = {"docstatus": 1, "contract": ["is", "set"]}
	if filters.get("contract"):
		f["contract"] = filters.get("contract")
	if filters.get("blanket_order_type"):
		f["blanket_order_type"] = filters.get("blanket_order_type")
	result = []
	for bo in frappe.get_all(
		"Blanket Order", filters=f, fields=["name", "contract", "supplier_name", "customer_name", "to_date"]
	):
		c = (
			frappe.db.get_value(
				"Contract", bo.contract, ["contract_title", "party_full_name", "party_name"], as_dict=True
			)
			or {}
		)
		for it in frappe.get_all(
			"Blanket Order Item",
			filters={"parent": bo.name, "parenttype": "Blanket Order"},
			fields=["item_code", "item_name", "qty", "rate", "ordered_qty"],
		):
			q = it.qty or 0
			o = it.ordered_qty or 0
			r = it.rate or 0
			result.append(
				{
					"contract": bo.contract,
					"title": c.get("contract_title"),
					"party": c.get("party_full_name")
					or c.get("party_name")
					or bo.supplier_name
					or bo.customer_name,
					"bo": bo.name,
					"to_date": bo.to_date,
					"item": it.item_code,
					"item_name": it.item_name,
					"qty": q,
					"rate": r,
					"ordered": o,
					"remaining": q - o,
					"pct": (o / q * 100) if q else 0,
					"value": q * r,
					"used_value": o * r,
				}
			)
	return columns, result
