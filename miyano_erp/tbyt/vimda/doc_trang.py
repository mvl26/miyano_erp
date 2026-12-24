"""Đọc các trang của cổng VIMDA đã tải về thành dữ liệu."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

from bs4 import BeautifulSoup
from frappe import _

from miyano_erp.tbyt.vimda.ket_noi import LoiVimda

KHONG_CO_DU_LIEU = "Không có dữ liệu"
THEO_PHU_LUC = "Theo phụ lục"


@dataclass
class DongHoSo:
	so: str
	ma_ho_so: str
	ten: str
	doanh_nghiep: str
	trang_thai: str
	lan_cap_nhat: int
	url_chi_tiet: str
	url_lich_su: str = ""


@dataclass
class TepVimda:
	nhan: str
	url: str


@dataclass
class ChiTiet:
	ten: str
	chung_loai: list[str]
	ma: list[str]
	quy_cach: str
	co_so_san_xuat: str
	chu_so_huu: str
	chu_so_huu_so: str
	loai: str
	ngay_cap: str
	tep: list[TepVimda] = field(default_factory=list)


@dataclass
class HoSo:
	so: str
	tim_thay: bool
	trang_thai: str = ""
	bi_thu_hoi: bool = False
	ma_ho_so: str = ""
	url: str = ""
	chi_tiet: ChiTiet | None = None
	ban_truoc: list[DongHoSo] = field(default_factory=list)
	goi_y: list[DongHoSo] = field(default_factory=list)
	html_chi_tiet: str = ""
	# Số không đủ dạng mới mà trang Thu hồi có dòng khớp một phần: để người xem, không kết luận
	nghi_thu_hoi: bool = False


def doc_danh_sach(html: str) -> list[DongHoSo]:
	"""Bảng ở trang Kết quả dịch vụ công."""
	dong = []
	for o in _dong_bang(html, "Số công bố", 8):
		thong_tin = o[3]
		link = thong_tin.select_one("a[href]")
		lan = re.search(r"Đã cập nhật lần\s*(\d+)", _chu(thong_tin))
		lich_su = o[7].select_one("a.oep-icon-history")
		url_lich_su = lich_su and re.search(r"'(https?://[^']*lichsu\.jsp[^']*)'", lich_su.get("onclick", ""))
		if not link:
			raise _thieu()
		dong.append(
			DongHoSo(
				so=_chu(o[2]),
				ma_ho_so=_chu(o[1]),
				ten=_chu(o[5]),
				doanh_nghiep=_chu(o[4]),
				trang_thai=_chu(o[6]),
				lan_cap_nhat=int(lan.group(1)) if lan else 0,
				url_chi_tiet=link["href"],
				url_lich_su=url_lich_su.group(1) if url_lich_su else "",
			)
		)
	return dong


def doc_thu_hoi(html: str) -> set[str]:
	"""Mã hồ sơ trong bảng Văn bản thu hồi. Bảng này không có cột số lưu hành."""
	return {_chu(o[1]) for o in _dong_bang(html, "Văn bản thu hồi", 5)}


def doc_lich_su(html: str) -> list[DongHoSo]:
	"""Popup lịch sử của một số: mỗi dòng một bản, "Cấp mới" là lần 0."""
	dong = []
	for o in _dong_bang(html, "Lần điều chỉnh", 7):
		link = o[2].select_one("a[href]")
		lan = _chu(o[4])
		if not link:
			raise _thieu()
		dong.append(
			DongHoSo(
				so=_chu(o[1]),
				ma_ho_so=_chu(o[2]),
				ten="",
				doanh_nghiep="",
				trang_thai=_chu(o[5]),
				lan_cap_nhat=int(lan) if lan.isdigit() else 0,
				url_chi_tiet=link["href"],
			)
		)
	return dong


def con_trang_sau(html: str) -> bool:
	"""Thanh phân trang dưới bảng để trống khi kết quả vừa một trang."""
	thanh = _sup(html).select_one(".taglib-page-iterator")
	return bool(thanh and thanh.find(True))


def doc_chi_tiet(html: str) -> ChiTiet:
	"""Trang chi tiết. Ô ghi "Theo phụ lục" giữ nguyên chữ, file phụ lục nằm ở `tep`."""
	trang = _sup(html)
	noi_dung = trang.select_one("#oep-hoso-content")
	o = _cac_o(noi_dung) if noi_dung else {}
	if not o.get("Tên trang thiết bị y tế"):
		raise _thieu()

	def gia_tri(*nhan):
		return next((_gon(o[n]) for n in nhan if o.get(n)), "")

	loai = re.search(r"Loại\s+([ABCD])\b", gia_tri("Loại trang thiết bị y tế"))
	chung_loai = o.get("Chủng loại", "")
	# tách theo dấu phẩy chỉ khi ô không dùng dấu chấm phẩy
	dau_tach = r";" if ";" in chung_loai else r",\s"
	ngay = next(
		(
			re.search(r"\d{2}/\d{2}/\d{4}", _chu(li))
			for li in trang.select("li.services__item")
			if li.a and _chu(li.a) == "Thông tin công bố"
		),
		None,
	)
	return ChiTiet(
		ten=gia_tri("Tên trang thiết bị y tế"),
		chung_loai=_tach(chung_loai, dau_tach),
		ma=_tach(o.get("Mã sản phẩm", ""), r"[;,]"),
		quy_cach=gia_tri("Quy cách đóng gói (nếu có)"),
		co_so_san_xuat=gia_tri("Tên cơ sở sản xuất"),
		chu_so_huu=gia_tri("Tên chủ sở hữu"),
		chu_so_huu_so=gia_tri("Tên cơ sở công bố", "Tên cơ sở đăng ký"),
		loai=loai.group(1) if loai else "",
		ngay_cap=ngay.group() if ngay else "",
		tep=_cac_tep(trang, noi_dung),
	)


def _cac_o(noi_dung) -> dict[str, str]:
	"""Các ô "- Nhãn: <span class=text_value>"; nhãn lặp lại thì lấy ô đầu."""
	o = {}
	for p in noi_dung.find_all("p"):
		gia_tri = p.select_one("span.text_value")
		if gia_tri:
			nhan = re.sub(r"^(-|\d+\.)\s*", "", _chu(p)).split(":")[0].strip()
			o.setdefault(nhan, unicodedata.normalize("NFC", gia_tri.get_text()).strip())
	return o


def _cac_tep(trang, noi_dung) -> list[TepVimda]:
	"""Mỗi địa chỉ một lần. Link nằm trong ô thông tin là phụ lục, dù chữ trên link là gì;
	file đính kèm mang tên nhóm giấy tờ thay vì tên file."""
	nhan_theo_url = {}
	for a in trang.select("li.services__item a[href]"):
		nhan_theo_url.setdefault(a["href"], _chu(a))
	for a in noi_dung.select('a[href*="/documents/"]'):
		o = a.find_parent("p")
		# ô thông tin mở đầu bằng "- "; link hướng dẫn sử dụng, nhãn cũng bọc text_value nhưng không
		if o and _chu(o).startswith("- "):
			nhan_theo_url.setdefault(a["href"], THEO_PHU_LUC)
	for nhom in noi_dung.select("ul#oep-hoso-tailieudinhkem > li"):
		ten_nhom = _gon(next(nhom.stripped_strings, ""))
		for a in nhom.select('a[href*="/documents/"]'):
			nhan_theo_url.setdefault(a["href"], ten_nhom)
	for a in noi_dung.select('a[href*="/documents/"]'):
		nhan_theo_url.setdefault(a["href"], _chu(a))
	return [TepVimda(nhan, url) for url, nhan in nhan_theo_url.items()]


def _dong_bang(html: str, cot_rieng: str, so_cot: int) -> list:
	"""Các dòng dữ liệu của bảng có cột `cot_rieng`. Bảng trống phải kèm đúng câu báo không có
	dữ liệu, riêng popup lịch sử không có câu đó."""
	trang = _sup(html)
	for bang in trang.select("table.oep-table"):
		if cot_rieng not in [_chu(th) for th in bang.find_all("th")]:
			continue
		dong = [tr.find_all("td", recursive=False) for tr in bang.find_all("tr")]
		dong = [o for o in dong if o]
		if any(len(o) != so_cot for o in dong):
			break
		if not dong and not any(_chu(a) == KHONG_CO_DU_LIEU for a in trang.select(".alert")):
			break
		return dong
	raise _thieu()


def _sup(html: str) -> BeautifulSoup:
	return BeautifulSoup(html, "html.parser")


def _gon(chu: str) -> str:
	return " ".join(unicodedata.normalize("NFC", chu).split())


def _chu(the) -> str:
	return _gon(the.get_text(" "))


def _tach(chu: str, dau_tach: str) -> list[str]:
	return [gon for phan in re.split(dau_tach, chu) if (gon := _gon(phan).rstrip("."))]


def _thieu() -> LoiVimda:
	return LoiVimda(_("VIMDA page is missing expected content"))
