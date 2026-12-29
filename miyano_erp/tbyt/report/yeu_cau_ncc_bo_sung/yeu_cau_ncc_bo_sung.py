# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Yêu cầu nhà cung cấp bổ sung theo trạng thái, NCC, quá hạn (FR-22 điểm 2).

Quyền xem: `tbyt.quyen_bao_cao`.
"""

import frappe
from frappe import _
from frappe.utils import cint, date_diff, today

from miyano_erp.tbyt.constants import YC_DA_GUI
from miyano_erp.tbyt.intake import escape_like
from miyano_erp.tbyt.quyen_bao_cao import bo_link_khong_doc_duoc, trong_pham_vi


def execute(filters=None):
	filters = frappe._dict(filters or {})
	return get_columns(), get_data(filters)


def get_columns():
	cot = [
		{
			"fieldname": "yeu_cau",
			"label": _("Request", context="TBYT Supplier Request"),
			"fieldtype": "Link",
			"options": "TBYT Supplier Request",
			"width": 130,
		},
		{
			"fieldname": "supplier",
			"label": _("Supplier"),
			"fieldtype": "Link",
			"options": "Supplier",
			"width": 160,
		},
		{"fieldname": "supplier_name", "label": _("Supplier Name"), "fieldtype": "Data", "width": 200},
		{"fieldname": "mat_hang", "label": _("Item"), "fieldtype": "Link", "options": "Item", "width": 180},
		{"fieldname": "trang_thai", "label": _("Status"), "fieldtype": "Data", "width": 120},
		{"fieldname": "ngay_gui", "label": _("Sent Date"), "fieldtype": "Date", "width": 110},
		{"fieldname": "han_phan_hoi", "label": _("Response Due"), "fieldtype": "Date", "width": 110},
		{"fieldname": "so_ngay_qua", "label": _("Days Overdue"), "fieldtype": "Int", "width": 100},
	]
	return bo_link_khong_doc_duoc(cot)


def get_data(filters):
	loc = {}
	if filters.trang_thai:
		loc["trang_thai"] = filters.trang_thai
	if filters.supplier:
		khop = _ncc_theo_chu(filters.supplier)
		if not khop:
			return []
		loc["supplier"] = ["in", khop]
	yeu_cau = frappe.get_all(
		"TBYT Supplier Request",
		filters=loc,
		fields=["name", "supplier", "mat_hang", "trang_thai", "ngay_gui", "han_phan_hoi"],
		order_by="creation desc",
	)
	nguon = "TBYT Supplier Request"
	xem_hang, xem_ncc = trong_pham_vi("Item", nguon), trong_pham_vi("Supplier", nguon)
	yeu_cau = [yc for yc in yeu_cau if xem_hang(yc.mat_hang) and xem_ncc(yc.supplier)]
	ten_ncc = dict(
		frappe.get_all(
			"Supplier",
			{"name": ["in", [yc.supplier for yc in yeu_cau]]},
			["name", "supplier_name"],
			as_list=True,
		)
	)

	rows = []
	for yc in yeu_cau:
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
				"supplier_name": ten_ncc.get(yc.supplier),
				"mat_hang": yc.mat_hang,
				"trang_thai": _(trang_thai, context="TBYT Supplier Request"),
				"ngay_gui": yc.ngay_gui,
				"han_phan_hoi": yc.han_phan_hoi,
				"so_ngay_qua": so_ngay_qua,
			}
		)
	return rows


def _ncc_theo_chu(chu: str) -> list[str]:
	"""Các NCC có mã hoặc tên chứa `chu`. Ô lọc là chữ để người không đọc được Supplier vẫn lọc."""
	mau = f"%{escape_like(chu.strip())}%"
	# Query builder: `get_all` của v15 tự nhân đôi `\` trong mẫu LIKE, thành thoát hai lần.
	ncc = frappe.qb.DocType("Supplier")
	return (
		frappe.qb.from_(ncc)
		.select(ncc.name)
		.where(ncc.name.like(mau) | ncc.supplier_name.like(mau))
		.run(pluck=True)
	)
