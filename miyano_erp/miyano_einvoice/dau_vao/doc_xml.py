# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Đọc file XML hóa đơn điện tử theo định dạng của Tổng cục Thuế (Quyết định 1450/QĐ-TCT).

Chỉ đọc, không chạm DB, không xác thực chữ ký số. File đến từ email của người ngoài nên bộ đọc không
phân giải entity, không tải DTD, không ra mạng, và từ chối file có DOCTYPE.
"""

from decimal import Decimal, InvalidOperation

import frappe
from lxml import etree

# Hóa đơn thật chỉ vài chục KB; file lớn hơn mức này không phải hóa đơn.
CO_TOI_DA = 10 * 1024 * 1024

THAY_THE = "Thay thế"
DIEU_CHINH = "Điều chỉnh"
_QUAN_HE = {"1": THAY_THE, "2": DIEU_CHINH}


def doc(noi_dung):
	"""Danh sách hóa đơn trong file; rỗng nếu file không phải hóa đơn điện tử đọc được.

	Gốc thường là `HDon`. Một số nhà cung cấp gửi cả thông điệp truyền nhận `TDiep`, bên trong có thể
	có nhiều `HDon`.
	"""
	if isinstance(noi_dung, str):
		noi_dung = noi_dung.encode("utf-8")
	if not noi_dung or len(noi_dung) > CO_TOI_DA:
		return []

	bo_doc = etree.XMLParser(resolve_entities=False, load_dtd=False, no_network=True, huge_tree=False)
	try:
		goc = etree.fromstring(noi_dung.strip(), bo_doc)
	except (etree.XMLSyntaxError, ValueError):
		return []
	if goc.getroottree().docinfo.doctype:
		return []

	cac_the = [goc] if _ten(goc) == "HDon" else [n for n in goc.iter() if _ten(n) == "HDon"]
	return [hd for the in cac_the if (hd := _doc_hoa_don(the))]


def _doc_hoa_don(the):
	chung = _tim(the, "DLHDon/TTChung")
	noi_dung = _tim(the, "DLHDon/NDHDon")
	if chung is None or noi_dung is None:
		return None

	hd = frappe._dict(
		mau_so=_chu(chung, "KHMSHDon"),
		ky_hieu=_chu(chung, "KHHDon"),
		so=_chu(chung, "SHDon"),
		ngay=_ngay(_chu(chung, "NLap")),
		loai=_chu(chung, "THDon"),
		tien_te=_chu(chung, "DVTTe") or "VND",
		ma_cqt=_chu(the, "MCCQT"),
		mst_ban=_chu(noi_dung, "NBan/MST"),
		ten_ban=_chu(noi_dung, "NBan/Ten"),
		mst_mua=_chu(noi_dung, "NMua/MST"),
		ten_mua=_chu(noi_dung, "NMua/Ten"),
		tien_hang=_so(noi_dung, "TToan/TgTCThue"),
		tien_thue=_so(noi_dung, "TToan/TgTThue"),
		tong_tien=_so(noi_dung, "TToan/TgTTTBSo"),
		chiet_khau=_so(noi_dung, "TToan/TTCKTMai") or Decimal(0),
		giam_tru=sum(
			(_so(noi_dung, f"TToan/{t}") or Decimal(0) for t in ("TGTKCThue", "TGTKhac")), Decimal(0)
		),
		phi=sum((_so(n, "TPhi") or Decimal(0) for n in _tat_ca(noi_dung, "TToan/DSLPhi/LPhi")), Decimal(0)),
		ky_so_nguoi_ban=_co_chu_ky(_tim(the, "DSCKS/NBan")),
		quan_he="",
		hoa_don_goc="",
	)
	if not hd.so or not hd.ky_hieu:
		return None

	lien_quan = _tim(chung, "TTHDLQuan")
	if lien_quan is not None and (tinh_chat := _chu(lien_quan, "TCHDon")):
		hd.quan_he = _QUAN_HE.get(tinh_chat, tinh_chat)
		goc = (_chu(lien_quan, "KHHDCLQuan"), _chu(lien_quan, "SHDCLQuan"))
		hd.hoa_don_goc = " ".join(chu for chu in goc if chu)

	hd.dong = [
		frappe._dict(tinh_chat=_chu(d, "TChat"), thanh_tien=_so(d, "ThTien"))
		for d in _tat_ca(noi_dung, "DSHHDVu/HHDVu")
	]
	hd.nhom_thue = [
		frappe._dict(
			thue_suat=_thue_suat(_chu(n, "TSuat")), tien_hang=_so(n, "ThTien"), tien_thue=_so(n, "TThue")
		)
		for n in _tat_ca(noi_dung, "TToan/THTTLTSuat/LTSuat")
	]
	return hd


def tu_may_tinh_tien(ky_hieu):
	"""Hóa đơn khởi tạo từ máy tính tiền: chữ cái thứ tư của ký hiệu là "M" (vd C26MHD).

	Loại này không bắt buộc có chữ ký số của người bán (Nghị định 123/2020/NĐ-CP, điều 11).
	"""
	return len(ky_hieu or "") >= 4 and ky_hieu[3].upper() == "M"


def _ten(the):
	return etree.QName(the).localname if isinstance(the.tag, str) else ""


def _tat_ca(the, duong_dan):
	cac_the = [the]
	for ten in duong_dan.split("/"):
		cac_the = [con for cha in cac_the for con in cha if _ten(con) == ten]
	return cac_the


def _tim(the, duong_dan):
	return next(iter(_tat_ca(the, duong_dan)), None)


def _chu(the, duong_dan):
	nut = _tim(the, duong_dan)
	return " ".join((nut.text or "").split()) if nut is not None else ""


def _so(the, duong_dan):
	"""Số thập phân; None khi thẻ thiếu, trống hoặc không phải số."""
	try:
		so = Decimal(_chu(the, duong_dan))
	except InvalidOperation:
		return None
	return so if so.is_finite() else None


def _thue_suat(chu):
	"""Thuế suất dạng số; None với KCT, KKKNT (không chịu thuế, không kê khai)."""
	try:
		return Decimal(chu.replace("%", "").strip())
	except InvalidOperation:
		return None


def _ngay(chu):
	try:
		return frappe.utils.getdate(chu[:10]) if chu else None
	except Exception:
		return None


def _co_chu_ky(the):
	return the is not None and any(_ten(n) == "Signature" for n in the.iter())
