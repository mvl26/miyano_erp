# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Đọc các trang VIMDA (cấu trúc khảo sát 22/12/2026). Nội dung trang chỉ là dữ liệu.

Trang thiếu bảng, thiếu cột bắt buộc hoặc lạ cấu trúc thì ném `DuLieuThieu`: lượt tra ghi "Dữ liệu thiếu" và không
kết luận gì về số (prompt: VIMDA đổi giao diện hoặc trả dữ liệu thiếu thì không đổi trạng thái).
"""

import re
from dataclasses import dataclass, field
from urllib.parse import parse_qs, urljoin, urlparse

from bs4 import BeautifulSoup

GOC = "https://vimda.moh.gov.vn"
NS_CONG_BO = "_vanbancongbo_WAR_trangthietbiyteportlet_"
NS_THU_HOI = "_vanbanthuhoi_WAR_trangthietbiyteportlet_"

COT_CONG_BO = [
	"STT",
	"Mã hồ sơ",
	"Số công bố",
	"Thông tin hồ sơ",
	"Tên doanh nghiệp/Cá nhân",
	"Tên TBYT",
	"Trạng thái",
	"Văn bản công bố",
]
COT_THU_HOI = ["STT", "Mã hồ sơ", "Thông tin hồ sơ", "Tên doanh nghiệp", "Văn bản thu hồi"]
COT_LICH_SU = ["STT", "Số văn bản", "Mã hồ sơ", "Thông tin hồ sơ", "Lần điều chỉnh", "Trang thái", "Thao tác"]

_RE_TONG = re.compile(r"of\s+([\d.]+)\s+kết quả|Hiển thị\s+([\d.]+)\s+kết quả")
_RE_NGAY_CONG_BO = re.compile(r"Ngày công bố:\s*(\d{2}/\d{2}/\d{4})")
_RE_NGAY_THU_HOI = re.compile(r"Ngày thu hồi:\s*(\d{2}/\d{2}/\d{4})")
_RE_LOAI = re.compile(r"Loại\s+([ABCD])\b")
_RE_CHAN = re.compile(
	r"captcha|recaptcha|hcaptcha|/c/portal/login|Bạn cần đăng nhập|Access Denied|Request blocked", re.I
)


class DuLieuThieu(Exception):
	"""Trang không đúng cấu trúc đã biết."""


@dataclass
class DongCongBo:
	ma_ho_so: str
	so: str
	thu_tuc: str
	ngay_cong_bo: str
	da_cap_nhat: bool
	doanh_nghiep: str
	ten_tbyt: str
	trang_thai: str
	url_chi_tiet: str
	ho_so_id: str
	van_ban_id: str
	doanh_nghiep_id: str
	url_tep: str
	url_lich_su: str


@dataclass
class DanhSach:
	tong: int | None
	dong: list
	khong_co_du_lieu: bool


@dataclass
class BanCapNhat:
	lan: str  # "Cấp mới" hoặc "1", "2"…
	so: str
	ma_ho_so: str
	trang_thai: str
	url_chi_tiet: str
	url_tep: str

	@property
	def thu_tu(self) -> int:
		return int(self.lan) if self.lan.isdigit() else 0


@dataclass
class TepKem:
	nhan: str
	ten: str
	url: str


@dataclass
class ChiTiet:
	truong: dict
	loai: str  # A, B, C, D hoặc ""
	ten_tbyt: str
	chung_loai: str
	ma_san_pham: str
	quy_cach: str
	co_so_san_xuat: str
	dia_chi_san_xuat: str
	chu_so_huu: str
	dia_chi_chu_so_huu: str
	co_so_dang_ky: str
	theo_phu_luc: bool
	tep_phu_luc: list = field(default_factory=list)
	tep_ket_qua: list = field(default_factory=list)
	ho_so_kem_theo: list = field(default_factory=list)
	chung_loai_rieng: list = field(default_factory=list)


@dataclass
class DongThuHoi:
	ma_ho_so: str
	thu_tuc: str
	ngay_thu_hoi: str
	doanh_nghiep: str
	url_chi_tiet: str
	url_tep: str


def bi_chan(html: str) -> bool:
	"""Trang CAPTCHA, đăng nhập hay chặn: dừng lượt, không tìm cách vượt."""
	if not html:
		return False
	s = BeautifulSoup(html, "html.parser")
	if s.find("form", attrs={"id": re.compile("login", re.I)}) or s.find("input", attrs={"type": "password"}):
		return True
	noi_dung = s.find(id="content") or s
	return bool(_RE_CHAN.search(str(noi_dung)))


def _txt(el) -> str:
	return re.sub(r"\s+", " ", el.get_text(" ", strip=True)).strip() if el else ""


def _url(href: str) -> str:
	return urljoin(GOC, (href or "").replace("&amp;", "&"))


def _tham_so(url: str, ns: str, ten: str) -> str:
	return (parse_qs(urlparse(url).query).get(ns + ten) or [""])[0]


def _bang(s, cot_mong_doi: list):
	t = s.find("table", class_="oep-table")
	if t is None:
		return None
	dau = [_txt(c) for c in t.find("tr").find_all(["th", "td"])]
	if dau != cot_mong_doi:
		raise DuLieuThieu(f"cột bảng khác: {dau}")
	return t


def _tong(html: str) -> int | None:
	m = _RE_TONG.search(html)
	if not m:
		return None
	return int((m.group(1) or m.group(2)).replace(".", ""))


def doc_danh_sach(html: str) -> DanhSach:
	s = BeautifulSoup(html, "html.parser")
	t = _bang(s, COT_CONG_BO)
	if t is None:
		if "Không có dữ liệu" in html and s.find("form", attrs={"id": NS_CONG_BO + "fm"}):
			return DanhSach(0, [], True)
		raise DuLieuThieu("không có bảng kết quả")
	dong = []
	for tr in t.find_all("tr")[1:]:
		td = tr.find_all("td")
		if len(td) != len(COT_CONG_BO):
			if len(td) == 1 and "Không có dữ liệu" in _txt(td[0]):
				return DanhSach(0, [], True)
			raise DuLieuThieu(f"dòng có {len(td)} ô")
		chi_tiet = next((a["href"] for a in td[3].find_all("a", href=True) if "hoSoId=" in a["href"]), "")
		tep = next((a["href"] for a in tr.find_all("a", href=True) if "/documents/" in a["href"]), "")
		lich_su = ""
		for a in tr.find_all("a", onclick=True):
			if m := re.search(r"'(https?://[^']*lichsu\.jsp[^']*)'", a["onclick"]):
				lich_su = m.group(1)
		thong_tin = _txt(td[3])
		ngay = _RE_NGAY_CONG_BO.search(thong_tin)
		url_ct = _url(chi_tiet) if chi_tiet else ""
		dong.append(
			DongCongBo(
				ma_ho_so=_txt(td[1]),
				so=_txt(td[2]),
				thu_tuc=thong_tin.split(" Ngày công bố:")[0].strip(),
				ngay_cong_bo=ngay.group(1) if ngay else "",
				da_cap_nhat="Đã cập nhật" in thong_tin,
				doanh_nghiep=_txt(td[4]),
				ten_tbyt=_txt(td[5]),
				trang_thai=_txt(td[6]),
				url_chi_tiet=url_ct,
				ho_so_id=_tham_so(url_ct, NS_CONG_BO, "hoSoId"),
				van_ban_id=_tham_so(url_ct, NS_CONG_BO, "vanBanId"),
				doanh_nghiep_id=_tham_so(url_ct, NS_CONG_BO, "doanhNghiepId"),
				url_tep=_url(tep) if tep else "",
				url_lich_su=_url(lich_su) if lich_su else "",
			)
		)
	tong = _tong(html)
	return DanhSach(len(dong) if tong is None else tong, dong, not dong)


def doc_lich_su(html: str) -> list:
	s = BeautifulSoup(html, "html.parser")
	t = _bang(s, COT_LICH_SU)
	if t is None:
		raise DuLieuThieu("không có bảng lịch sử")
	ban = []
	for tr in t.find_all("tr")[1:]:
		td = tr.find_all("td")
		if len(td) != len(COT_LICH_SU):
			raise DuLieuThieu(f"dòng lịch sử có {len(td)} ô")
		ct = next((a["href"] for a in tr.find_all("a", href=True) if "hoSoId=" in a["href"]), "")
		tep = next((a["href"] for a in tr.find_all("a", href=True) if "/documents/" in a["href"]), "")
		ban.append(
			BanCapNhat(
				_txt(td[4]),
				_txt(td[1]),
				_txt(td[2]),
				_txt(td[5]),
				_url(ct) if ct else "",
				_url(tep) if tep else "",
			)
		)
	if not ban:
		raise DuLieuThieu("lịch sử rỗng")
	return ban


def ban_moi_nhat(ban: list) -> BanCapNhat:
	return max(ban, key=lambda b: b.thu_tu)


def _cap_nhan_gia_tri(s):
	"""Các cặp (nhãn, giá trị) dạng <p>Nhãn: <span class="text_value">giá trị</span></p>, theo thứ tự trên trang."""
	cap = []
	for p in s.find_all("p"):
		sp = p.find_all("span", class_="text_value")
		if not sp:
			continue
		nhan = re.sub(r"\s+", " ", "".join(p.find_all(string=True, recursive=False))).strip()
		cap.append((nhan.lstrip("- ").rstrip(":").strip(), " | ".join(_txt(x) for x in sp).strip(" |"), p))
	return cap


def doc_chi_tiet(html: str) -> ChiTiet:
	s = BeautifulSoup(html, "html.parser")
	if not s.find(string=lambda t: t and "Tên trang thiết bị y tế" in t):
		raise DuLieuThieu("trang chi tiết không có mục Tên trang thiết bị y tế")
	cap = _cap_nhan_gia_tri(s)
	truong = {}
	chung_loai_rieng = []
	for nhan, gia_tri, _p in cap:
		if nhan == "Tên chủng loại trang thiết bị y tế":
			chung_loai_rieng.append(gia_tri)
			continue
		truong.setdefault(nhan, gia_tri)

	def lay(*nhan):
		return next((truong[n] for n in nhan if truong.get(n)), "")

	loai_txt = lay("Loại trang thiết bị y tế")
	m = _RE_LOAI.search(loai_txt)
	theo_phu_luc = any(
		"Theo phụ lục" in (truong.get(n) or "") for n in ("Chủng loại", "Mã sản phẩm", "Tên cơ sở sản xuất")
	)
	tep_phu_luc, tep_ket_qua = [], []
	for a in s.find_all("a", href=True):
		h, nhan = a["href"], _txt(a)
		if "/documents/" not in h:
			continue
		if "PHU_LUC" in h or nhan == "Theo phụ lục":
			if _url(h) not in [t.url for t in tep_phu_luc]:
				tep_phu_luc.append(TepKem("Theo phụ lục", h.rsplit("/", 1)[-1].split("?")[0], _url(h)))
		elif nhan.startswith("Thông tin công bố"):
			tep_ket_qua.append(TepKem(nhan, h.rsplit("/", 1)[-1].split("?")[0], _url(h)))
	ho_so = []
	for ul in s.find_all("ul", id="oep-hoso-tailieudinhkem"):
		for li in ul.find_all("li", class_="fileDinhkem", recursive=False):
			nhan = re.sub(r"\s+", " ", "".join(li.find_all(string=True, recursive=False))).strip()
			for a in li.find_all("a", href=True):
				ho_so.append(TepKem(nhan, _txt(a), _url(a["href"])))
	return ChiTiet(
		truong=truong,
		loai=m.group(1) if m else "",
		ten_tbyt=lay("Tên trang thiết bị y tế"),
		chung_loai=lay("Chủng loại"),
		ma_san_pham=lay("Mã sản phẩm"),
		quy_cach=lay("Quy cách đóng gói (nếu có)", "Quy cách đóng gói"),
		co_so_san_xuat=lay("Tên cơ sở sản xuất"),
		dia_chi_san_xuat=lay("Địa chỉ cơ sở sản xuất"),
		chu_so_huu=lay("Tên chủ sở hữu"),
		dia_chi_chu_so_huu=lay("Địa chỉ chủ sở hữu"),
		co_so_dang_ky=lay("1. Tên cơ sở công bố", "1. Tên cơ sở đăng ký"),
		theo_phu_luc=theo_phu_luc,
		tep_phu_luc=tep_phu_luc,
		tep_ket_qua=tep_ket_qua,
		ho_so_kem_theo=ho_so,
		chung_loai_rieng=chung_loai_rieng,
	)


def doc_thu_hoi(html: str) -> DanhSach:
	s = BeautifulSoup(html, "html.parser")
	t = _bang(s, COT_THU_HOI)
	if t is None:
		if "Không có dữ liệu" in html and s.find("form", attrs={"id": NS_THU_HOI + "fm"}):
			return DanhSach(0, [], True)
		raise DuLieuThieu("không có bảng thu hồi")
	dong = []
	for tr in t.find_all("tr")[1:]:
		td = tr.find_all("td")
		if len(td) != len(COT_THU_HOI):
			if len(td) == 1 and "Không có dữ liệu" in _txt(td[0]):
				return DanhSach(0, [], True)
			raise DuLieuThieu(f"dòng thu hồi có {len(td)} ô")
		thong_tin = _txt(td[2])
		ngay = _RE_NGAY_THU_HOI.search(thong_tin)
		ct = next(
			(
				a["href"]
				for a in tr.find_all("a", href=True)
				if "hoSoId=" in a["href"] or "xem-ho-so" in a["href"]
			),
			"",
		)
		tep = next((a["href"] for a in tr.find_all("a", href=True) if "/documents/" in a["href"]), "")
		dong.append(
			DongThuHoi(
				ma_ho_so=_txt(td[1]),
				thu_tuc=thong_tin.split(" Đã thu hồi")[0].strip(),
				ngay_thu_hoi=ngay.group(1) if ngay else "",
				doanh_nghiep=_txt(td[3]),
				url_chi_tiet=_url(ct) if ct else "",
				url_tep=_url(tep) if tep else "",
			)
		)
	tong = _tong(html)
	return DanhSach(len(dong) if tong is None else tong, dong, not dong)
