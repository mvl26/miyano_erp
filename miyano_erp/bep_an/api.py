# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""API cho trang /bep-an.

Trên site gốc đây là Server Script kiểu API "Bếp ăn - API dữ liệu ngày (trang /bep-an)", gọi ở
`/api/method/bep_an_ngay`. Trang /bep-an vẫn gọi đúng đường dẫn đó: hooks.py ánh xạ tên
`bep_an_ngay` sang hàm dưới đây (`override_whitelisted_methods`).
"""

import frappe
import frappe.utils


@frappe.whitelist()
def bep_an_ngay(**kwargs):
	"""Dữ liệu suất ăn 1 ngày cho trang /bep-an (tab Bếp hôm nay). Chỉ đọc."""
	if frappe.session.user == "Guest":
		frappe.throw("Vui lòng đăng nhập", frappe.PermissionError)
	d = frappe.form_dict.get("date") or frappe.utils.today()
	d = str(frappe.utils.getdate(d))
	out = {"dlc": None, "items": [], "adjs": []}
	name = frappe.db.get_value("Daily Lunch Count", {"date": d}, "name")
	if name:
		out["dlc"] = frappe.db.get_value(
			"Daily Lunch Count",
			name,
			[
				"name",
				"date",
				"total_meals",
				"checkin_count",
				"opt_out_count",
				"extra_count",
				"guest_count",
				"food_cost_per_meal",
				"fruit_cost_per_meal",
				"food_cost_total",
				"fruit_cost_total",
				"fruit_qty_kg",
				"budget_total",
				"actual_cost",
				"variance",
				"notified_at",
			],
			as_dict=True,
		)
		out["items"] = frappe.get_all(
			"Daily Lunch Count Item",
			filters={"parent": name, "parenttype": "Daily Lunch Count"},
			fields=["employee_name", "department", "source", "eats"],
			order_by="idx asc",
		)
	out["adjs"] = frappe.get_all(
		"Lunch Adjustment",
		filters={"date": d},
		fields=["adjustment_type", "employee_name", "qty", "reason"],
		order_by="adjustment_type asc",
	)
	return out
