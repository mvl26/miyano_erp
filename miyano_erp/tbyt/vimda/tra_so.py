# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Tra trọn một số lưu hành trên cổng VIMDA (FR-05)."""

import re
from dataclasses import replace

import frappe
from frappe import _

from miyano_erp.tbyt.so_luu_hanh import chuan_hoa_cbmb, chuan_hoa_so, la_so_cbmb, so_de_so_sanh
from miyano_erp.tbyt.vimda import doc_trang
from miyano_erp.tbyt.vimda.doc_trang import DA_THU_HOI, DongHoSo, HoSo
from miyano_erp.tbyt.vimda.ket_noi import CONG, LoiVimda

TRANG_KET_QUA = f"{CONG}/web/guest/van-ban-cong-bo"
TRANG_THU_HOI = f"{CONG}/web/guest/van-ban-thu-hoi"
CONG_KET_QUA = "vanbancongbo_WAR_trangthietbiyteportlet"
CONG_THU_HOI = "vanbanthuhoi_WAR_trangthietbiyteportlet"
MOI_TRANG = 75  # mức lớn nhất cổng cho chọn
TOI_DA_TRANG = 10
# Số trọn vẹn với hậu tố đã biết. Ô tìm khớp một phần chuỗi và trang Thu hồi không có cột số,
# nên chỉ số dạng này mới đủ riêng để kết luận thu hồi từ việc tra bằng số; số khác chỉ để nghi.
SO_TRON_VEN = re.compile(r"\d{9}/PCB[AB]-(HN|HCM|BYT)|\d{7}ĐKLH/(BYT-HTTB|BYT-TB-CT|HTTB-ĐKKD)")


def phan_so(so: str) -> str:
	"""Phần chữ số ở đầu: 9 chữ số với loại A, B; 7 với loại C, D."""
	return re.match(r"\d*", chuan_hoa_so(so)).group()


def tra(phien, so: str, *, ten: str | None = None, doanh_nghiep: str | None = None, ma_da_duyet=()) -> HoSo:
	"""Tra một số. Cổng lỗi hoặc trang hỏng thì ném LoiVimda, không bao giờ trả "không thấy".

	`ten`, `doanh_nghiep` chỉ để tìm gợi ý khi không thấy số; gợi ý không phải kết quả.
	Một số có thể có nhiều hồ sơ của các công ty khác nhau: các hồ sơ sau nằm ở `ho_so_khac`, người gọi
	chọn hồ sơ của từng mặt hàng. `ma_da_duyet` là mã các hồ sơ đã duyệt cho số này: mã nào không còn ở
	trang Kết quả thì tra thêm ở trang Thu hồi, vì hồ sơ cùng số còn lại che mất việc nó bị thu hồi.
	"""
	can_tim = so_de_so_sanh(so)  # cổng ghi số viết hoa
	if not can_tim:
		raise ValueError("Số lưu hành trống")
	dung_so = _tim_dong(phien, so, can_tim) or _tim_dong(phien, can_tim, can_tim)
	if not dung_so:
		return _khong_co_trong_ket_qua(phien, so, can_tim, ten, doanh_nghiep)

	cac_ho_so = []
	for dong in sorted(dung_so, key=lambda d: d.lan_cap_nhat, reverse=True):
		if not any(dong.ma_ho_so in ho_so.cac_ma for ho_so in cac_ho_so):
			cac_ho_so.append(_doc_ho_so(phien, dong))
	da_thay = {ma for ho_so in cac_ho_so for ma in ho_so.cac_ma}
	for ma in sorted(set(ma_da_duyet) - da_thay - {None, ""}):
		if _thu_hoi_theo_ma(phien, ma):
			cac_ho_so.append(HoSo(so=so, tim_thay=True, bi_thu_hoi=True, ma_ho_so=ma))
	cac_ho_so[0].ho_so_khac = cac_ho_so[1:]
	return cac_ho_so[0]


def _doc_ho_so(phien, dong: DongHoSo) -> HoSo:
	"""Một hồ sơ từ dòng của bản mới nhất."""
	html = phien.lay_trang(dong.url_chi_tiet, kiem=doc_trang.doc_chi_tiet)
	chi_tiet = doc_trang.doc_chi_tiet(html)
	da_thu_hoi = _thu_hoi_theo_ma(phien, dong.ma_ho_so)
	ban_truoc = _lich_su(phien, dong) if dong.lan_cap_nhat else []
	return HoSo(
		so=dong.so,
		tim_thay=True,
		trang_thai=dong.trang_thai,
		bi_thu_hoi=da_thu_hoi is True,
		nghi_thu_hoi=da_thu_hoi is False,
		ma_ho_so=dong.ma_ho_so,
		url=dong.url_chi_tiet,
		chi_tiet=chi_tiet,
		ban_truoc=sorted(ban_truoc, key=lambda d: d.lan_cap_nhat, reverse=True),
		html_chi_tiet=html,
	)


def tra_cbmb(phien, so: str) -> DongHoSo | None:
	"""Tra số công bố đủ điều kiện mua bán (CBMB) của nhà cung cấp: dòng của số, None khi không thấy.

	Hồ sơ đã thu hồi thì `trang_thai` là "Đã thu hồi", dù trang Kết quả còn dòng hay không. Cổng lỗi
	thì ném LoiVimda như `tra`. Chỉ nhận số đúng dạng CBMB: số lưu hành nhập nhầm mà còn hiệu lực
	không được thành CBMB còn hiệu lực.
	"""
	if not la_so_cbmb(so):
		raise ValueError("Không phải số CBMB")
	can_tim = chuan_hoa_cbmb(so)
	dung_so = _tim_dong(phien, can_tim, can_tim)
	if not dung_so:
		ma_ho_so, _co_dong = _thu_hoi_theo_so(phien, can_tim)
		return ma_ho_so and DongHoSo(so, ma_ho_so, "", "", DA_THU_HOI, 0, "")
	dong = max(dung_so, key=lambda d: d.lan_cap_nhat)
	return replace(dong, trang_thai=DA_THU_HOI) if _thu_hoi_theo_ma(phien, dong.ma_ho_so) else dong


def _khong_co_trong_ket_qua(phien, so, can_tim, ten, doanh_nghiep) -> HoSo:
	# Hồ sơ bị thu hồi biến mất khỏi trang Kết quả
	ma_ho_so, co_dong = _thu_hoi_theo_so(phien, can_tim)
	if ma_ho_so:
		return HoSo(so=so, tim_thay=True, bi_thu_hoi=True, ma_ho_so=ma_ho_so)
	goi_y = []
	if ten or doanh_nghiep:
		try:
			html = _trang_ket_qua(phien, ten=ten, doanh_nghiep=doanh_nghiep)
			goi_y = doc_trang.doc_danh_sach(html)
		except LoiVimda:  # đã biết chắc không có số; gợi ý chỉ là phần thêm
			frappe.log_error(title=f"TBYT: không lấy được gợi ý VIMDA cho {so}"[:140])
	return HoSo(so=so, tim_thay=False, goi_y=goi_y, nghi_thu_hoi=co_dong)


def _tim_dong(phien, tu_khoa: str, can_tim: str) -> list[DongHoSo]:
	"""Các dòng đúng cả số, kể cả hậu tố. Đọc hết mọi trang để không sót mà không báo."""
	dung_so = []
	for trang in range(1, TOI_DA_TRANG + 1):
		html = _trang_ket_qua(phien, tu_khoa=tu_khoa, trang=trang)
		dung_so += [d for d in doc_trang.doc_danh_sach(html) if so_de_so_sanh(d.so) == can_tim]
		if not doc_trang.con_trang_sau(html):
			return dung_so
	raise _qua_nhieu(tu_khoa)


def _trang_ket_qua(phien, *, tu_khoa="", ten=None, doanh_nghiep=None, trang=1) -> str:
	tim = {
		"tthcId": 0,
		"keyword": tu_khoa,
		"tenTTBYT": ten or "",
		"tenDoanhNghiep": doanh_nghiep or "",
		"delta": MOI_TRANG,
		"cur": trang,
	}
	return phien.lay_trang(TRANG_KET_QUA, _tham_so(CONG_KET_QUA, tim), kiem=doc_trang.doc_danh_sach)


def _thu_hoi_theo_so(phien, can_tim: str) -> tuple[str | None, bool]:
	"""(mã hồ sơ khi chắc chắn số đã bị thu hồi, trang có dòng nào khớp một phần không)."""
	html = _trang_thu_hoi(phien, can_tim)
	thu_hoi = doc_trang.doc_dong_thu_hoi(html)
	chac = (
		(SO_TRON_VEN.fullmatch(can_tim) or la_so_cbmb(can_tim))
		and list(thu_hoi.values()) == [True]
		and not doc_trang.con_trang_sau(html)
	)
	return next(iter(thu_hoi)) if chac else None, bool(thu_hoi)


def _thu_hoi_theo_ma(phien, ma_ho_so: str) -> bool | None:
	"""None: không có dòng của hồ sơ. False: có dòng nhưng không ghi "Đã thu hồi"."""
	for trang in range(1, TOI_DA_TRANG + 1):
		html = _trang_thu_hoi(phien, ma_ho_so, trang)
		dong = doc_trang.doc_dong_thu_hoi(html)
		if ma_ho_so in dong:
			return dong[ma_ho_so]
		if not doc_trang.con_trang_sau(html):
			return None
	raise _qua_nhieu(ma_ho_so)


def _trang_thu_hoi(phien, tu_khoa: str, trang=1) -> str:
	tim = {"tthcId": 0, "keyword": tu_khoa, "delta": MOI_TRANG, "cur": trang}
	return phien.lay_trang(TRANG_THU_HOI, _tham_so(CONG_THU_HOI, tim), kiem=doc_trang.doc_dong_thu_hoi)


def _qua_nhieu(tu_khoa: str) -> LoiVimda:
	return LoiVimda(_("VIMDA returned too many results for {0}").format(tu_khoa))


def _lich_su(phien, dong: DongHoSo) -> list[DongHoSo]:
	"""Các bản trước, lấy ở popup lịch sử: danh sách chỉ có một dòng mỗi số."""
	if not dong.url_lich_su:
		raise LoiVimda(_("VIMDA page is missing expected content"))
	html = phien.lay_trang(dong.url_lich_su, kiem=doc_trang.doc_lich_su)
	return [d for d in doc_trang.doc_lich_su(html) if d.lan_cap_nhat < dong.lan_cap_nhat]


def _tham_so(cong: str, tim: dict) -> dict:
	chung = {
		"p_p_id": cong,
		"p_p_lifecycle": 0,
		"p_p_state": "normal",
		"p_p_mode": "view",
		"p_p_col_id": "column-1",
		"p_p_col_count": 1,
	}
	return chung | {f"_{cong}_{ten}": gia_tri for ten, gia_tri in tim.items()}
