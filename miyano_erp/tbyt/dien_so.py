# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Nhập số lưu hành thì tự điền phần còn lại của bản ghi số từ VIMDA (quyết định 28/12/2026).

Form gọi `tra_de_dien` khi người dùng vừa gõ số, và `hang_cua_ho_so` khi lưu mà ERP chưa có hãng.
Chỉ đọc trang danh sách, chi tiết và thu hồi, không tải tệp: khoảng 8 giây. Tệp do tác vụ tra tải sau.

Chủ sở hữu điền từ VIMDA luôn trùng với VIMDA, nên không dùng nó để biết số có đúng của mặt hàng
không: `so_khop` so mã, model và hãng khai trên mặt hàng.
"""

import frappe
from frappe import _
from frappe.utils import cstr

from miyano_erp.tbyt.constants import AUTH_STATUS_EXPIRED, AUTH_STATUS_REVOKED, AUTH_STATUS_VALID
from miyano_erp.tbyt.doi_chieu import SO_LUU_HANH, con_hieu_luc_tren_vimda
from miyano_erp.tbyt.luu_ho_so import _ngay, rut_gon_url
from miyano_erp.tbyt.so_khop import TRUNG, _gia_tri, so_ten_cong_ty
from miyano_erp.tbyt.so_luu_hanh import kiem_dinh_dang, loai_theo_so, so_de_so_sanh
from miyano_erp.tbyt.tac_vu_vimda import bat_tra_vimda
from miyano_erp.tbyt.vimda import tra_so
from miyano_erp.tbyt.vimda.doc_trang import HoSo
from miyano_erp.tbyt.vimda.ket_noi import DangTraVimda, LoiVimda, PhienVimda

TEN_MIYANO = "Công ty TNHH Miyano Việt Nam"
NHO = 60 * 60  # giây: từ lúc tra tới lúc lưu
DAI_TEN_HANG = 140


@frappe.whitelist(methods=["POST"])
def tra_de_dien(so: str, ban_ghi: str | None = None) -> dict:
	"""Tra số vừa gõ. Trả `{"buoc", ...}`:

	- `trung`: đã có bản ghi khác của số này, ở `ban_ghi`.
	- `tat`: công tắc tra VIMDA đang tắt. `ban`: lượt khác đang giữ cổng, gọi lại sau. `loi`: cổng lỗi.
	- `khong_thay`: VIMDA không có số này.
	- `thay`: `ho_so` là danh sách hồ sơ, thường một; mỗi hồ sơ có `truong` để điền vào form.

	Không ghi gì vào DB. Số sai dạng thì ném lỗi như khi lưu.
	"""
	_kiem_quyen()
	kiem_dinh_dang(so)
	khoa = so_de_so_sanh(so)
	trung = khoa and frappe.db.get_value(SO_LUU_HANH, {"so_luu_hanh": khoa, "name": ["!=", ban_ghi or ""]})
	if trung:
		return {"buoc": "trung", "ban_ghi": trung}
	if not bat_tra_vimda():
		return {"buoc": "tat"}
	try:
		with PhienVimda() as phien:
			ho_so = tra_so.tra(phien, so)
	except DangTraVimda:
		return {"buoc": "ban"}
	except LoiVimda:
		frappe.log_error(title=f"TBYT: không tra được số để điền: {so}"[:140], message=frappe.get_traceback())
		return {"buoc": "loi"}
	if not ho_so.tim_thay:
		return {"buoc": "khong_thay"}
	cac_ho_so = [_de_dien(so, h) for h in (ho_so, *ho_so.ho_so_khac)]
	frappe.cache.set_value(
		_khoa_nho(so), {h["ma_ho_so"]: h["ten_hang"] for h in cac_ho_so}, expires_in_sec=NHO
	)
	return {"buoc": "thay", "ho_so": cac_ho_so}


@frappe.whitelist(methods=["POST"])
def hang_cua_ho_so(so: str, ma_ho_so: str) -> str:
	"""Manufacturer của chủ sở hữu trên hồ sơ vừa tra, chưa có thì tạo.

	Tên lấy từ kết quả tra máy chủ đang nhớ, không nhận từ trình duyệt.
	"""
	_kiem_quyen()
	ten = (frappe.cache.get_value(_khoa_nho(so)) or {}).get(ma_ho_so)
	if not ten:
		frappe.throw(_("The VIMDA details are no longer available. Press Look Up on VIMDA again."))
	hang = _tim_hang(ten)
	if hang:
		return hang
	doc = frappe.get_doc({"doctype": "Manufacturer", "short_name": ten[:DAI_TEN_HANG], "full_name": ten})
	# Người nhập số không có quyền tạo Manufacturer; quyền đã xét ở trên, tên do VIMDA quyết.
	return doc.insert(ignore_permissions=True).name


def _kiem_quyen() -> None:
	if not (frappe.has_permission(SO_LUU_HANH, "create") or frappe.has_permission(SO_LUU_HANH, "write")):
		frappe.throw(_("Not permitted"), frappe.PermissionError)


def _khoa_nho(so: str) -> str:
	return f"tbyt_dien_so:{so_de_so_sanh(so)}"


def _de_dien(so: str, ho_so: HoSo) -> dict:
	"""Một hồ sơ cho form. Ô nào VIMDA không ghi rõ thì không có trong `truong`, để người dùng nhập."""
	ct = ho_so.chi_tiet
	if ho_so.bi_thu_hoi:
		trang_thai = AUTH_STATUS_REVOKED
	else:
		trang_thai = AUTH_STATUS_VALID if con_hieu_luc_tren_vimda(ho_so.trang_thai) else AUTH_STATUS_EXPIRED
	truong = {"trang_thai": trang_thai}
	ten_hang, canh_bao = "", None
	if ct:
		ten_hang = _gia_tri(ct.chu_so_huu)
		cho_phep = loai_theo_so(so)
		if ct.loai and cho_phep and ct.loai not in cho_phep:
			canh_bao = _(
				"VIMDA shows class {0}, but marketing authorization number {1} can only be {2}."
			).format(ct.loai, so, " / ".join(cho_phep))
		elif ct.loai:
			truong["phan_loai"] = ct.loai
		if ngay := _ngay(ct.ngay_cap):
			truong["ngay_cap"] = str(ngay)
		if chu_so := _gia_tri(ct.chu_so_huu_so):
			truong["chu_so_huu_so"] = chu_so[:DAI_TEN_HANG]
			truong["miyano_la_chu_so_huu"] = int(so_ten_cong_ty(chu_so, TEN_MIYANO) == TRUNG)
		if hang := _tim_hang(ten_hang):
			truong["chu_so_huu"] = hang
	return {
		"ma_ho_so": ho_so.ma_ho_so,
		"url": rut_gon_url(ho_so.url) if ho_so.url else None,
		"ten": ct.ten if ct else "",
		"ten_hang": ten_hang,
		"co_so_san_xuat": ct.co_so_san_xuat if ct else "",
		"canh_bao": canh_bao,
		"nghi_thu_hoi": ho_so.nghi_thu_hoi,
		"truong": truong,
	}


def _tim_hang(ten: str) -> str | None:
	"""Manufacturer trùng tên, bỏ qua dấu, hoa thường và đuôi pháp nhân. Trùng nhiều hãng thì lấy tên đúng nhất."""
	if not ten:
		return None
	cac_hang = frappe.get_all("Manufacturer", fields=["name", "full_name"], order_by="creation")
	cac_ten = [(h.name, {cstr(h.name), cstr(h.full_name)} - {""}) for h in cac_hang]
	for name, ten_erp in cac_ten:
		if ten in ten_erp or ten[:DAI_TEN_HANG] in ten_erp:
			return name
	return next(
		(name for name, ten_erp in cac_ten if any(so_ten_cong_ty(t, ten) == TRUNG for t in ten_erp)), None
	)
