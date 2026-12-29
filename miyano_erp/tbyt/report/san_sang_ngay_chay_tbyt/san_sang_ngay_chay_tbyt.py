# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Sẵn sàng cho Ngày chạy (SRS mục 10): mặt hàng chưa xong theo nhóm ưu tiên (a), (b), (c), rồi mặt hàng
TBYT đã có giao dịch kho mà chưa bật serial, lô. Một mặt hàng có thể nằm ở cả hai phần.

Quyền xem: `tbyt.quyen_bao_cao`. Số tổng ở đầu báo cáo cũng chỉ đếm mặt hàng người xem được thấy.
"""

import frappe
from frappe import _

from miyano_erp.tbyt.cai_dat import (
	CAC_NHOM_UU_TIEN,
	NHOM_CON_LAI,
	NHOM_DON_MO,
	NHOM_PHAT_SINH,
	co_can_bat,
	danh_sach_mat_hang,
	thieu_serial_lo,
	tong_hop,
)
from miyano_erp.tbyt.quyen_bao_cao import bo_link_khong_doc_duoc, trong_pham_vi

SERIAL_LO = "serial_lo"


def execute(filters=None):
	filters = frappe._dict(filters or {})
	duoc_xem = trong_pham_vi("Item")
	mat_hang = [item for item in danh_sach_mat_hang() if duoc_xem(item.name)]
	thieu = thieu_serial_lo(mat_hang)
	return get_columns(), get_data(mat_hang, thieu, filters.phan), None, None, tom_tat(mat_hang, thieu)


def ten_phan() -> dict[str, str]:
	return {
		NHOM_DON_MO: _("(a) Open orders"),
		NHOM_PHAT_SINH: _("(b) Transactions in the last 6 months"),
		NHOM_CON_LAI: _("(c) Other items"),
		SERIAL_LO: _("Serial or batch not enabled"),
	}


def get_columns():
	cot = [
		("phan", _("Readiness Group"), "Data", None, 220),
		("mat_hang", _("Item"), "Link", "Item", 160),
		("item_name", _("Goods Name"), "Data", None, 220),
		("item_group", _("Group"), "Link", "Item Group", 140),
		("trang_thai", _("Control Status"), "Data", None, 170),
		("so_luu_hanh", _("Marketing Authorization Number"), "Link", "TBYT Marketing Authorization", 170),
		("nhom_kiem_tra", _("Receipt Check Group"), "Data", None, 150),
		("can_bat", _("Not Enabled"), "Data", None, 130),
	]
	return bo_link_khong_doc_duoc(
		[
			{"fieldname": ten, "label": nhan, "fieldtype": loai, "options": options, "width": rong}
			for ten, nhan, loai, options, rong in cot
		]
	)


def get_data(mat_hang: list[dict], thieu: list[dict], phan: str | None = None) -> list[dict]:
	nhan = ten_phan()
	rows = [
		_dong(item, nhan[nhom])
		for nhom in CAC_NHOM_UU_TIEN
		if phan in (None, "", nhom)
		for item in mat_hang
		if item.nhom == nhom and not item.da_xong
	]
	if phan in (None, "", SERIAL_LO):
		for item in thieu:
			rows.append(
				{
					**_dong(item, nhan[SERIAL_LO]),
					"nhom_kiem_tra": _ten_nhom_kiem_tra(item),
					"can_bat": _ten_can_bat(item),
				}
			)
	return rows


def _ten_nhom_kiem_tra(item: dict) -> str:
	nhom = item.tbyt_nhom_nhap_hang
	return _(nhom) if nhom else _("Group not selected")


def _ten_can_bat(item: dict) -> str:
	"""Chưa chọn nhóm thì chưa biết cần serial hay lô, trừ khi đã bật serial: phiếu nhập đòi thêm lô."""
	if not item.tbyt_nhom_nhap_hang and not item.has_serial_no:
		return _("Serial No or Batch No")
	return _("Serial No") if co_can_bat(item) == "has_serial_no" else _("Batch No")


def _dong(item: dict, phan: str) -> dict:
	trang_thai = item.tbyt_trang_thai
	return {
		"phan": phan,
		"mat_hang": item.name,
		"item_name": item.item_name,
		"item_group": item.item_group,
		"trang_thai": _(trang_thai),
		"so_luu_hanh": item.so_luu_hanh,
	}


def tom_tat(mat_hang: list[dict], thieu: list[dict]) -> list[dict]:
	nhan = ten_phan()
	the = [
		{
			"label": nhan[nhom],
			"value": f"{so['phan_tram']}% ({so['da_xong']}/{so['tong']})",
			"datatype": "Data",
			"indicator": "Green" if so["phan_tram"] == 100 else "Red",
		}
		for nhom, so in tong_hop(mat_hang).items()
	]
	the.append(
		{
			"label": nhan[SERIAL_LO],
			"value": len(thieu),
			"datatype": "Int",
			"indicator": "Red" if thieu else "Green",
		}
	)
	return the
