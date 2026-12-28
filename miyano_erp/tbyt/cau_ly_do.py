# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Các câu lý do, ghi chú do hệ thống viết, và cách dịch chúng lúc hiện.

DB luôn lưu câu tiếng Việt: hồ sơ truy vết và thư gửi đi là tiếng Việt, và `duyet` nhận ra
`ERP_THIEU_CO_SO` bằng chính chữ đã lưu. Người xem dùng ngôn ngữ khác thì `dich` nhận lại câu theo mẫu
rồi dịch, nên câu lưu từ trước cũng dịch được. Chữ người dùng tự gõ không khớp mẫu nào thì giữ nguyên.

Câu hệ thống mới phải khai mẫu ở đây và thêm bản dịch vào `en.csv`, `ja.csv`.
"""

import re

from frappe import _
from frappe.utils import cstr

from miyano_erp.tbyt.constants import (
	AUTH_STATUS_EXPIRED,
	AUTH_STATUS_PENDING,
	AUTH_STATUS_REVOKED,
	AUTH_STATUS_VALID,
	KL_HET_HIEU_LUC,
	KL_KHONG_KHOP,
	KL_KHONG_THAY,
	KL_KHOP,
	KL_MOT_PHAN,
	TT_CHO_NCC,
	TT_CHO_TRA,
	TT_CHUA_PHAN_LOAI,
	TT_DU_DIEU_KIEN,
	TT_KHONG_PHAI,
	TT_TAM_NGUNG,
)

# --- So khớp với hồ sơ VIMDA ---
CHUA_DOC_DUOC = "chưa đọc được phụ lục"
# Ghi chú duy nhất không cản tự duyệt: thiếu trên ERP, không phải lệch với VIMDA.
ERP_THIEU_CO_SO = "ERP chưa ghi cơ sở sản xuất"
DONG_THU_HOI = "trang Thu hồi có dòng khớp một phần với số này"
HAN_DA_QUA = "ngày hết hạn in trên giấy đã qua"
CAN_XEM_GOC = "phụ lục đọc chưa chắc đủ, cần xem file gốc"
CHI_TRUNG_TEN = "hồ sơ không ghi mã, chỉ trùng theo tên"
PHU_KIEN_KHONG_CO = "phụ kiện không có trong phụ lục"
THIEU_CHU = "{0} chưa ghi chủ sở hữu"
CHU_CUNG_TEN_RIENG = "chủ sở hữu cùng tên riêng, khác phần còn lại"
CHU_QUA_CHUNG = "tên chủ sở hữu quá chung, chưa so được"
CHU_TRUNG_MOT_PHAN = "tên chủ sở hữu chỉ trùng một phần"
THIEU_MA = "ERP chưa ghi mã sản phẩm"
THIEU_MA_MODEL = "mặt hàng chưa có mã sản phẩm và model để so"
CO_TRONG_TEP = "phụ lục không có nhưng thấy {0} trong tệp: {1}"
TEP_CHUA_DOC = "không thấy trong phụ lục, còn tệp máy chưa đọc được: {0}"
DONG_KHONG_MA = "dòng phụ lục trùng chủng loại không ghi mã"
CACH_VIET_KHAC = "cách viết khác nhau"
TRUNG_NHIEU_DONG = "trùng với {0} dòng phụ lục"
HO_SO_THIEU_CO_SO = "hồ sơ không ghi cơ sở sản xuất của dòng này"
CO_SO_CHUA_DU = "chưa đủ để so cơ sở sản xuất"
CO_SO_TRUNG_MOT_PHAN = "tên cơ sở sản xuất chỉ trùng một phần"
NHIEU_HO_SO = "số này có {0} hồ sơ trên VIMDA; đang so với {1}, hồ sơ khác: {2}"
NHIEU_HO_SO_CHUA_RO = f"{NHIEU_HO_SO}. Chưa rõ hồ sơ nào của mặt hàng này"

# --- Tra lại định kỳ ---
KHONG_THAY = "không tìm thấy trên VIMDA"
KHONG_THAY_HAI_LAN = "không tìm thấy trên VIMDA hai lần liên tiếp"
MAT_DONG = "dòng phụ lục đã duyệt không còn trên VIMDA"
KHAC_LAN_TRUOC = "khác lần tra trước: {0}"
CHUA_RO_HO_SO = "số có nhiều hồ sơ trên VIMDA, chưa rõ hồ sơ nào của mặt hàng"

# --- Lịch sử trạng thái, dòng thời gian của Yêu cầu NCC ---
TU_DUYET = "Tự động: khớp đủ với VIMDA"
VAN_DAT = "Vẫn đạt: {0}"
DOI_CHU = "Chủ sở hữu: {0} → {1}"
SO_MAT_HIEU_LUC = "{0}: {1}"
SO_HET_HAN = "{0}: {1} (ngày hết hạn {2})"
TU_HUY = "Tự hủy ({0}): mặt hàng chuyển sang {1}"
DA_CHUYEN_SANG = "Nội dung đã chuyển sang {0}"

DA_THU_HOI = "đã thu hồi"

# Chữ của hệ thống nằm bên trong một câu, và cả câu chỉ gồm đúng chữ đó. Năm chữ đầu là các mục của
# `doi_chieu.noi_khac_lan_truoc`.
TU_TRONG_CAU = (
	"chủ sở hữu số",
	"chủ sở hữu thiết bị",
	"cơ sở sản xuất",
	"tên thiết bị",
	"phụ lục",
	DA_THU_HOI,
	AUTH_STATUS_PENDING,
	AUTH_STATUS_VALID,
	AUTH_STATUS_EXPIRED,
	AUTH_STATUS_REVOKED,
	KL_KHOP,
	KL_MOT_PHAN,
	KL_KHONG_KHOP,
	KL_KHONG_THAY,
	KL_HET_HIEU_LUC,
	TT_CHUA_PHAN_LOAI,
	TT_KHONG_PHAI,
	TT_CHO_TRA,
	TT_CHO_NCC,
	TT_DU_DIEU_KIEN,
	TT_TAM_NGUNG,
)

_SO_HET = f"(?:{re.escape(AUTH_STATUS_EXPIRED)}|{re.escape(AUTH_STATUS_REVOKED)})"

# Mẫu -> dạng của từng chỗ trống; không khai thì chỗ trống nhận mọi chữ. Mẫu cụ thể đứng trước.
MAU_CAU = {
	CHUA_DOC_DUOC: (),
	ERP_THIEU_CO_SO: (),
	DONG_THU_HOI: (),
	HAN_DA_QUA: (),
	CAN_XEM_GOC: (),
	CHI_TRUNG_TEN: (),
	PHU_KIEN_KHONG_CO: (),
	THIEU_CHU: ("ERP|VIMDA",),
	CHU_CUNG_TEN_RIENG: (),
	CHU_QUA_CHUNG: (),
	CHU_TRUNG_MOT_PHAN: (),
	THIEU_MA: (),
	THIEU_MA_MODEL: (),
	CO_TRONG_TEP: (),
	TEP_CHUA_DOC: (),
	DONG_KHONG_MA: (),
	CACH_VIET_KHAC: (),
	TRUNG_NHIEU_DONG: (r"\d+",),
	HO_SO_THIEU_CO_SO: (),
	CO_SO_CHUA_DU: (),
	CO_SO_TRUNG_MOT_PHAN: (),
	NHIEU_HO_SO_CHUA_RO: (r"\d+",),
	NHIEU_HO_SO: (r"\d+",),
	KHONG_THAY: (),
	KHONG_THAY_HAI_LAN: (),
	MAT_DONG: (),
	KHAC_LAN_TRUOC: ("[^;]+",),
	CHUA_RO_HO_SO: (),
	TU_DUYET: (),
	VAN_DAT: (),
	DOI_CHU: (),
	SO_HET_HAN: (".+?", _SO_HET, r"[\d/]+"),
	SO_MAT_HIEU_LUC: (".+?", _SO_HET),
	TU_HUY: (r"T\d+",),
	DA_CHUYEN_SANG: (r"\S+",),
}
# Chỉ gồm chỗ trống và dấu câu: không có gì để dịch.
MAU_KHONG_CHU = {SO_MAT_HIEU_LUC}

_MA_CHUYEN = re.compile(r"(T\d+): (.+)", re.DOTALL)
# Trạng thái hồ sơ ở cuối ngoặc, trong `so_khop.ghi_nhieu_ho_so`.
_TRANG_THAI_CUOI = re.compile(
	rf"(?<=[ (])({'|'.join(map(re.escape, (DA_THU_HOI, AUTH_STATUS_VALID, AUTH_STATUS_EXPIRED)))})(?=\))"
)


def _bieu_thuc(mau: str, dang: tuple[str, ...]) -> re.Pattern:
	phan = re.split(r"\{(\d)\}", mau)
	chuoi = "".join(
		re.escape(p) if i % 2 == 0 else f"({dang[int(p)] if int(p) < len(dang) else '.*?'})"
		for i, p in enumerate(phan)
	)
	return re.compile(chuoi, re.DOTALL)


_NHAN = [(mau, _bieu_thuc(mau, dang)) for mau, dang in MAU_CAU.items()]


def dich(chu: str | None, lang: str | None = None) -> str:
	"""Câu của hệ thống bằng ngôn ngữ người xem; chữ khác trả nguyên văn.

	Một ô có thể ghép nhiều câu: lý do của tác vụ tra lại nối bằng "; ", ghi chú về mã nối bằng ", ".
	Có một phần không nhận ra thì để nguyên cả ô, tránh dịch dở chữ người dùng gõ.
	"""
	chu = cstr(chu)
	if not chu:
		return chu
	if (cau := _mot_cau(chu, lang)) is not None:
		return cau
	for noi in ("; ", ", "):
		phan = chu.split(noi)
		if len(phan) > 1 and None not in (cac_cau := [_mot_cau(p, lang) for p in phan]):
			return noi.join(cac_cau)
	return chu


def dich_dong_thoi_gian(chu: str | None, lang: str | None = None) -> str:
	"""Như `dich`, thêm dạng "T11: lý do" mà `yeu_cau_ncc.tao_nhap` ghi."""
	khop = _MA_CHUYEN.fullmatch(cstr(chu))
	return f"{khop[1]}: {dich(khop[2], lang)}" if khop else dich(chu, lang)


def _mot_cau(chu: str, lang: str | None) -> str | None:
	if chu in TU_TRONG_CAU:
		return _(chu, lang=lang)
	for mau, bieu_thuc in _NHAN:
		if khop := bieu_thuc.fullmatch(chu):
			cho_trong = khop.groups()
			if mau != VAN_DAT:  # phần sau là chữ người duyệt gõ
				cho_trong = [_cho_trong(gia_tri, lang) for gia_tri in cho_trong]
			return (mau if mau in MAU_KHONG_CHU else _(mau, lang=lang)).format(*cho_trong)
	return None


def _cho_trong(gia_tri: str, lang: str | None) -> str:
	phan = gia_tri.split(", ")
	if gia_tri in TU_TRONG_CAU:
		return _(gia_tri, lang=lang)
	if all(p in TU_TRONG_CAU for p in phan):
		return ", ".join(_(p, lang=lang) for p in phan)
	return _TRANG_THAI_CUOI.sub(lambda khop: _(khop[1], lang=lang), gia_tri)
