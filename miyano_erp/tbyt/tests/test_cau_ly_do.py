# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Câu lý do hệ thống viết: lưu tiếng Việt, hiện theo ngôn ngữ người xem. Bản dịch đọc từ tệp, không đụng DB."""

import unittest
from unittest.mock import patch

from miyano_erp.tbyt import cau_ly_do as c
from miyano_erp.tbyt.tests.test_ban_dich_kiem_soat import CO_DAU, _ban_dich

TU_DIEN = {ngon_ngu: _ban_dich(ngon_ngu) for ngon_ngu in ("vi", "en", "ja")}


def _tra(chuoi, lang=None, context=None):
	return TU_DIEN[lang].get((chuoi, "")) or chuoi


@patch.object(c, "_", _tra)
class TestCauLyDo(unittest.TestCase):
	def _mau(self):
		"""Mỗi mẫu một câu thật, dựng như nơi ghi dựng."""
		gia_tri = {
			c.THIEU_CHU: ("ERP",),
			c.CO_TRONG_TEP: ("RM301-02", "FSC.pdf | LOA.pdf"),
			c.TEP_CHUA_DOC: ("Label.zip",),
			c.TRUNG_NHIEU_DONG: (2,),
			c.NHIEU_HO_SO: (3, "HS1 (A, B Co, Còn hiệu lực)", "HS2 (C Co, đã thu hồi); HS3 (Hết hiệu lực)"),
			c.KHAC_LAN_TRUOC: ("chủ sở hữu số, phụ lục",),
			c.VAN_DAT: ("ok",),
			c.DOI_CHU: ("A Corp", "B Inc"),
			c.SO_MAT_HIEU_LUC: ("123/PCBB-HN", "Bị thu hồi"),
			c.SO_HET_HAN: ("123/PCBB-HN", "Hết hiệu lực", "30/01/2027"),
			c.TU_HUY: ("T06", "Đủ điều kiện"),
			c.DA_CHUYEN_SANG: ("YC-NCC-0001",),
		}
		gia_tri[c.NHIEU_HO_SO_CHUA_RO] = gia_tri[c.NHIEU_HO_SO]
		return [mau.format(*gia_tri.get(mau, ())) for mau in c.MAU_CAU]

	def test_moi_mau_deu_dich_het(self):
		for cau in self._mau():
			with self.subTest(cau):
				self.assertEqual(c.dich(cau, "vi"), cau)
				for lang in ("en", "ja"):
					self.assertIsNone(CO_DAU.search(c.dich(cau, lang)), c.dich(cau, lang))

	def test_nhieu_ho_so(self):
		cau = c.NHIEU_HO_SO_CHUA_RO.format(2, "HS1 (A, B Co, Còn hiệu lực)", "HS2 (đã thu hồi)")
		self.assertEqual(
			c.dich(cau, "en"),
			"this number has 2 dossiers on VIMDA; compared with HS1 (A, B Co, Valid), other dossiers:"
			" HS2 (revoked). It is not clear which dossier belongs to this item",
		)

	def test_nhieu_cau_trong_mot_o(self):
		cau = "; ".join((c.MAT_DONG, c.KHAC_LAN_TRUOC.format("chủ sở hữu số, phụ lục"), c.CHUA_RO_HO_SO))
		self.assertEqual(
			c.dich(cau, "en"),
			"the approved appendix row is no longer on VIMDA; changed since the previous check:"
			" marketing authorization holder, appendix; the number has more than one dossier on VIMDA;"
			" it is not clear which one belongs to the item",
		)
		cau = ", ".join((c.THIEU_MA, c.CACH_VIET_KHAC, c.TRUNG_NHIEU_DONG.format(2)))
		self.assertEqual(
			c.dich(cau, "en"),
			"ERP has no product code recorded, written differently, matches 2 appendix rows",
		)

	def test_chu_nguoi_dung_giu_nguyen(self):
		for chu in ("Sai mã, NCC gửi lại", "đã xem; cách viết khác nhau", "PO: gấp", "", "{0}"):
			self.assertEqual(c.dich(chu, "en"), chu)
		self.assertEqual(c.dich(None, "en"), "")
		self.assertEqual(c.dich("Vẫn đạt: phụ lục {0}\nđã xem", "en"), "Still compliant: phụ lục {0}\nđã xem")

	def test_dong_thoi_gian(self):
		self.assertEqual(
			c.dich_dong_thoi_gian("T12: dòng phụ lục đã duyệt không còn trên VIMDA", "en"),
			"T12: the approved appendix row is no longer on VIMDA",
		)
		self.assertEqual(c.dich_dong_thoi_gian("T07: Không khớp", "en"), "T07: Not Matched")
		self.assertEqual(
			c.dich_dong_thoi_gian("T07: &lt;b&gt;mã khác&lt;/b&gt;", "en"), "T07: &lt;b&gt;mã khác&lt;/b&gt;"
		)
