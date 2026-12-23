# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Bộ gọi VIMDA.

Luật (prompt giao việc, SRS NFR):
- Gửi TUẦN TỰ, tối đa 1 yêu cầu mỗi 2 giây, tính cả tải tệp và thử lại. Khoảng cách giữ chung cho mọi tiến trình
  của bench bằng khóa tệp + mốc thời gian lần gọi cuối.
- Thử lại tối đa 3 lần, cách 2, 4, 8 giây, chỉ với lỗi mạng tạm thời và HTTP 5xx.
- Luôn kiểm tra SSL. Máy chủ VIMDA chỉ gửi chứng chỉ lá: CA bundle = certifi + chứng chỉ trung gian
  "GlobalSign GCC R46 OV TLS CA 2025" (tệp ca/, kiểm vân tay SHA-256 trước khi dùng).
- Gặp CAPTCHA, trang đăng nhập, HTTP 401/403/429: ném `BiChan`, không thử lại, không tìm cách vượt.
"""

import hashlib
import os
import tempfile
import time
from contextlib import contextmanager
from dataclasses import dataclass
from urllib.parse import urlencode, urlparse

import requests

from miyano_erp.tbyt.vimda import pages

URL_CONG_BO = pages.GOC + "/web/guest/van-ban-cong-bo"
URL_THU_HOI = pages.GOC + "/web/guest/van-ban-thu-hoi"
TEN_MIEN = "vimda.moh.gov.vn"

KHOANG_TOI_THIEU = 2.0
CHO_THU_LAI = (2, 4, 8)
THOI_GIAN_CHO = 60
TEP_TOI_DA = 80 * 1024 * 1024
UA = "ERP-Miyano TBYT VIMDA/1.0 (tra cuu so luu hanh; tuan tu 1 yeu cau/2 giay)"

_TEP_TRUNG_GIAN = os.path.join(os.path.dirname(__file__), "ca", "globalsign_gcc_r46_ov_tls_ca_2025.pem")
_VAN_TAY_TRUNG_GIAN = "d160e2de4e56cb10b66c1cb0adcb79cf93c78dcd9db30c2018220262c04063f9"


class LoiVIMDA(Exception):
	"""VIMDA không trả lời được (mạng, 5xx sau 3 lần thử, SSL)."""


class BiChan(LoiVIMDA):
	"""CAPTCHA, yêu cầu đăng nhập hoặc bị chặn. Dừng lượt và báo người phụ trách."""


@dataclass
class PhanHoi:
	url: str
	ma: int
	noi_dung: bytes
	loai: str
	so_lan_goi: int

	@property
	def html(self) -> str:
		return self.noi_dung.decode("utf-8", errors="replace")


def ca_bundle() -> str:
	"""Đường dẫn CA bundle (certifi + trung gian GlobalSign). Không bao giờ trả False/None."""
	import ssl

	import certifi

	with open(_TEP_TRUNG_GIAN) as f:
		pem = f.read()
	van_tay = hashlib.sha256(ssl.PEM_cert_to_DER_cert(pem)).hexdigest()
	if van_tay != _VAN_TAY_TRUNG_GIAN:
		raise LoiVIMDA("chứng chỉ trung gian GlobalSign không đúng vân tay đã ghim")
	with open(certifi.where(), "rb") as f:
		goc = f.read()
	tong = goc + b"\n" + pem.encode()
	duong = os.path.join(tempfile.gettempdir(), f"tbyt_vimda_ca_{hashlib.sha256(tong).hexdigest()[:16]}.pem")
	if not os.path.exists(duong):
		tam = duong + f".{os.getpid()}"
		with open(tam, "wb") as f:
			f.write(tong)
		os.replace(tam, duong)
	return duong


class NhipChung:
	"""Giữ khoảng cách >= `khoang` giây giữa hai yêu cầu bất kỳ, cho mọi tiến trình của bench."""

	def __init__(self, khoang: float = KHOANG_TOI_THIEU):
		self.khoang = max(float(khoang), KHOANG_TOI_THIEU)

	@contextmanager
	def luot(self):
		from frappe.utils import get_bench_path
		from frappe.utils.synchronization import filelock

		moc = os.path.join(get_bench_path(), "config", "tbyt_vimda_moc_goi")
		with filelock("tbyt_vimda_goi", timeout=600, is_global=True):
			try:
				with open(moc) as f:
					cuoi = float(f.read().strip() or 0)
			except (OSError, ValueError):
				cuoi = 0.0
			cho = cuoi + self.khoang - time.time()
			if cho > 0:
				time.sleep(cho)
			try:
				yield
			finally:
				with open(moc, "w") as f:
					f.write(repr(time.time()))


class NhipCucBo:
	"""Nhịp trong một tiến trình (test, công cụ dòng lệnh). Cùng luật khoảng cách."""

	def __init__(self, khoang: float = KHOANG_TOI_THIEU, ngu=time.sleep, gio=time.monotonic):
		self.khoang = max(float(khoang), KHOANG_TOI_THIEU)
		self._ngu, self._gio, self._cuoi = ngu, gio, None

	@contextmanager
	def luot(self):
		if self._cuoi is not None:
			cho = self._cuoi + self.khoang - self._gio()
			if cho > 0:
				self._ngu(cho)
		try:
			yield
		finally:
			self._cuoi = self._gio()


class VimdaClient:
	"""Mọi yêu cầu tới VIMDA đi qua `_goi`. `phien` và `nhip` thay được trong test (không gọi VIMDA thật)."""

	def __init__(self, nhip=None, phien=None, ngu=time.sleep, khoang: float = KHOANG_TOI_THIEU):
		self.nhip = nhip or NhipChung(khoang)
		self.phien = phien or requests.Session()
		self.phien.headers.update({"User-Agent": UA, "Accept-Language": "vi,en;q=0.5"})
		self._ngu = ngu
		self.so_yeu_cau = 0
		self._ca = None if phien else ca_bundle()

	def _goi(self, url: str, tep: bool = False) -> PhanHoi:
		u = urlparse(url)
		if u.scheme != "https" or u.hostname != TEN_MIEN:
			raise LoiVIMDA(f"chỉ gọi {TEN_MIEN} qua https: {url[:120]}")
		loi_cuoi = None
		for lan in range(len(CHO_THU_LAI) + 1):
			if lan:
				self._ngu(CHO_THU_LAI[lan - 1])
			with self.nhip.luot():
				self.so_yeu_cau += 1
				try:
					r = self.phien.get(
						url,
						timeout=THOI_GIAN_CHO,
						allow_redirects=True,
						stream=tep,
						verify=self._ca if self._ca else True,
					)
					noi_dung = self._doc(r, tep)
				except requests.exceptions.SSLError as e:
					raise LoiVIMDA(f"lỗi SSL: {e}") from e
				except (
					requests.exceptions.ConnectionError,
					requests.exceptions.Timeout,
					requests.exceptions.ChunkedEncodingError,
				) as e:
					loi_cuoi = f"mạng: {type(e).__name__}"
					continue
			if urlparse(r.url).hostname != TEN_MIEN:
				raise BiChan(f"bị chuyển hướng ra ngoài: {r.url[:120]}")
			if r.status_code in (401, 403, 429):
				raise BiChan(f"HTTP {r.status_code}")
			if r.status_code >= 500:
				loi_cuoi = f"HTTP {r.status_code}"
				continue
			if r.status_code != 200:
				raise LoiVIMDA(f"HTTP {r.status_code}")
			loai = (r.headers.get("Content-Type") or "").split(";")[0].strip().lower()
			if not tep or loai.startswith("text/html"):
				html = noi_dung.decode("utf-8", errors="replace")
				if pages.bi_chan(html):
					raise BiChan("trang yêu cầu đăng nhập hoặc CAPTCHA")
				if tep:
					raise LoiVIMDA("tải tệp nhưng nhận trang HTML")
			return PhanHoi(r.url, r.status_code, noi_dung, loai, lan + 1)
		raise LoiVIMDA(f"hết {len(CHO_THU_LAI)} lần thử lại ({loi_cuoi})")

	@staticmethod
	def _doc(r, tep: bool) -> bytes:
		if not tep:
			return r.content
		khai = int(r.headers.get("Content-Length") or 0)
		if khai > TEP_TOI_DA:
			r.close()
			raise LoiVIMDA(f"tệp quá lớn ({khai} byte)")
		phan, tong = [], 0
		for khuc in r.iter_content(256 * 1024):
			tong += len(khuc)
			if tong > TEP_TOI_DA:
				r.close()
				raise LoiVIMDA("tệp quá lớn")
			phan.append(khuc)
		return b"".join(phan)

	# --- các trang -------------------------------------------------------------------------------

	@staticmethod
	def url_tim(keyword: str, delta: int = 20, cur: int = 1) -> str:
		ns = pages.NS_CONG_BO
		q = {
			"p_p_id": "vanbancongbo_WAR_trangthietbiyteportlet",
			"p_p_lifecycle": "0",
			"p_p_state": "normal",
			"p_p_mode": "view",
			"p_p_col_id": "column-1",
			"p_p_col_count": "1",
			ns + "keyword": keyword,
			ns + "tthcId": "0",
			ns + "tenTTBYT": "",
			ns + "tenDoanhNghiep": "",
			ns + "delta": str(delta),
			ns + "cur": str(cur),
		}
		return URL_CONG_BO + "?" + urlencode(q)

	@staticmethod
	def url_thu_hoi(keyword: str = "", tu: str = "", den: str = "", delta: int = 200, cur: int = 1) -> str:
		ns = pages.NS_THU_HOI
		q = {
			"p_p_id": "vanbanthuhoi_WAR_trangthietbiyteportlet",
			"p_p_lifecycle": "0",
			"p_p_state": "normal",
			"p_p_mode": "view",
			"p_p_col_id": "column-1",
			"p_p_col_count": "1",
			ns + "keyword": keyword,
			ns + "tthcId": "0",
			ns + "ngayCongBoTu": tu,
			ns + "ngayCongBoDen": den,
			ns + "delta": str(delta),
			ns + "cur": str(cur),
		}
		return URL_THU_HOI + "?" + urlencode(q)

	def _trang(self, url: str, doc) -> tuple:
		"""Tải và đọc một trang. Trang sai cấu trúc (DuLieuThieu) thì tải lại, tổng cộng 3 lần, cách 2 rồi 4 giây
		(TC-16); vẫn sai thì ném DuLieuThieu để lượt ghi "Dữ liệu thiếu" và không kết luận gì."""
		for lan in range(3):
			if lan:
				self._ngu(CHO_THU_LAI[lan - 1])
			ph = self._goi(url)
			try:
				return doc(ph.html), ph
			except pages.DuLieuThieu:
				if lan == 2:
					raise

	def tim(self, keyword: str) -> tuple:
		return self._trang(self.url_tim(keyword), pages.doc_danh_sach)

	def lich_su(self, url: str) -> tuple:
		return self._trang(url, pages.doc_lich_su)

	def chi_tiet(self, url: str) -> tuple:
		return self._trang(url, pages.doc_chi_tiet)

	def thu_hoi(self, keyword: str = "", tu: str = "", den: str = "", cur: int = 1) -> tuple:
		return self._trang(self.url_thu_hoi(keyword, tu, den, cur=cur), pages.doc_thu_hoi)

	def tai_tep(self, url: str) -> PhanHoi:
		return self._goi(url, tep=True)
