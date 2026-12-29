# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Kiểm tra số lưu hành (FR-04, TC-09, TC-10)."""

import frappe
from frappe.tests.utils import FrappeTestCase

from miyano_erp.tbyt import constants
from miyano_erp.tbyt.doctype.tbyt_marketing_authorization.test_tbyt_marketing_authorization import (
	DOCTYPE,
	make_authorization,
)
from miyano_erp.tbyt.so_luu_hanh import chuan_hoa_so, co_so, kiem_dinh_dang, loai_theo_so


def so_moi(duoi: str) -> str:
	"""Số lưu hành có phần đầu ngẫu nhiên, để không đụng ràng buộc duy nhất với dữ liệu sẵn trên site."""
	return f"{int(frappe.generate_hash(length=10), 16)}{duoi}"


class TestSoLuuHanh(FrappeTestCase):
	def test_chuan_hoa(self):
		self.assertEqual(chuan_hoa_so(" 260002566/PCBB-HCM "), "260002566/PCBB-HCM")
		self.assertEqual(chuan_hoa_so("2602598\u00d0KLH/HTTB-\u00d0KKD"), "2602598ĐKLH/HTTB-ĐKKD")

	def test_chuan_hoa_khoang_trang_va_chu_d_to_hop(self):
		self.assertEqual(chuan_hoa_so("260002566 /\u00a0PCBB\u200b-HCM\t\n"), "260002566/PCBB-HCM")
		for chu_d in ("D\u0335", "D\u0336", "\u0189"):
			self.assertEqual(chuan_hoa_so(f"2602598{chu_d}KLH/BYT"), "2602598\u0110KLH/BYT")
		self.assertEqual(chuan_hoa_so(None), "")

	def test_loai(self):
		self.assertEqual(loai_theo_so("220000596/PCBA-HCM"), ("A",))
		self.assertEqual(loai_theo_so("260002566/PCBB-HN"), ("B",))
		self.assertEqual(loai_theo_so("260002566/PCBB-BYT"), ("B",))
		self.assertEqual(loai_theo_so("2402699ĐKLH/BYT-HTTB"), ("C", "D"))
		self.assertEqual(loai_theo_so("2100277ĐKLH/BYT-TB-CT"), ("C", "D"))
		self.assertEqual(loai_theo_so("_TEST-SLH-001"), ())
		self.assertEqual(loai_theo_so(None), ())

	def test_bao_loi(self):  # TC-09, TC-10
		for so in ("2602598DKLH/HTTB-ĐKKD", "2602598dklh/HTTB-ĐKKD", "123GPNK/BYT"):
			self.assertRaises(frappe.ValidationError, kiem_dinh_dang, so)

	def test_so_hop_le_khong_bao_loi(self):
		for so in ("2602598ĐKLH/HTTB-ĐKKD", "2602598\u00d0KLH/BYT", "_TEST-SLH-001", "", None):
			kiem_dinh_dang(so)

	def test_luu_ban_ghi_chuan_hoa_va_tu_nhan_loai(self):
		so = so_moi("/PCBA-HCM")
		doc = make_authorization(so_luu_hanh=f" {so} ", phan_loai="B")
		self.assertEqual(doc.so_luu_hanh, so)
		self.assertEqual(doc.phan_loai, "A")
		self.assertEqual(doc.loai_hinh, constants.LOAI_HINH_CONG_BO)

	def test_luu_ban_ghi_so_dang_ky_khai_sai_loai(self):
		with self.assertRaises(frappe.ValidationError):
			make_authorization(so_luu_hanh=so_moi("ĐKLH/BYT-HTTB"), phan_loai="B")
		doc = make_authorization(so_luu_hanh=so_moi("ĐKLH/BYT-HTTB"), phan_loai="D")
		self.assertEqual(doc.phan_loai, "D")

	def test_luu_ban_ghi_so_sai_dinh_dang(self):
		with self.assertRaises(frappe.ValidationError):
			make_authorization(so_luu_hanh=so_moi("DKLH/BYT-HTTB"), phan_loai="C")

	def test_luu_ban_ghi_so_khong_nhan_ra(self):
		so = f"_TEST-SLH-{frappe.generate_hash(length=8)}"
		doc = make_authorization(so_luu_hanh=so, phan_loai="C")
		self.assertEqual((doc.so_luu_hanh, doc.phan_loai), (so, "C"))

	def test_luu_chu_so_huu_so_va_ncc_cung_cap(self):
		meta = frappe.get_meta(DOCTYPE)
		self.assertEqual(meta.get_field("chu_so_huu_so").fieldtype, "Data")
		ncc = meta.get_field("ncc_cung_cap")
		self.assertEqual((ncc.fieldtype, ncc.options), ("Link", "Supplier"))

	def test_co_so(self):
		co = make_authorization(so_luu_hanh=so_moi("/PCBB-HN"))
		self.assertTrue(co_so({"so_luu_hanh": co.name}))

		chua_co = make_authorization(so_luu_hanh=None, trang_thai=constants.AUTH_STATUS_PENDING)
		self.assertFalse(co_so({"so_luu_hanh": chua_co.name}))

		khong_chu_so = make_authorization(so_luu_hanh="_TEST-SLH-CHUA-CAP")
		self.assertFalse(co_so({"so_luu_hanh": khong_chu_so.name}))

		for item in ({}, {"so_luu_hanh": None}, {"so_luu_hanh": "_TEST-KHONG-CO-BAN-GHI"}):
			self.assertFalse(co_so(item))

	def test_chuan_hoa_chu_d_thuong_giong(self):
		for chu_d in ("\u00f0", "d\u0335", "d\u0336"):
			self.assertEqual(chuan_hoa_so(f"2602598{chu_d}klh/byt"), "2602598\u0111klh/byt")

	def test_thong_bao_loi_khong_chen_the_html(self):
		the = "<img/src=x/onerror=1>"
		for so, phan_loai in ((f"{the}DKLH", "C"), (f"{the}GPNK/BYT", "C"), (f"{the}ĐKLH/BYT", "B")):
			doc = frappe.new_doc(DOCTYPE)
			doc.so_luu_hanh = so
			doc.phan_loai = phan_loai
			with self.assertRaises(frappe.ValidationError) as loi:
				doc.validate()
			thong_bao = str(loi.exception)
			self.assertNotIn(the, thong_bao)
			self.assertIn("&lt;img", thong_bao)
