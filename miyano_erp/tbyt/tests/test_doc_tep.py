# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Đọc chữ của tệp scan, đoán loại giấy và hạn. Không gọi mạng, không đụng DB.

Bài đọc scan chạy thật Tesseract: hỏng ở đây nghĩa là máy cài thiếu thư viện hoặc thiếu dữ liệu ngôn ngữ.
"""

import io
import subprocess
import unittest
import zipfile
from datetime import date
from unittest.mock import patch

from PIL import Image, ImageDraw, ImageFont

from miyano_erp.tbyt.tests.pdf_mau import minimal_pdf_bytes
from miyano_erp.tbyt.tests.test_vimda_tra_so import MAU
from miyano_erp.tbyt.vimda import doc_chu, doc_trang, loc_trang, nhan_dang
from miyano_erp.tbyt.vimda.doc_tep_rieng import CHI_CHU


def pdf_scan(*cac_trang: str) -> bytes:
	"""PDF chỉ có ảnh chữ, như giấy scan."""
	anh = []
	for chu in cac_trang:
		trang = Image.new("L", (1650, 1000), 255)
		ImageDraw.Draw(trang).multiline_text(
			(100, 100), chu, fill=0, font=ImageFont.load_default(44), spacing=30
		)
		anh.append(trang)
	ra = io.BytesIO()
	anh[0].save(ra, "PDF", save_all=True, append_images=anh[1:], resolution=200)
	return ra.getvalue()


CFS_SCAN = (
	"CONSULAR AUTHENTICATION\nCountry Viet Nam",
	"CERTIFICATE FOR EXPORTATION OF MEDICAL PRODUCTS\nCertificate No: SNY-1197\n"
	"Manufacturer: Example Biotech Co., Ltd.\nThis certification valid until: 2026-03-27",
)


class TestDocChu(unittest.TestCase):
	def test_du_thu_vien(self):
		self.assertEqual(doc_chu.thieu_thu_vien(), [])

	def test_doc_pdf_scan(self):
		kq = doc_chu.doc_tep(pdf_scan(*CFS_SCAN))
		self.assertEqual((kq.du, kq.ocr, kq.doc_lai), (True, True, False))
		self.assertEqual(len(kq.chu.split("\f")), 2)
		self.assertEqual(nhan_dang.theo_chu(kq.chu), nhan_dang.CFS)
		self.assertEqual(nhan_dang.ngay_het_han(kq.chu), date(2026, 3, 27))

	def test_dung_khi_da_biet_loai_va_han(self):
		"""Trang sau trang có đủ loại và hạn thì để lại, đọc tiếp được đúng các trang đó."""
		tep = pdf_scan(*CFS_SCAN, "ANNEX\nCat. No. RM301-02", "LAST PAGE")
		kq = doc_chu.doc_tep(tep)
		self.assertEqual((kq.du, kq.doc_lai, kq.so_trang, kq.chua_doc), (False, False, 4, (2, 3)))
		self.assertEqual(nhan_dang.ngay_het_han(kq.chu), date(2026, 3, 27))
		them = doc_chu.doc_trang_scan(tep, [2], 60)
		self.assertEqual(list(them), [2])
		self.assertIn("RM301-02", them[2])

	def test_chua_ro_loai_thi_xem_toi_muoi_trang(self):
		kq = doc_chu.doc_tep(pdf_scan(*(f"PAGE NUMBER {i}" for i in range(12))))
		self.assertEqual((kq.so_trang, kq.chua_doc), (12, (10, 11)))

	def test_chi_lay_chu_co_san(self):
		kq = doc_chu.doc_tep(pdf_scan(*CFS_SCAN), che_do=CHI_CHU)
		self.assertEqual((kq.ocr, kq.du, kq.chua_doc, kq.chu.strip()), (False, False, (0, 1), ""))

	def test_doc_docx(self):
		goi = io.BytesIO()
		with zipfile.ZipFile(goi, "w") as z:
			z.writestr("word/document.xml", "<w:p><w:t>GIẤY ỦY </w:t><w:t>QUYỀN</w:t></w:p>")
		kq = doc_chu.doc_tep(goi.getvalue())
		self.assertEqual((kq.chu.strip(), kq.du, kq.ocr), ("GIẤY ỦY QUYỀN", True, False))

	def test_tep_khong_doc_duoc(self):
		"""Tệp lạ, hỏng, trang trắng: chưa đọc được, không ném lỗi, cũng không đọc lại mãi."""
		for noi_dung in (b"", b"Rar!\x1a\x07", b"%PDF-1.4 hong", minimal_pdf_bytes()):
			kq = doc_chu.doc_tep(noi_dung)
			self.assertEqual((kq.chu, kq.du, kq.doc_lai), ("", False, False), noi_dung[:12])

	def test_thieu_thu_vien_thi_lan_sau_doc_lai(self):
		loi = subprocess.CalledProcessError(1, "python")
		with (
			patch.object(doc_chu, "find_spec", return_value=None),
			patch.object(doc_chu.subprocess, "run", side_effect=loi),
		):
			self.assertEqual(doc_chu.thieu_thu_vien(), list(doc_chu.THU_VIEN))
			self.assertTrue(doc_chu.doc_tep(b"%PDF").doc_lai)

	def test_het_gio_chung_thi_de_lan_sau(self):
		with patch.object(doc_chu.subprocess, "run") as chay:
			self.assertTrue(doc_chu.doc_tep(b"%PDF", 0).doc_lai)
		chay.assert_not_called()


class TestNhanDang(unittest.TestCase):
	def test_theo_ten(self):
		for ten, loai in (
			("FSC.pdf", nhan_dang.CFS),
			("1.CFS-提取仪&试剂.pdf", nhan_dang.CFS),
			("LOA.pdf", nhan_dang.UY_QUYEN),
			("Giấy_ủy_quyền 2025.pdf", nhan_dang.UY_QUYEN),
			("IFU RM301 VENBA11.pdf", nhan_dang.HDSD),
			("Outer Label-RM301.pdf", nhan_dang.NHAN),
			("ISO13485_2026.pdf", nhan_dang.ISO),
			("ISO 14971 report.pdf", None),
			("7.2 SDS.pdf", None),
			("Load test.pdf", None),
			("", None),
		):
			with self.subTest(ten):
				self.assertEqual(nhan_dang.theo_ten(ten), loai)

	def test_theo_chu(self):
		for chu, loai in (
			("GIẤY CHỨNG NHẬN\nđã được đánh giá phù hợp với tiêu chuẩn ISO 13485:2016", nhan_dang.ISO),
			("THƯ ỦY QUYỀN\nLETTER OF AUTHORIZATION ... ISO 13485", nhan_dang.UY_QUYEN),
			("MẪU NHÃN PHỤ DỰ KIẾN. Đọc kỹ hướng dẫn sử dụng", nhan_dang.NHAN),
			# trang công chứng đứng trước, giấy thật ở trang sau
			("CHỨNG NHẬN LÃNH SỰ\fCERTIFICATE OF FREE SALE", nhan_dang.CFS),
			("Thông báo thay đổi thông tin", None),
			("", None),
		):
			with self.subTest(chu):
				self.assertEqual(nhan_dang.theo_chu(chu), loai)

	def test_ngay_het_han(self):
		for chu, ngay in (
			("valid until: 2026-03-27", date(2026, 3, 27)),
			("Expiry date: 31 December 2027", date(2027, 12, 31)),
			("Expiration Date: Dec. 31, 2027", date(2027, 12, 31)),
			("có hiệu lực đến ngày 05 tháng 6 năm 2028", date(2028, 6, 5)),
			("Ngày hết hạn: 30/04/2028", date(2028, 4, 30)),
			("有效期至: 2028年4月30日", date(2028, 4, 30)),
			("expiry date: 03/04/2028", None),  # tháng 3 hay tháng 4
			("My commission expires 05/22/2030", None),  # của công chứng viên
			("valid until 2026-03-27 ... valid until 2027-03-27", None),
			("valid until 2026-13-45", None),
		):
			with self.subTest(chu):
				self.assertEqual(nhan_dang.ngay_het_han(chu), ngay)


class TestTepTrenTrang(unittest.TestCase):
	def test_ban_luu_ra_cung_cac_tep(self):
		"""Bản trước đã lưu từ trước tính năng này: đọc tệp từ bản lưu, không hỏi cổng lại."""
		so_ten = 0
		for trang in sorted(MAU.glob("*/chi_tiet.html")):
			with self.subTest(trang.parent.name):
				html = trang.read_text(encoding="utf-8")
				goc = doc_trang.doc_chi_tiet(html).tep
				luu = doc_trang.doc_tep_ban_luu(loc_trang.loc_trang(html, "1", "HS", "/x"))
				self.assertEqual(
					{(t.nhan, doc_trang_url(t.url)) for t in luu},
					{(t.nhan, doc_trang_url(t.url)) for t in goc},
				)
				so_ten += sum(bool(t.ten) for t in goc)
		self.assertGreater(so_ten, 0)


def doc_trang_url(url: str) -> str:
	return url.removeprefix(loc_trang.CONG)
