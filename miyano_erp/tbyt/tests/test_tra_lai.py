# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Số có thời hạn (FR-12) và tra lại VIMDA 30 ngày (FR-11). Không gọi mạng."""

from unittest.mock import patch

import frappe
from frappe.utils import getdate

from miyano_erp.tbyt import doi_chieu
from miyano_erp.tbyt.constants import (
	AUTH_STATUS_EXPIRED,
	AUTH_STATUS_PENDING,
	AUTH_STATUS_VALID,
	TT_CHO_TRA,
	TT_DU_DIEU_KIEN,
	TT_TAM_NGUNG,
)
from miyano_erp.tbyt.expiry import het_han_so_luu_hanh, update_document_status
from miyano_erp.tbyt.tests.test_doi_chieu import SO, NenDoiChieu, cac_ma, co, item, ket_qua_dat, tao_mat_hang
from miyano_erp.tbyt.tests.tien_ich import gia_giao_dich, thu_tu_khoa, vao_ngay

LOAI_IVD = "Số IVD cấp từ 2020"


class TestSoCoThoiHan(NenDoiChieu):
	def setUp(self):
		super().setUp()
		gia_giao_dich(self)

	def _so_co_han(self, duoi="HAN", han="2027-01-30"):
		return self._tao_so(duoi, khong_thoi_han=0, loai_co_thoi_han=LOAI_IVD, ngay_het_han=han)

	def _so(self, so, truong="trang_thai"):
		return frappe.db.get_value(SO, so, truong)

	def test_so_co_thoi_han(self):  # TC-35 phần 2
		so = self._so_co_han()
		a, b = self._du_dieu_kien(so), self._du_dieu_kien(so)
		vo_han = self._du_dieu_kien()
		with vao_ngay("2027-01-29"):
			self.assertNotIn(so, het_han_so_luu_hanh())
		self.assertEqual((item(a), self._so(so)), (TT_DU_DIEU_KIEN, AUTH_STATUS_VALID))
		with vao_ngay("2027-01-30"):
			update_document_status()
			self.assertNotIn(so, het_han_so_luu_hanh())
		self.assertEqual(self._so(so), AUTH_STATUS_EXPIRED)
		for ma in (a, b):
			self.assertEqual((item(ma), co(ma), cac_ma(ma)[-1]), (TT_TAM_NGUNG, (0, 0), "T09"))
		log = frappe.get_last_doc("TBYT Status Log", {"mat_hang": a})
		self.assertEqual((log.tac_vu, AUTH_STATUS_EXPIRED in log.ly_do), ("Số hết hạn", True))
		self.assertEqual(item(vo_han), TT_DU_DIEU_KIEN)

	def test_ban_ghi_cu_sai_dinh_dang_van_tam_ngung(self):
		so = self._so_co_han()
		ma = self._du_dieu_kien(so)
		frappe.db.set_value(SO, so, {"so_luu_hanh": f"{self.suffix}DKLH/BYT-HTTB", "loai_co_thoi_han": None})
		self.assertIn(so, het_han_so_luu_hanh("2027-01-30"))
		self.assertEqual((item(ma), co(ma), self._so(so)), (TT_TAM_NGUNG, (0, 0), AUTH_STATUS_EXPIRED))

	def test_mot_so_loi_khong_dung_cac_so_khac(self):
		cac_so = [self._so_co_han(f"L{i}") for i in range(3)]
		ma = [self._du_dieu_kien(so) for so in cac_so]
		that = doi_chieu.ghi_so_mat_hieu_luc

		def ghi(so, **kw):
			that(so, **kw)
			if so == cac_so[1]:
				raise ValueError("hỏng")

		with patch.object(doi_chieu, "ghi_so_mat_hieu_luc", ghi):
			da_doi = het_han_so_luu_hanh("2027-01-30")
		self.assertEqual([so for so in da_doi if so in cac_so], [cac_so[0], cac_so[2]])
		self.assertEqual([item(m) for m in ma], [TT_TAM_NGUNG, TT_DU_DIEU_KIEN, TT_TAM_NGUNG])
		self.assertTrue(frappe.db.exists("Error Log", {"method": ("like", f"%{cac_so[1]}%")}))

	def test_xung_dot_thi_lam_lai(self):
		so = self._so_co_han()
		ma = self._du_dieu_kien(so)
		that, con_lai = doi_chieu.ghi_so_mat_hieu_luc, [frappe.QueryDeadlockError]

		def ghi(*args, **kw):
			that(*args, **kw)
			if con_lai:
				raise con_lai.pop()

		with patch.object(doi_chieu, "ghi_so_mat_hieu_luc", ghi):
			self.assertIn(so, het_han_so_luu_hanh("2027-01-30"))
		self.assertEqual((item(ma), cac_ma(ma).count("T09")), (TT_TAM_NGUNG, 1))

	def test_khoa_so_truoc_mat_hang(self):
		self._du_dieu_kien(self._so_co_han())
		self.assertEqual(thu_tu_khoa(lambda: het_han_so_luu_hanh("2027-01-30"), SO, "Item"), [SO, "Item"])

	def test_bo_vo_thoi_han_phai_co_loai_va_ngay(self):
		doc = frappe.get_doc(SO, self.so)
		self.assertEqual((frappe.new_doc(SO).khong_thoi_han, doc.loai_co_thoi_han or ""), (1, ""))
		for truong in (
			{"khong_thoi_han": 0},
			{"khong_thoi_han": 0, "loai_co_thoi_han": LOAI_IVD},
			{"khong_thoi_han": 0, "ngay_het_han": "2027-01-30"},
			{"khong_thoi_han": 1, "loai_co_thoi_han": LOAI_IVD},
			# chưa cấp số cũng vậy
			{"khong_thoi_han": 0, "loai_co_thoi_han": LOAI_IVD, "trang_thai": AUTH_STATUS_PENDING},
		):
			with self.subTest(**truong):
				doc = frappe.get_doc(SO, self.so)
				doc.update(truong)
				self.assertRaises(frappe.ValidationError, doc.save)
		self._doi_so(khong_thoi_han=0, loai_co_thoi_han=LOAI_IVD, ngay_het_han="2027-01-30")
		self.assertEqual(self._so(self.so, "ngay_het_han"), getdate("2027-01-30"))

	def test_ban_ghi_cu_chi_bi_kiem_khi_doi_phan_thoi_han(self):
		frappe.db.set_value(SO, self.so, {"khong_thoi_han": 0, "ngay_het_han": "2027-01-30"})
		self._doi_so(hang_nhap_khau=0)
		self.assertRaises(frappe.ValidationError, self._doi_so, ngay_het_han="2027-02-28")
		self._doi_so(ngay_het_han="2027-02-28", loai_co_thoi_han=LOAI_IVD)

	def test_duyet_khong_tu_tich_vo_thoi_han(self):
		so = self._so_co_han()
		ma = tao_mat_hang(so)
		ket_qua = ket_qua_dat(ma)
		frappe.db.set_value(SO, so, "ngay_het_han", None)
		self.assertRaises(frappe.ValidationError, self._duyet, ket_qua)
		self.assertEqual((item(ma), self._so(so, "khong_thoi_han")), (TT_CHO_TRA, 0))
