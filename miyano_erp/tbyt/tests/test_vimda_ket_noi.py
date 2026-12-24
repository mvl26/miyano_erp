# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Kết nối cổng VIMDA. Không bài nào gọi mạng: giả ở `HTTPAdapter.send`, phần còn lại của requests chạy thật."""

import hashlib
import io
import ssl
from types import SimpleNamespace
from unittest.mock import patch

import frappe
import redis
import requests
from frappe.tests.utils import FrappeTestCase
from frappe.utils.synchronization import filelock

from miyano_erp.tbyt.vimda import ket_noi
from miyano_erp.tbyt.vimda.ket_noi import DangTraVimda, LoiVimda, PhienVimda, TuChoiVimda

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


class TepNhoGiot(TepVoTan):
	def __init__(self, ca_bai):
		super().__init__()
		self.ca_bai = ca_bai

	def read(self, so_byte=None):
		self.ca_bai.gio += 50
		return super().read(so_byte)


class TestKetNoiVimda(FrappeTestCase):
	def setUp(self):
		self.gio = 1000.0
		self.lan_cho = []
		self.yeu_cau = []
		self.kich_ban = []
		dong_ho = SimpleNamespace(time=lambda: self.gio, monotonic=lambda: self.gio, sleep=self._ngu)
		for doi_tuong, ten, gia in (
			# Chỉ thay đồng hồ của ket_noi: khoá tệp và redis vẫn chạy giờ thật
			(ket_noi, "time", dong_ho),
			(requests.adapters.HTTPAdapter, "send", self._gui),
			(PhienVimda, "_moc_trong_tien_trinh", None),
		):
			va = patch.object(doi_tuong, ten, gia, create=True)
			va.start()
			self.addCleanup(va.stop)
		frappe.cache.delete_value(ket_noi.KHOA_MOC)
		self.addCleanup(frappe.cache.delete_value, ket_noi.KHOA_MOC)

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

	def test_cho_bu_phan_con_thieu(self):
		with PhienVimda() as phien:
			phien.lay_trang(URL)
			self.gio += 0.5
			phien.lay_trang(URL)
		self.assertEqual(self.lan_cho, [1.5])

	def _tien_trinh_khac_ghi_moc(self, moc):
		# Ghi thẳng redis: tiến trình khác không đụng được vào bản nhớ frappe.local.cache của ta
		frappe.cache.set(frappe.cache.make_key(ket_noi.KHOA_MOC), str(moc), ex=60)

	def test_moc_do_tien_trinh_khac_ghi(self):
		with PhienVimda() as phien:
			phien.lay_trang(URL)
		self.gio += 10
		self._tien_trinh_khac_ghi_moc(self.gio - 1.25)
		with PhienVimda() as phien:
			phien.lay_trang(URL)
		self.assertEqual(self.lan_cho, [0.75])

	def test_moc_o_tuong_lai_chi_cho_mot_nhip(self):
		self._tien_trinh_khac_ghi_moc(self.gio + 3600)
		with PhienVimda() as phien:
			phien.lay_trang(URL)
		self.assertEqual(self.lan_cho, [2.0])

	def test_redis_loi_van_giu_nhip_trong_tien_trinh(self):
		loi = redis.exceptions.ConnectionError("redis tắt")
		with patch.object(frappe.cache, "get", side_effect=loi):
			with patch.object(frappe.cache, "set", side_effect=loi):
				with PhienVimda() as phien:
					phien.lay_trang(URL)
				with PhienVimda() as phien:
					phien.lay_trang(URL)
		self.assertEqual(self.lan_cho, [2.0])

	def test_charset_la_lui_ve_utf8(self):
		self.kich_ban = [phan_hoi("Thiết bị".encode(), content_type="text/html; charset=khong-co")]
		with PhienVimda() as phien:
			self.assertEqual(phien.lay_trang(URL), "Thiết bị")

	def test_404_cua_tep_khong_thu_lai_cua_trang_thi_co(self):
		for ma in (404, 410):
			self.kich_ban = [phan_hoi(ma=ma)] * 3
			self.yeu_cau.clear()
			with PhienVimda() as phien, self.assertRaises(TuChoiVimda):
				phien.lay_tep(TEP)
			self.assertEqual(len(self.yeu_cau), 1)
			self.kich_ban = [phan_hoi(ma=ma) for _lan in range(3)]
			self.yeu_cau.clear()
			with PhienVimda() as phien, self.assertRaises(LoiVimda) as loi:
				phien.lay_trang(URL)
			self.assertNotIsInstance(loi.exception, TuChoiVimda)
			self.assertEqual(len(self.yeu_cau), 3)

	def test_khoa_dang_bi_giu(self):
		with patch.object(ket_noi, "CHO_KHOA", 0.1), filelock(ket_noi.TEN_KHOA):
			with self.assertRaises(DangTraVimda):
				with PhienVimda() as phien:
					phien.lay_trang(URL)
		self.assertEqual(self.yeu_cau, [])
		self.assertTrue(issubclass(DangTraVimda, LoiVimda))

	def test_phien_long_nhau_bi_tu_choi(self):
		with patch.object(ket_noi, "CHO_KHOA", 0.1), PhienVimda() as ngoai:
			with self.assertRaises(DangTraVimda):
				with PhienVimda():
					pass
			# Phiên ngoài vẫn dùng được, vẫn giữ khoá
			self.assertEqual(ngoai.lay_trang(URL), "ok")

	def test_khoa_nha_sau_loi(self):
		with patch.object(ket_noi, "CHO_KHOA", 0.1):
			with self.assertRaises(ZeroDivisionError), PhienVimda():
				1 / 0
			with filelock(ket_noi.TEN_KHOA, timeout=0.1):
				pass

	def test_ngoai_with_thi_tu_choi(self):
		phien = PhienVimda()
		with self.assertRaises(RuntimeError):
			phien.lay_trang(URL)
		with phien:
			pass
		with self.assertRaises(RuntimeError):
			phien.lay_tep(TEP)
		self.assertEqual(self.yeu_cau, [])

	def test_dia_chi_hong_la_loi_vimda(self):
		with PhienVimda() as phien, self.assertRaises(LoiVimda):
			phien.lay_tep("https://[hong/a.pdf")
		self.assertEqual(self.yeu_cau, [])

	def test_chuyen_huong_toi_dia_chi_hong(self):
		self.kich_ban = [phan_hoi(ma=302, location="https://[hong") for _i in range(3)]
		with PhienVimda() as phien, self.assertRaises(LoiVimda):
			phien.lay_tep(TEP)

	def test_tai_qua_lau(self):
		tep = [TepNhoGiot(self) for _i in range(3)]
		self.kich_ban = [phan_hoi(t) for t in tep]
		with PhienVimda() as phien, self.assertRaises(LoiVimda):
			phien.lay_tep(TEP)
		# 50 giây một khúc, hạn 120 giây: khúc thứ ba là dừng
		self.assertEqual([t.da_doc for t in tep], [3 * ket_noi.KHUC] * 3)

	def test_kiem_hong_ca_ba_lan(self):
		def kiem(trang):
			raise LoiVimda("thiếu bảng")

		with PhienVimda() as phien, self.assertRaises(LoiVimda):
			phien.lay_trang(URL, kiem=kiem)
		self.assertEqual(len(self.yeu_cau), 3)
