# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Bản tải trang chi tiết VIMDA để lưu làm bằng chứng: không dữ liệu cá nhân, không mã chạy được.

Trang của cổng ghi cả họ tên, số giấy tờ, điện thoại, email của người đại diện
(docs/tbyt/ket-qua-ban-thu-vimda.md mục 8). Bản lưu giữ chữ và link tệp của hồ sơ; khối người đại diện
và phần ký tên bỏ cả khối, kể cả nhãn chưa biết. Chỗ khác lọc theo nhãn ô, rồi quét chữ còn lại.
"""

import re
import unicodedata
from collections.abc import Iterator

from bs4 import BeautifulSoup, Tag
from bs4.element import NavigableString, PreformattedString
from frappe import _
from frappe.utils import escape_html

from miyano_erp.tbyt.vimda.ket_noi import CONG, LoiVimda

DA_BO = "[đã lược bỏ]"

NHAN_CA_NHAN = re.compile(
	r"(?<!\w)(họ\s*(và\s*)?tên|người (đại diện|liên hệ|phụ trách)|ngày sinh"
	r"|(số\s*)?(cmnd|cmt|cccd|chứng minh (nhân dân|thư)|căn cước|định danh cá nhân|hộ chiếu|passport)"
	r"|ngày cấp|nơi cấp|(số\s*)?(điện thoại|đt|sđt)|di động|hotline|tel|phone|mobile|fax|e-?mail"
	r"|thư điện tử)(?!\w)",
	re.IGNORECASE,
)
MUC = re.compile(r"\d{1,2}\s*[.)]\s")
MUC_DAI_DIEN = re.compile(r"\d{1,2}\s*[.)]\s*người đại diện", re.IGNORECASE)
KY_TEN = re.compile(r"người đại diện|ký tên", re.IGNORECASE)

EMAIL = re.compile(r"[\w.+%-]+@[\w-]+(?:\.[\w-]+)+")
# Số điện thoại, hoặc 12 chữ số của CCCD.
DAY_SO = re.compile(r"(?<![\w.+])(?:(?:\+?84|0)[\s.\-]?\d(?:[\s.\-]?\d){7,9}|\d{12})(?!\w)")
# Mã số thuế và mã hàng có thể trông như số điện thoại: các ô này chỉ lọc email.
O_CO_MA_SO = re.compile(r"-\s|.*mã số thuế", re.IGNORECASE)

BO_HAN = "script, style, noscript, template, head, title, iframe, object, embed, svg, img, input, button, select, textarea"
KHOI = {"html", "body", "form", "section", "center", "div", "p", "table", "thead", "tbody", "tr", "td", "th"}
KHOI |= {"ul", "ol", "li", "hr", "h1", "h2", "h3", "h4", "h5", "h6"}
THE_GIU = KHOI - {"html", "body", "form", "section", "center"} | {"span", "b", "strong", "i", "em", "br", "a"}

KIEU = "body{font-family:serif;max-width:60em;margin:2em auto}td{vertical-align:top}"


def loc_trang(html: str, so: str, ma_ho_so: str, url: str) -> str:
	"""Trang HTML mới dựng từ phần hồ sơ của trang chi tiết. Cùng hồ sơ thì ra cùng nội dung."""
	trang = BeautifulSoup(html, "html.parser")
	noi_dung = trang.select_one("#oep-hoso-content")
	if not noi_dung:
		raise LoiVimda(_("VIMDA page is missing expected content"))

	goc = BeautifulSoup("<div><ul></ul></div>", "html.parser").div
	for ket_qua in trang.select("li.services__item"):
		goc.ul.append(ket_qua.extract())
	goc.append(noi_dung.extract())

	for the in goc.select(BO_HAN):
		the.decompose()
	for chu in goc.find_all(string=lambda s: isinstance(s, PreformattedString)):
		chu.extract()  # chú thích HTML
	_bo_nguoi_dai_dien(goc)
	_bo_ky_ten(goc)
	for cum in list(_cac_cum(goc)):
		_loc_cum(cum)
	_chi_giu_the_an_toan(goc)

	dau_trang = "".join(
		f"<p>{nhan}: {escape_html(gia_tri)}</p>"
		for nhan, gia_tri in (("Số lưu hành", so), ("Mã hồ sơ", ma_ho_so), ("Nguồn", url))
		if gia_tri
	)
	return (
		'<!DOCTYPE html>\n<html lang="vi"><head><meta charset="utf-8">'
		f"<title>{escape_html(so)}</title><style>{KIEU}</style></head>\n"
		f"<body>{dau_trang}<p>Bản lưu từ VIMDA, đã lược bỏ dữ liệu cá nhân.</p><hr>\n{goc}</body></html>\n"
	)


def _bo_nguoi_dai_dien(goc: Tag) -> None:
	"""Bỏ cả mục người đại diện, tới đầu mục đánh số kế tiếp: nhãn lạ trong đó cũng không lọt."""
	for dau_muc in [t for t in goc.find_all(KHOI) if MUC_DAI_DIEN.match(_chu(t)) and not t.find(KHOI)]:
		for sau in list(dau_muc.next_siblings):
			if MUC.match(_chu(sau)):
				break
			sau.extract()
		dau_muc.string = f"{MUC.match(_chu(dau_muc)).group()}Người đại diện hợp pháp: {DA_BO}"


def _bo_ky_ten(goc: Tag) -> None:
	"""Bỏ phần ký tên cuối văn bản và mọi thứ đi sau trong cùng khối."""
	for the in goc.select(".kyten"):
		the.decompose()
	for the in [t for t in goc.find_all(KHOI) if KY_TEN.match(_chu(t)) and not t.find(KHOI)]:
		khoi = the.find_parent("table") or the
		for sau in list(khoi.next_siblings):
			sau.extract()
		khoi.extract()


def _cac_cum(goc: Tag) -> Iterator[list]:
	"""Các đoạn chữ liền nhau, không bị thẻ khối ngắt. Mỗi đoạn là một ô "Nhãn: giá trị"."""
	for the in [goc, *goc.find_all(True)]:
		if the is not goc and not _la_khoi(the):
			continue
		cum = []
		for con in the.children:
			if _la_khoi(con):
				yield cum
				cum = []
			else:
				cum.append(con)
		yield cum


def _la_khoi(nut) -> bool:
	return isinstance(nut, Tag) and (nut.name in KHOI or nut.find(KHOI) is not None)


def _loc_cum(cum: list) -> None:
	"""Từ nhãn cá nhân đầu tiên trở đi chỉ giữ chữ của nhãn; phần còn lại quét email, dãy số."""
	manh = []
	for nut in cum:
		manh += nut.find_all(string=True) if isinstance(nut, Tag) else [nut]
	ca_cum = _gon(" ".join(manh))
	for i, chu in enumerate(manh):
		nhan = None if _la_gia_tri(chu) else NHAN_CA_NHAN.search(_gon(chu))
		if not nhan:
			continue
		o = chu.find_parent(["td", "th"])
		if o and not _gon(chu)[nhan.end() :].strip(" :") and not "".join(manh[i + 1 :]).strip():
			_xoa_o_ben_canh(o)
		chu.replace_with(f"{_gon(chu)[: nhan.end()]}: {DA_BO}")
		for sau in manh[i + 1 :]:
			sau.extract()
		manh = manh[:i]
		break
	for chu in manh:
		moi = EMAIL.sub(DA_BO, chu)
		if not O_CO_MA_SO.match(ca_cum):
			moi = DAY_SO.sub(DA_BO, moi)
		if moi != chu:
			chu.replace_with(moi)


def _la_gia_tri(chu: NavigableString) -> bool:
	"""Chữ trong `text_value` là giá trị, trừ khi cổng để cả nhãn vào đó ("Fax:")."""
	return bool(chu.find_parent(class_="text_value") or chu.find_parent("a")) and not _gon(chu).endswith(":")


def _xoa_o_ben_canh(o: Tag) -> None:
	ben_canh = o.find_next_sibling(["td", "th"])
	if ben_canh:
		ben_canh.string = DA_BO


def _chi_giu_the_an_toan(goc: Tag) -> None:
	"""Bỏ mọi thuộc tính, trừ link tới tệp của cổng; thẻ ngoài danh sách chỉ còn chữ."""
	for the in goc.find_all(True):
		link = the.get("href", "") if the.name == "a" else ""
		the.attrs = {}
		if link.removeprefix(CONG).startswith("/documents/"):
			the["href"] = CONG + link.removeprefix(CONG)
		if the.name not in THE_GIU:
			the.unwrap()
	goc.attrs = {}


def _chu(nut) -> str:
	return _gon(nut.get_text(" ") if isinstance(nut, Tag) else str(nut))


def _gon(chu: str) -> str:
	return " ".join(unicodedata.normalize("NFC", chu).split())
