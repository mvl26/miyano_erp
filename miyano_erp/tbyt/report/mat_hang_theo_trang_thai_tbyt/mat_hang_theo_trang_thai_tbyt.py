# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Mặt hàng theo trạng thái kiểm soát (FR-22 điểm 3).

Đọc gộp: mặt hàng và cờ tay mỗi thứ một truy vấn. Quyền xem: `tbyt.quyen_bao_cao`.
"""

import frappe
from frappe import _
from frappe.utils import add_days, cint, date_diff, formatdate, getdate, today

from miyano_erp.tbyt.co_mua_ban import BAT, CAC_CO, _con_hieu_luc
from miyano_erp.tbyt.constants import TT_CHUA_PHAN_LOAI
from miyano_erp.tbyt.don_hang import qua_han_tra
from miyano_erp.tbyt.quyen_bao_cao import bo_link_khong_doc_duoc, trong_pham_vi

SO_NGAY_CO_TAY_SAP_HET = 30


def execute(filters=None):
	filters = frappe._dict(filters or {})
	return get_columns(), get_data(filters)


def get_columns():
	cot = [
		("mat_hang", _("Item"), "Link", "Item", 160),
		("item_name", _("Goods Name"), "Data", None, 220),
		("item_group", _("Group"), "Link", "Item Group", 140),
		("trang_thai", _("Control Status"), "Data", None, 170),
		("so_luu_hanh", _("Marketing Authorization Number"), "Link", "TBYT Marketing Authorization", 170),
		("ngay_tra", _("Last Check Date"), "Date", None, 120),
		("so_ngay", _("Days Since Check"), "Int", None, 100),
		("can_duyet_lai", _("Needs Re-approval"), "Check", None, 110),
		("co_tay", _("Manual Flags in Effect"), "Data", None, 260),
		("chung_tu", _("Documentation Status"), "Data", None, 170),
	]
	return bo_link_khong_doc_duoc(
		[
			{"fieldname": ten, "label": nhan, "fieldtype": loai, "options": options, "width": rong}
			for ten, nhan, loai, options, rong in cot
		]
	)


def get_data(filters):
	loc = {"disabled": 0}
	if filters.item_group:
		nhom = [filters.item_group, *frappe.db.get_descendants("Item Group", filters.item_group)]
		loc["item_group"] = ["in", nhom]
	if filters.trang_thai == TT_CHUA_PHAN_LOAI:
		# Mặt hàng có từ trước tính năng này để trống ô trạng thái.
		loc["tbyt_trang_thai"] = ["in", [TT_CHUA_PHAN_LOAI, ""]]
	elif filters.trang_thai:
		loc["tbyt_trang_thai"] = filters.trang_thai
	if cint(filters.can_duyet_lai):
		loc["tbyt_can_duyet_lai"] = 1

	items = frappe.get_all(
		"Item",
		filters=loc,
		fields=[
			"name",
			"item_name",
			"item_group",
			"tbyt_trang_thai",
			"so_luu_hanh",
			"tbyt_ngay_tra",
			"tbyt_can_duyet_lai",
			"la_thiet_bi_y_te",
			"tbyt_chi_bao_chung_tu",
		],
		order_by="name",
	)
	duoc_xem = trong_pham_vi("Item")
	items = [item for item in items if duoc_xem(item.name)]
	if cint(filters.qua_30_ngay):
		# Cùng luật với cảnh báo vàng trên đơn: mặt hàng TBYT chưa tra lần nào cũng là quá hạn.
		items = [item for item in items if qua_han_tra(item)]

	co_tay = _co_tay_hien_hanh()
	han_sap_het = getdate(add_days(today(), SO_NGAY_CO_TAY_SAP_HET))
	rows = []
	for item in items:
		cac_co = co_tay.get(item.name, [])
		if cint(filters.co_tay_sap_het) and not any(getdate(c.ngay_het_han) <= han_sap_het for c in cac_co):
			continue
		trang_thai = item.tbyt_trang_thai or TT_CHUA_PHAN_LOAI
		rows.append(
			{
				"mat_hang": item.name,
				"item_name": item.item_name,
				"item_group": item.item_group,
				"trang_thai": _(trang_thai),
				"so_luu_hanh": item.so_luu_hanh,
				"ngay_tra": item.tbyt_ngay_tra,
				"so_ngay": date_diff(today(), item.tbyt_ngay_tra) if item.tbyt_ngay_tra else None,
				"can_duyet_lai": item.tbyt_can_duyet_lai,
				"co_tay": "; ".join(_cau_co_tay(c) for c in cac_co),
				"chung_tu": _chi_bao(item.tbyt_chi_bao_chung_tu),
			}
		)
	return rows


def _co_tay_hien_hanh() -> dict[str, list]:
	"""`{mã: các cờ tay còn hiệu lực}`, mỗi cờ mua, bán lấy dòng mới nhất."""
	moi_nhat = {}
	for dong in frappe.get_all(
		"TBYT Manual Flag",
		fields=["mat_hang", "co", "hanh_dong", "ngay_het_han"],
		order_by="creation asc",
	):
		moi_nhat[dong.mat_hang, dong.co] = dong
	co_tay = {}
	for co in CAC_CO.values():
		for (mat_hang, loai), dong in moi_nhat.items():
			if loai == co.luu and _con_hieu_luc(dong):
				co_tay.setdefault(mat_hang, []).append(dong)
	return co_tay


def _cau_co_tay(dong: dict) -> str:
	han = formatdate(dong.ngay_het_han)
	if dong.co == CAC_CO["mua"].luu:
		cau = _("Purchase on until {0}") if dong.hanh_dong == BAT else _("Purchase off until {0}")
	else:
		cau = _("Sales on until {0}") if dong.hanh_dong == BAT else _("Sales off until {0}")
	return cau.format(han)


def _chi_bao(trang_thai: str | None) -> str | None:
	return _(trang_thai) if trang_thai else None
