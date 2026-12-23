# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Trang và tệp VIMDA GIẢ LẬP cho test (không gọi VIMDA thật).

Cấu trúc HTML chép theo trang thật đã khảo sát 22/12/2026 (bảng `oep-table`, cặp nhãn/`text_value`, mục
"Hồ sơ kèm theo gồm", trang lịch sử, trang thu hồi). Dữ liệu là bịa: tên doanh nghiệp, người, mã đều không có thật.
Trang thật tải về KHÔNG nằm trong git (có dữ liệu cá nhân); test với trang thật đọc từ thư mục ngoài git
(site_config `tbyt_vimda_fixture_dir`) và tự bỏ qua khi không có.
"""

import html as _h
import zlib
from urllib.parse import parse_qs, urlencode, urlparse

G = "https://vimda.moh.gov.vn"
NS = "_vanbancongbo_WAR_trangthietbiyteportlet_"
NST = "_vanbanthuhoi_WAR_trangthietbiyteportlet_"

COT_DS = [
	"STT",
	"Mã hồ sơ",
	"Số công bố",
	"Thông tin hồ sơ",
	"Tên doanh nghiệp/Cá nhân",
	"Tên TBYT",
	"Trạng thái",
	"Văn bản công bố",
]


def url_chi_tiet(ho_so_id, van_ban_id, lan=None):
	q = {
		"p_p_id": "vanbancongbo_WAR_trangthietbiyteportlet",
		"p_p_lifecycle": "0",
		"p_p_state": "normal",
		"p_p_mode": "view",
		NS + "hoSoId": ho_so_id,
		NS + "vanBanId": van_ban_id,
		NS + "doanhNghiepId": "900",
		NS + "jspPage": "/html/ttbyte/portlet/vanbancongbo/xemhoso_tuybien.jsp",
	}
	if lan is not None:
		q[NS + "lanCapNhat"] = str(lan)
	return f"{G}/web/guest/van-ban-cong-bo?" + urlencode(q)


def url_lich_su(van_ban_id):
	q = {
		"p_p_id": "vanbancongbo_WAR_trangthietbiyteportlet",
		"p_p_lifecycle": "0",
		"p_p_state": "pop_up",
		"p_p_mode": "view",
		NS + "vanBanId": van_ban_id,
		NS + "jspPage": "/html/ttbyte/portlet/vanbancongbo/lichsu.jsp",
		NS + "doanhNghiepId": "900",
	}
	return f"{G}/web/guest/van-ban-cong-bo?" + urlencode(q)


def url_tep(ten, file_id):
	return f"/documents/10182/1/{ten}?version=1.0&fileId={file_id}"


def _khung(than: str) -> str:
	return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>VIMDA</title></head><body>
<div id="content"><form id="{NS}fm" name="{NS}fm"></form>{than}</div></body></html>"""


def trang_danh_sach(dong: list, tong_txt: str = "") -> str:
	"""dong: dict(ma_ho_so, so, thu_tuc, ngay, da_cap_nhat, dn, ten, trang_thai, ho_so_id, van_ban_id, tep)."""
	tr = []
	for i, d in enumerate(dong, 1):
		cap_nhat = '<label class="action">Đã cập nhật</label>' if d.get("da_cap_nhat") else ""
		tr.append(f"""<tr><td>{i}</td><td>{d['ma_ho_so']}</td><td>{d['so']}</td>
<td><label><a href="{_h.escape(url_chi_tiet(d['ho_so_id'], d['van_ban_id']))}">{d.get('thu_tuc', 'Công bố tiêu chuẩn áp dụng đối với thiết bị y tế loại B')}</a></label>
<p class="oep-hoso-info">{cap_nhat}<label class="date">Ngày công bố: {d.get('ngay', '01/07/2026')} &nbsp; </label></p></td>
<td>{d.get('dn', 'CÔNG TY TNHH THỬ NGHIỆM')}</td><td><span>{d.get('ten', 'Thiết bị thử')}</span></td>
<td><p>{d.get('trang_thai', 'Còn hiệu lực')}</p></td>
<td><a target="_blank" href="{_h.escape(d['tep'])}" class="oep-icon-download"></a>
<a onclick="javascript:openDialogOEPAdv('xemLichSuPopup', 'Xem lịch sử', '{url_lich_su(d['van_ban_id'])}', '600', '1000');" href="javascript:void(0);" class="oep-icon-history"></a></td></tr>""")
	dau = "".join(f"<th>{c}</th>" for c in COT_DS)
	if not dong:
		return _khung(
			f'<table class="oep-table"><tr>{dau}</tr><tr><td colspan="8">Không có dữ liệu</td></tr></table>'
		)
	return _khung(f'<p>{tong_txt}</p><table class="oep-table"><tr>{dau}</tr>{"".join(tr)}</table>')


def trang_lich_su(so: str, ma_ho_so: str, ban: list) -> str:
	"""ban: list (lan_txt, ho_so_id, van_ban_id, lan_so, tep)."""
	dau = "".join(
		f"<th>{c}</th>"
		for c in [
			"STT",
			"Số văn bản",
			"Mã hồ sơ",
			"Thông tin hồ sơ",
			"Lần điều chỉnh",
			"Trang thái",
			"Thao tác",
		]
	)
	tr = []
	for i, (lan_txt, hs, vb, lan_so, tep) in enumerate(ban, 1):
		tr.append(f"""<tr><td>{i}</td><td>{so}</td><td><a href="{_h.escape(url_chi_tiet(hs, vb, lan_so))}">{ma_ho_so}</a></td>
<td><label>Cấp mới số lưu hành</label></td><td><label>{lan_txt}</label></td><td><label>Đang hiệu lực</label></td>
<td><a class="oep-icon-download" href="{_h.escape(tep)}"></a></td></tr>""")
	return _khung(
		f'<table class="oep-table"><thead><tr>{dau}</tr></thead><tbody>{"".join(tr)}</tbody></table>'
	)


def trang_chi_tiet(
	loai: str,
	chung_loai: str = "Theo phụ lục",
	ma_sp: str = "Theo phụ lục",
	phu_luc_url: str = "",
	ket_qua: list = (),
	kem_theo: list = (),
	ten: str = "Thiết bị thử",
	chu_so_huu: str = "Hãng Thử Nghiệm",
) -> str:
	def gt(nhan, v, url=""):
		if url:
			return f'<p>- {nhan}: <a href="{_h.escape(url)}" class="pdf"><span class="text_value">{v}</span></a></p>'
		return f'<p>- {nhan}: <span class="text_value">{v}</span></p>'

	kq = "".join(
		f'<li class="services__item"><a href="{_h.escape(u)}" class="pdf">{n} </a></li>' for n, u in ket_qua
	)
	kt = "".join(
		f'<ul id="oep-hoso-tailieudinhkem"><li class="fileDinhkem">{n}<ul><ul><li class="fileDinhkem">'
		f'<a class="pdf" href="{_h.escape(u)}">{t}</a></li></ul></ul></li></ul>'
		for n, t, u in kem_theo
	)
	than = f"""<div style="margin:15px 0;">
<p>1. Tên cơ sở công bố: <span class="text_value">CÔNG TY TNHH THỬ NGHIỆM</span></p>
<p>3. Trang thiết bị y tế:</p><div style="padding-left:15px;">
{gt("Tên trang thiết bị y tế", ten)}
{gt("Chủng loại", chung_loai, phu_luc_url if chung_loai == "Theo phụ lục" else "")}
{gt("Mã sản phẩm", ma_sp, phu_luc_url if ma_sp == "Theo phụ lục" else "")}
{gt("Quy cách đóng gói (nếu có)", "Hộp 1 cái")}
{gt("Loại trang thiết bị y tế", "TBYT Loại " + loai)}
{gt("Tên cơ sở sản xuất", "Theo phụ lục" if phu_luc_url else "Nhà máy Thử")}
{gt("Tên chủ sở hữu", chu_so_huu)}
</div></div>
<div><label class="oep-label-bold">Kết quả xử lý hồ sơ</label><ul class="services">{kq}</ul></div>
<div class="maudon"><div class="bold">Hồ sơ kèm theo gồm:{kt}</div></div>"""
	return _khung(than)


def trang_thu_hoi(dong: list, tong_txt: str = "") -> str:
	"""dong: (ma_ho_so, ngay_thu_hoi, dn)."""
	dau = "".join(
		f"<th>{c}</th>" for c in ["STT", "Mã hồ sơ", "Thông tin hồ sơ", "Tên doanh nghiệp", "Văn bản thu hồi"]
	)
	tr = []
	for i, (ma, ngay, dn) in enumerate(dong, 1):
		u = f"{G}/web/guest/van-ban-thu-hoi?" + urlencode(
			{NST + "hoSoId": str(1000 + i), NST + "jspPage": "/x/xemhoso_tuybien.jsp"}
		)
		tr.append(f"""<tr><td>{i}</td><td>{ma}</td><td><a href="{_h.escape(u)}">Công bố tiêu chuẩn áp dụng
<span class="blink-red"> Đã thu hồi</span></a><p class="oep-hoso-info"><label class="date">Ngày thu hồi: {ngay} </label></p></td>
<td>{dn}</td><td><a href="/documents/10182/9/upload_thu_hoi_{i}.pdf?version=1.0&fileId={7000 + i}" class="oep-icon-download"></a></td></tr>""")
	ns_form = f'<form id="{NST}fm"></form>'
	if not dong:
		return _khung(
			ns_form
			+ f'<table class="oep-table"><tr>{dau}</tr><tr><td colspan="5">Không có dữ liệu</td></tr></table>'
		)
	return _khung(ns_form + f'<p>{tong_txt}</p><table class="oep-table"><tr>{dau}</tr>{"".join(tr)}</table>')


TRANG_DANG_NHAP = """<!DOCTYPE html><html><body><div id="content"><form id="_58_fm" action="/c/portal/login">
<input type="text" name="login"><input type="password" name="password"></form></div></body></html>"""
TRANG_CAPTCHA = """<!DOCTYPE html><html><body><div id="content"><div class="g-recaptcha" data-sitekey="x"></div>
Vui lòng xác nhận bạn không phải robot</div></body></html>"""
TRANG_LA = _khung("<div>Trang đang bảo trì</div>")


# --- PDF ---------------------------------------------------------------------------------------------


def _pdf(trang_noi_dung: list) -> bytes:
	"""PDF tối thiểu, mỗi phần tử là nội dung (content stream) một trang, font Helvetica."""
	obj = [
		b"<< /Type /Catalog /Pages 2 0 R >>",
		None,
		b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
	]
	kids = []
	for nd in trang_noi_dung:
		so_stream = len(obj) + 2
		so_trang = len(obj) + 1
		kids.append(so_trang)
		obj.append(
			f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 842 595] /Resources << /Font << /F1 3 0 R >> >> /Contents {so_stream} 0 R >>".encode()
		)
		z = zlib.compress(nd)
		obj.append(
			b"<< /Length " + str(len(z)).encode() + b" /Filter /FlateDecode >>\nstream\n" + z + b"\nendstream"
		)
	obj[1] = f"<< /Type /Pages /Kids [{' '.join(f'{k} 0 R' for k in kids)}] /Count {len(kids)} >>".encode()
	out = bytearray(b"%PDF-1.4\n")
	off = []
	for i, b in enumerate(obj, 1):
		off.append(len(out))
		out += f"{i} 0 obj\n".encode() + b + b"\nendobj\n"
	x = len(out)
	out += f"xref\n0 {len(obj) + 1}\n0000000000 65535 f \n".encode()
	for o in off:
		out += f"{o:010d} 00000 n \n".encode()
	out += f"trailer\n<< /Size {len(obj) + 1} /Root 1 0 R >>\nstartxref\n{x}\n%%EOF\n".encode()
	return bytes(out)


def _chu(x, y, s, co=8):
	import unicodedata

	s = unicodedata.normalize("NFD", s.replace("Đ", "D").replace("đ", "d"))
	s = (
		"".join(c for c in s if unicodedata.category(c) != "Mn")
		.encode("latin-1", "replace")
		.decode("latin-1")
	)
	s = s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
	return f"BT /F1 {co} Tf {x} {y} Td ({s}) Tj ET\n"


def pdf_bang(
	dong: list, tieu_de: str = "PHU LUC: BANG KE CHI TIET TRANG THIET BI Y TE", dau: list | None = None
) -> bytes:
	"""PDF có bảng kẻ ô (pdfplumber đọc được). dong: list 8 ô. Tiêu đề cột không dấu (font chuẩn)."""
	dau = dau or [
		"STT",
		"Ten thiet bi y te",
		"Chung loai",
		"Ma san pham",
		"Quy cach dong goi",
		"Ten co so san xuat",
		"Dia chi co so san xuat",
		"Nuoc san xuat",
	]
	rong = [30, 110, 120, 90, 80, 120, 150, 90]
	x0, y0, cao = 30, 520, 24
	hang = [dau, *dong]
	nd = _chu(30, 560, tieu_de, 11)
	for r, o in enumerate(hang):
		y = y0 - r * cao
		x = x0
		for c, w in enumerate(rong):
			nd += f"{x} {y - cao} {w} {cao} re S\n"
			nd += _chu(x + 2, y - 15, str(o[c]) if c < len(o) else "", 7)
			x += w
	return _pdf([nd.encode("latin-1")])


def pdf_chu(dong_chu: list) -> bytes:
	"""PDF chỉ có chữ, không bảng kẻ ô (để thử đường Claude)."""
	nd = "".join(_chu(40, 560 - i * 14, s, 9) for i, s in enumerate(dong_chu))
	return _pdf([nd.encode("latin-1")])


def pdf_scan() -> bytes:
	"""PDF không có lớp chữ (giả ảnh scan)."""
	return _pdf([b"0.5 g 30 30 780 530 re f\n"])


# --- phiên HTTP giả ------------------------------------------------------------------------------------


class PhanHoiGia:
	def __init__(self, url, ma=200, noi_dung=b"", loai="text/html; charset=utf-8"):
		self.url, self.status_code, self.content = url, ma, noi_dung
		self.headers = {"Content-Type": loai, "Content-Length": str(len(noi_dung))}

	def iter_content(self, n):
		for i in range(0, len(self.content), n):
			yield self.content[i : i + n]

	def close(self):
		pass


class PhienGia:
	"""Thay requests.Session. `bo_dinh_tuyen(url) -> (mã, bytes|str, content-type) | Exception`."""

	def __init__(self, bo_dinh_tuyen):
		self.dt = bo_dinh_tuyen
		self.headers = {}
		self.goi = []

	def get(self, url, **kw):
		assert kw.get("verify") is not False, "không bao giờ tắt kiểm tra SSL"
		self.goi.append(url)
		kq = self.dt(url)
		if isinstance(kq, Exception):
			raise kq
		ma, nd, loai = kq
		if isinstance(nd, str):
			nd = nd.encode("utf-8")
		return PhanHoiGia(url, ma, nd, loai)


def tham_so(url: str) -> dict:
	q = parse_qs(urlparse(url).query)
	return {k.split("_WAR_trangthietbiyteportlet_")[-1]: v[0] for k, v in q.items()}


class GioGia:
	"""Đồng hồ giả: ngủ là cộng giờ, không chờ thật."""

	def __init__(self):
		self.t = 1000.0
		self.ngu_list = []

	def ngu(self, s):
		self.ngu_list.append(s)
		self.t += s

	def gio(self):
		return self.t
