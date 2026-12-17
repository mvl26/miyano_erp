# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Lịch hết hạn và thanh toán hợp đồng — chuyển nguyên từ Script Report cùng tên của site gốc."""

import frappe
from frappe import _

from miyano_erp.contract_management.nhac_viec import BUOC_THANG


def execute(filters=None):
	filters = filters or {}
	columns = [
		{"label": _("Date"), "fieldname": "date", "fieldtype": "Date", "width": 100},
		{"label": _("Event Type"), "fieldname": "kind", "fieldtype": "Data", "width": 150},
		{
			"label": _("Contract"),
			"fieldname": "contract",
			"fieldtype": "Dynamic Link",
			"options": "doctype",
			"width": 150,
		},
		{"label": "Doctype", "fieldname": "doctype", "fieldtype": "Data", "width": 1, "hidden": 1},
		{"label": _("Title"), "fieldname": "title", "fieldtype": "Data", "width": 240},
		{"label": _("Party / Employee"), "fieldname": "party", "fieldtype": "Data", "width": 200},
		{"label": _("Contract Type"), "fieldname": "category", "fieldtype": "Data", "width": 160},
		{"label": _("Amount"), "fieldname": "amount", "fieldtype": "Currency", "width": 130},
		{"label": _("Person in Charge"), "fieldname": "manager", "fieldtype": "Data", "width": 150},
		{"label": _("Days Left"), "fieldname": "days", "fieldtype": "Int", "width": 90},
	]
	days = int(filters.get("days") or 90)
	today = frappe.utils.getdate(frappe.utils.today())
	until = frappe.utils.add_days(today, days)
	result = []
	for c in frappe.get_all(
		"Contract",
		filters={
			"docstatus": ["!=", 2],
			"termination_date": ["is", "not set"],
			"party_type": ["!=", "Employee"],
		},
		fields=[
			"name",
			"contract_title",
			"party_full_name",
			"party_name",
			"contract_category",
			"end_date",
			"contract_manager_name",
			"is_recurring",
			"billing_frequency",
			"amount_type",
			"recurring_amount",
			"due_day",
			"start_date",
			"status",
			"auto_renew",
		],
	):
		if c.end_date and today <= frappe.utils.getdate(c.end_date) <= until:
			result.append(
				{
					"date": c.end_date,
					"kind": "Hết hạn hợp đồng" + (" (tự gia hạn)" if c.auto_renew else ""),
					"contract": c.name,
					"doctype": "Contract",
					"title": c.contract_title,
					"party": c.party_full_name or c.party_name,
					"category": c.contract_category,
					"amount": None,
					"manager": c.contract_manager_name,
					"days": frappe.utils.date_diff(c.end_date, today),
				}
			)
		if c.is_recurring and c.status == "Active":
			step = BUOC_THANG.get(c.billing_frequency) or 1
			start = frappe.utils.getdate(c.start_date) if c.start_date else today
			k = 0
			while k < 14:
				m = frappe.utils.add_months(frappe.utils.get_first_day(today), k)
				mfs = (m.year - start.year) * 12 + (m.month - start.month)
				if mfs >= 0 and mfs % step == 0:
					last = frappe.utils.get_last_day(m)
					due = frappe.utils.getdate(
						str(m.year)
						+ "-"
						+ str(m.month).rjust(2, "0")
						+ "-"
						+ str(min(c.due_day or 1, last.day)).rjust(2, "0")
					)
					if today <= due <= until and (not c.end_date or due <= frappe.utils.getdate(c.end_date)):
						result.append(
							{
								"date": due,
								"kind": "Kỳ thanh toán " + (c.billing_frequency or ""),
								"contract": c.name,
								"doctype": "Contract",
								"title": c.contract_title,
								"party": c.party_full_name or c.party_name,
								"category": c.contract_category,
								"amount": c.recurring_amount if c.amount_type == "Cố định" else None,
								"manager": c.contract_manager_name,
								"days": frappe.utils.date_diff(due, today),
							}
						)
				k = k + 1
	# Hợp đồng lao động là DocType riêng của mảng nhân sự, không thuộc module này: site chưa
	# có DocType đó thì bỏ qua phần này.
	if not filters.get("hide_hr") and frappe.db.exists("DocType", "Employment Contract"):
		for e in frappe.get_all(
			"Employment Contract",
			filters={
				"docstatus": 0,
				"termination_date": ["is", "not set"],
				"end_date": ["is", "set"],
				"document_kind": "Hợp đồng",
			},
			fields=["name", "employee_name", "contract_kind", "end_date", "contract_number"],
		):
			if today <= frappe.utils.getdate(e.end_date) <= until:
				result.append(
					{
						"date": e.end_date,
						"kind": "Hết hạn HĐLĐ",
						"contract": e.name,
						"doctype": "Employment Contract",
						"title": e.contract_number,
						"party": e.employee_name,
						"category": e.contract_kind,
						"amount": None,
						"manager": "HR",
						"days": frappe.utils.date_diff(e.end_date, today),
					}
				)
	result = sorted(result, key=lambda r: str(r["date"]))
	return columns, result
