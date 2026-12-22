"""Thêm nhóm "Vị trí kho" vào Connections của Batch / Purchase Receipt / Delivery Note.

Gắn qua `override_doctype_dashboards` (hooks.py) thay cho việc sửa
`*_dashboard.py` của erpnext. Sổ vị trí trỏ về chứng từ bằng Dynamic Link
(`chung_tu_type` + `chung_tu`); phiếu nhập lô trỏ về phiếu nhập bằng `phieu_nhap`;
sổ vị trí gọi tên lô là `so_lo`.
"""

from frappe import _

from miyano_erp.dich import N_

NHOM = N_("Warehouse Location")


def _them_nhom(data, items):
	for nhom in data.get("transactions") or []:
		if nhom.get("label") == _(NHOM):
			for i in items:
				if i not in nhom["items"]:
					nhom["items"].append(i)
			return
	data.setdefault("transactions", []).append({"label": _(NHOM), "items": list(items)})


def batch(data):
	data.setdefault("non_standard_fieldnames", {})["Location Ledger Entry"] = "so_lo"
	_them_nhom(data, ["Location Ledger Entry"])
	return data


def purchase_receipt(data):
	data.setdefault("non_standard_fieldnames", {}).update(
		{"Batch Entry": "phieu_nhap", "Location Ledger Entry": "chung_tu"}
	)
	data.setdefault("dynamic_links", {})["chung_tu"] = ["Purchase Receipt", "chung_tu_type"]
	_them_nhom(data, ["Batch Entry", "Location Ledger Entry"])
	return data


def delivery_note(data):
	data.setdefault("non_standard_fieldnames", {})["Location Ledger Entry"] = "chung_tu"
	data.setdefault("dynamic_links", {})["chung_tu"] = ["Delivery Note", "chung_tu_type"]
	_them_nhom(data, ["Location Ledger Entry"])
	return data
