# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Hồ sơ TBYT của nhà cung cấp: bản cam kết và số CBMB (FR-22 điểm 4).

Chỉ NCC cung cấp mặt hàng TBYT (bảng Supplier Items, gồm NCC mặc định, hoặc đơn mua chưa huỷ), có
yêu cầu bổ sung hoặc đã có dữ liệu hồ sơ TBYT: NCC khác không phải cam kết.
Quyền xem: `tbyt.quyen_bao_cao`.
"""

import frappe
from frappe import _
from frappe.utils import cint

from miyano_erp.tbyt.don_hang import _la_tbyt
from miyano_erp.tbyt.ho_so_ncc import du_cam_ket, so_cbmb_dat
from miyano_erp.tbyt.quyen_bao_cao import bo_link_khong_doc_duoc, trong_pham_vi

# Có một trong các ô này là NCC đã được làm hồ sơ TBYT.
TRUONG_HO_SO = (
	"tbyt_cam_ket_tep",
	"tbyt_cam_ket_ngay_ky",
	"tbyt_cam_ket_nguoi_ky",
	"tbyt_cam_ket_phien_ban",
	"tbyt_so_cbmb",
	"tbyt_ngay_cbmb",
	"tbyt_cbmb_trang_thai",
	"tbyt_cbmb_ngay_tra",
	"tbyt_lien_he_ten",
	"tbyt_lien_he_dien_thoai",
	"tbyt_lien_he_email",
	"tbyt_chuoi_phan_phoi",
)


def execute(filters=None):
	filters = frappe._dict(filters or {})
	return get_columns(), get_data(filters)


def get_columns():
	cot = [
		{
			"fieldname": "supplier",
			"label": _("Supplier"),
			"fieldtype": "Link",
			"options": "Supplier",
			"width": 180,
		},
		{"fieldname": "supplier_name", "label": _("Supplier Name"), "fieldtype": "Data", "width": 240},
		{"fieldname": "cam_ket", "label": _("Commitment Signed"), "fieldtype": "Check", "width": 120},
		{"fieldname": "ngay_ky", "label": _("Signing Date"), "fieldtype": "Date", "width": 110},
		{"fieldname": "so_cbmb", "label": _("CBMB Number"), "fieldtype": "Data", "width": 180},
		{"fieldname": "trang_thai", "label": _("CBMB Status"), "fieldtype": "Data", "width": 140},
		{"fieldname": "ngay_tra", "label": _("Last Check Date"), "fieldtype": "Date", "width": 120},
	]
	return bo_link_khong_doc_duoc(cot)


def get_data(filters):
	lien_quan = _ncc_lien_quan_tbyt()
	duoc_xem = trong_pham_vi("Supplier")
	rows = []
	for ncc in frappe.get_all(
		"Supplier",
		filters={"disabled": 0},
		fields=["name", "supplier_name", *TRUONG_HO_SO],
		order_by="name",
	):
		if not (ncc.name in lien_quan or any(ncc[truong] for truong in TRUONG_HO_SO)):
			continue
		if not duoc_xem(ncc.name):
			continue
		cam_ket = du_cam_ket(ncc.tbyt_cam_ket_tep, ncc.tbyt_cam_ket_ngay_ky)
		if cint(filters.chua_cam_ket) and cam_ket:
			continue
		if cint(filters.cbmb_khong_dat) and so_cbmb_dat(ncc.tbyt_so_cbmb, ncc.tbyt_cbmb_trang_thai):
			continue
		trang_thai = ncc.tbyt_cbmb_trang_thai
		rows.append(
			{
				"supplier": ncc.name,
				"supplier_name": ncc.supplier_name,
				"cam_ket": cint(cam_ket),
				"ngay_ky": ncc.tbyt_cam_ket_ngay_ky,
				"so_cbmb": ncc.tbyt_so_cbmb,
				"trang_thai": _(trang_thai) if trang_thai else None,
				"ngay_tra": ncc.tbyt_cbmb_ngay_tra,
			}
		)
	return rows


def _ncc_lien_quan_tbyt() -> set[str]:
	"""NCC cung cấp mặt hàng TBYT hoặc có yêu cầu bổ sung."""
	mat_hang = [
		item.name
		for item in frappe.get_all("Item", fields=["name", "tbyt_trang_thai", "la_thiet_bi_y_te"])
		if _la_tbyt(item)
	]
	ncc = set(frappe.get_all("TBYT Supplier Request", pluck="supplier", distinct=True))
	if not mat_hang:
		return ncc
	ncc.update(
		frappe.get_all("Item Supplier", {"parenttype": "Item", "parent": ["in", mat_hang]}, pluck="supplier")
	)
	don, dong = frappe.qb.DocType("Purchase Order"), frappe.qb.DocType("Purchase Order Item")
	ncc.update(
		frappe.qb.from_(dong)
		.join(don)
		.on(don.name == dong.parent)
		.select(don.supplier)
		.distinct()
		.where((don.docstatus < 2) & dong.item_code.isin(mat_hang))
		.run(pluck=True)
	)
	return ncc
