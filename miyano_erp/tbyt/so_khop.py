# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""So một mặt hàng với hồ sơ VIMDA của số nó đang gắn (FR-06). Hàm thuần, không đọc ghi DB.

Thiếu dữ liệu để chắc chắn thì ra Khớp một phần, không ra Khớp: người duyệt xem từng trường.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from frappe.utils import cstr, getdate

from miyano_erp.tbyt.constants import (
	KL_HET_HIEU_LUC,
	KL_KHONG_KHOP,
	KL_KHONG_THAY,
	KL_KHOP,
	KL_MOT_PHAN,
	NHOM_PHU_KIEN,
)
from miyano_erp.tbyt.doi_chieu import con_hieu_luc_tren_vimda
from miyano_erp.tbyt.so_luu_hanh import KHOANG_TRANG

if TYPE_CHECKING:
	from miyano_erp.tbyt.vimda.doc_trang import HoSo
	from miyano_erp.tbyt.vimda.phu_luc import DongPhuLuc, PhuLuc

# Các dòng cảnh báo trong `truong_lech`: không phải trường lệch, không đổi kết luận. Tách khỏi khoá
# "ma", "co_so_san_xuat"… vì `yeu_cau_ncc` suy nguyên nhân gửi NCC từ các khoá đó.
CB_HAN_TREN_GIAY = "Hạn trên giấy"
CB_NGHI_THU_HOI = "Nghi thu hồi"
CB_GHI_CHU = "Ghi chú"

CHUA_DOC_DUOC = "chưa đọc được phụ lục"
TOI_THIEU_KY_TU_CHUNG = 5  # phần ngắn hơn mức này nằm trong mã khác thì không nói lên gì
TI_LE_TU = 0.6
TOI_DA_GIA_TRI = 10

KHONG_GHI = {"NA", "KHONGCO", "KHONGAPDUNG"}

DUOI_PHAP_NHAN = set(
	"co company ltd limited inc incorporated corp corporation llc llp lp plc gmbh ag kg kgaa se sa sas sarl"
	" srl spa sl bv nv ab as aps oy kk pte pty sdn bhd ltda tnhh".split()
)
DAU_PHAP_NHAN = re.compile(
	r"^(?:cong ty|cty)\b(?: (?:tnhh|trach nhiem huu han|co phan|cp|mtv|(?:mot|1) thanh vien|lien doanh)\b)*"
)
TEN_NUOC = set(
	"usa|us|uk|united states|united kingdom|germany|deutschland|france|italy|spain|ireland|switzerland"
	"|netherlands|belgium|austria|sweden|denmark|finland|norway|poland|turkey|japan|china|pr china"
	"|korea|south korea|republic of korea|taiwan|hong kong|singapore|malaysia|thailand|indonesia|philippines"
	"|india|pakistan|israel|australia|canada|mexico|brazil|russia|vietnam|viet nam"
	"|my|anh|duc|phap|y|tay ban nha|thuy si|ha lan|bi|ao|thuy dien|dan mach|phan lan|ba lan|tho nhi ky"
	"|nhat|nhat ban|trung quoc|han quoc|dai loan|thai lan|an do|uc|nga".split("|")
)


@dataclass
class KetLuan:
	ket_luan: str
	truong_lech: list[dict] = field(default_factory=list)
	dong: DongPhuLuc | None = None


def so_khop(mat_hang: dict, ho_so: HoSo, phu_luc: PhuLuc) -> KetLuan:
	"""Kết luận theo luật đầu tiên đúng. `mat_hang`: `ma`, `model`, `ten`, `chu_so_huu`,
	`co_so_san_xuat`, `loai`, `nhom`; thêm `chu_so_huu_la_hang` khi số chưa ghi chủ sở hữu và
	`chu_so_huu` là hãng sản xuất lấy thay.

	`dong` để None khi không chỉ ra được dòng phụ lục nào của mặt hàng.
	"""
	if not ho_so.tim_thay:
		nghi = [_lech(CB_NGHI_THU_HOI, "", "", "trang Thu hồi có dòng khớp một phần với số này")]
		return KetLuan(KL_KHONG_THAY, nghi if ho_so.nghi_thu_hoi else [])

	canh_bao = []
	han = phu_luc.han_tren_giay
	if han and han < getdate():
		canh_bao.append(
			_lech(CB_HAN_TREN_GIAY, "", han.strftime("%d/%m/%Y"), "ngày hết hạn in trên giấy đã qua")
		)
	if ho_so.bi_thu_hoi or not con_hieu_luc_tren_vimda(ho_so.trang_thai):
		return KetLuan(KL_HET_HIEU_LUC, canh_bao)

	chi_tiet = ho_so.chi_tiet
	loai = cstr(mat_hang.get("loai")).strip().upper()
	if loai and chi_tiet.loai and loai != chi_tiet.loai:
		canh_bao.append(_lech("loai", loai, chi_tiet.loai))

	chu = cstr(mat_hang.get("chu_so_huu")).strip()
	thieu_chu = not chu or not chi_tiet.chu_so_huu
	if thieu_chu:
		noi = "VIMDA" if chu else "ERP"
		canh_bao.append(_lech(CB_GHI_CHU, chu, chi_tiet.chu_so_huu, f"{noi} chưa ghi chủ sở hữu"))
	elif not cung_ten_cong_ty(chu, chi_tiet.chu_so_huu):
		lech = _lech("chu_so_huu", chu, chi_tiet.chu_so_huu)
		lech["erp_la_hang"] = bool(mat_hang.get("chu_so_huu_la_hang"))
		return KetLuan(KL_KHONG_KHOP, [lech, *canh_bao])

	tim = _tim_dong(mat_hang, phu_luc.dong)
	if tim:
		dong, lech, chac = tim
		lech_co_so, dung_co_so = _so_co_so(mat_hang, dong)
		lech += lech_co_so
		if phu_luc.can_doc_file_goc:
			lech.append(_lech(CB_GHI_CHU, "", "", "phụ lục đọc chưa chắc đủ, cần xem file gốc"))
		dat = chac and dung_co_so and not thieu_chu
		return KetLuan(KL_KHOP if dat else KL_MOT_PHAN, lech + canh_bao, dong)

	lech = _lech_ma(mat_hang, phu_luc.dong)
	if not _co_ma(phu_luc.dong) and _trung_ten(mat_hang, ho_so, phu_luc):
		ten = _lech("ten", mat_hang.get("ten"), chi_tiet.ten, "hồ sơ không ghi mã, chỉ trùng theo tên")
		# hồ sơ không có cột mã thì chỉ model mới có gì để so
		return KetLuan(KL_MOT_PHAN, [ten, *(d for d in lech if d["truong"] == "model"), *canh_bao])
	if mat_hang.get("nhom") == NHOM_PHU_KIEN:
		return KetLuan(KL_MOT_PHAN, _ghi_chu(lech, "phụ kiện không có trong phụ lục") + canh_bao)
	if phu_luc.can_doc_file_goc:
		return KetLuan(KL_MOT_PHAN, _ghi_chu(lech, CHUA_DOC_DUOC) + canh_bao)
	return KetLuan(KL_KHONG_KHOP, lech + canh_bao)


def khoa_dong(dong: dict) -> str:
	"""Khoá nhận lại một dòng phụ lục ở lần tra sau: mã, không có thì chủng loại, rồi tên."""
	ma = _chi_chu_so(dong.get("ma"))
	return (ma not in KHONG_GHI and ma) or _chi_chu_so(dong.get("chung_loai")) or _chi_chu_so(dong.get("ten"))


def cung_ten_cong_ty(a: str | None, b: str | None) -> bool:
	"""Bỏ dấu, tên nước trong ngoặc và phần pháp nhân; tên này là tập con từ của tên kia thì là một."""
	tu_a, tu_b = _tu_ten_cong_ty(a), _tu_ten_cong_ty(b)
	return bool(tu_a and tu_b) and (tu_a <= tu_b or tu_b <= tu_a)


# --- Tìm dòng phụ lục của mặt hàng ---


def _tim_dong(mat_hang: dict, cac_dong: list[DongPhuLuc]) -> tuple[DongPhuLuc, list[dict], bool] | None:
	"""Dòng của mặt hàng, các trường lệch của mã và model, và có chắc đúng dòng đó không."""
	ma, model = _ma_model(mat_hang)
	co_ma = _co_ma(cac_dong)
	if co_ma and ma:
		# hồ sơ có mã thì chỉ mã quyết định, model trùng không cứu được mã khác
		def gia_tri(dong):
			return [(ma, _ma(dong))]
	elif co_ma:

		def gia_tri(dong):
			return [(model, _ma(dong)), *((model, c) for c in _chung_loai(dong))]
	else:

		def gia_tri(dong):
			return [(m, c) for m in (ma, model) for c in _chung_loai(dong)]

	for giong in (_trung, _gan_trung):
		thay = [d for d in cac_dong if any(giong(a, b) for a, b in gia_tri(d))]
		if thay:
			break
	else:
		return None

	dong = max(
		thay,
		key=lambda d: (
			any(_chi_chu_so(a) == _chi_chu_so(b) for a, b in gia_tri(d)),
			any(_trung(model, c) for c in _chung_loai(d)),
			cung_ten_cong_ty(mat_hang.get("co_so_san_xuat"), d.co_so_san_xuat),
		),
	)
	chac = giong is _trung and len(thay) == 1 and not (co_ma and not ma)
	lech = []
	if not chac:
		ly_do = []
		if co_ma and not ma:
			ly_do.append("ERP chưa ghi mã sản phẩm")
		if giong is _gan_trung:
			ly_do.append("cách viết khác nhau")
		if len(thay) > 1:
			ly_do.append(f"trùng với {len(thay)} dòng phụ lục")
		if co_ma:
			lech.append(_lech("ma", ma, _ma(dong), ", ".join(ly_do)))
		else:
			trung = next(m for m in (model, ma) if any(giong(m, c) for c in _chung_loai(dong)))
			lech.append(_lech("model", trung, dong.chung_loai, ", ".join(ly_do)))
	elif co_ma and model and _chung_loai(dong):
		if not any(_trung(model, c) or _gan_trung(model, c) for c in _chung_loai(dong)):
			lech.append(_lech("model", model, dong.chung_loai))
	return dong, lech, chac


def _so_co_so(mat_hang: dict, dong: DongPhuLuc) -> tuple[list[dict], bool]:
	"""So với cơ sở sản xuất của chính dòng đó, không phải của cả hồ sơ."""
	erp, vimda = cstr(mat_hang.get("co_so_san_xuat")).strip(), dong.co_so_san_xuat
	if not erp:
		return [_lech(CB_GHI_CHU, "", vimda, "ERP chưa ghi cơ sở sản xuất")], True
	if not vimda:
		return [_lech(CB_GHI_CHU, erp, "", "hồ sơ không ghi cơ sở sản xuất của dòng này")], False
	if cung_ten_cong_ty(erp, vimda):
		return [], True
	return [_lech("co_so_san_xuat", erp, vimda)], False


def _lech_ma(mat_hang: dict, cac_dong: list[DongPhuLuc]) -> list[dict]:
	"""Mã, model của mặt hàng bên cạnh những gì hồ sơ có, khi không tìm được dòng nào."""
	ma, model = _ma_model(mat_hang)
	lech = []
	if ma or not model or _co_ma(cac_dong):
		lech.append(_lech("ma", ma, _liet_ke(_ma(d) for d in cac_dong)))
	if model:
		lech.append(_lech("model", model, _liet_ke(c for d in cac_dong for c in _chung_loai(d))))
	return lech


def _trung_ten(mat_hang: dict, ho_so: HoSo, phu_luc: PhuLuc) -> bool:
	tu = set(_tu(mat_hang.get("ten")))
	chu = [ho_so.chi_tiet.ten, *(c for d in phu_luc.dong for c in (d.ten, d.chung_loai))]
	cua_ho_so = {t for c in chu for t in _tu(c)}
	return bool(tu) and len(tu & cua_ho_so) >= TI_LE_TU * len(tu)


# --- Chuẩn hoá chữ ---


def _ma_model(mat_hang: dict) -> tuple[str, str]:
	return cstr(mat_hang.get("ma")).strip(), cstr(mat_hang.get("model")).strip()


def _ma(dong: DongPhuLuc) -> str:
	"""Mã của dòng, rỗng khi ô chỉ ghi "-", "N/A"."""
	gon = _chi_chu_so(dong.ma)
	return cstr(dong.ma).strip() if gon and gon not in KHONG_GHI else ""


def _co_ma(cac_dong: list[DongPhuLuc]) -> bool:
	return any(_ma(d) for d in cac_dong)


def _chung_loai(dong: DongPhuLuc) -> list[str]:
	"""Một dòng có thể giữ cả danh sách chủng loại, cách nhau bằng dấu chấm phẩy."""
	return [c.strip() for c in cstr(dong.chung_loai).split(";") if _chi_chu_so(c)]


def _trung(a: str, b: str) -> bool:
	"""Bằng nhau, không kể hoa thường và khoảng trắng."""
	a, b = (KHOANG_TRANG.sub("", unicodedata.normalize("NFC", c)).casefold() for c in (a, b))
	return bool(a) and a == b


def _gan_trung(a: str, b: str) -> bool:
	a, b = _chi_chu_so(a), _chi_chu_so(b)
	ngan, dai = sorted((a, b), key=len)
	return bool(ngan) and (ngan == dai or (len(ngan) >= TOI_THIEU_KY_TU_CHUNG and ngan in dai))


def _bo_dau(chu: str | None) -> str:
	tach = unicodedata.normalize("NFD", cstr(chu).casefold())
	return "".join(c for c in tach if not unicodedata.combining(c)).replace("đ", "d")


def _chi_chu_so(chu: str | None) -> str:
	return "".join(c for c in _bo_dau(chu) if c.isalnum()).upper()


def _tu(chu: str | None) -> list[str]:
	return re.findall(r"[^\W_]+", _bo_dau(chu))


def _tu_ten_cong_ty(ten: str | None) -> set[str]:
	ten = re.sub(r"\b(\w)\.\s?(?=\w\b)", r"\1", _bo_dau(ten))  # "S.p.A." thành "spa"
	ten = re.sub(r"\(([^()]*)\)", lambda m: " " if " ".join(_tu(m[1])) in TEN_NUOC else m[0], ten)
	tu = DAU_PHAP_NHAN.sub("", " ".join(_tu(ten))).split()
	while tu and tu[-1] in DUOI_PHAP_NHAN:
		tu.pop()
	return set(tu)


def _liet_ke(gia_tri) -> str:
	cac = list(dict.fromkeys(g for g in gia_tri if g))
	return "; ".join(cac[:TOI_DA_GIA_TRI]) + ("; …" if len(cac) > TOI_DA_GIA_TRI else "")


def _lech(truong: str, erp, vimda, ghi_chu: str | None = None) -> dict:
	return {"truong": truong, "erp": cstr(erp), "vimda": cstr(vimda), "ghi_chu": ghi_chu}


def _ghi_chu(lech: list[dict], ghi_chu: str) -> list[dict]:
	return [{**d, "ghi_chu": ghi_chu} for d in lech]
