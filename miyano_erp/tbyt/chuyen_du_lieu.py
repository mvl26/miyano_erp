# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Nhập các quyết định phân loại đã có từ bảng tính (SRS mục 10, điểm 2 và 3).

Người duyệt và ngày duyệt lấy từ tệp, nên đường này phải chặt như duyệt trực tiếp: người chạy và
người duyệt ghi trong tệp đều phải là người duyệt trong TBYT Settings, luật phân loại dùng chung với
`duyet.phan_loai`, và mỗi bản ghi phân loại mang tên người chạy (`nguoi_nhap`) cùng bản nhập (`nguon`).
`nhap` chỉ nhận đúng nội dung tệp mà `kiem_thu` đã cho người chạy xem, nhận ra bằng mã băm.
"""

import hashlib
import unicodedata
from collections import Counter
from datetime import date, datetime
from html import unescape
from itertools import islice

import frappe
from frappe import _
from frappe.utils import cint, cstr, escape_html, formatdate, get_datetime, getdate, strip_html_tags

from miyano_erp.tbyt.cai_dat import kiem_nguoi_duyet, la_nguoi_duyet
from miyano_erp.tbyt.constants import (
	CAC_KET_LUAN_PHAN_LOAI,
	CAC_NHOM,
	CAC_NHOM_NHAP_HANG,
	DEVICE_CLASSES,
	PL_KHONG_PHAI,
	PL_TBYT,
	TT_CHO_NCC,
	TT_CHO_TRA,
	TT_CHUA_PHAN_LOAI,
	TT_KHONG_PHAI,
)
from miyano_erp.tbyt.duyet import (
	_khong_tu_lam_may_chu,
	_kiem_phan_loai,
	_phan_loai_mot,
	_trong_danh_sach,
)
from miyano_erp.tbyt.nhap_phu_luc import (
	COT_QUET_TOI_DA,
	_mo_tep,
	_noi_dung_tep,
	_vi_tri_cot,
	doc_bang_tinh,
)
from miyano_erp.tbyt.phien import PhienKhacVuaDoi, bao_phien_khac_vua_doi

BAN_NHAP = "TBYT Decision Import"
DA_NHAP, BO_QUA, LOI = "Đã nhập", "Bỏ qua", "Lỗi"
DIEM_LUU = "tbyt_nhap_quyet_dinh"
# Mỗi dòng là một lần chuyển trạng thái: một yêu cầu web chỉ xét một mẻ, để không quá thời gian chờ.
DONG_MOT_ME = 100
# Ngày duyệt sớm hơn mốc này coi là gõ nhầm năm.
NGAY_SOM_NHAT = date(2020, 1, 1)

# (trường, tên cột viết thường, tên cột để báo thiếu). Phần trong ngoặc của tên cột không tính khi so.
COT = (
	("ma_hang", "mã hàng", "Mã hàng"),
	("ket_luan", "kết luận", "Kết luận"),
	("nhom", "nhóm", "Nhóm"),
	("loai", "loại", "Loại"),
	("may_chu", "máy chủ", "Máy chủ"),
	("nhom_nhap_hang", "nhóm kiểm tra nhập hàng", "Nhóm kiểm tra nhập hàng"),
	("ly_do", "lý do", "Lý do"),
	("nguoi_duyet", "người duyệt", "Người duyệt (email)"),
	("ngay_duyet", "ngày duyệt", "Ngày duyệt"),
)
# Ô chọn một trong danh sách: viết khác hoa thường, thừa khoảng trắng vẫn nhận.
CHON_TRONG = {
	"ket_luan": CAC_KET_LUAN_PHAN_LOAI,
	"nhom": CAC_NHOM,
	"loai": DEVICE_CLASSES,
	"nhom_nhap_hang": CAC_NHOM_NHAP_HANG,
}


class BoQua(Exception):
	"""Dòng không có gì để nhập; nội dung là lý do."""


# --- Đọc tệp ---


def doc_bang(noi_dung: bytes) -> list[dict]:
	"""Các dòng quyết định trong tệp Excel: `so_dong` và các trường của `COT`, đều là chuỗi đã làm sạch."""
	_kiem_mot_trang_tinh(noi_dung)
	cac_dong = doc_bang_tinh(noi_dung, COT, _khop_ten_cot)
	return [
		{"so_dong": so_dong, **{truong: _lam_sach(truong, chu) for truong, chu in dong.items()}}
		for so_dong, dong in cac_dong
	]


def _khop_ten_cot(ten: str, cot: str) -> bool:
	return ten.split("(")[0].strip() == cot


def _kiem_mot_trang_tinh(noi_dung: bytes) -> None:
	"""Hai trang cùng đủ cột thì không biết trang nào là quyết định: từ chối, không lấy trang đầu."""
	wb = _mo_tep(noi_dung)
	try:
		khop = []
		for ws in wb.worksheets:
			ws.reset_dimensions()
			dau_trang = islice(ws.iter_rows(max_col=COT_QUET_TOI_DA), 100)
			if any(len(_vi_tri_cot(o, COT, _khop_ten_cot)) == len(COT) for o in dau_trang):
				khop.append(ws.title)
	finally:
		wb.close()
	if len(khop) > 1:
		frappe.throw(
			_("Several sheets have the decision columns: {0}. Keep only one.").format(
				escape_html(", ".join(khop))
			)
		)


def _lam_sach(truong: str, chu: str) -> str:
	chu = unicodedata.normalize("NFC", chu).strip()
	if truong in CHON_TRONG:
		gon = " ".join(chu.split())
		return next((gt for gt in CHON_TRONG[truong] if gt.casefold() == gon.casefold()), gon)
	if truong == "nguoi_duyet":
		return chu.lower()
	if truong == "ngay_duyet":
		return chu.split("T")[0]  # ô ngày thật được đọc thành 2026-12-08T00:00:00
	return chu


# --- Kiểm thử và nhập ---


@frappe.whitelist()
def kiem_thu(name: str) -> dict:
	"""Kết quả mà `nhap` sẽ cho với từng dòng, không ghi gì vào DB.

	Trả `xong`, `canh_bao`, `bo_qua`, `loi` như `nhap`; `hop_le` là đúng những gì sẽ được ghi; `ma_bam` là
	mã băm tệp mà `nhap` đòi lại.
	"""
	kiem_nguoi_duyet()
	doc = frappe.get_doc(BAN_NHAP, name)
	doc.check_permission("read")
	cac_dong, ma_bam = _doc_tep(doc)
	tep = _doc_mat_hang(cac_dong)
	ket_qua = [(dong, *_xet_dong(dong, tep)) for dong in cac_dong]
	hop_le = [
		{**_se_ghi(dong, tep), "ghi_chu": ghi_chu} for dong, loai, ghi_chu in ket_qua if loai == DA_NHAP
	]
	return {**_tong_hop(ket_qua), "hop_le": hop_le, "ma_bam": ma_bam}


@frappe.whitelist(methods=["POST"])
def nhap(name: str, ma_bam: str | None = None, tiep_tuc: int = 0) -> dict:
	"""Nhập một mẻ dòng; mỗi dòng một savepoint, lỗi của dòng nào chỉ hỏng dòng đó.

	`ma_bam` là giá trị `kiem_thu` trả; tệp đã khác thì từ chối, ở mẻ nào cũng vậy.

	Trả `xong` (mã mặt hàng), `canh_bao` (dòng đã nhập nhưng có ô bị bỏ), `bo_qua` và `loi` (`dong`,
	`mat_hang`, `ly_do` là chữ thường, chưa escape) của riêng lần gọi này, cùng `con_lai` và `tong`.
	`tiep_tuc=0` mở một lượt mới: xét lại các dòng chưa nhập được. Nơi gọi gọi tiếp với `tiep_tuc=1` tới
	khi `con_lai` bằng 0; mỗi lần tối đa `DONG_MOT_ME` dòng.
	"""
	kiem_nguoi_duyet()
	with bao_phien_khac_vua_doi():
		doc = frappe.get_doc(BAN_NHAP, name, for_update=True)
		doc.check_permission("write")
		cac_dong, ma_bam_hien_tai = _doc_tep(doc)
		if cstr(ma_bam) != ma_bam_hien_tai:
			frappe.throw(
				_("The file is not the one that was checked. Check the file again before importing.")
			)
		if not doc.dong:
			doc.ma_bam = ma_bam_hien_tai
			for dong in cac_dong:
				doc.append("dong", dong)
		tep = _doc_mat_hang(doc.dong)

		ket_qua = []
		if not cint(tiep_tuc):
			for dong in doc.dong:
				if dong.ket_qua == DA_NHAP:
					ket_qua.append((dong, *_xet_dong(dong, tep)))
				else:
					dong.ket_qua = dong.ghi_chu = None
		chua_xet = [dong for dong in doc.dong if not dong.ket_qua]
		for dong in chua_xet[:DONG_MOT_ME]:
			dong.ket_qua, dong.ghi_chu = _xet_dong(dong, tep, ban_nhap=doc.name)
			ket_qua.append((dong, dong.ket_qua, dong.ghi_chu))
		doc.flags.tbyt_he_thong = True
		doc.save()
	return {**_tong_hop(ket_qua), "con_lai": len(chua_xet[DONG_MOT_ME:]), "tong": len(doc.dong)}


def _doc_tep(doc) -> tuple[list, str]:
	"""(các dòng, mã băm của đúng nội dung chứa các dòng đó)."""
	noi_dung = _noi_dung_tep(doc.tep)
	ma_bam = hashlib.sha256(noi_dung).hexdigest()
	if not doc.dong:
		return [frappe._dict(dong) for dong in doc_bang(noi_dung)], ma_bam
	if ma_bam != doc.ma_bam:
		frappe.throw(
			_("The file has changed since its rows were read. Create a new import for the new file.")
		)
	return doc.dong, ma_bam


def _tong_hop(ket_qua: list[tuple]) -> dict:
	def cac_dong(loai: str, chi_co_ghi_chu: bool = False) -> list[dict]:
		return [
			{"dong": dong.so_dong, "mat_hang": dong.ma_hang, "ly_do": ghi_chu}
			for dong, kq, ghi_chu in ket_qua
			if kq == loai and (ghi_chu or not chi_co_ghi_chu)
		]

	return {
		"xong": [dong["mat_hang"] for dong in cac_dong(DA_NHAP)],
		"canh_bao": cac_dong(DA_NHAP, chi_co_ghi_chu=True),
		"bo_qua": cac_dong(BO_QUA),
		"loi": cac_dong(LOI),
	}


def _xet_dong(dong, tep: dict, ban_nhap: str | None = None) -> tuple[str, str | None]:
	"""(kết quả, ghi chú) của một dòng. Chỉ ghi vào DB khi có `ban_nhap`."""
	if dong.ket_qua == DA_NHAP:
		return BO_QUA, _("This row has already been imported.")
	so_thong_bao = len(frappe.local.message_log)
	try:
		item_code, ket_qua, nhom_nhap_hang = _quyet_dinh(dong, tep)
		if ban_nhap:
			_ghi(item_code, {**ket_qua, "nguon": ban_nhap}, nhom_nhap_hang)
	except PhienKhacVuaDoi:
		raise  # savepoint đã mất cùng các dòng làm trước đó
	except BoQua as e:
		return BO_QUA, _chu_thuong(e)
	except frappe.ValidationError as e:
		# Lỗi đã nằm trong kết quả: bỏ hộp thoại mà frappe.throw xếp sẵn.
		del frappe.local.message_log[so_thong_bao:]
		return LOI, _chu_thuong(e)
	return DA_NHAP, _o_bi_bo(dong, ket_qua)


def _o_bi_bo(dong, ket_qua: dict) -> str | None:
	"""Luật phân loại bỏ các ô không hợp với kết luận: nói ra để người nhập không tưởng đã ghi."""
	bo = {truong for truong in ("nhom", "loai", "may_chu") if dong.get(truong) and not ket_qua[truong]}
	if dong.nhom_nhap_hang and ket_qua["ket_luan"] != PL_TBYT:
		bo.add("nhom_nhap_hang")
	if not bo:
		return None
	return _("These cells do not apply to the conclusion and are not recorded: {0}").format(
		"; ".join(ten for truong, _cot, ten in COT if truong in bo)
	)


def _se_ghi(dong, tep: dict) -> dict:
	item_code, ket_qua, nhom_nhap_hang = _quyet_dinh(dong, tep)
	return {
		"dong": dong.so_dong,
		"mat_hang": item_code,
		"ten_hang": tep["mat_hang"][dong.ma_hang].item_name,
		**{truong: ket_qua[truong] for truong in ("ket_luan", "nhom", "loai", "may_chu", "ly_do")},
		"nhom_nhap_hang": nhom_nhap_hang if ket_qua["ket_luan"] == PL_TBYT else None,
		"nguoi_duyet": ket_qua["nguoi"],
		"ngay_duyet": str(ket_qua["thoi_diem"].date()),
	}


def _ghi(item_code: str, ket_qua: dict, nhom_nhap_hang: str | None) -> None:
	frappe.db.savepoint(DIEM_LUU)
	try:
		_phan_loai_mot(item_code, {**ket_qua, "nguoi_nhap": frappe.session.user}, 0, nhom_nhap_hang)
	except PhienKhacVuaDoi:
		raise
	except frappe.ValidationError:
		frappe.db.rollback(save_point=DIEM_LUU)
		raise
	frappe.db.release_savepoint(DIEM_LUU)


def _chu_thuong(loi: Exception) -> str:
	return unescape(strip_html_tags(str(loi))) or type(loi).__name__


# --- Luật của một dòng: không ghi gì ---


def _doc_mat_hang(cac_dong: list) -> dict:
	"""Mặt hàng của các mã trong tệp, và điều phải nhìn cả tệp mới biết."""
	theo_ma = {}
	for ma in {dong.ma_hang for dong in cac_dong if dong.ma_hang}:
		theo_ma[ma] = frappe.db.get_value("Item", ma, ["name", "item_name", "tbyt_trang_thai"], as_dict=True)
	cua_dong = [(theo_ma.get(dong.ma_hang), dong.ket_luan) for dong in cac_dong]
	return {
		"mat_hang": theo_ma,
		"so_lan": Counter(item.name for item, _ket_luan in cua_dong if item),
		# Mặt hàng đã phân loại thì dòng của nó bị bỏ qua, hiện trạng trong DB mới tính.
		"khong_phai": {
			item.name
			for item, ket_luan in cua_dong
			if item and ket_luan == PL_KHONG_PHAI and _chua_phan_loai(item)
		},
	}


def _chua_phan_loai(item: dict) -> bool:
	return (item.tbyt_trang_thai or TT_CHUA_PHAN_LOAI) == TT_CHUA_PHAN_LOAI


def _cau_da_phan_loai(dong, trang_thai: str) -> str:
	if dong.ket_luan in (PL_TBYT, PL_KHONG_PHAI) and (
		(dong.ket_luan == PL_KHONG_PHAI) != (trang_thai == TT_KHONG_PHAI)
	):
		return _(
			"The conclusion in the file contradicts the item. Control status: {0}. Nothing was changed; if the file is right, reopen the classification first."
		).format(_(trang_thai))
	cau = _("The item is already classified. Control status: {0}.").format(_(trang_thai))
	if trang_thai in (TT_CHO_TRA, TT_CHO_NCC) and (dong.nhom or dong.loai):
		cau += " " + _(
			"The device group and class in the file were not recorded; add them when approving the VIMDA comparison."
		)
	return cau


def _quyet_dinh(dong, tep: dict) -> tuple[str, dict, str | None]:
	"""(mặt hàng, các trường của TBYT Classification, nhóm kiểm tra nhập hàng) của một dòng hợp lệ."""
	if not dong.ma_hang:
		frappe.throw(_("The row has no item code."))
	item = tep["mat_hang"][dong.ma_hang]
	if not item:
		frappe.throw(_("Item {0} not found").format(escape_html(dong.ma_hang)), frappe.DoesNotExistError)
	if not _chua_phan_loai(item):
		raise BoQua(_cau_da_phan_loai(dong, item.tbyt_trang_thai))
	if tep["so_lan"][item.name] > 1:
		frappe.throw(_("Item {0} is on more than one row of the file.").format(escape_html(item.name)))

	nguoi, ngay = _nguoi_duyet(dong.nguoi_duyet), _ngay_duyet(dong.ngay_duyet)
	ket_qua = _kiem_phan_loai(dong.ket_luan, dong.ly_do, dong.nhom, dong.loai, dong.may_chu, None, 0, 0)
	if dong.nhom_nhap_hang:
		_trong_danh_sach(_("Receipt Check Group"), dong.nhom_nhap_hang, CAC_NHOM_NHAP_HANG)
	may_chu = ket_qua["may_chu"]
	_khong_tu_lam_may_chu(item.name, may_chu)
	if may_chu in tep["khong_phai"]:
		# Không xét ở đây thì kết quả tuỳ dòng nào đứng trước.
		frappe.throw(
			_("Host device {0} is concluded as not a medical device in the same file.").format(
				escape_html(may_chu)
			)
		)

	ket_qua.update(nguoi=nguoi, thoi_diem=get_datetime(ngay))
	_chua_nhap_lan_nao(item.name, ket_qua)
	return item.name, ket_qua, dong.nhom_nhap_hang or None


def _chua_nhap_lan_nao(item_code: str, ket_qua: dict) -> None:
	"""Mặt hàng được mở lại phân loại sau khi nhập: tệp cũ không được đưa quyết định cũ trở lại."""
	nguon = frappe.db.get_value(
		"TBYT Classification",
		{
			"mat_hang": item_code,
			"nguon": ("is", "set"),
			**{
				truong: ket_qua[truong] or ("is", "not set")
				for truong in ("ket_luan", "nhom", "loai", "may_chu", "nguoi", "thoi_diem")
			},
		},
		"nguon",
	)
	if nguon:
		raise BoQua(_("This decision was already imported by {0}.").format(nguon))


def _nguoi_duyet(email: str) -> str:
	nguoi = frappe.db.get_value("User", email) if email else None
	if not nguoi or not la_nguoi_duyet(nguoi):
		frappe.throw(
			_(
				"The approver in the file is not a medical device approver listed in TBYT Settings: {0}"
			).format(escape_html(email or "?"))
		)
	return nguoi


def _ngay_duyet(chu: str) -> date:
	for kieu in ("%d/%m/%Y", "%Y-%m-%d"):
		try:
			ngay = datetime.strptime(cstr(chu), kieu).date()
		except ValueError:
			continue
		if ngay > getdate():
			frappe.throw(_("The approval date {0} is in the future.").format(chu))
		if ngay < NGAY_SOM_NHAT:
			frappe.throw(
				_("The approval date {0} is before {1}.").format(chu, formatdate(NGAY_SOM_NHAT, "dd/MM/yyyy"))
			)
		return ngay
	frappe.throw(_("Invalid approval date: {0}. Use dd/mm/yyyy.").format(escape_html(cstr(chu) or "?")))
