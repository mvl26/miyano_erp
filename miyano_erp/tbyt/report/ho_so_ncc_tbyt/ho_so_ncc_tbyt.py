# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Hồ sơ TBYT của nhà cung cấp: bản cam kết và số CBMB (FR-22 điểm 4)."""

import frappe
from frappe import _
from frappe.utils import cint

from miyano_erp.tbyt.ho_so_ncc import du_cam_ket, so_cbmb_dat


def execute(filters=None):
	filters = frappe._dict(filters or {})
	return get_columns(), get_data(filters)


def get_columns():
	return [
		{
			"fieldname": "supplier",
			"label": _("Supplier"),
			"fieldtype": "Link",
			"options": "Supplier",
			"width": 260,
		},
		{"fieldname": "cam_ket", "label": _("Commitment Signed"), "fieldtype": "Check", "width": 120},
		{"fieldname": "ngay_ky", "label": _("Signing Date"), "fieldtype": "Date", "width": 110},
		{"fieldname": "so_cbmb", "label": _("CBMB Number"), "fieldtype": "Data", "width": 180},
		{"fieldname": "trang_thai", "label": _("CBMB Status"), "fieldtype": "Data", "width": 140},
		{"fieldname": "ngay_tra", "label": _("Last Check Date"), "fieldtype": "Date", "width": 120},
	]


def get_data(filters):
	rows = []
	for ncc in frappe.get_all(
		"Supplier",
		filters={"disabled": 0},
		fields=[
			"name",
			"tbyt_cam_ket_tep",
			"tbyt_cam_ket_ngay_ky",
			"tbyt_so_cbmb",
			"tbyt_cbmb_trang_thai",
			"tbyt_cbmb_ngay_tra",
		],
		order_by="name",
	):
		cam_ket = du_cam_ket(ncc.tbyt_cam_ket_tep, ncc.tbyt_cam_ket_ngay_ky)
		if cint(filters.chua_cam_ket) and cam_ket:
			continue
		if cint(filters.cbmb_khong_dat) and so_cbmb_dat(ncc.tbyt_so_cbmb, ncc.tbyt_cbmb_trang_thai):
			continue
		trang_thai = ncc.tbyt_cbmb_trang_thai
		rows.append(
			{
				"supplier": ncc.name,
				"cam_ket": cint(cam_ket),
				"ngay_ky": ncc.tbyt_cam_ket_ngay_ky,
				"so_cbmb": ncc.tbyt_so_cbmb,
				"trang_thai": _(trang_thai) if trang_thai else None,
				"ngay_tra": ncc.tbyt_cbmb_ngay_tra,
			}
		)
	return rows
