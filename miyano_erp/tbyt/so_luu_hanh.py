# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Chuẩn hoá, kiểm định dạng và nhận loại số lưu hành (FR-04)."""

import re
import unicodedata

import frappe
from frappe import _
from frappe.utils import escape_html

# NFC không ghép "D + nét gạch" thành "Đ", và "Ð" (U+00D0), "Ɖ" (U+0189) là chữ khác nhìn giống hệt.
CHU_D_GIONG = (
	("D\u0335", "Đ"),
	("D\u0336", "Đ"),
	("\u00d0", "Đ"),
	("\u0189", "Đ"),
	("d\u0335", "đ"),
	("d\u0336", "đ"),
	("\u00f0", "đ"),
)
# Khoảng trắng, kể cả ký tự rộng 0 hay đi kèm khi chép từ PDF, trang web.
KHOANG_TRANG = re.compile(r"[\s\u200b\ufeff]+")

# Giấy phép nhập khẩu cũ, không còn được dùng (FR-12 điểm 4)
GIAY_PHEP_CU = re.compile(r"NK/BYT-TB-CT|GPNK")

# Số công bố đủ điều kiện mua bán (CBMB) của nhà cung cấp, sau `chuan_hoa_cbmb`
SO_CBMB = re.compile(r"\d{9}/PCBMB-[^\W\d_]+")
# Các gạch nối, gạch dài nhìn giống "-", hay đi kèm khi chép từ Word, PDF
GACH_NGANG = re.compile("[\u2010-\u2015\u2212]")

# (mẫu dò trên số đã viết hoa, các phân loại ứng với mẫu)
LOAI_THEO_HAU_TO = (
	(re.compile(r"/PCBA-"), ("A",)),
	(re.compile(r"/PCBB-"), ("B",)),
	(re.compile(r"ĐKLH/"), ("C", "D")),
)


def chuan_hoa_so(so: str | None) -> str:
	"""NFC, đưa các dạng chữ Đ về U+0110, bỏ mọi khoảng trắng. Giữ nguyên hoa thường."""
	so = unicodedata.normalize("NFC", so or "")
	for giong, chu_d in CHU_D_GIONG:
		so = so.replace(giong, chu_d)
	return KHOANG_TRANG.sub("", so)


def so_de_so_sanh(so: str | None) -> str:
	"""Hai lần viết cùng một số cho cùng giá trị: bỏ khoảng trắng, không phân biệt hoa thường."""
	return chuan_hoa_so(so).upper()


def chuan_hoa_cbmb(so: str | None) -> str:
	"""Như `so_de_so_sanh`, và mọi kiểu gạch ngang thành "-"."""
	return GACH_NGANG.sub("-", so_de_so_sanh(so))


def la_so_cbmb(so: str | None) -> bool:
	"""Đúng dạng số CBMB (`220001975/PCBMB-HN`), hậu tố chữ nào cũng được."""
	return bool(SO_CBMB.fullmatch(chuan_hoa_cbmb(so)))


def kiem_dinh_dang(so: str) -> None:
	"""Chặn số viết thiếu dấu và số giấy phép nhập khẩu. Số không nhận ra thì cho qua."""
	hoa = chuan_hoa_so(so).upper()
	if "DKLH" in hoa:
		frappe.throw(
			_(
				'Marketing Authorization Number {0} must be written with "ĐKLH" (Đ with a stroke), not "DKLH".'
			).format(escape_html(so)),
			frappe.ValidationError,
		)
	if "GPNK/" in hoa:
		frappe.throw(
			_("{0} is an import licence number, not a marketing authorization number.").format(
				escape_html(so)
			),
			frappe.ValidationError,
		)


def loai_theo_so(so: str) -> tuple[str, ...]:
	"""Các phân loại mà hậu tố của số cho phép; `()` khi không nhận ra."""
	hoa = chuan_hoa_so(so).upper()
	for mau, loai in LOAI_THEO_HAU_TO:
		if mau.search(hoa):
			return loai
	return ()


def la_giay_phep_cu(so: str | None) -> bool:
	return bool(GIAY_PHEP_CU.search(so_de_so_sanh(so)))


def co_so(item: dict) -> bool:
	"""Mặt hàng đã có số chưa: bản ghi đang đăng ký, chưa được cấp số thì coi là chưa có."""
	ban_ghi = item.get("so_luu_hanh")
	if not ban_ghi:
		return False
	so = frappe.db.get_value("TBYT Marketing Authorization", ban_ghi, "so_luu_hanh")
	return any(ky_tu.isdigit() for ky_tu in so or "")
