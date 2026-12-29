"""Đọc bảng kê thiết bị từ chữ PDF trích ở chế độ giữ cột (`extraction_mode="layout"`).

Chế độ này đặt chữ gần đúng vị trí trên giấy nhưng không cho biết đường kẻ, nên cột suy từ tiêu đề và
dòng suy từ số thứ tự. Chỗ suy không chắc thì `chac = False`: người gọi báo cần đọc file gốc."""

from __future__ import annotations

import re
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from itertools import pairwise

STT, TEN, CHUNG_LOAI, MA, QUY_CACH, CO_SO = "stt", "ten", "chung_loai", "ma", "quy_cach", "co_so"
# BO: cột hiểu được nhưng không dùng; LA: cột không hiểu tiêu đề
BO, LA = "bo", "la"
COT_GIU = (TEN, CHUNG_LOAI, MA, QUY_CACH, CO_SO)
COT_QUAN_TRONG = (CHUNG_LOAI, MA, CO_SO)

# Các cụm chữ của dòng tiêu đề, đã bỏ dấu và khoảng trắng. Tiêu đề ngắt dòng tuỳ ý, nên một mẩu chữ là
# tiêu đề khi nó nằm trong một cụm.
CUM_TIEU_DE = (
	"stt",
	"sothutu",
	"sott",
	"tentrangthietbiyte",
	"tensanpham",
	"donvitinh",
	"soluong",
	"chungloaisanpham",
	"chungloai/masanpham",
	"kyhieu/model",
	"masanpham(neuco)",
	"mahanghoa/catalogue/refcode",
	"mahieu",
	"masotrangthietbiyte",
	"partnumber",
	"itemno.",
	"cat.no.",
	"quycachdonggoi(neuco)",
	"tencososanxuat/hang,nuocsanxuat",
	"ten,diachicososanxuat",
	"cososanxuat/chusohuu",
	"hangsanxuat",
	"nhasanxuat",
	"nhamaysanxuat",
	"noisanxuat",
	"tendonvisanxuat",
	"manufacturer",
	"xuatxu",
	"diachicososanxuat",
	"tencosochusohuu/hang,nuocchusohuu",
	"diachichusohuu",
	"tencosobaohanh",
	"diachicosobaohanh",
	"ghichu",
)
TEN_STT = ("stt", "tt", "sott", "sothutu")
MAU_CO_SO = re.compile(
	r"(?<!diachi)(coso|congty|donvi|hang|nhamay|nha|noi)([,/]|va)?(nuoc)?(sanxuat|sx)|manufacturer"
	r"|diachi.*ten.*sanxuat|^ten.*diachi.*sanxuat"
)
# các cụm của cột cố ý bỏ; bỏ chúng đi mà tiêu đề còn chữ của cột cần đọc thì là cột không rõ
MAU_BO = re.compile(
	r"(hang[,/]?)?(nuoc)?chusohuu|(diachi)(coso|congty|hang|nhamay|nha|noi|donvi)?(sanxuat|baohanh)?|baohanh"
	r"|nuocsanxuat|xuatxu|quocgia|donvi(tinh)?|\bdvt|soluong|ghichu|phanloai|tenthuongmai|mucdich|tieuchuan"
	r"|handung|hansudung|ma(hs|so(hs|thue)|gmdn)(?!\w*sanpham)|globalmedical.*"
)
MAU_VAI = (
	(
		MA,
		r"(^|\W|cac)ma(sanpham|hang|hieu|so|sp|vattu|thietbi|trangthietbi|code|ref|catalog|\W|$)|masanpham"
		r"|(^|\W)ref|catalog|(^|\W)cat\.|catno|^(product)?code|part(no|number)|item(no|number|code)",
	),
	(CHUNG_LOAI, r"chungloai|model|kyhieu"),
	(QUY_CACH, r"quycach|donggoi"),
	(TEN, r"ten(trang)?thietbi|tensanpham|tenhang(?!san|sx)"),
)
# chữ sau bảng, xét ở đầu một mẩu chữ
HET_BANG = re.compile(
	r"\W*(noinhan|(nguoi)?daidien|(tong)?giamdoc|kyten|xacnhanbang|(\D{0,25},)?ngay\d*thang\d*nam|ghichu:)"
)
CHAN_TRANG = re.compile(r"trang\d+(/\d+)?")
SO_TRANG = re.compile(r"\W*(\d{1,3})(?:/(\d{1,3}))?\W*")
TIEU_DE_BANG = re.compile(r"(phuluc:?)?(bangkechitiet.*|phuluc.*)")
THAM_CHIEU = re.compile(r"phuluc|bangke|danhmucdinhkem|filedinhkem|tailieudinhkem")

# Vượt các mức này thì không cố chia dòng: phụ lục thật ngắn hơn nhiều, còn thời gian chia tăng nhanh
SO_DONG_CHU_TOI_DA = 5000
SO_DONG_CHU_MOT_O = 200


@dataclass
class DongBang:
	ten: str
	chung_loai: str
	ma: str
	quy_cach: str
	co_so_san_xuat: str
	nguyen_van: str
	# bảng có ghi cơ sở sản xuất, kể cả khi dòng này không đọc được
	bang_co_co_so: bool = True


@dataclass
class KetQuaBang:
	dong: list[DongBang] = field(default_factory=list)
	chac: bool = True
	# trang đầu tiên có bảng kê; None khi không thấy bảng
	trang_dau: int | None = None


@dataclass
class _Chu:
	"""Một mẩu chữ liền (cách mẩu kế trên cùng dòng từ hai khoảng trắng)."""

	y: int
	x0: int
	x1: int
	chu: str
	nghi: bool = False

	def chong(self, khac) -> int:
		return min(self.x1, khac.x1) - max(self.x0, khac.x0)


@dataclass
class _Cot:
	x0: int
	x1: int
	tieu_de: str
	vai: str = LA


@dataclass
class _Phan:
	"""Phần của một bảng nằm dưới một dòng tiêu đề."""

	cot: list[_Cot]
	than: list[_Chu]
	# các dòng chữ sau chỗ coi là hết bảng
	sau_cat: list[list[_Chu]] = field(default_factory=list)
	nghi: bool = False
	theo_vai: dict[str, list[_Chu]] = field(default_factory=lambda: defaultdict(list))


@dataclass
class _Bang:
	stt: list[tuple[int, int]] = field(default_factory=list)
	theo_vai: dict[str, list[_Chu]] = field(default_factory=lambda: defaultdict(list))
	cuoi: int = 0
	nghi: bool = False


def doc_bang(trang: list[str]) -> KetQuaBang:
	"""Mọi dòng của các bảng kê trong các trang, theo thứ tự trên giấy."""
	kq = KetQuaBang()
	cac_bang: list[_Bang] = []
	dang_mo = False
	for i, chu in enumerate(trang):
		dong = _tach_dong(chu)
		cac_phan, con_mo = _tach_phan(dong, (i + 1, len(trang)))
		if cac_phan:
			if kq.trang_dau is None:
				kq.trang_dau = i
			_gan_cot(cac_phan)
			for phan in cac_phan:
				_noi_vao_bang(cac_bang, phan)
				_soi_sau_cat(cac_bang[-1], phan.sau_cat)
			dang_mo = con_mo
		elif dang_mo and any(dong):
			if not all(_la_chan_trang(d) or _la_so_trang(d, (i + 1, len(trang))) for d in dong if d):
				# bảng chạy sang trang không lặp tiêu đề: không biết cột nằm đâu
				kq.chac = False
				dang_mo = False
		elif cac_bang:
			_soi_sau_cat(cac_bang[-1], dong)
	for bang in cac_bang:
		dong_bang, chac = _doc_dong(bang)
		kq.dong += dong_bang
		kq.chac = kq.chac and chac
	return kq


def la_tham_chieu(chu: str) -> bool:
	"""Ô chỉ dẫn sang chỗ khác: "Theo phụ lục", "Như ở phần phụ lục kết quả phân loại…"."""
	gon = _gon(chu)
	return len(gon) <= 80 and bool(THAM_CHIEU.search(gon))


# --- Tiêu đề, cột ---


def _tach_dong(trang: str) -> list[list[_Chu]]:
	return [
		[_Chu(y, m.start(), m.end(), m.group()) for m in re.finditer(r"\S+(?: \S+)*", d)]
		for y, d in enumerate(unicodedata.normalize("NFC", trang).split("\n"))
	]


def _la_chan_trang(dong: list[_Chu]) -> bool:
	return bool(CHAN_TRANG.fullmatch(_gon("".join(c.chu for c in dong))))


def _la_so_trang(dong: list[_Chu], trang: tuple[int, int]) -> bool:
	"""Dòng chỉ có một số tối đa ba chữ số, hoặc đúng "trang này/tổng số trang" của file."""
	m = SO_TRANG.fullmatch(dong[0].chu) if len(dong) == 1 else None
	return bool(m) and (not m[2] or (int(m[1]), int(m[2])) == trang)


def _tach_phan(dong: list[list[_Chu]], trang: tuple[int, int]) -> tuple[list[_Phan], bool]:
	"""Các phần bảng của một trang, và phần cuối có chạy tới hết trang hay không. `trang` là số của
	trang này và tổng số trang."""
	tieu_de = []
	for y, d in enumerate(dong):
		if any(_gon(c.chu) in TEN_STT for c in d):
			dau, cuoi = y, y
			while dau > 0 and y - dau < 3 and _la_tieu_de(dong[dau - 1]):
				dau -= 1
			while cuoi + 1 < len(dong) and cuoi - y < 4 and _la_tieu_de(dong[cuoi + 1]):
				cuoi += 1
			cot = _cot_tieu_de([c for d2 in dong[dau : cuoi + 1] for c in d2])
			if {CHUNG_LOAI, MA} & {c.vai for c in cot}:
				tieu_de.append((dau, cuoi, cot))

	cac_phan, con_mo = [], False
	co_chu = [y for y, d in enumerate(dong) if d]
	for i, (_dau, cuoi, cot) in enumerate(tieu_de):
		het = tieu_de[i + 1][0] if i + 1 < len(tieu_de) else len(dong)
		phan, con_mo = _Phan(cot, []), True
		for y in range(cuoi + 1, het):
			d = dong[y]
			co_stt = d and re.match(r"\d{1,4}\.?(\s|$)", d[0].chu) and d[0].x0 <= cot[0].x1
			if not co_stt and any(HET_BANG.match(_gon(c.chu)) for c in d):
				phan.sau_cat = dong[y:het]
				con_mo = False
				break
			gon = _gon("".join(c.chu for c in d))
			if not d or _la_chan_trang(d) or (len(d) == 1 and TIEU_DE_BANG.fullmatch(gon)):
				continue
			if y == co_chu[-1] and len(d) == 1 and SO_TRANG.fullmatch(d[0].chu) and d[0].x0 > cot[0].x1 + 5:
				# số trang hay phần cuối của ô bị xuống dòng
				duoi_cot = _cot_cua(d[0], cot, cot).vai in (CHUNG_LOAI, MA)
				if _la_so_trang(d, trang) and not dong[y - 1] and not duoi_cot:
					continue
				phan.nghi = True
			phan.than += d
		cac_phan.append(phan)
	return cac_phan, con_mo


def _la_tieu_de(dong: list[_Chu]) -> bool:
	trung = sum(len(g) > 1 and any(g in cum for cum in CUM_TIEU_DE) for g in (_gon(c.chu) for c in dong))
	return bool(dong) and trung * 2 >= len(dong)


def _cot_tieu_de(cac_chu: list[_Chu]) -> list[_Cot]:
	cot: list[_Cot] = []
	for c in sorted(cac_chu, key=lambda c: c.x0):
		if cot and c.x0 < cot[-1].x1:
			cot[-1].x1 = max(cot[-1].x1, c.x1)
		else:
			cot.append(_Cot(c.x0, c.x1, ""))
	for o in cot:
		o.tieu_de = "".join(_gon(c.chu) for c in cac_chu if c.chong(o) > 0)
		o.vai = _vai(o.tieu_de)
	return cot


def _vai(tieu_de: str) -> str:
	if tieu_de in TEN_STT:
		return STT
	co = [vai for vai, mau in MAU_VAI if re.search(mau, tieu_de)]
	if MAU_CO_SO.search(tieu_de):
		return LA if co else CO_SO
	con_lai, bo = MAU_BO.subn("", tieu_de)
	if bo and not co and not re.search(r"sanxuat|(^|\W)hang(\W|$)", con_lai):
		return BO
	if co in ([MA], [CHUNG_LOAI], [QUY_CACH], [TEN]) and not bo:
		return co[0]
	# "Chủng loại/Mã sản phẩm": đọc vào cột mã, người gọi báo không chắc
	if co == [MA, CHUNG_LOAI] and not bo:
		return MA
	return TEN if not co and not bo and "thietbi" in tieu_de else LA


def _gan_cot(cac_phan: list[_Phan]) -> None:
	"""Xếp chữ của từng phần vào cột. Các phần cùng tiêu đề trên một trang dùng chung bề rộng cột."""
	nhom = defaultdict(list)
	for phan in cac_phan:
		nhom[tuple(c.tieu_de for c in phan.cot)].append(phan)
	for cung in nhom.values():
		so_cot = range(len(cung[0].cot))
		rong = [
			_Cot(min(p.cot[i].x0 for p in cung), max(p.cot[i].x1 for p in cung), "", cung[0].cot[i].vai)
			for i in so_cot
		]
		goc = [_Cot(r.x0, r.x1, "", r.vai) for r in rong]
		# chữ nằm dưới đúng một tiêu đề nới bề rộng của cột đó
		for c in (c for p in cung for c in p.than):
			chong = [i for i in so_cot if c.chong(goc[i]) > 0]
			if len(chong) == 1:
				r = rong[chong[0]]
				r.x0, r.x1 = min(r.x0, c.x0), max(r.x1, c.x1)
		for p in cung:
			for c in p.than:
				vai = _cot_cua(c, goc, rong).vai
				if vai != BO:
					p.theo_vai[vai].append(c)


def _cot_cua(c: _Chu, goc: list[_Cot], rong: list[_Cot]) -> _Cot:
	for cac_cot in (goc, rong):
		chong = sorted((o for o in cac_cot if c.chong(o) > 0), key=c.chong, reverse=True)
		if chong:
			# một mẩu chữ phủ hai cột có nghĩa: hai ô dính nhau
			c.nghi = c.nghi or len({o.vai for o in chong if o.vai != BO}) > 1
			return chong[0]
	gan = sorted(rong, key=c.chong, reverse=True)
	if len(gan) > 1 and c.chong(gan[0]) < 0.75 * c.chong(gan[1]):
		c.nghi = True
	return gan[0]


def _noi_vao_bang(cac_bang: list[_Bang], phan: _Phan) -> None:
	"""Phần có số thứ tự bắt đầu lại từ 1 là bảng mới, còn lại là phần nối tiếp của bảng trước."""
	so, nghi = [], False
	for c in phan.theo_vai.pop(STT, []):
		# "1 Bơm tiêm": số thứ tự dính tên thiết bị
		m = re.fullmatch(r"(\d{1,4})\.?(?: (.+))?", c.chu)
		if m:
			so.append((c.y, int(m.group(1))))
		else:
			nghi = True  # "1.1", "II": bảng có dòng phụ, dòng nhóm
		phan_con_lai = m.group(2) if m else c.chu
		if phan_con_lai:
			phan.theo_vai[TEN].insert(0, _Chu(c.y, c.x0, c.x1, phan_con_lai, not m))
	if not cac_bang or (cac_bang[-1].stt and so and so[0][1] == 1):
		cac_bang.append(_Bang())
	bang = cac_bang[-1]
	# cột gộp "Chủng loại/Mã sản phẩm": không biết chữ trong ô là loại nào
	bang.nghi = (
		bang.nghi or phan.nghi or nghi or any(o.vai == MA and "chungloai" in o.tieu_de for o in phan.cot)
	)
	# nối liền dòng cuối trang trước với dòng đầu trang này
	doi = bang.cuoi - min((c.y for c in phan.than), default=0)
	bang.stt += [(y + doi, n) for y, n in so]
	for vai, cac_chu in phan.theo_vai.items():
		for c in sorted(cac_chu, key=lambda c: (c.y, c.x0)):
			bang.theo_vai[vai].append(_Chu(c.y + doi, c.x0, c.x1, c.chu, c.nghi))
	bang.cuoi = max((c.y + doi + 1 for c in phan.than), default=bang.cuoi)


def _soi_sau_cat(bang: _Bang, dong: list[list[_Chu]]) -> None:
	"""Sau chỗ coi là hết bảng mà còn dòng trông như của bảng thì chỗ cắt có thể sai."""
	so_ke = str(bang.stt[-1][1] + 1) if bang.stt else "1"
	dang_ma = {
		_dang(t) for c in bang.theo_vai[MA] for t in re.split(r"[\s;,]+", c.chu) if re.search(r"\d", t)
	}
	for d in dong:
		dau = re.fullmatch(r"(\d{1,4})\.?( .+)?", d[0].chu) if d else None
		co_stt = dau and dau[1] == so_ke and (dau[2] or len(d) > 1)
		co_ma = any(
			_dang(t) in dang_ma
			or (t == c.chu and re.search(r"\d", t) and re.search(r"[^\W\d_]", t) and la_ma(t))
			for c in d
			for t in c.chu.split(" ")
		)
		if co_stt or co_ma:
			bang.nghi = True
			return


# --- Dòng ---


def _doc_dong(bang: _Bang) -> tuple[list[DongBang], bool]:
	so = [n for _y, n in bang.stt]
	co_chu = any(bang.theo_vai[vai] for vai in COT_GIU)
	if not so:
		return [], not co_chu and not bang.nghi
	if bang.cuoi > SO_DONG_CHU_TOI_DA:
		return [], False
	chac = not bang.nghi and not bang.theo_vai[LA] and so == list(range(1, len(so) + 1))
	neo = [y for y, _n in bang.stt]
	da_chia = _chia_cac_cot(neo, {vai: _gop_dong(bang.theo_vai[vai]) for vai in COT_GIU})
	o_theo_vai = {vai: o for vai, (o, _ro) in da_chia.items()}
	for vai in COT_QUAN_TRONG:
		chac = chac and da_chia[vai][1]
		# cột chỉ có chữ ở một số dòng: ô bỏ trống hay chữ đã xếp nhầm sang dòng khác
		co = [bool(o) for o in o_theo_vai[vai]]
		chac = chac and (all(co) or not any(co))
	co_so_gop = len(neo) > 1 and all(o and o == o_theo_vai[CO_SO][0] for o in o_theo_vai[CO_SO])
	bang_co_co_so = bool(bang.theo_vai[CO_SO] or bang.theo_vai[LA])

	dong = []
	for i in range(len(neo)):
		moi, ro = _doc_mot_dong({vai: o_theo_vai[vai][i] for vai in COT_GIU}, co_so_gop)
		for d in moi:
			d.bang_co_co_so = bang_co_co_so
		dong += moi
		chac = chac and ro
	return dong, chac


def _gop_dong(cac_chu: list[_Chu]) -> list[list[_Chu]]:
	theo_y = defaultdict(list)
	for c in cac_chu:
		theo_y[c.y].append(c)
	return [theo_y[y] for y in sorted(theo_y)]


def _chia_cac_cot(neo: list[int], cot: dict[str, list[list[_Chu]]]) -> dict[str, tuple[list, bool]]:
	"""Chia từng cột theo số thứ tự. Cột chia được chắc chắn cho biết khoảng dòng chữ của mỗi dòng bảng,
	dùng để chia tiếp các cột còn lại."""
	kq, dai = {}, {}
	con_lai = dict(cot)
	while con_lai:
		thu = {vai: _chia_o(neo, dong, dai, vai not in (CHUNG_LOAI, MA)) for vai, dong in con_lai.items()}
		chac = {vai: o for vai, (o, ro) in thu.items() if ro}
		if not chac:
			return kq | thu
		# cột nhiều dòng chữ nhất trước: nó phủ khoảng dòng đầy đủ nhất
		vai = max(chac, key=lambda v: len(con_lai[v]))
		kq[vai] = thu[vai]
		del con_lai[vai]
		for i, o in enumerate(chac[vai]):
			gop = o and any(khac is not o and khac == o for khac in chac[vai])
			if o and not gop:
				dai.update(dict.fromkeys(range(o[0][0].y, o[-1][0].y + 1), i))
	return kq


def _chia_o(
	neo: list[int], dong: list[list[_Chu]], dai: dict[int, int], cho_gop: bool
) -> tuple[list[list[list[_Chu]]], bool]:
	"""Chia các dòng chữ của một cột cho từng số thứ tự (đặt ở dòng `neo`).

	Cả cột canh giữa hoặc canh trên so với số thứ tự: thử cả hai, lấy cách chia ít lệch nhất. Trả thêm:
	cách đó có hơn hẳn mọi cách khác không."""
	cach = sorted(
		(c for canh_tren in (False, True) for c in _cac_cach_chia(neo, dong, dai, cho_gop, canh_tren)),
		key=lambda c: c[0],
	)
	if not cach:
		# cột này trái với khoảng dòng của các cột khác
		return (_chia_o(neo, dong, {}, cho_gop)[0], False) if dai and dong else ([[] for _ in neo], not dong)
	tot = cach[0][1]
	ro = all(gia - cach[0][0] >= 0.25 or o == tot for gia, o in cach[1:])
	# ô chạm mức tối đa là ô bị cắt vì mức đó, không phải vì hết ô
	return tot, ro and all(len(o) < SO_DONG_CHU_MOT_O for o in tot)


def _cac_cach_chia(
	neo: list[int], dong: list[list[_Chu]], dai: dict[int, int], cho_gop: bool, canh_tren: bool
) -> list[tuple[float, list]]:
	"""Tối đa hai cách chia tốt nhất kèm giá (càng nhỏ càng khớp).

	Đoạn lặp lại y nguyên và phủ gần hết cột (tên hãng) được coi là một ô; phủ ít hơn thì có thể chỉ là
	câu mở đầu giống nhau của các ô khác nhau. Ô gộp (`cho_gop`) chỉ xét khi cả cột là một ô: mọi dòng cùng
	nhận chữ; cột gộp từng phần thì có dòng thiếu chữ và người gọi báo không chắc.
	`dai` cho biết dòng chữ nào đã chắc thuộc dòng bảng nào."""
	n, so_dong = len(neo), len(dong)
	if not dong:
		return []
	y = [d[0].y for d in dong]
	chu = [" ".join(c.chu for c in d) for d in dong]
	vo_cuc = float("inf")
	tren = [-vo_cuc, *neo[:-1]]
	duoi = [*neo[1:], vo_cuc]

	dem = Counter(tuple(chu[k:e]) for k in range(so_dong) for e in range(k + 1, min(k + 11, so_dong + 1)))
	# đoạn luôn đi kèm cùng một dòng trước hoặc sau nó chỉ là một phần của ô
	mot_phan = {ngan for dai, lan in dem.items() for ngan in (dai[1:], dai[:-1]) if dem[ngan] == lan}
	lap = {t for t, lan in dem.items() if lan > 1 and lan * len(t) >= 0.8 * so_dong and t not in mot_phan}

	def gia(k, e, i, j):
		if canh_tren:
			lech = abs(y[k] - neo[i])
		else:
			# ô có số dòng chẵn luôn lệch nửa dòng; nửa dòng đó chỉ dùng để phân định khi bằng nhau
			tho = abs((y[k] + y[e]) / 2 - (neo[i] + neo[j]) / 2)
			lech = max(0, tho - 0.5) + 0.1 * tho
		cach_dong = y[e] - y[k] - (e - k)
		rieng = 0 if e - k < 10 and tuple(chu[k : e + 1]) in lap else 1
		return lech + cach_dong + rieng + 1.5 * (j - i)

	# trang_thai[i][k]: hai cách tốt nhất để i dòng bảng đầu dùng hết k dòng chữ đầu
	trang_thai = [defaultdict(list) for _ in range(n + 1)]
	trang_thai[0][0] = [(0, None)]

	def them(i, k, cac_cach, them_gia, o):
		ds = trang_thai[i][k]
		ds += [(g + them_gia, (truoc, o)) for g, truoc in cac_cach]
		ds.sort(key=lambda c: c[0])
		del ds[2:]

	for i in range(n):
		for k, cac_cach in trang_thai[i].items():
			if k < so_dong and y[k] <= tren[i]:
				continue  # dòng chữ này không còn dòng bảng nào nhận được
			them(i + 1, k, cac_cach, 2, (k, k, i, i))
			for e in range(k, min(k + SO_DONG_CHU_MOT_O, so_dong)):
				if y[e] >= duoi[i] or dai.get(y[e], i) != i:
					break
				them(i + 1, e + 1, cac_cach, gia(k, e, i, i), (k, e + 1, i, i))
	if cho_gop and n > 1 and y[-1] - y[0] == so_dong - 1:
		them(n, so_dong, trang_thai[0][0], gia(0, so_dong - 1, 0, n - 1), (0, so_dong, 0, n - 1))

	def cac_o(truoc):
		o = [[] for _ in neo]
		while truoc:
			truoc, (k, e, i, j) = truoc
			for h in range(i, j + 1):
				o[h] = dong[k:e]
		return o

	return [(g, cac_o(truoc)) for g, truoc in trang_thai[n].get(so_dong, [])]


def _doc_mot_dong(o: dict[str, list[list[_Chu]]], co_so_gop: bool) -> tuple[list[DongBang], bool]:
	"""Một dòng của bảng thành một hay nhiều dòng, mỗi mã một dòng. `co_so_gop`: cả cột cơ sở là một ô
	chung cho mọi dòng."""
	chu = {vai: _noi([" ".join(c.chu for c in d) for d in o[vai]]) for vai in COT_GIU}
	tham_chieu = {vai for vai in (CHUNG_LOAI, MA) if la_tham_chieu(chu[vai])}
	if tham_chieu and all(vai in tham_chieu or not chu[vai] for vai in (CHUNG_LOAI, MA)):
		return [], True
	for vai in tham_chieu:
		o[vai], chu[vai] = [], ""

	chac = not any(c.nghi for vai in COT_QUAN_TRONG for d in o[vai] for c in d)
	chac = chac and all(len(d) == 1 for vai in (CHUNG_LOAI, CO_SO) for d in o[vai])
	cap, ro = _tach_san_pham(o[CHUNG_LOAI], o[MA], chu[CHUNG_LOAI])
	chac = chac and ro
	# mã xếp nhiều dòng không dấu cách, cơ sở cũng nhiều dòng: có thể là dòng bảng thiếu số thứ tự
	if len(o[MA]) > 1 and not _co_dau_cach(o[MA]) and len(o[CO_SO]) > 1 and not co_so_gop:
		chac = False
	# chữ dạng mã đứng riêng ở cột khác: mã bị xếp nhầm cột
	dang_ma = {_dang(m) for _c, m in cap if la_ma(m)}
	chac = chac and not any(_dang(c.chu) in dang_ma for vai in (TEN, CO_SO) for d in o[vai] for c in d)

	nguyen_van = " | ".join(chu[vai] for vai in COT_GIU if chu[vai])
	co_so = "" if la_tham_chieu(chu[CO_SO]) else chu[CO_SO]
	return [DongBang(chu[TEN], c, m, chu[QUY_CACH], co_so, nguyen_van) for c, m in cap], chac


def _tach_san_pham(o_chung_loai, o_ma, chung_loai: str) -> tuple[list[tuple[str, str]], bool]:
	"""Các cặp (chủng loại, mã) của một dòng bảng."""
	dong_chung_loai = [" ".join(c.chu for c in d) for d in o_chung_loai]
	dong_ma = [[c.chu for c in d] for d in o_ma]
	if not dong_ma:
		cac_loai, chac = _tach_chung_loai(dong_chung_loai)
		return [(c, "") for c in cac_loai] or [("", "")], chac and bool(cac_loai)

	# ô chia nhỏ: mỗi chủng loại một dòng chữ riêng, mã của nó nằm cùng dòng chữ
	y_loai = [d[0].y for d in o_chung_loai]
	if len(y_loai) > 1 and y_loai == [d[0].y for d in o_ma]:
		cach_nhau = all(sau - truoc > 1 for truoc, sau in pairwise(y_loai))
		if cach_nhau or all(la_ma(c) and " " not in c for c in dong_chung_loai):
			cap, chac = [], True
			for loai, ma in zip(dong_chung_loai, dong_ma, strict=True):
				cac_ma, ro = tach_ma([ma])
				cap += [(loai, m) for m in cac_ma]
				chac = chac and ro
			return cap, chac

	cac_ma, chac = tach_ma(dong_ma)
	# nhiều chủng loại và nhiều mã không cùng hàng: không biết mã nào của chủng loại nào
	nhieu_loai = len(_tach_chung_loai(dong_chung_loai)[0]) > 1 or (
		len(dong_chung_loai) > 1 and len(dong_ma) > 1 and not _co_dau_cach(o_ma)
	)
	return [(chung_loai, m) for m in cac_ma], chac and not (len(cac_ma) > 1 and nhieu_loai)


def _co_dau_cach(o: list[list[_Chu]]) -> bool:
	return any(re.search(r"[;,]", c.chu) for d in o for c in d)


def tach_ma(dong: list[list[str]]) -> tuple[list[str], bool]:
	"""Các mã trong một ô; `dong` là các mẩu chữ của từng dòng trong ô."""
	if any(re.search(r"[;,]", c) for d in dong for c in d):
		# "\n" đánh dấu chỗ xuống dòng: mã còn dấu này ở giữa là mã bị cắt đôi hoặc hai mã thiếu dấu cách
		manh = [
			m.strip().rstrip(".")
			for m in re.split(r";|,(?!\d)|(?<!\d),", _noi([" ".join(d) for d in dong], "\n"))
		]
		ma, chac = [], True
		for m in filter(None, manh):
			phan = [p.strip() for p in m.split(",")]
			if len(phan) > 1 and all(len(p) >= 4 for p in phan):
				ma += phan  # "07P6001,07P6010"
			else:
				ma.append(" ".join(m.split()))
				chac = chac and len(phan) == 1 and "\n" not in m
	else:
		cac_dong = []
		for d in dong:
			if cac_dong and (cac_dong[-1][-1].endswith(("-", "/")) or d[0].startswith(("-", "/"))):
				cac_dong[-1][-1] += d[0]
				cac_dong[-1] += d[1:]
			else:
				cac_dong.append(list(d))
		ma = [c.rstrip(".") for d in cac_dong for c in d]
		# mã xuống dòng vì ô hẹp trông như hai mã; chỉ tin khi các mã cùng dạng
		chac = len({_dang(m) for m in ma}) == 1
	return ma, chac and all(la_ma(m) and not _co_the_nhieu_ma(m) for m in ma)


def _tach_chung_loai(dong: list[str]) -> tuple[list[str], bool]:
	chu = _noi(dong)
	if ";" in chu:
		return [c for p in chu.split(";") if (c := p.strip().rstrip("."))], True
	phan = [p.strip() for p in chu.split(",") if p.strip()]
	if len(phan) > 1 and all(la_ma(p) and " " not in p for p in phan):
		return phan, True
	if len(dong) > 1 and all(la_ma(d) and " " not in d for d in dong):
		return tach_ma([[d] for d in dong])
	return [chu] if chu else [], True


def la_ma(chu: str) -> bool:
	"""Chữ có dạng mã sản phẩm: có chữ số hoặc viết hoa toàn bộ, không quá ba từ."""
	return 0 < len(chu) <= 40 and len(chu.split()) <= 3 and (bool(re.search(r"\d", chu)) or chu.isupper())


def _co_the_nhieu_ma(ma: str) -> bool:
	if re.search(r"~|÷|…|\.\.|\s/\s|\s-\s|(?:^|\s)(đến|tới|và|hoặc|to|and)(?:\s|$)", ma, re.I):
		return True
	tu = ma.split()
	return len(tu) > 1 and all(re.search(r"\d", t) for t in tu)


def _dang(ma: str) -> str:
	"""Khuôn của mã: CT-0100 và CT-0414 cùng là AA-9999."""
	return re.sub(r"\d", "9", re.sub(r"[^\W\d_]", "A", ma))


def _noi(dong: list[str], cho_noi: str = " ") -> str:
	"""Nối các dòng của một ô; chữ ngắt sau dấu "-" thì nối liền."""
	kq = ""
	for d in dong:
		if kq and not re.search(r"\S-$", kq):
			kq += cho_noi
		kq += d
	return kq


def _gon(chu: str) -> str:
	"""Chữ thường, bỏ dấu và khoảng trắng: chữ trích từ PDF hay bị chèn khoảng trắng vào giữa từ."""
	phan_ra = unicodedata.normalize("NFD", chu.lower().replace("đ", "d"))
	return "".join(c for c in phan_ra if not unicodedata.combining(c) and not c.isspace())
