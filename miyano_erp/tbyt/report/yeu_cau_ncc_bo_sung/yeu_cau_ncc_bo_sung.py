# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Yêu cầu nhà cung cấp bổ sung theo trạng thái, NCC, quá hạn (FR-22 điểm 2)."""

import frappe
from frappe import _
from frappe.utils import cint, date_diff, today

from miyano_erp.tbyt.constants import YC_DA_GUI


def execute(filters=None):
	filters = frappe._dict(filters or {})
	return get_columns(), get_data(filters)


def get_columns():
	return [
		{
			"fieldname": "yeu_cau",
			"label": _("Request", context="TBYT Supplier Request"),
			"fieldtype": "Link",
			"options": "TBYT Supplier Request",
			"width": 130,
			# Quyền xét theo cột mặt hàng và NCC; người chỉ có vai trò của báo cáo vẫn thấy số.
			"ignore_user_permissions": 1,
		},
		{
			"fieldname": "supplier",
			"label": _("Supplier"),
			"fieldtype": "Link",
			"options": "Supplier",
			"width": 200,
		},
		{"fieldname": "mat_hang", "label": _("Item"), "fieldtype": "Link", "options": "Item", "width": 180},
		{"fieldname": "trang_thai", "label": _("Status"), "fieldtype": "Data", "width": 120},
		{"fieldname": "ngay_gui", "label": _("Sent Date"), "fieldtype": "Date", "width": 110},
		{"fieldname": "han_phan_hoi", "label": _("Response Due"), "fieldtype": "Date", "width": 110},
		{"fieldname": "so_ngay_qua", "label": _("Days Overdue"), "fieldtype": "Int", "width": 100},
	]


def get_data(filters):
	loc = {truong: filters[truong] for truong in ("trang_thai", "supplier") if filters.get(truong)}
	rows = []
	for yc in frappe.get_all(
		"TBYT Supplier Request",
		filters=loc,
		fields=["name", "supplier", "mat_hang", "trang_thai", "ngay_gui", "han_phan_hoi"],
		order_by="creation desc",
	):
		# Chỉ yêu cầu đang chờ NCC mới quá hạn; đúng ngày hạn thì chưa.
		so_ngay_qua = None
		if yc.trang_thai == YC_DA_GUI and yc.han_phan_hoi:
			so_ngay_qua = max(date_diff(today(), yc.han_phan_hoi), 0) or None
		if cint(filters.qua_han) and not so_ngay_qua:
			continue
		trang_thai = yc.trang_thai
		rows.append(
			{
				"yeu_cau": yc.name,
				"supplier": yc.supplier,
				"mat_hang": yc.mat_hang,
				"trang_thai": _(trang_thai),
				"ngay_gui": yc.ngay_gui,
				"han_phan_hoi": yc.han_phan_hoi,
				"so_ngay_qua": so_ngay_qua,
			}
		)
	return rows
