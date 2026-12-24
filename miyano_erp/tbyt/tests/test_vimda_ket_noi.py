# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Kết nối cổng VIMDA. Không bài nào gọi mạng: giả ở `HTTPAdapter.send`, phần còn lại của requests chạy thật."""

import hashlib
import io
import ssl
from unittest.mock import patch

import requests
from frappe.tests.utils import FrappeTestCase

from miyano_erp.tbyt.vimda import ket_noi
from miyano_erp.tbyt.vimda.ket_noi import LoiVimda, PhienVimda

URL = f"{ket_noi.CONG}/web/guest/van-ban-cong-bo"
TEP = f"{ket_noi.CONG}/documents/10182/1/a.pdf?version=1.0&fileId=2"
SHA256_TRUNG_GIAN = "d160e2de4e56cb10b66c1cb0adcb79cf93c78dcd9db30c2018220262c04063f9"


class TepVoTan:
	def __init__(self):
		self.da_doc = 0

	def read(self, so_byte=None):
		# Đọc không giới hạn (tải hết rồi mới đo) sẽ không bao giờ xong
		assert so_byte, "phải đọc theo từng khúc"
		self.da_doc += so_byte
		return b"x" * so_byte

	def close(self):
		pass


def phan_hoi(noi_dung=b"ok", ma=200, **dau_muc):
	ph = requests.Response()
	ph.status_code = ma
	ph.headers.update({k.replace("_", "-"): v for k, v in dau_muc.items()})
	ph.raw = io.BytesIO(noi_dung) if isinstance(noi_dung, bytes) else noi_dung
	return ph


class TestKetNoiVimda(FrappeTestCase):
	def setUp(self):
		self.gio = 1000.0
		self.lan_cho = []
		self.yeu_cau = []
		self.kich_ban = []
		for doi_tuong, ten, gia in (
			(ket_noi.time, "monotonic", lambda: self.gio),
			(ket_noi.time, "sleep", self._ngu),
			(requests.adapters.HTTPAdapter, "send", self._gui),
			(PhienVimda, "_lan_cuoi", None),
		):
			va = patch.object(doi_tuong, ten, gia)
			va.start()
			self.addCleanup(va.stop)

	def _ngu(self, giay):
		self.lan_cho.append(giay)
		self.gio += giay

	def _gui(self, yeu_cau, **tuy_chon):
		self.yeu_cau.append((yeu_cau, tuy_chon))
		buoc = self.kich_ban.pop(0) if self.kich_ban else phan_hoi()
		if isinstance(buoc, Exception):
			raise buoc
		buoc.url, buoc.request = yeu_cau.url, yeu_cau
		return buoc

	def test_gian_cach_hai_giay(self):
		with PhienVimda() as phien:
			phien.lay_trang(URL)
			phien.lay_trang(URL)
		# Phiên mới và lay_tep vẫn chung một nhịp
		with PhienVimda() as phien:
			phien.lay_tep(TEP)
		self.assertEqual(self.lan_cho, [2.0, 2.0])

	def test_da_qua_hai_giay_thi_khong_cho(self):
		with PhienVimda() as phien:
			phien.lay_trang(URL)
			self.gio += 5
			phien.lay_trang(URL)
		self.assertEqual(self.lan_cho, [])

	def test_thu_lai_roi_duoc(self):
		self.kich_ban = [requests.ConnectionError("đứt"), phan_hoi(ma=500), phan_hoi("Thiết bị".encode())]
		with PhienVimda() as phien:
			self.assertEqual(phien.lay_trang(URL, {"keyword": "1"}), "Thiết bị")
		self.assertEqual(len(self.yeu_cau), 3)
		self.assertIn("keyword=1", self.yeu_cau[0][0].url)
		# Chờ 1, 2 giây cộng với giãn cách
		self.assertEqual(self.lan_cho, [3.0, 4.0])

	def test_ba_lan_loi(self):
		self.kich_ban = [requests.Timeout("chậm")] * 4
		with PhienVimda() as phien, self.assertRaises(LoiVimda):
			phien.lay_trang(URL)
		self.assertEqual(len(self.yeu_cau), 3)

	def test_trang_thieu_bang_cung_thu_lai(self):
		def kiem(trang):
			if trang != "đủ bảng":
				raise LoiVimda("thiếu bảng")

		self.kich_ban = [phan_hoi(b"a"), phan_hoi(b"b"), phan_hoi("đủ bảng".encode())]
		with PhienVimda() as phien:
			self.assertEqual(phien.lay_trang(URL, kiem=kiem), "đủ bảng")
		self.assertEqual(len(self.yeu_cau), 3)

	def test_khong_tat_kiem_chung_chi(self):
		with PhienVimda() as phien:
			phien.lay_trang(URL)
			phien.lay_tep(TEP)
			bo_tiep = phien._phien.get_adapter(URL)
		for yeu_cau, tuy_chon in self.yeu_cau:
			self.assertNotIn(tuy_chon["verify"], (False, None))
			self.assertTrue(tuy_chon["timeout"])
			self.assertEqual(yeu_cau.headers["User-Agent"], ket_noi.USER_AGENT)
		# Ngữ cảnh TLS mà urllib3 thật sự dùng: bắt kiểm chứng chỉ, tên máy, có chứng chỉ trung gian
		_, kho = bo_tiep.build_connection_pool_key_attributes(self.yeu_cau[0][0], True)
		ngu_canh = kho["ssl_context"]
		self.assertEqual(ngu_canh.verify_mode, ssl.CERT_REQUIRED)
		self.assertTrue(ngu_canh.check_hostname)
		self.assertIs(bo_tiep.poolmanager.connection_pool_kw["ssl_context"], ngu_canh)
		dau_van_tay = {hashlib.sha256(c).hexdigest() for c in ngu_canh.get_ca_certs(binary_form=True)}
		self.assertIn(SHA256_TRUNG_GIAN, dau_van_tay)

	def test_tep_khac_ten_mien_bi_tu_choi(self):
		for url in (
			"https://example.com/a.pdf",
			"https://vimda.moh.gov.vn.example.com/a.pdf",
			"https://vimda.moh.gov.vn@example.com/a.pdf",
			"https://example.com\\@vimda.moh.gov.vn/a.pdf",
			"//example.com/a.pdf",
			"http://vimda.moh.gov.vn/a.pdf",
			"file:///etc/passwd",
		):
			with PhienVimda() as phien, self.assertRaises(LoiVimda, msg=url):
				phien.lay_tep(url)
		self.assertEqual(self.yeu_cau, [])

	def test_dia_chi_tuong_doi_thuoc_cong(self):
		with PhienVimda() as phien:
			phien.lay_tep("/documents/a.pdf")
		self.assertEqual(self.yeu_cau[0][0].url, f"{ket_noi.CONG}/documents/a.pdf")

	def test_chuyen_huong_sang_ten_mien_khac_bi_tu_choi(self):
		self.kich_ban = [phan_hoi(ma=302, location="https://example.com/a.pdf")]
		with PhienVimda() as phien, self.assertRaises(LoiVimda):
			phien.lay_tep(TEP)
		self.assertEqual([y.url for y, _ in self.yeu_cau], [TEP])

	def test_chuyen_huong_trong_cong_di_theo_va_gian_cach(self):
		self.kich_ban = [phan_hoi(ma=302, location="/documents/b.pdf"), phan_hoi(b"pdf")]
		with PhienVimda() as phien:
			self.assertEqual(phien.lay_tep(TEP), b"pdf")
		self.assertEqual(self.yeu_cau[1][0].url, f"{ket_noi.CONG}/documents/b.pdf")
		self.assertEqual(self.lan_cho, [2.0])

	def test_tep_qua_lon_dung_doc_va_khong_tai_lai(self):
		tep = TepVoTan()
		self.kich_ban = [phan_hoi(tep)]
		with patch.object(ket_noi, "TOI_DA_TEP", 200_000), PhienVimda() as phien:
			with self.assertRaises(LoiVimda):
				phien.lay_tep(TEP)
		self.assertLess(tep.da_doc, 200_000 + 2 * ket_noi.KHUC)
		self.assertEqual(len(self.yeu_cau), 1)
		self.assertEqual(ket_noi.TOI_DA_TEP, 50 * 1024 * 1024)

	def test_tep_khai_qua_lon_thi_khong_doc(self):
		tep = TepVoTan()
		self.kich_ban = [phan_hoi(tep, content_length=str(60 * 1024 * 1024))]
		with PhienVimda() as phien, self.assertRaises(LoiVimda):
			phien.lay_tep(TEP)
		self.assertEqual(tep.da_doc, 0)
