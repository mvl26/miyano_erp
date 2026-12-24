"""Đọc bảng kê chủng loại, mã sản phẩm của một hồ sơ VIMDA.

Bảng kê ở một trong ba chỗ: file "Theo phụ lục", cuối file kết quả, hoặc ghi thẳng trên trang
chi tiết (văn bản đề nghị). Chỗ nào đọc không chắc chắn thì bật `can_doc_file_goc` để người duyệt
mở file, không đoán mã."""

from __future__ import annotations

import io
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date

from pypdf import PdfReader
from rq.timeouts import BaseTimeoutException

from miyano_erp.tbyt.vimda.doc_bang import DongBang, doc_bang, la_tham_chieu
from miyano_erp.tbyt.vimda.doc_trang import THEO_PHU_LUC, ChiTiet

VAN_BAN_DE_NGHI = "Văn bản đề nghị"
FILE_KET_QUA = "File kết quả"
FILE_RIENG = "File riêng"
ANH_SCAN = "Ảnh scan"

NHAN_KET_QUA = "Thông tin công bố"
NHAN_CAP_NHAT = "Thông tin công bố cập nhật"

# trang ít chữ hơn mức này là ảnh scan
KY_TU_TOI_THIEU = 20

NGAY = r"\d{1,2}(?:[/.-]\d{1,2}[/.-]| tháng \d{1,2} năm )\d{4}"
CAU_HIEU_LUC = re.compile(
	rf"Số lưu hành,? có hiệu lực từ(?: ngày)? ?:? ?(?P<tu>{NGAY})?"
	rf"[ ,]*đến(?: hết)?(?: ngày)? ?:? ?(?P<den>{NGAY})?",
	re.I,
)


@dataclass
class DongPhuLuc:
	thu_tu: int
	ten: str
	chung_loai: str
	ma: str
	quy_cach: str
	co_so_san_xuat: str
	nguyen_van: str


@dataclass
class PhuLuc:
	dong: list[DongPhuLuc] = field(default_factory=list)
	vi_tri: str = VAN_BAN_DE_NGHI
	can_doc_file_goc: bool = False
	# "hiệu lực từ … đến …" in trên giấy; chỉ để cảnh báo, không phải ngày hết hạn theo VIMDA
	han_tren_giay: date | None = None


def doc_phu_luc(chi_tiet: ChiTiet, tep: dict[str, bytes]) -> PhuLuc:
	"""`tep` là nội dung các file đã tải, khoá là `TepVimda.url`. File không mở được, bị mã hoá
	hay chưa tải được thì không ném lỗi mà bật `can_doc_file_goc`."""
	can_dung = {t.url for t in chi_tiet.tep if t.nhan in (THEO_PHU_LUC, NHAN_KET_QUA)}
	chu = {url: trich_chu(noi_dung) for url, noi_dung in tep.items() if url in can_dung}
	phu_luc = phan_tich(chi_tiet, chu)
	if not phu_luc.han_tren_giay:
		# giấy điền ngày bằng lớp chữ riêng, có khi chỉ chế độ trích thường mới cho ngày liền nhau
		phu_luc.han_tren_giay = _han_cua_ket_qua(
			chi_tiet, {u: trich_chu(tep[u], giu_cot=False) for u in _url(chi_tiet, NHAN_KET_QUA) if u in tep}
		)
	return phu_luc


def trich_chu(noi_dung: bytes, giu_cot: bool = True) -> list[str] | None:
	"""Chữ của từng trang; None khi không mở được file."""
	try:
		che_do = "layout" if giu_cot else "plain"
		return [
			trang.extract_text(extraction_mode=che_do) or ""
			for trang in PdfReader(io.BytesIO(noi_dung)).pages
		]
	except BaseTimeoutException:
		raise  # hết giờ của job nền, không phải lỗi của file
	except Exception:  # pypdf ném đủ loại lỗi với file lạ; người gọi báo cần đọc file gốc
		return None


def phan_tich(chi_tiet: ChiTiet, chu: dict[str, list[str] | None]) -> PhuLuc:
	"""Như `doc_phu_luc`, nhận chữ từng trang đã trích thay cho nội dung file."""
	phu_luc = PhuLuc(han_tren_giay=_han_cua_ket_qua(chi_tiet, chu))
	url_rieng = _url(chi_tiet, THEO_PHU_LUC)
	url_ket_qua = _url(chi_tiet, NHAN_KET_QUA)

	if url_rieng:
		dong, chac = _doc_cac_file(url_rieng, chu)
		if dong:
			phu_luc.vi_tri = FILE_RIENG
			phu_luc.dong = _dong_tu_bang(dong, chi_tiet)
			phu_luc.can_doc_file_goc = not chac
			return phu_luc

	# Trang chi tiết ghi thẳng chủng loại, mã thì theo trang đó: nó là bản mới nhất, còn file kết quả
	# của hồ sơ đã cập nhật là bản gốc.
	thieu_tren_trang = bool(url_rieng) or _thieu_tren_trang(chi_tiet)
	if thieu_tren_trang and url_ket_qua:
		dong, chac = _doc_cac_file(url_ket_qua, chu, chi_tu_trang_co_bang=True)
		if dong:
			phu_luc.vi_tri = FILE_KET_QUA
			phu_luc.dong = _dong_tu_bang(dong, chi_tiet)
			phu_luc.can_doc_file_goc = not chac or bool(url_rieng) or bool(_url(chi_tiet, NHAN_CAP_NHAT))
			return phu_luc

	phu_luc.dong, chac = _dong_tu_trang(chi_tiet)
	ket_qua_hong = any(not chu.get(url) or _la_anh_scan(chu[url]) for url in url_ket_qua)
	phu_luc.can_doc_file_goc = thieu_tren_trang or not chac or ket_qua_hong
	if any(chu.get(url) and _la_anh_scan(chu[url]) for url in url_ket_qua):
		phu_luc.vi_tri = ANH_SCAN
	return phu_luc


def _url(chi_tiet: ChiTiet, nhan: str) -> list[str]:
	return [t.url for t in chi_tiet.tep if t.nhan == nhan]


def _doc_cac_file(cac_url, chu, chi_tu_trang_co_bang=False) -> tuple[list[DongBang], bool]:
	"""Dòng của mọi bảng kê trong các file, và có chắc là đủ, đúng hay không."""
	dong, chac = [], True
	for url in cac_url:
		trang = chu.get(url)
		if not trang:
			chac = False
			continue
		bang = doc_bang(trang)
		dau = bang.trang_dau if chi_tu_trang_co_bang and bang.trang_dau is not None else 0
		dong += bang.dong
		chac = chac and bang.chac and bool(bang.dong) and not any(_it_chu(t) for t in trang[dau:])
	return dong, chac


def _dong_tu_bang(bang: list[DongBang], chi_tiet: ChiTiet) -> list[DongPhuLuc]:
	co_so_chung = _bo_tham_chieu(chi_tiet.co_so_san_xuat)
	return [
		DongPhuLuc(
			thu_tu=i,
			ten=d.ten or chi_tiet.ten,
			chung_loai=d.chung_loai,
			ma=d.ma,
			quy_cach=d.quy_cach,
			co_so_san_xuat=d.co_so_san_xuat if d.bang_co_co_so else co_so_chung,
			nguyen_van=d.nguyen_van,
		)
		for i, d in enumerate(bang, start=1)
	]


def _dong_tu_trang(chi_tiet: ChiTiet) -> tuple[list[DongPhuLuc], bool]:
	"""Các dòng theo văn bản đề nghị. Nhiều chủng loại và nhiều mã cùng lúc thì trang không cho biết
	mã nào của chủng loại nào: mỗi mã giữ cả danh sách chủng loại."""
	chung_loai = [c for c in chi_tiet.chung_loai if _bo_tham_chieu(c)]
	ma = [m for m in chi_tiet.ma if _bo_tham_chieu(m)]
	if ma:
		cap = [("; ".join(chung_loai), m) for m in ma]
	else:
		cap = [(c, "") for c in chung_loai]
	quy_cach = _bo_tham_chieu(chi_tiet.quy_cach)
	co_so = _bo_tham_chieu(chi_tiet.co_so_san_xuat)
	dong = [
		DongPhuLuc(i, chi_tiet.ten, c, m, quy_cach, co_so, " | ".join(filter(None, (chi_tiet.ten, c, m))))
		for i, (c, m) in enumerate(cap, start=1)
	]
	return dong, not (len(ma) > 1 and len(chung_loai) > 1)


def _thieu_tren_trang(chi_tiet: ChiTiet) -> bool:
	gia_tri = [*chi_tiet.chung_loai, *chi_tiet.ma]
	return not gia_tri or any(not _bo_tham_chieu(g) for g in [*gia_tri, chi_tiet.co_so_san_xuat] if g)


def _bo_tham_chieu(chu: str) -> str:
	return "" if la_tham_chieu(chu or "") else chu or ""


def _it_chu(trang: str) -> bool:
	return len(re.sub(r"\s", "", trang)) < KY_TU_TOI_THIEU


def _la_anh_scan(trang: list[str]) -> bool:
	return all(_it_chu(t) for t in trang)


def _han_cua_ket_qua(chi_tiet: ChiTiet, chu: dict[str, list[str] | None]) -> date | None:
	han = {
		h
		for url in _url(chi_tiet, NHAN_KET_QUA)
		for trang in chu.get(url) or []
		if (h := doc_han_tren_giay(trang))
	}
	return han.pop() if len(han) == 1 else None


def doc_han_tren_giay(trang: str) -> date | None:
	"""Ngày sau chữ "đến" của câu "Số lưu hành có hiệu lực từ ngày … đến ngày …". Giấy có khi để trống
	hai chỗ đó và in ngày ở lớp chữ riêng: khi ấy lấy cặp ngày đứng cạnh nhau trên trang. Đọc ra nhiều
	ngày khác nhau thì coi như không đọc được."""
	gon = " ".join(unicodedata.normalize("NFC", trang).split())
	cac_cau = list(CAU_HIEU_LUC.finditer(gon))
	cap = {(c["tu"], c["den"]) for c in cac_cau if c["tu"] or c["den"]}
	if cac_cau and not cap:
		cap = set(re.findall(rf"({NGAY}) ({NGAY})", gon))
	han = {(_ngay(tu), _ngay(den)) for tu, den in cap}
	if len(han) != 1:
		return None
	tu, den = han.pop()
	return den if tu and den and tu < den else None


def _ngay(chu: str | None) -> date | None:
	so = [int(n) for n in re.findall(r"\d+", chu or "")]
	try:
		return date(so[2], so[1], so[0]) if len(so) == 3 else None
	except ValueError:
		return None
