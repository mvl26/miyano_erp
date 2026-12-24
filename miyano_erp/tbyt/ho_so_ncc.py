# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Hồ sơ TBYT của nhà cung cấp: bản cam kết, số công bố đủ điều kiện mua bán (CBMB) (FR-17).

Đọc qua cache bản ghi của Frappe: đơn có bao nhiêu dòng cũng chỉ nạp NCC một lần.
"""

import frappe
from frappe.utils import cstr

CBMB_HET_HIEU_LUC = "Không còn hiệu lực"


def co_cam_ket(supplier: str) -> bool:
	"""NCC có bản cam kết đã ký: đủ tệp và ngày ký."""
	ho_so = frappe.get_cached_value("Supplier", supplier, ["tbyt_cam_ket_tep", "tbyt_cam_ket_ngay_ky"])
	return bool(ho_so) and du_cam_ket(*ho_so)


def du_cam_ket(tep: str | None, ngay_ky) -> bool:
	"""`co_cam_ket` cho người gọi đã đọc sẵn hồ sơ (báo cáo đọc gộp)."""
	return bool(tep and ngay_ky)


def cbmb_dat(supplier: str) -> bool:
	"""NCC có số CBMB và lần tra gần nhất không báo hết hiệu lực. Chưa tra lần nào vẫn là đạt."""
	so, trang_thai = frappe.get_cached_value(
		"Supplier", supplier, ["tbyt_so_cbmb", "tbyt_cbmb_trang_thai"]
	) or (None, None)
	return so_cbmb_dat(so, trang_thai)


def so_cbmb_dat(so: str | None, trang_thai: str | None) -> bool:
	"""`cbmb_dat` cho người gọi đã đọc sẵn hồ sơ."""
	return bool(cstr(so).strip()) and trang_thai != CBMB_HET_HIEU_LUC


def email_lien_he(supplier: str) -> str | None:
	"""Email người liên hệ về TBYT, ghi theo bản cam kết. Chưa kiểm là địa chỉ hợp lệ."""
	return cstr(frappe.get_cached_value("Supplier", supplier, "tbyt_lien_he_email")).strip() or None
