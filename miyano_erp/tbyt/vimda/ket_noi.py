# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Kết nối cổng VIMDA: chỉ GET, tuần tự, tối đa một yêu cầu mỗi hai giây.

Cổng chỉ gửi chứng chỉ của mình, thiếu chứng chỉ trung gian, nên phải nạp thêm chứng chỉ ở
`chung_chi/` (docs/tbyt/ket-qua-ban-thu-vimda.md mục 2). Lần gia hạn chứng chỉ của cổng có thể đổi
trung gian; khi đó tra báo lỗi TLS và phải thay tệp này. Không bao giờ tắt kiểm chứng chỉ.
"""

import ssl
import time
from collections.abc import Callable
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import certifi
import requests
from frappe import _
from requests.adapters import HTTPAdapter

CONG = "https://vimda.moh.gov.vn"
TEN_MIEN = "vimda.moh.gov.vn"
CHUNG_CHI_TRUNG_GIAN = Path(__file__).parent / "chung_chi" / "globalsign_gcc_r46_ov_tls_ca_2025.pem"
USER_AGENT = "Mozilla/5.0 (compatible; tra-cuu-cong-khai/1.0)"

GIAN_CACH = 2.0
SO_LAN_THU = 3
CHO_DAU = 1.0
THOI_GIAN_CHO = (10, 30)  # giây: nối máy, chờ giữa hai lần nhận
TOI_DA_TEP = 50 * 1024 * 1024
KHUC = 64 * 1024
TOI_DA_CHUYEN_HUONG = 3


class LoiVimda(Exception):
	pass


class _TuChoi(LoiVimda):
	"""Địa chỉ ngoài cổng, tệp quá lớn: thử lại cũng vậy nên dừng ngay."""


class _BoTiep(HTTPAdapter):
	def __init__(self):
		self.ngu_canh = ssl.create_default_context(cafile=certifi.where())
		self.ngu_canh.load_verify_locations(cafile=str(CHUNG_CHI_TRUNG_GIAN))
		super().__init__()

	def init_poolmanager(self, *args, **kwargs):
		super().init_poolmanager(*args, ssl_context=self.ngu_canh, **kwargs)

	def proxy_manager_for(self, *args, **kwargs):
		return super().proxy_manager_for(*args, ssl_context=self.ngu_canh, **kwargs)

	def build_connection_pool_key_attributes(self, request, verify, cert=None):
		# requests 2.32.2-2.32.3 đưa ngữ cảnh TLS của riêng nó vào đây, đè ngữ cảnh ở trên
		may_chu, kho = super().build_connection_pool_key_attributes(request, verify, cert)
		kho["ssl_context"] = self.ngu_canh
		return may_chu, kho


def _dia_chi_cua_cong(url: str) -> str:
	"""Địa chỉ đầy đủ, chỉ nhận https của đúng cổng (kể cả địa chỉ tương đối lấy từ trang)."""
	day_du = urljoin(CONG, url)
	phan = urlsplit(day_du)
	# So cả netloc, không chỉ hostname: chặn "tên@máy" và "\" mà mỗi bộ phân tích hiểu một kiểu
	if phan.scheme != "https" or phan.netloc.lower() not in (TEN_MIEN, f"{TEN_MIEN}:443"):
		raise _TuChoi(_("Address outside the VIMDA portal: {0}").format(url))
	return day_du


class PhienVimda:
	# Chung cho mọi phiên trong tiến trình: mở phiên mới không được bỏ qua giãn cách
	_lan_cuoi: float | None = None

	def __enter__(self):
		self._phien = requests.Session()
		self._phien.headers["User-Agent"] = USER_AGENT
		self._phien.mount("https://", _BoTiep())
		return self

	def __exit__(self, *loi):
		self._phien.close()

	def lay_trang(
		self, url: str, tham_so: dict | None = None, *, kiem: Callable[[str], None] | None = None
	) -> str:
		"""Nội dung trang. `kiem` ném LoiVimda khi trang thiếu phần cần đọc, để được tải lại."""

		def doc(phan_hoi):
			if "charset" not in phan_hoi.headers.get("content-type", "").lower():
				phan_hoi.encoding = "utf-8"
			trang = phan_hoi.text
			if kiem:
				kiem(trang)
			return trang

		return self._lay(url, tham_so, doc)

	def lay_tep(self, url: str) -> bytes:
		def doc(phan_hoi):
			qua_lon = _("File from VIMDA is larger than {0} MB").format(TOI_DA_TEP // (1024 * 1024))
			khai = phan_hoi.headers.get("content-length", "")
			if khai.isdigit() and int(khai) > TOI_DA_TEP:
				raise _TuChoi(qua_lon)
			tep = bytearray()
			for khuc in phan_hoi.iter_content(KHUC):
				tep += khuc
				if len(tep) > TOI_DA_TEP:
					raise _TuChoi(qua_lon)
			return bytes(tep)

		return self._lay(url, None, doc)

	def _lay(self, url, tham_so, doc):
		url = _dia_chi_cua_cong(url)
		for lan in range(SO_LAN_THU):
			try:
				return self._mot_lan(url, tham_so, doc, CHO_DAU * 2 ** (lan - 1) if lan else 0)
			except _TuChoi:
				raise
			except (OSError, LoiVimda) as e:  # lỗi của requests là con của OSError
				loi = e
		raise LoiVimda(_("VIMDA request failed after {0} attempts: {1}").format(SO_LAN_THU, loi)) from loi

	def _mot_lan(self, url, tham_so, doc, cho_them):
		for _chang in range(TOI_DA_CHUYEN_HUONG + 1):
			self._cho(cho_them)
			cho_them = 0
			try:
				# Không để requests tự chuyển hướng: mỗi chặng phải qua kiểm tên miền và giãn cách
				with self._phien.get(
					url,
					params=tham_so,
					timeout=THOI_GIAN_CHO,
					verify=True,
					stream=True,
					allow_redirects=False,
				) as phan_hoi:
					if phan_hoi.is_redirect:
						url = _dia_chi_cua_cong(urljoin(url, phan_hoi.headers["location"]))
						tham_so = None
						continue
					if phan_hoi.status_code != 200:
						raise LoiVimda(_("VIMDA returned status {0}").format(phan_hoi.status_code))
					return doc(phan_hoi)
			finally:
				PhienVimda._lan_cuoi = time.monotonic()
		raise LoiVimda(_("VIMDA redirected too many times"))

	def _cho(self, cho_them: float):
		con_lai = 0
		if PhienVimda._lan_cuoi is not None:
			con_lai = max(0, PhienVimda._lan_cuoi + GIAN_CACH - time.monotonic())
		if con_lai + cho_them > 0:
			time.sleep(con_lai + cho_them)
