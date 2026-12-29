# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Kết quả tra VIMDA của từng mặt hàng: ghi lại, và chuyển trạng thái khi không cần người duyệt.

Các hàm ở đây chỉ gọi từ máy chủ. Duyệt một kết luận: `duyet.duyet_doi_chieu`.
"""

import unicodedata

import frappe
from frappe import _
from frappe.utils import cint, cstr, escape_html, getdate, now

from miyano_erp.tbyt.co_mua_ban import khoa_so_cua
from miyano_erp.tbyt.constants import (
	AUTH_STATUS_EXPIRED,
	AUTH_STATUS_REVOKED,
	AUTH_STATUS_VALID,
	KL_HET_HIEU_LUC,
	KL_KHONG_THAY,
	QD_TU_DONG,
	TT_CHO_NCC,
	TT_CHO_TRA,
	TT_DU_DIEU_KIEN,
)
from miyano_erp.tbyt.trang_thai import (
	chuyen,
	huy_ket_luan_dang_cho,
	khoa_va_doc_trang_thai,
	lam_rieng,
	tam_ngung_theo_so,
)

SO_LUU_HANH = "TBYT Marketing Authorization"

TAC_VU_TRA = "Tra VIMDA"
TAC_VU_TRA_LAI = "Tra lại VIMDA"
TAC_VU_HET_HAN = "Số hết hạn"


def ghi_ket_qua_tra(item_code: str, ket_luan: str, *, so_luu_hanh: str, **truong) -> str:
	"""Ghi một lần tra đã xong của mặt hàng, trả tên TBYT VIMDA Check.

	`so_luu_hanh` là bản ghi số đã tra; mặt hàng đã gắn số khác thì ném `ValidationError`, không ghi gì.
	`truong` là các trường khác của TBYT VIMDA Check.
	Chỉ mặt hàng Chờ tra cần người duyệt kết luận. Riêng Không tìm thấy thì về Chờ NCC ngay (T07).
	Mặt hàng Đủ điều kiện: gọi tiếp `xu_ly_tra_lai`. VIMDA lỗi thì đừng gọi hàm này.
	"""
	khoa_so_cua([item_code])  # trước Item: `xu_ly_tra_lai` gọi tiếp trong cùng giao dịch có thể ghi số
	trang_thai = khoa_va_doc_trang_thai(item_code)
	if not so_luu_hanh or so_luu_hanh != frappe.db.get_value("Item", item_code, "so_luu_hanh"):
		frappe.throw(
			_(
				"Item {0} now has a different marketing authorization number. It must be checked again."
			).format(escape_html(item_code))
		)
	huy_ket_luan_dang_cho(item_code)
	ket_qua = frappe.get_doc(
		{
			"thoi_diem": now(),
			**truong,
			"doctype": "TBYT VIMDA Check",
			"mat_hang": item_code,
			"so_luu_hanh": so_luu_hanh,
			"ket_luan": ket_luan,
		}
	).insert(ignore_permissions=True)
	frappe.db.set_value("Item", item_code, "tbyt_ngay_tra", getdate(ket_qua.thoi_diem))

	khong_thay = trang_thai == TT_CHO_TRA and ket_luan == KL_KHONG_THAY
	if khong_thay or trang_thai != TT_CHO_TRA:
		ket_qua.ghi_quyet_dinh(quyet_dinh=QD_TU_DONG, thoi_diem_duyet=now())
	if khong_thay:
		chuyen(item_code, "T07", TT_CHO_NCC, tu=(TT_CHO_TRA,), ly_do=ket_luan, tac_vu=TAC_VU_TRA)
	return ket_qua.name


def khac_lan_truoc(cu: dict, moi: dict) -> list[str]:
	"""Các mục khác nhau giữa hai lần tra (FR-11 điểm 2.3), theo tên người đọc hiểu; rỗng là như cũ."""
	return list(noi_khac_lan_truoc(cu, moi))


def noi_khac_lan_truoc(cu: dict, moi: dict) -> dict[str, tuple[list[str], list[str]]]:
	"""{mục khác nhau: (chỉ lần trước có, chỉ lần này có)}, chữ nguyên văn trên VIMDA.

	`cu`, `moi` là `TBYT VIMDA Check.du_lieu` của hai lần tra thấy hồ sơ. Không kể hoa thường, dấu câu,
	khoảng trắng, thứ tự các dòng phụ lục.
	"""
	from miyano_erp.tbyt.so_khop import khoa_dong  # `so_khop` import module này

	def chu(gia_tri) -> str:
		return "".join(c for c in _gon(gia_tri) if c.isalnum())

	def mot_o(truong: str):
		return lambda ho_so: [(chu(ho_so.get(truong)), ho_so.get(truong))]

	def co_so(ho_so: dict) -> list[tuple[str, str]]:
		# trang chi tiết có khi chỉ ghi "Theo phụ lục", tên nằm ở từng dòng
		cac_o = [ho_so, *(ho_so.get("phu_luc") or [])]
		return [(chu(ten), ten) for o in cac_o for ten in cstr(o.get("co_so_san_xuat")).split(";")]

	def phu_luc(ho_so: dict) -> list[tuple[str, str]]:
		return [
			(khoa_dong(d), " | ".join(filter(None, (cstr(d.get(k)) for k in ("ma", "chung_loai", "ten")))))
			for d in ho_so.get("phu_luc") or []
		]

	cac_muc = (
		("chủ sở hữu số", mot_o("chu_so_huu_so")),
		("chủ sở hữu thiết bị", mot_o("chu_so_huu")),
		("cơ sở sản xuất", co_so),
		("tên thiết bị", mot_o("ten")),
		("phụ lục", phu_luc),
	)
	khac = {}
	for ten, lay in cac_muc:
		# khoá rỗng là ô trống; hai cách viết cùng khoá thì giữ cách viết đầu
		truoc, nay = ({k: cstr(v).strip() for k, v in reversed(lay(o)) if k} for o in (cu, moi))
		if truoc.keys() != nay.keys():
			khac[ten] = (
				[v for k, v in reversed(truoc.items()) if k not in nay],
				[v for k, v in reversed(nay.items()) if k not in truoc],
			)
	return khac


def xu_ly_tra_lai(
	item_code: str, ket_qua: str, *, thay_doi: bool, con_trong_phu_luc: bool, ly_do: str | None = None
) -> str | None:
	"""Chuyển mặt hàng Đủ điều kiện theo kết quả tra lại (FR-11 điểm 2), trả mã chuyển hoặc None.

	`thay_doi`: thông tin trên VIMDA khác lần tra trước. `con_trong_phu_luc`: dòng phụ lục đã duyệt
	cho mặt hàng vẫn còn. T09 ghi cả bản ghi số, nên mọi mặt hàng chung số đều Tạm ngưng.
	`ly_do` của T11, T12 trống thì lấy kết luận.
	"""
	khoa_so_cua([item_code])  # trước Item: T09 ghi số
	if khoa_va_doc_trang_thai(item_code) != TT_DU_DIEU_KIEN:
		return None
	dong = frappe.db.get_value(
		"TBYT VIMDA Check",
		ket_qua,
		["mat_hang", "so_luu_hanh", "ket_luan", "bi_thu_hoi", "trang_thai_vimda"],
		as_dict=True,
	)
	so = frappe.db.get_value("Item", item_code, "so_luu_hanh")
	if not dong or dong.mat_hang != item_code or not so or dong.so_luu_hanh != so:
		raise ValueError(f"Kết quả tra {ket_qua} không phải của mặt hàng {item_code} với số {so}")

	trang_thai_so = _trang_thai_mat_hieu_luc(dong)
	if trang_thai_so:
		_ghi_so_mat_hieu_luc(so, trang_thai_so, TAC_VU_TRA_LAI)
		return "T09"
	tu = (TT_DU_DIEU_KIEN,)
	ly_do = ly_do or dong.ket_luan
	if not con_trong_phu_luc:
		chuyen(item_code, "T12", TT_CHO_NCC, tu=tu, ly_do=ly_do, tac_vu=TAC_VU_TRA_LAI)
		return "T12"
	if thay_doi:
		chuyen(
			item_code,
			"T11",
			TT_DU_DIEU_KIEN,
			tu=tu,
			ly_do=ly_do,
			tac_vu=TAC_VU_TRA_LAI,
			tbyt_can_duyet_lai=1,
		)
		return "T11"
	return None


def ghi_so_mat_hieu_luc(
	so: str, *, bi_thu_hoi: bool, tac_vu: str, chi_mat_hang: list[str] | None = None
) -> None:
	"""Cổng cho thấy bản ghi số `so` không còn dùng được: ghi vào bản ghi, tạm ngưng mọi mặt hàng dùng nó.

	`chi_mat_hang`: số còn hồ sơ khác đang hiệu lực, nên giữ bản ghi số, chỉ tạm ngưng các mặt hàng này.
	Phải khoá số (`khoa_so_cua`) trước khi gọi.
	"""
	trang_thai = AUTH_STATUS_REVOKED if bi_thu_hoi else AUTH_STATUS_EXPIRED
	if chi_mat_hang is None:
		_ghi_so_mat_hieu_luc(so, trang_thai, tac_vu)
	else:
		tam_ngung_theo_so(so, trang_thai, tac_vu, chi_mat_hang)


def con_hieu_luc_tren_vimda(trang_thai: str | None) -> bool:
	"""Chữ trạng thái trên VIMDA có đúng là "Còn hiệu lực" không, bỏ qua hoa thường và khoảng trắng."""
	return _gon(trang_thai) == _gon(AUTH_STATUS_VALID)


def _gon(chu: str | None) -> str:
	return " ".join(unicodedata.normalize("NFC", cstr(chu)).split()).casefold()


def _trang_thai_mat_hieu_luc(ket_qua: dict) -> str | None:
	"""Trạng thái mới của bản ghi số khi VIMDA cho thấy số không còn dùng được, None nếu còn."""
	if cint(ket_qua.bi_thu_hoi):
		return AUTH_STATUS_REVOKED
	# Chưa biết cổng ghi chữ gì khi số hết hiệu lực: mọi chữ khác "Còn hiệu lực" là không còn.
	khac = _gon(ket_qua.trang_thai_vimda) and not con_hieu_luc_tren_vimda(ket_qua.trang_thai_vimda)
	return AUTH_STATUS_EXPIRED if khac or ket_qua.ket_luan == KL_HET_HIEU_LUC else None


def _ghi_so_mat_hieu_luc(so: str, trang_thai: str, tac_vu: str) -> None:
	"""Đổi trạng thái bản ghi số, tạm ngưng mọi mặt hàng dùng nó, kể cả khi bản ghi cũ không lưu được."""
	doc = frappe.get_doc(SO_LUU_HANH, so)
	if doc.trang_thai == AUTH_STATUS_REVOKED:
		trang_thai = AUTH_STATUS_REVOKED  # đã thu hồi thì không hạ thành Hết hiệu lực
	if doc.trang_thai != trang_thai:
		doc.trang_thai = trang_thai
		doc.flags.tbyt_tac_vu = tac_vu
		if not lam_rieng(f"TBYT: không lưu được số lưu hành {so}", _luu, doc):
			# Bản ghi nhập trước khi có kiểm định dạng: ghi thẳng, việc chặn mua bán không chờ sửa dữ liệu.
			frappe.db.set_value(SO_LUU_HANH, so, "trang_thai", trang_thai)
	# Còn việc khi bản ghi không lưu qua form được, hoặc số đã mất hiệu lực từ trước.
	tam_ngung_theo_so(so, trang_thai, tac_vu)


def _luu(doc) -> None:
	doc.save(ignore_permissions=True)
