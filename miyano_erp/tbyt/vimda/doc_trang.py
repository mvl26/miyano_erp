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
CHU_LINK_CHUNG = "File đã tải lên"  # cổng hiện chữ này thay cho tên tệp
DA_THU_HOI = "Đã thu hồi"
# Tiêu đề cột đúng như trên cổng. Ô được đọc theo vị trí nên lệch một chữ, một chỗ là dừng.
COT_KET_QUA = (
	"STT",
	"Mã hồ sơ",
	"Số công bố",
	"Thông tin hồ sơ",
	"Tên doanh nghiệp/Cá nhân",
	"Tên TBYT",
	"Trạng thái",
	"Văn bản công bố",
)
COT_THU_HOI = ("STT", "Mã hồ sơ", "Thông tin hồ sơ", "Tên doanh nghiệp", "Văn bản thu hồi")
COT_LICH_SU = (
	"STT",
	"Số văn bản",
	"Mã hồ sơ",
	"Thông tin hồ sơ",
	"Lần điều chỉnh",
	"Trang thái",  # cổng viết thiếu dấu
	"Thao tác",
)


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
	# Tên tệp người nộp đặt ("FSC.pdf"), chỉ có ở tệp đính kèm và khi cổng hiện nó
	ten: str = ""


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
	# Trang Thu hồi có dòng nhưng chưa đủ chắc để kết luận: để người xem
	nghi_thu_hoi: bool = False
	# URL các tệp đã lưu vào hệ thống, do `luu_ho_so.luu_tep` ghi
	tep_da_luu: set[str] = field(default_factory=set)
	# Của `ban_truoc`, khoá là `url_chi_tiet`: trang vừa tải; {"tep", "sha256"} của trang đã lưu,
	# do `luu_ho_so.luu_ban_truoc` ghi
	html_ban_truoc: dict[str, str] = field(default_factory=dict)
	ban_truoc_da_luu: dict[str, dict] = field(default_factory=dict)
	# Các hồ sơ khác mang cùng số này: cổng có khi cấp một số cho hai công ty
	ho_so_khac: list[HoSo] = field(default_factory=list)
	# Trang chi tiết không lưu được làm bằng chứng
	khong_luu_duoc_trang: bool = False

	@property
	def cac_ma(self) -> set[str]:
		"""Mã của hồ sơ này qua mọi lần cập nhật: cổng có khi cấp mã mới cho bản cập nhật."""
		return {self.ma_ho_so, *(ban.ma_ho_so for ban in self.ban_truoc)}

	def __repr__(self) -> str:
		"""Không có trang thô: Error Log ghi cả biến cục bộ, mà trang có dữ liệu cá nhân.

		Phải viết tay: bộ in biến của Error Log bỏ qua `__repr__` tự sinh và `field(repr=False)`.
		"""
		return f"HoSo(so={self.so!r}, ma_ho_so={self.ma_ho_so!r}, trang_thai={self.trang_thai!r})"


def doc_danh_sach(html: str) -> list[DongHoSo]:
	"""Bảng ở trang Kết quả dịch vụ công."""
	dong = []
	for o in _dong_bang(html, COT_KET_QUA):
		# Trạng thái trống cũng là trang hỏng: hiểu thành "không còn hiệu lực" là tắt mua bán oan
		if not (_chu(o[1]) and _chu(o[2]) and _chu(o[6])):
			raise _thieu()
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
	con_trang_sau(html)  # thanh phân trang hỏng cũng là trang hỏng, để được tải lại
	return dong


def doc_thu_hoi(html: str) -> set[str]:
	"""Mã hồ sơ đã thu hồi trong bảng Văn bản thu hồi."""
	return {ma for ma, da_thu_hoi in doc_dong_thu_hoi(html).items() if da_thu_hoi}


def doc_dong_thu_hoi(html: str) -> dict[str, bool]:
	"""Mã hồ sơ của mọi dòng, kèm dòng đó có ghi "Đã thu hồi" không. Bảng không có cột số."""
	dong = {}
	for o in _dong_bang(html, COT_THU_HOI):
		ma = _chu(o[1])
		if not ma:
			raise _thieu()
		dong[ma] = dong.get(ma, False) or DA_THU_HOI in _chu(o[2])
	con_trang_sau(html)
	return dong


def doc_lich_su(html: str) -> list[DongHoSo]:
	"""Popup lịch sử của một số: mỗi dòng một bản, "Cấp mới" là lần 0."""
	dong = []
	for o in _dong_bang(html, COT_LICH_SU):
		link = o[2].select_one("a[href]")
		lan = _chu(o[4])
		if not link or not (lan.isdigit() or lan == "Cấp mới"):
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
	"""Thanh phân trang ghi "x của y" trang, để trống khi ít dòng. Bảng có dòng mà không có thanh,
	hoặc thanh có nội dung nhưng không đọc được số trang, thì không biết còn trang hay không."""
	trang = _sup(html)
	thanh = trang.select_one(".taglib-page-iterator")
	if not thanh:
		if trang.select_one("table.oep-table tr > td"):
			raise _thieu()
		return False
	if not thanh.find(True) and not _chu(thanh):
		return False
	so_trang = re.search(r"(\d[\d.,]*) của (\d[\d.,]*)", _chu(thanh))
	if not so_trang:
		raise _thieu()
	hien_tai, tong = (int(re.sub(r"\D", "", so)) for so in so_trang.groups())
	return hien_tai < tong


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


def doc_tep_ban_luu(html: str) -> list[TepVimda]:
	"""Các tệp trong bản lưu của trang chi tiết (`loc_trang` đã bỏ mọi class, id), như `doc_chi_tiet` đọc."""
	trang = _sup(html)
	danh_sach = trang.find("ul")  # `loc_trang` luôn để các kết quả dịch vụ công ở danh sách đầu tiên
	theo_url = {}
	for a in trang.select('a[href*="/documents/"]'):
		muc = a.find_parents("li")
		o = a.find_parent("p")
		if danh_sach in a.parents:
			tep = TepVimda(_chu(a), a["href"])
		elif o and _chu(o).startswith("- "):
			tep = TepVimda(THEO_PHU_LUC, a["href"])
		elif muc:
			tep = TepVimda(_gon(next(muc[-1].stripped_strings, "")), a["href"], _ten_tep(a))
		else:
			tep = TepVimda(_chu(a), a["href"])
		theo_url.setdefault(tep.url, tep)
	return list(theo_url.values())


def _cac_tep(trang, noi_dung) -> list[TepVimda]:
	"""Mỗi địa chỉ một lần. Link nằm trong ô thông tin là phụ lục, dù chữ trên link là gì;
	file đính kèm mang tên nhóm giấy tờ, tên file để riêng ở `ten`."""
	theo_url = {}

	def them(a, nhan: str, ten: str = "") -> None:
		theo_url.setdefault(a["href"], TepVimda(nhan, a["href"], ten))

	for a in trang.select("li.services__item a[href]"):
		them(a, _chu(a))
	for a in noi_dung.select('a[href*="/documents/"]'):
		o = a.find_parent("p")
		# ô thông tin mở đầu bằng "- "; link hướng dẫn sử dụng, nhãn cũng bọc text_value nhưng không
		if o and _chu(o).startswith("- "):
			them(a, THEO_PHU_LUC)
	for nhom in noi_dung.select("ul#oep-hoso-tailieudinhkem > li"):
		ten_nhom = _gon(next(nhom.stripped_strings, ""))
		for a in nhom.select('a[href*="/documents/"]'):
			them(a, ten_nhom, _ten_tep(a))
	for a in noi_dung.select('a[href*="/documents/"]'):
		them(a, _chu(a))
	return list(theo_url.values())


def _ten_tep(a) -> str:
	ten = _chu(a)
	return "" if ten == CHU_LINK_CHUNG else ten


def _dong_bang(html: str, cot: tuple[str, ...]) -> list:
	"""Các dòng dữ liệu của bảng có đúng các cột `cot`. Bảng trống phải kèm đúng câu báo không có
	dữ liệu, riêng popup lịch sử không có câu đó."""
	trang = _sup(html)
	for bang in trang.select("table.oep-table"):
		if tuple(_chu(th) for th in bang.find_all("th")) != cot:
			continue
		dong = [tr.find_all("td", recursive=False) for tr in bang.find_all("tr")]
		dong = [o for o in dong if o]
		if any(len(o) != len(cot) for o in dong):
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
