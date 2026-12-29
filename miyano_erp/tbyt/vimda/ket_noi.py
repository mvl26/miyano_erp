# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Kết nối cổng VIMDA: chỉ GET, tuần tự, tối đa một yêu cầu mỗi hai giây.

Cổng chỉ gửi chứng chỉ của mình, thiếu chứng chỉ trung gian, nên phải nạp thêm chứng chỉ ở
`chung_chi/` (docs/tbyt/ket-qua-ban-thu-vimda.md mục 2). Lần gia hạn chứng chỉ của cổng có thể đổi
trung gian; khi đó tra báo lỗi TLS và phải thay tệp này. Không bao giờ tắt kiểm chứng chỉ.

Nhịp đúng cả giữa web và worker: cả khối `with PhienVimda()` giữ một khoá tệp của site, còn giờ của
yêu cầu cuối nằm ở redis của site để phiên sau, có thể ở tiến trình khác, chờ cho đủ. Khoá KHÔNG lồng
được: mở phiên thứ hai khi đang ở trong một phiên (kể cả cùng tiến trình) sẽ ném `DangTraVimda` sau
`CHO_KHOA` giây. Nơi gọi không tự lấy khoá này.
"""

import ssl
import time
from collections.abc import Callable
from contextlib import suppress
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import certifi
import frappe
import redis
import requests
from filelock import FileLock, Timeout
from frappe import _
from frappe.utils import get_site_path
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
TOI_DA_THOI_GIAN_TAI = 120  # giây cho thân một phản hồi
# Một khúc chỉ trả về khi đủ byte, nên khúc nhỏ thì hạn tổng thời gian mới được xét đủ thường
KHUC = 16 * 1024
TEN_KHOA = "tbyt_vimda"
CHO_KHOA = 5  # giây
KHOA_MOC = "tbyt_vimda_lan_cuoi"  # giờ thật lúc yêu cầu cuối xong
TOI_DA_CHUYEN_HUONG = 3
# Chỉ với tệp: trang trả 404 thì có thể là cổng đang hỏng
KHONG_CON = (404, 410)


class LoiVimda(Exception):
	pass


class DangTraVimda(LoiVimda):
	"""Phiên khác đang giữ cổng: tác vụ bỏ lượt này."""


class TuChoiVimda(LoiVimda):
	"""Địa chỉ ngoài cổng, tệp quá lớn hoặc không còn trên cổng: thử lại cũng vậy nên dừng ngay."""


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


def _dia_chi_cua_cong(url: str, goc: str = CONG) -> str:
	"""Địa chỉ đầy đủ, chỉ nhận https của đúng cổng (kể cả địa chỉ tương đối lấy từ trang)."""
	try:
		day_du = urljoin(goc, url)
		phan = urlsplit(day_du)
	except ValueError as e:
		raise TuChoiVimda(_("Address outside the VIMDA portal: {0}").format(url)) from e
	# So cả netloc, không chỉ hostname: chặn "tên@máy" và "\\" mà mỗi bộ phân tích hiểu một kiểu
	if phan.scheme != "https" or phan.netloc.lower() not in (TEN_MIEN, f"{TEN_MIEN}:443"):
		raise TuChoiVimda(_("Address outside the VIMDA portal: {0}").format(url))
	return day_du


def _doc_than(phan_hoi) -> bytes:
	"""Đọc thân theo khúc, dừng khi quá lớn hoặc quá lâu."""
	qua_lon = _("File from VIMDA is larger than {0} MB").format(TOI_DA_TEP // (1024 * 1024))
	khai = phan_hoi.headers.get("content-length", "")
	if khai.isdigit() and int(khai) > TOI_DA_TEP:
		raise TuChoiVimda(qua_lon)
	han = time.monotonic() + TOI_DA_THOI_GIAN_TAI
	than = bytearray()
	for khuc in phan_hoi.iter_content(KHUC):
		than += khuc
		if len(than) > TOI_DA_TEP:
			raise TuChoiVimda(qua_lon)
		if time.monotonic() > han:
			raise LoiVimda(_("VIMDA download took longer than {0} seconds").format(TOI_DA_THOI_GIAN_TAI))
	return bytes(than)


class PhienVimda:
	"""Chỉ dùng trong `with`."""

	_phien: requests.Session | None = None
	# Dự phòng khi redis lỗi: nhịp trong cùng tiến trình vẫn giữ
	_moc_trong_tien_trinh: float | None = None

	def __enter__(self):
		# Cùng tệp khoá với `frappe.utils.synchronization.filelock`. Không dùng hàm đó vì nó ghi một
		# Error Log mỗi lần không lấy được khoá, mà lượt sau bỏ qua khi lượt trước còn chạy là thường.
		self._khoa = FileLock(Path(get_site_path("locks", f"{TEN_KHOA}.lock")).absolute(), timeout=CHO_KHOA)
		try:
			self._khoa.__enter__()
		except Timeout as e:
			raise DangTraVimda(_("Another VIMDA lookup is running. Try again later.")) from e
		try:
			phien = requests.Session()
			phien.headers["User-Agent"] = USER_AGENT
			phien.mount("https://", _BoTiep())
		except BaseException:
			self._khoa.__exit__(None, None, None)
			raise
		self._phien = phien
		return self

	def __exit__(self, *loi):
		try:
			self._phien.close()
		finally:
			self._phien = None
			self._khoa.__exit__(None, None, None)

	def lay_trang(
		self, url: str, tham_so: dict | None = None, *, kiem: Callable[[str], None] | None = None
	) -> str:
		"""Nội dung trang. `kiem` ném LoiVimda khi trang thiếu phần cần đọc, để được tải lại."""

		def doc(phan_hoi):
			# Không khai charset thì requests đoán ISO-8859-1; cổng dùng UTF-8
			khai = "charset" in phan_hoi.headers.get("content-type", "").lower()
			ma_hoa = requests.utils.get_encoding_from_headers(phan_hoi.headers) if khai else "utf-8"
			than = _doc_than(phan_hoi)
			try:
				trang = than.decode(ma_hoa, errors="replace")
			except LookupError:  # cổng khai một bảng mã không có thật
				trang = than.decode("utf-8", errors="replace")
			if kiem:
				kiem(trang)
			return trang

		return self._lay(url, tham_so, doc)

	def lay_tep(self, url: str) -> bytes:
		def doc(phan_hoi):
			if phan_hoi.status_code in KHONG_CON:
				raise TuChoiVimda(_("File is no longer on VIMDA: {0}").format(url))
			return _doc_than(phan_hoi)

		return self._lay(url, None, doc, chap_nhan=(200, *KHONG_CON))

	def _lay(self, url, tham_so, doc, chap_nhan=(200,)):
		if self._phien is None:
			raise RuntimeError("PhienVimda chỉ dùng trong khối with")
		url = _dia_chi_cua_cong(url)
		for lan in range(SO_LAN_THU):
			try:
				return self._mot_lan(url, tham_so, doc, chap_nhan, CHO_DAU * 2 ** (lan - 1) if lan else 0)
			except TuChoiVimda:
				raise
			except (OSError, LoiVimda) as e:  # lỗi của requests là con của OSError
				loi = e
		raise LoiVimda(_("VIMDA request failed after {0} attempts: {1}").format(SO_LAN_THU, loi)) from loi

	def _mot_lan(self, url, tham_so, doc, chap_nhan, cho_them):
		for _chang in range(TOI_DA_CHUYEN_HUONG + 1):
			self._cho(cho_them)
			cho_them = 0
			try:
				# Không để requests tự chuyển hướng: mỗi chặng phải qua kiểm tên miền và giãn cách
				with self._goi(url, tham_so) as phan_hoi:
					if phan_hoi.is_redirect:
						url = _dia_chi_cua_cong(phan_hoi.headers["location"], url)
						tham_so = None
						continue
					if phan_hoi.status_code not in chap_nhan:
						raise LoiVimda(_("VIMDA returned status {0}").format(phan_hoi.status_code))
					return doc(phan_hoi)
			finally:
				self._ghi_moc()
		raise LoiVimda(_("VIMDA redirected too many times"))

	def _goi(self, url, tham_so):
		try:
			return self._phien.get(
				url,
				params=tham_so,
				timeout=THOI_GIAN_CHO,
				verify=True,
				stream=True,
				allow_redirects=False,
			)
		except ValueError as e:  # requests tự đọc Location hỏng
			raise LoiVimda(str(e)) from e

	# Đọc ghi redis bằng lệnh thô: get_value trả bản nhớ frappe.local.cache của chính tiến trình
	# (set_value luôn ghi vào đó), nên không thấy mốc tiến trình khác ghi.
	def _ghi_moc(self):
		PhienVimda._moc_trong_tien_trinh = time.time()
		with suppress(redis.exceptions.RedisError):
			frappe.cache.set(frappe.cache.make_key(KHOA_MOC), str(PhienVimda._moc_trong_tien_trinh), ex=60)

	def _cho(self, cho_them: float):
		cac_moc = [PhienVimda._moc_trong_tien_trinh]
		with suppress(redis.exceptions.RedisError):
			chuoi = frappe.cache.get(frappe.cache.make_key(KHOA_MOC))
			cac_moc.append(float(chuoi) if chuoi else None)
		moc = max((m for m in cac_moc if m is not None), default=None)
		con_lai = 0
		if moc is not None:
			# Kẹp: đồng hồ bị chỉnh lùi (mốc ở tương lai) cũng không chờ quá một nhịp
			con_lai = min(GIAN_CACH, max(0, moc + GIAN_CACH - time.time()))
		if con_lai + cho_them > 0:
			time.sleep(con_lai + cho_them)
