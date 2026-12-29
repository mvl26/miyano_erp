# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""So một mặt hàng với hồ sơ VIMDA của số nó đang gắn (FR-06). Hàm thuần, không đọc ghi DB.

Thiếu dữ liệu để chắc chắn thì ra Khớp một phần, không ra Khớp: người duyệt xem từng trường.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Sequence
from dataclasses import asdict, dataclass, field, replace
from typing import TYPE_CHECKING

from frappe.utils import cstr, getdate

from miyano_erp.tbyt import cau_ly_do
from miyano_erp.tbyt.constants import (
	AUTH_STATUS_VALID,
	KL_HET_HIEU_LUC,
	KL_KHONG_KHOP,
	KL_KHONG_THAY,
	KL_KHOP,
	KL_MOT_PHAN,
	NHOM_PHU_KIEN,
	TEN_NUOC,
	TEN_NUOC_DE_NHAM,
)
from miyano_erp.tbyt.doi_chieu import con_hieu_luc_tren_vimda
from miyano_erp.tbyt.so_luu_hanh import CHU_D_GIONG, KHOANG_TRANG

if TYPE_CHECKING:
	from miyano_erp.tbyt.tep_ho_so import TepDaDoc
	from miyano_erp.tbyt.vimda.doc_trang import ChiTiet, HoSo
	from miyano_erp.tbyt.vimda.phu_luc import DongPhuLuc, PhuLuc

# Các dòng cảnh báo trong `truong_lech`: không phải trường lệch, không đổi kết luận. Tách khỏi khoá
# "ma", "co_so_san_xuat"… vì `yeu_cau_ncc` suy nguyên nhân gửi NCC từ các khoá đó.
CB_HAN_TREN_GIAY = "Hạn trên giấy"
CB_NGHI_THU_HOI = "Nghi thu hồi"
CB_GHI_CHU = "Ghi chú"

TOI_THIEU_KY_TU_CHUNG = 5  # phần ngắn hơn mức này nằm trong mã khác thì không nói lên gì
TI_LE_TU = 0.6
TOI_DA_TEP = 3  # số tệp nêu tên trong một ghi chú
# Chữ máy hay đọc lẫn nhau trên bản scan
DOC_LAN = str.maketrans("OIL", "011")
TOI_DA_GIA_TRI = 10

# ô chỉ ghi những chữ này là ô trống
KHONG_GHI = {"NA", "KHONG", "KHONGCO", "KHONGAPDUNG", "KHONGGHI", "CHUACO", "NONE", "NIL", "THEOPHULUC"}

# Từ không giúp nhận ra mặt hàng khi so theo tên, đã bỏ dấu
TU_DEM = set(
	"bo cac cai chiec cho co cua dung hang khong kho la loai size tai theo trong va ve voi mm cm ml".split()
)

PHAP_NHAN = set(
	"co company ltd limited inc incorporated corp corporation llc llp plc gmbh kgaa pte pty sdn bhd ltda"
	" sarl srl tnhh".split()
)
# chỉ là đuôi pháp nhân khi đứng cuối; ở đầu có thể là tên riêng ("AB Medica")
PHAP_NHAN_CUOI = PHAP_NHAN | set("lp ag kg se sa sas spa sl bv nv ab as aps oy kk".split())
CUM_PHAP_NHAN = re.compile(
	r"\b(?:cong ty|cty)\b(?: (?:tnhh|trach nhiem huu han|co phan|cp|mtv|(?:mot|1) thanh vien|lien doanh)\b)*"
)

# Từ chung và địa danh: tên chỉ còn những từ này thì không nhận ra được công ty nào
CUM_CHUNG = re.compile(
	r"\b(?:trang thiet bi|thiet bi|vat tu|y te|thuong mai|dich vu|san xuat|xuat nhap khau|nhap khau|xuat khau"
	r"|cong nghe|ky thuat|khoa hoc|duoc pham|nha may|tap doan|quoc te|phat trien|dau tu|chi nhanh|co so|co phan|va"
	r"|ha noi|ho chi minh|tp hcm|sai gon|da nang|hai phong|can tho|binh duong|dong nai|new york|hong kong)\b"
)
TU_CHUNG = set(
	"medical medicals biomedical bio medicine healthcare health care hospital surgical dental diagnostic diagnostics"
	" pharma pharmaceutical pharmaceuticals biotech laboratory laboratories lab instrument instruments device"
	" electronic electronics devices equipment apparatus technology technologies tech technical science sciences scientific industry"
	" industries industrial international global group holding holdings manufacturing manufacturer manufacture"
	" factory trading trade import export commercial product products solution solutions system systems service"
	" services supply supplies development enterprise enterprises of the and for hcm"
	" shanghai beijing shenzhen guangzhou guangdong hangzhou zhejiang suzhou jiangsu changzhou nanjing tianjin"
	" ningbo wuhan chengdu seoul tokyo osaka taipei berlin paris london".split()
)
NUOC_THEO_TEN = {ten: ma for ma, cac_ten in TEN_NUOC.items() for ten in cac_ten}
TRONG_CAU = re.compile(rf"\b(?:{'|'.join(sorted(NUOC_THEO_TEN, key=len, reverse=True))})\b")

# Kết quả so hai tên công ty
TRUNG = "trùng"
GAN = "gần trùng"  # tên này nằm trọn trong tên kia
KHONG_RO = "không rõ"
KHAC = "khác"


@dataclass
class KetLuan:
	ket_luan: str
	truong_lech: list[dict] = field(default_factory=list)
	dong: DongPhuLuc | None = None
	thieu_dong: bool = False  # Không khớp chỉ vì không thấy mã, model ở đâu cả


def so_khop(mat_hang: dict, ho_so: HoSo, phu_luc: PhuLuc, tep: Sequence[TepDaDoc] = ()) -> KetLuan:
	"""Kết luận theo luật đầu tiên đúng. `mat_hang`: `ma`, `model`, `ten`, `chu_so_huu`,
	`co_so_san_xuat`, `loai`, `nhom`; thêm `chu_so_huu_la_hang` khi số chưa ghi chủ sở hữu và
	`chu_so_huu` là hãng sản xuất lấy thay. `hang` là hãng khai trên mặt hàng khi số đã ghi chủ sở hữu.

	Trùng mã mà phụ lục cần đọc file gốc thì vẫn chỉ Khớp một phần: dòng đọc được có thể ghép sai cột.
	`tep` là các tệp của hồ sơ đã đọc chữ. Trước khi ra Không khớp thì tìm mã, model trong đó: thấy, hoặc
	còn tệp chưa đọc được, thì để người duyệt xem.
	`dong` để None khi không chỉ ra được dòng phụ lục nào của mặt hàng.
	"""
	canh_bao = []
	if ho_so.nghi_thu_hoi:
		canh_bao.append(_lech(CB_NGHI_THU_HOI, "", "", cau_ly_do.DONG_THU_HOI))
	if not ho_so.tim_thay:
		return KetLuan(KL_KHONG_THAY, canh_bao)

	han = phu_luc.han_tren_giay
	if han and han < getdate():
		canh_bao.append(_lech(CB_HAN_TREN_GIAY, "", han.strftime("%d/%m/%Y"), cau_ly_do.HAN_DA_QUA))
	if ho_so.bi_thu_hoi or not con_hieu_luc_tren_vimda(ho_so.trang_thai):
		return KetLuan(KL_HET_HIEU_LUC, canh_bao)

	chi_tiet = ho_so.chi_tiet
	loai = cstr(mat_hang.get("loai")).strip().upper()
	if loai and chi_tiet.loai and loai != chi_tiet.loai:
		canh_bao.append(_lech("loai", loai, chi_tiet.loai))

	lech_chu, dung_chu = _so_chu_so_huu(mat_hang, chi_tiet.chu_so_huu)
	canh_bao = lech_chu + canh_bao
	if dung_chu is None:
		return KetLuan(KL_KHONG_KHOP, canh_bao)

	tim = _tim_dong(mat_hang, phu_luc.dong)
	lech_hang = _so_hang(mat_hang, chi_tiet, tim[0] if tim else None)
	canh_bao = lech_hang + canh_bao
	if tim:
		dong, lech, chac = tim
		lech_co_so, dung_co_so = _so_co_so(mat_hang, dong)
		lech += lech_co_so
		if phu_luc.can_doc_file_goc:
			lech.append(_lech(CB_GHI_CHU, "", "", cau_ly_do.CAN_XEM_GOC))
		dat = chac and dung_co_so and dung_chu and not lech_hang and not phu_luc.can_doc_file_goc
		return KetLuan(KL_KHOP if dat else KL_MOT_PHAN, lech + canh_bao, dong)

	lech = _lech_ma(mat_hang, phu_luc.dong)
	ten_trung = None if _co_ma(phu_luc.dong) else _ten_trung(mat_hang, ho_so, phu_luc)
	if ten_trung is not None:
		ten = _lech("ten", mat_hang.get("ten"), ten_trung, cau_ly_do.CHI_TRUNG_TEN)
		# hồ sơ không có cột mã thì chỉ model mới có gì để so
		return KetLuan(KL_MOT_PHAN, [ten, *(d for d in lech if d["truong"] == "model"), *canh_bao])
	if mat_hang.get("nhom") == NHOM_PHU_KIEN:
		return KetLuan(KL_MOT_PHAN, _ghi_chu(lech, cau_ly_do.PHU_KIEN_KHONG_CO) + canh_bao)
	if phu_luc.can_doc_file_goc:
		return KetLuan(KL_MOT_PHAN, _ghi_chu(lech, cau_ly_do.CHUA_DOC_DUOC) + canh_bao)
	if not any(_ma_model(mat_hang)):
		return KetLuan(KL_MOT_PHAN, _ghi_chu(lech, cau_ly_do.THIEU_MA_MODEL) + canh_bao)
	if trong_tep := _tim_trong_tep(mat_hang, tep):
		return KetLuan(KL_MOT_PHAN, _ghi_chu(lech, trong_tep) + canh_bao)
	return KetLuan(KL_KHONG_KHOP, lech + canh_bao, thieu_dong=True)


def chon_ho_so(
	mat_hang: dict, cac_ho_so: list[tuple[HoSo, PhuLuc]], ma_da_duyet: str | None = None
) -> tuple[int, bool]:
	"""Hồ sơ của mặt hàng khi một số có nhiều hồ sơ: (vị trí, có chắc không).

	Hồ sơ đã duyệt cho mặt hàng (`ma_da_duyet`) thì giữ. Không thì lấy hồ sơ khớp nhất, bằng nhau thì xét
	chủ sở hữu. Việc hết hiệu lực không tính vào điểm: mặt hàng của hồ sơ bị thu hồi không được chuyển
	sang hồ sơ của công ty khác. Vẫn bằng nhau thì không chắc, lấy hồ sơ còn hiệu lực đầu tiên.
	"""
	if len(cac_ho_so) == 1:
		return 0, True
	for i, (ho_so, _phu_luc) in enumerate(cac_ho_so):
		if ma_da_duyet and ma_da_duyet in ho_so.cac_ma:
			return i, True

	def diem(ho_so: HoSo, phu_luc: PhuLuc) -> tuple[int, int]:
		if not ho_so.chi_tiet:
			return 0, 0
		con_hieu_luc = replace(ho_so, bi_thu_hoi=False, trang_thai=AUTH_STATUS_VALID)
		muc = (KL_KHONG_KHOP, KL_MOT_PHAN, KL_KHOP).index(so_khop(mat_hang, con_hieu_luc, phu_luc).ket_luan)
		dung_chu = _so_chu_so_huu(mat_hang, ho_so.chi_tiet.chu_so_huu)[1]
		return muc, (None, False, True).index(dung_chu)

	cac_diem = [diem(*cap) for cap in cac_ho_so]
	cao_nhat = [i for i, d in enumerate(cac_diem) if d == max(cac_diem)]
	con = [i for i in cao_nhat if not mat_hieu_luc(cac_ho_so[i][0])]
	return (con or cao_nhat)[0], len(cao_nhat) == 1


def mat_hieu_luc(ho_so: HoSo) -> bool:
	return ho_so.tim_thay and (ho_so.bi_thu_hoi or not con_hieu_luc_tren_vimda(ho_so.trang_thai))


def ghi_nhieu_ho_so(ket_luan: KetLuan, ho_so: HoSo, khac: list[HoSo], chac: bool) -> KetLuan:
	"""Cho người duyệt biết số này còn hồ sơ khác; chưa chắc hồ sơ nào thì không để kết luận Khớp."""
	if not khac:
		return ket_luan

	def ten(h: HoSo) -> str:
		trang_thai = cau_ly_do.DA_THU_HOI if h.bi_thu_hoi else h.trang_thai
		cong_ty = h.chi_tiet and (h.chi_tiet.chu_so_huu_so or h.chi_tiet.chu_so_huu)
		return f"{h.ma_ho_so} ({', '.join(filter(None, (cong_ty, trang_thai)))})"

	mau = cau_ly_do.NHIEU_HO_SO if chac else cau_ly_do.NHIEU_HO_SO_CHUA_RO
	ghi_chu = mau.format(len(khac) + 1, ten(ho_so), "; ".join(map(ten, khac)))
	return KetLuan(
		KL_MOT_PHAN if ket_luan.ket_luan == KL_KHOP and not chac else ket_luan.ket_luan,
		[*ket_luan.truong_lech, _lech(CB_GHI_CHU, "", "", ghi_chu)],
		ket_luan.dong,
	)


def khoa_dong(dong: dict) -> str:
	"""Khoá nhận lại một dòng phụ lục ở lần tra sau: mã, không có thì chủng loại, rồi tên.

	Không đổi khi hoa thường, khoảng trắng, gạch nối giữa hai chữ hay thứ tự "A; B" khác đi. Các ký tự
	khác được giữ, nên "A-1.5" khác "A-15", "A+" khác "A-".

	Khoá có hai chỗ yếu: "1-12" và "11-2" ra cùng khoá vì gạch nối bị bỏ; "SP.8800" và "SP 8800" ra khác
	khoá vì dấu chấm được giữ. Khoá cũng đổi khi hồ sơ thêm cột mã, vì cùng dòng đó chuyển từ khoá chủng
	loại sang khoá mã.

	Tra lại (Task 21): không thấy khoá cũ chưa phải là mất dòng. Phải so lại bằng chủng loại (khoá của
	dòng mới khi bỏ `ma`) hoặc bằng `so_khop`, vẫn không thấy mới kết luận mất dòng.
	Khoá rỗng là dòng không có gì để nhận lại.
	"""
	for truong in ("ma", "chung_loai", "ten"):
		phan = {_khoa(g) for g in cstr(dong.get(truong)).split(";") if _gia_tri(g)}
		if phan:
			return ";".join(sorted(phan))
	return ""


def con_dong_da_duyet(da_duyet: dict, mat_hang: dict, ho_so: HoSo, phu_luc: PhuLuc) -> bool:
	"""Dòng phụ lục đã duyệt cho mặt hàng còn trong hồ sơ mới tra không (FR-11 điểm 2.4).

	Không có dòng nào được duyệt, hoặc lần này đọc phụ lục không chắc đủ, thì coi là còn: thiếu dữ liệu
	không phải là mất dòng. Chỉ trả False khi khoá dòng, chủng loại và `so_khop` đều không thấy.
	"""
	khoa = khoa_dong(da_duyet)
	if not khoa or phu_luc.can_doc_file_goc or not phu_luc.dong:
		return True
	cac_dong = [asdict(d) for d in phu_luc.dong]
	if khoa in {khoa_dong(d) for d in cac_dong}:
		return True
	# Hồ sơ thêm hoặc bỏ cột mã thì khoá đổi. Cả hai bên đều có mã thì chủng loại không nói lên gì:
	# nhiều mã chung một chủng loại, mã này bị bỏ mà các mã kia vẫn còn.
	co_ma = _gia_tri(da_duyet.get("ma"))
	theo_chung_loai = {
		khoa_dong({**d, "ma": ""}) for d in cac_dong if not (co_ma and _gia_tri(d.get("ma")))
	} - {""}
	if khoa_dong({**da_duyet, "ma": ""}) in theo_chung_loai:
		return True
	# Bỏ chủ sở hữu: đổi chủ thì `so_khop` dừng trước khi tìm dòng, mà ở đây chỉ hỏi về dòng.
	return so_khop({**mat_hang, "chu_so_huu": None}, ho_so, phu_luc).dong is not None


def so_ten_cong_ty(a: str | None, b: str | None, *, xet_nuoc: bool = False) -> str:
	"""So hai tên sau khi bỏ dấu, phần pháp nhân, tên nước trong ngoặc: TRUNG, GAN, KHONG_RO, KHAC.

	`xet_nuoc` dùng cho cơ sở sản xuất: hai bên ghi hai nước khác nhau là KHAC dù cùng tên.
	"""
	ten_a, ten_b = _tach_ten(a), _tach_ten(b)
	tu_a, tu_b = ten_a.tu, ten_b.tu
	mot_ben_co_nuoc = False
	if xet_nuoc:
		if ten_a.nuoc and ten_b.nuoc and not ten_a.nuoc & ten_b.nuoc:
			return KHAC
		mot_ben_co_nuoc = bool(ten_a.nuoc) != bool(ten_b.nuoc)
		tu_a, tu_b = tu_a - set(TEN_NUOC), tu_b - set(TEN_NUOC)
	if not ten_a.rieng or not ten_b.rieng:
		return KHONG_RO
	if tu_a == tu_b:
		return TRUNG
	if tu_a <= tu_b or tu_b <= tu_a:
		# phần chữ thừa có thể là một nước không có trong bảng
		return KHONG_RO if mot_ben_co_nuoc else GAN
	if not xet_nuoc and not (tu_a ^ tu_b) & (ten_a.rieng | ten_b.rieng):
		return KHONG_RO  # cùng tên riêng, chỉ khác từ chung, địa danh, tên nước
	return KHAC


def _so_chu_so_huu(mat_hang: dict, vimda: str) -> tuple[list[dict], bool | None]:
	"""Trường lệch và: True là đúng chủ, False là chưa đủ để nói, None là chủ khác."""
	erp, vimda = _gia_tri(mat_hang.get("chu_so_huu")), _gia_tri(vimda)
	if not erp or not vimda:
		noi = "VIMDA" if erp else "ERP"
		return [_lech(CB_GHI_CHU, erp, vimda, cau_ly_do.THIEU_CHU.format(noi))], False
	ket_qua = so_ten_cong_ty(erp, vimda)
	if ket_qua == KHONG_RO:
		cung_ten_rieng = _tach_ten(erp).rieng and _tach_ten(vimda).rieng
		ly_do = cau_ly_do.CHU_CUNG_TEN_RIENG if cung_ten_rieng else cau_ly_do.CHU_QUA_CHUNG
		return [_lech(CB_GHI_CHU, erp, vimda, ly_do)], False
	if ket_qua == KHAC:
		la_hang = bool(mat_hang.get("chu_so_huu_la_hang"))
		return [{**_lech("chu_so_huu", erp, vimda), "erp_la_hang": la_hang}], False if la_hang else None
	if ket_qua == GAN:
		return [_lech(CB_GHI_CHU, erp, vimda, cau_ly_do.CHU_TRUNG_MOT_PHAN)], True
	return [], True


def _so_hang(mat_hang: dict, chi_tiet: ChiTiet, dong: DongPhuLuc | None) -> list[dict]:
	"""Hãng khai trên mặt hàng khác hẳn chủ sở hữu và mọi cơ sở sản xuất của hồ sơ thì là một trường lệch.

	Chủ sở hữu trên bản ghi số được điền từ chính VIMDA nên luôn trùng, không cho biết số có gán nhầm
	mặt hàng không. Hãng khác thì người duyệt quyết (28/12/2026), không ra Không khớp.
	"""
	hang, chu = _gia_tri(mat_hang.get("hang")), _gia_tri(chi_tiet.chu_so_huu)
	if not hang or not chu or so_ten_cong_ty(hang, chu) != KHAC:
		return []
	cac_co_so = [chi_tiet.co_so_san_xuat, dong.co_so_san_xuat if dong else ""]
	if any(so_ten_cong_ty(hang, co_so) in (TRUNG, GAN) for co_so in cac_co_so):
		return []
	return [{**_lech("chu_so_huu", hang, chu), "erp_la_hang": True}]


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

	thay, giong = _loc_dong(cac_dong, gia_tri)
	khong_ma = False
	if not thay and co_ma and ma:
		# phụ lục hỗn hợp: dòng không ghi mã thì chỉ so được bằng chủng loại
		khong_ma = True

		def gia_tri(dong):
			return [(m, c) for m in (ma, model) for c in _chung_loai(dong)]

		thay, giong = _loc_dong([d for d in cac_dong if not _ma(d)], gia_tri)
	if not thay:
		return None

	dong = max(
		thay,
		key=lambda d: (
			any(_chi_chu_so(a) == _chi_chu_so(b) for a, b in gia_tri(d)),
			any(_trung(model, c) for c in _chung_loai(d)),
			_so_co_so(mat_hang, d)[1],
		),
	)
	chac = giong is _trung and len(thay) == 1 and not khong_ma and not (co_ma and not ma)
	lech = []
	if not chac:
		ly_do = []
		if co_ma and not ma:
			ly_do.append(cau_ly_do.THIEU_MA)
		if khong_ma:
			ly_do.append(cau_ly_do.DONG_KHONG_MA)
		if giong is _gan_trung:
			ly_do.append(cau_ly_do.CACH_VIET_KHAC)
		if len(thay) > 1:
			ly_do.append(cau_ly_do.TRUNG_NHIEU_DONG.format(len(thay)))
		if co_ma:
			lech.append(_lech("ma", ma, _ma(dong), ", ".join(ly_do)))
		else:
			truong = "model" if any(giong(model, c) for c in _chung_loai(dong)) else "ma"
			lech.append(_lech(truong, model if truong == "model" else ma, dong.chung_loai, ", ".join(ly_do)))
	co_trong_dong = [_ma(dong), *_chung_loai(dong)]
	if model and _chung_loai(dong) and not any(_gan_trung(model, c) for c in co_trong_dong):
		lech.append(_lech("model", model, dong.chung_loai))
	return dong, lech, chac


def _tim_trong_tep(mat_hang: dict, cac_tep: Sequence[TepDaDoc]) -> str | None:
	"""Ghi chú khi mã hoặc model có trong một tệp, hay còn tệp chưa đọc được; None là chắc chắn không có."""

	def liet_ke(tep) -> str:
		ten = list(dict.fromkeys(t.ten_hien for t in tep))
		return " | ".join(ten[:TOI_DA_TEP]) + (" | …" if len(ten) > TOI_DA_TEP else "")

	for gia_tri in _ma_model(mat_hang):
		thay = [t for t in cac_tep if _co_trong_chu(gia_tri, t.chu)]
		if thay:
			return cau_ly_do.CO_TRONG_TEP.format(gia_tri, liet_ke(thay))
	chua_doc = [t for t in cac_tep if not t.du]
	return cau_ly_do.TEP_CHUA_DOC.format(liet_ke(chua_doc)) if chua_doc else None


def co_ma_model(mat_hang: dict, chu: str) -> bool:
	"""Mã hoặc model của mặt hàng có trong chữ của một tệp."""
	return any(_co_trong_chu(gia_tri, chu) for gia_tri in _ma_model(mat_hang))


def _co_trong_chu(gia_tri: str, chu: str) -> bool:
	"""Mã đứng riêng trong chữ, không kể dấu ngăn bên trong mã và các chữ máy đọc lẫn."""
	can = _chi_chu_so(gia_tri).translate(DOC_LAN)
	if len(can) < 3 or not chu:
		return False
	mau = r"[\W_]*".join(map(re.escape, can))
	return bool(re.search(rf"(?<![^\W_]){mau}(?![^\W_])", _bo_dau(chu).upper().translate(DOC_LAN)))


def _loc_dong(cac_dong, gia_tri):
	"""Các dòng trùng hẳn, không có thì các dòng gần trùng, kèm phép so đã dùng."""
	for giong in (_trung, _gan_trung):
		thay = [d for d in cac_dong if any(giong(a, b) for a, b in gia_tri(d))]
		if thay:
			return thay, giong
	return [], None


def _so_co_so(mat_hang: dict, dong: DongPhuLuc) -> tuple[list[dict], bool]:
	"""So với cơ sở sản xuất của chính dòng đó, không phải của cả hồ sơ."""
	erp, vimda = _gia_tri(mat_hang.get("co_so_san_xuat")), _gia_tri(dong.co_so_san_xuat)
	if not erp:
		return [_lech(CB_GHI_CHU, "", vimda, cau_ly_do.ERP_THIEU_CO_SO)], True
	if not vimda:
		return [_lech(CB_GHI_CHU, erp, "", cau_ly_do.HO_SO_THIEU_CO_SO)], False
	ket_qua = so_ten_cong_ty(erp, vimda, xet_nuoc=True)
	if ket_qua == KHAC:
		return [_lech("co_so_san_xuat", erp, vimda)], False
	if ket_qua == KHONG_RO:
		return [_lech(CB_GHI_CHU, erp, vimda, cau_ly_do.CO_SO_CHUA_DU)], False
	if ket_qua == GAN:
		return [_lech(CB_GHI_CHU, erp, vimda, cau_ly_do.CO_SO_TRUNG_MOT_PHAN)], True
	return [], True


def _lech_ma(mat_hang: dict, cac_dong: list[DongPhuLuc]) -> list[dict]:
	"""Mã, model của mặt hàng bên cạnh những gì hồ sơ có, khi không tìm được dòng nào."""
	ma, model = _ma_model(mat_hang)
	lech = []
	if ma or not model or _co_ma(cac_dong):
		lech.append(_lech("ma", ma, _liet_ke(_ma(d) for d in cac_dong)))
	if model:
		lech.append(_lech("model", model, _liet_ke(c for d in cac_dong for c in _chung_loai(d))))
	return lech


def _ten_trung(mat_hang: dict, ho_so: HoSo, phu_luc: PhuLuc) -> str | None:
	"""Tên của hồ sơ hoặc của dòng phụ lục trùng với tên mặt hàng, None khi không tên nào trùng."""
	tu = set(_tu(_gia_tri(mat_hang.get("ten"))))
	cac_ten = [ho_so.chi_tiet.ten, *(d.ten for d in phu_luc.dong)]
	trung_han = next((ten for ten in cac_ten if tu and tu == set(_tu(ten))), None)
	if trung_han is not None:
		return trung_han
	chu = [*cac_ten, *(d.chung_loai for d in phu_luc.dong)]
	chung = tu & {t for c in chu for t in _tu(c)}
	co_nghia = [t for t in chung if len(t) > 1 and not t[0].isdigit() and t not in TU_DEM]
	if len(co_nghia) < 2 or len(chung) < TI_LE_TU * len(tu):
		return None
	return max(cac_ten, key=lambda ten: len(tu & set(_tu(ten))))  # bằng nhau thì lấy tên hồ sơ


# --- Chuẩn hoá chữ ---


def _gia_tri(chu: str | None) -> str:
	"""Chữ trong ô, rỗng khi ô chỉ ghi "-", "N/A", "Không có"."""
	gon = _chi_chu_so(chu)
	return cstr(chu).strip() if gon and gon not in KHONG_GHI else ""


def _ma_model(mat_hang: dict) -> tuple[str, str]:
	return _gia_tri(mat_hang.get("ma")), _gia_tri(mat_hang.get("model"))


def _ma(dong: DongPhuLuc) -> str:
	return _gia_tri(dong.ma)


def _co_ma(cac_dong: list[DongPhuLuc]) -> bool:
	return any(_ma(d) for d in cac_dong)


def _chung_loai(dong: DongPhuLuc) -> list[str]:
	"""Một dòng có thể giữ cả danh sách chủng loại, cách nhau bằng dấu chấm phẩy."""
	return [gon for c in cstr(dong.chung_loai).split(";") if (gon := _gia_tri(c))]


def _trung(a: str, b: str) -> bool:
	"""Bằng nhau, không kể hoa thường và khoảng trắng."""
	a, b = (KHOANG_TRANG.sub("", _chuan(c)) for c in (a, b))
	return bool(a) and a == b


def _gan_trung(a: str, b: str) -> bool:
	a, b = _chi_chu_so(a), _chi_chu_so(b)
	ngan, dai = sorted((a, b), key=len)
	return bool(ngan) and (ngan == dai or (len(ngan) >= TOI_THIEU_KY_TU_CHUNG and ngan in dai))


def _chuan(chu: str | None) -> str:
	"""NFKC, chữ thường, một dạng chữ đ; giữ dấu và mọi ký tự khác. Bỏ ™ trước khi NFKC đổi nó thành "TM"."""
	chu = unicodedata.normalize("NFKC", re.sub("[™®©]", "", cstr(chu)))
	for giong, chu_d in CHU_D_GIONG:
		chu = chu.replace(giong, chu_d)
	return chu.casefold()


def _bo_dau(chu: str | None) -> str:
	tach = unicodedata.normalize("NFKD", _chuan(chu))
	return "".join(c for c in tach if not unicodedata.combining(c)).replace("đ", "d")


def _khoa(chu: str) -> str:
	chu = KHOANG_TRANG.sub("", _chuan(chu)).upper()
	chu = re.sub("[\u2010-\u2015\u2212]", "-", chu)
	return re.sub(r"(?<=\w)-(?=\w)", "", chu)


def _chi_chu_so(chu: str | None) -> str:
	return "".join(c for c in _bo_dau(chu) if c.isalnum()).upper()


def _tu(chu: str | None) -> list[str]:
	return re.findall(r"[^\W_]+", _bo_dau(chu))


@dataclass
class _TenCongTy:
	tu: set[str]  # tên nước ngoài ngoặc đổi thành mã nước viết hoa
	nuoc: set[str]
	rieng: set[str]  # các từ ngoài từ chung, địa danh, tên nước


def _tach_ten(ten: str | None) -> _TenCongTy:
	chu = re.sub(r"\b(\w)\.\s?(?=\w\b)", r"\1", _bo_dau(_gia_tri(ten)))  # "S.p.A." thành "spa"
	kq = _TenCongTy(set(), set(), set())
	for i, doan in enumerate(re.split(r"\(([^()]*)\)", chu)):
		trong_ngoac = i % 2 == 1
		for phan in re.split(r"[,;\n]|\s[-\u2013]\s", doan):
			_them_phan(kq, " ".join(_tu(phan)), trong_ngoac)
	return kq


def _them_phan(kq: _TenCongTy, phan: str, trong_ngoac: bool) -> None:
	nuoc = NUOC_THEO_TEN.get(phan) or TEN_NUOC_DE_NHAM.get(phan)
	if nuoc:
		kq.nuoc.add(nuoc)
		if not trong_ngoac:
			kq.tu.add(nuoc)
		return
	phan = TRONG_CAU.sub(lambda m: NUOC_THEO_TEN[m[0]], CUM_PHAP_NHAN.sub(" ", phan))
	tu = phan.split()
	while tu and tu[-1] in PHAP_NHAN_CUOI and (len(tu) > 1 or kq.tu):
		tu.pop()
	con_lai = CUM_CHUNG.sub(" ", " ".join(tu)).split()
	tu = [t for t in tu if t not in PHAP_NHAN]
	kq.nuoc.update(t for t in tu if t in TEN_NUOC)
	kq.tu.update(tu)
	kq.rieng.update(
		t
		for t in con_lai
		if len(t) > 1 and not t.isdigit() and t not in (TU_CHUNG | PHAP_NHAN) and t not in TEN_NUOC
	)


def _liet_ke(gia_tri) -> str:
	cac = list(dict.fromkeys(g for g in gia_tri if g))
	return "; ".join(cac[:TOI_DA_GIA_TRI]) + ("; …" if len(cac) > TOI_DA_GIA_TRI else "")


def _lech(truong: str, erp, vimda, ghi_chu: str | None = None) -> dict:
	return {"truong": truong, "erp": cstr(erp), "vimda": cstr(vimda), "ghi_chu": ghi_chu}


def _ghi_chu(lech: list[dict], ghi_chu: str) -> list[dict]:
	return [{**d, "ghi_chu": ghi_chu} for d in lech]
