# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Việc của người duyệt TBYT, gọi từ Hàng chờ duyệt TBYT và form Item.

Mọi API ở đây gọi `kiem_nguoi_duyet` đầu tiên: `trang_thai.chuyen` không kiểm quyền.
"""

import json
from collections.abc import Iterator
from contextlib import contextmanager

import frappe
from frappe import _
from frappe.utils import cint, cstr, escape_html

from miyano_erp.tbyt.cai_dat import kiem_nguoi_duyet
from miyano_erp.tbyt.constants import (
	CAC_KET_LUAN_PHAN_LOAI,
	CAC_NHOM,
	CAC_TRANG_THAI,
	DEVICE_CLASSES,
	NHOM_PHU_KIEN,
	NHOM_RUO,
	PL_CAN_THEM,
	PL_KHONG_PHAI,
	PL_TBYT,
	TT_CHO_TRA,
	TT_CHUA_PHAN_LOAI,
	TT_KHONG_PHAI,
)
from miyano_erp.tbyt.trang_thai import (
	PhienKhacVuaDoi,
	chuyen,
	ghi_phan_loai,
	huy_ket_luan_dang_cho,
	trang_thai_tbyt,
)

# Loại được mua bán như hàng hóa thông thường khi thuộc danh mục Điều 42 (FR-03 điểm 5).
LOAI_HANG_HOA_THONG_THUONG = ("B", "C", "D")


# --- Phân loại (FR-03) ---


@frappe.whitelist(methods=["POST"])
def phan_loai(
	mat_hang: str | list,
	ket_luan: str,
	ly_do: str,
	nhom: str | None = None,
	loai: str | None = None,
	may_chu: str | None = None,
	cau_hoi: str | None = None,
	ruo: int = 0,
	hang_hoa_thong_thuong: int = 0,
) -> dict:
	"""Kết luận phân loại một hoặc nhiều mặt hàng Chưa phân loại (T02 đến T05).

	Đầu vào sai thì ném lỗi, không làm gì. Lỗi riêng của một mặt hàng nằm trong `loi` của kết quả
	(`ly_do` là HTML đã escape), các mặt hàng khác vẫn xong. Riêng `PhienKhacVuaDoi` làm hỏng cả lô.
	"""
	kiem_nguoi_duyet()
	cac_ma = _cac_ma(mat_hang)
	ket_qua_phan_loai = _kiem_phan_loai(
		ket_luan, ly_do, nhom, loai, may_chu, cau_hoi, cint(ruo), cint(hang_hoa_thong_thuong)
	)

	xong, loi = [], []
	for item_code in cac_ma:
		so_thong_bao = len(frappe.local.message_log)
		with _bao_phien_khac_vua_doi():
			frappe.db.savepoint("tbyt_phan_loai")
			try:
				_phan_loai_mot(item_code, ket_qua_phan_loai, cint(hang_hoa_thong_thuong))
			except PhienKhacVuaDoi:
				raise  # savepoint đã mất cùng các mặt hàng làm trước đó
			except frappe.ValidationError as e:
				frappe.db.rollback(save_point="tbyt_phan_loai")
				# Lỗi đã nằm trong kết quả: bỏ hộp thoại mà frappe.throw xếp sẵn.
				del frappe.local.message_log[so_thong_bao:]
				loi.append({"mat_hang": item_code, "ly_do": str(e)})
			else:
				frappe.db.release_savepoint("tbyt_phan_loai")
				xong.append(item_code)
	return {"xong": xong, "loi": loi}


@frappe.whitelist(methods=["POST"])
def mo_lai_phan_loai(item_code: str, ly_do: str) -> None:
	"""Bỏ kết luận phân loại đã duyệt nhầm, đưa mặt hàng về Chưa phân loại (T16)."""
	kiem_nguoi_duyet()
	ly_do = _can_ly_do(ly_do)
	da_phan_loai = tuple(tt for tt in CAC_TRANG_THAI if tt != TT_CHUA_PHAN_LOAI)
	with _bao_phien_khac_vua_doi():
		chuyen(item_code, "T16", TT_CHUA_PHAN_LOAI, tu=da_phan_loai, ly_do=ly_do)
		huy_ket_luan_dang_cho(item_code)


def _phan_loai_mot(item_code: str, ket_qua: dict, hang_hoa_thong_thuong: int) -> None:
	# Khoá trước khi đọc số lưu hành: trạng thái đích tính theo số đang có.
	item = frappe.db.get_value("Item", item_code, ["name", "so_luu_hanh"], as_dict=True, for_update=True)
	if not item:
		frappe.throw(_("Item {0} not found").format(escape_html(item_code)), frappe.DoesNotExistError)
	if ket_qua["may_chu"] == item_code:
		frappe.throw(_("Item {0} cannot be its own host device.").format(escape_html(item_code)))

	truong = {"tbyt_nhom": ket_qua["nhom"], "tbyt_may_chu": ket_qua["may_chu"]}
	if ket_qua["ket_luan"] == PL_CAN_THEM:
		ma, den, truong = "T05", TT_CHUA_PHAN_LOAI, {}
	elif ket_qua["ket_luan"] == PL_KHONG_PHAI:
		ma, den = "T02", TT_KHONG_PHAI
		truong["tbyt_ruo"] = cint(ket_qua["nhom"] == NHOM_RUO)
	else:
		den = trang_thai_tbyt(item)
		ma = "T03" if den == TT_CHO_TRA else "T04"
		truong["tbyt_hang_hoa_thong_thuong"] = hang_hoa_thong_thuong

	ghi_phan_loai(item_code, **ket_qua)
	chuyen(item_code, ma, den, tu=(TT_CHUA_PHAN_LOAI,), ly_do=ket_qua["ly_do"], **truong)


def _kiem_phan_loai(
	ket_luan, ly_do, nhom, loai, may_chu, cau_hoi, ruo: int, hang_hoa_thong_thuong: int
) -> dict:
	"""Kiểm phần dùng chung cho mọi mặt hàng; trả các trường của TBYT Classification.

	Ô không thuộc kết luận đang chọn (form còn giữ giá trị cũ) thì bỏ, trừ khi nó trái với kết luận.
	"""
	_trong_danh_sach(_("Conclusion"), ket_luan, CAC_KET_LUAN_PHAN_LOAI)
	ly_do = _can_ly_do(ly_do)
	nhom, loai, may_chu = nhom or None, loai or None, may_chu or None
	cau_hoi = cstr(cau_hoi).strip() or None
	if nhom:
		_trong_danh_sach(_("Device Group"), nhom, CAC_NHOM)
	if loai:
		_trong_danh_sach(_("Classification"), loai, DEVICE_CLASSES)

	if ket_luan != PL_KHONG_PHAI and (ruo or nhom == NHOM_RUO):
		frappe.throw(_("Research use only (RUO) goes only with the conclusion {0}.").format(_(PL_KHONG_PHAI)))
	if ket_luan == PL_KHONG_PHAI and nhom not in (None, NHOM_RUO):
		frappe.throw(_("Device group {0} goes only with a medical device.").format(_(nhom)))
	if hang_hoa_thong_thuong and (ket_luan != PL_TBYT or loai not in LOAI_HANG_HOA_THONG_THUONG):
		frappe.throw(_("Only class B, C or D medical devices can be traded as ordinary goods."))

	if ket_luan == PL_CAN_THEM:
		if not cau_hoi:
			frappe.throw(_("A question for the supplier is required."))
		return _ket_qua(ket_luan, ly_do, cau_hoi=cau_hoi)
	if ket_luan == PL_KHONG_PHAI:
		return _ket_qua(ket_luan, ly_do, nhom=NHOM_RUO if ruo else nhom)

	if not nhom:
		frappe.throw(_("Device Group is required for a medical device."))
	if nhom != NHOM_PHU_KIEN:
		return _ket_qua(ket_luan, ly_do, nhom=nhom, loai=loai)
	if not may_chu:
		frappe.throw(_("Host Device is required for an accessory."))
	if not frappe.db.exists("Item", may_chu):
		frappe.throw(_("Item {0} not found").format(escape_html(may_chu)), frappe.DoesNotExistError)
	return _ket_qua(ket_luan, ly_do, nhom=nhom, loai=loai, may_chu=may_chu)


def _ket_qua(ket_luan, ly_do, *, nhom=None, loai=None, may_chu=None, cau_hoi=None) -> dict:
	return {
		"ket_luan": ket_luan,
		"ly_do": ly_do,
		"nhom": nhom,
		"loai": loai,
		"may_chu": may_chu,
		"cau_hoi": cau_hoi,
	}


def _cac_ma(mat_hang: str | list) -> list[str]:
	"""Mã mặt hàng, mỗi mã một lần, đúng thứ tự gửi. Danh sách gửi qua HTTP là chuỗi JSON."""
	if isinstance(mat_hang, str):
		try:
			doc_duoc = json.loads(mat_hang)
		except ValueError:
			doc_duoc = None
		mat_hang = doc_duoc if isinstance(doc_duoc, list) else [mat_hang]
	cac_ma = [ma for ma in dict.fromkeys(cstr(ma).strip() for ma in mat_hang) if ma]
	if not cac_ma:
		frappe.throw(_("Please select at least one item."))
	return cac_ma


# --- Dùng chung ---


def _can_ly_do(ly_do: str | None) -> str:
	ly_do = cstr(ly_do).strip()
	if not ly_do:
		frappe.throw(_("Reason is required."))
	return ly_do


def _trong_danh_sach(nhan: str, gia_tri: str, danh_sach: tuple[str, ...]) -> None:
	if gia_tri not in danh_sach:
		frappe.throw(_("Invalid {0}: {1}").format(nhan, escape_html(cstr(gia_tri))))


@contextmanager
def _bao_phien_khac_vua_doi() -> Iterator[None]:
	"""Xung đột với phiên khác ở câu lệnh nào cũng thành một thông báo hiểu được, và cả yêu cầu hỏng."""
	try:
		yield
	except frappe.QueryDeadlockError:
		frappe.throw(
			_(
				"The data has just been changed by someone else. Nothing was saved. Please reload and try again."
			),
			PhienKhacVuaDoi,
		)
