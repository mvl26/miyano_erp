# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Nhập số thì tự điền từ VIMDA. Không gọi mạng: phiên giả trả hồ sơ mẫu thật."""

from contextlib import nullcontext
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase

from miyano_erp.tbyt import dien_so
from miyano_erp.tbyt.constants import AUTH_STATUS_REVOKED, AUTH_STATUS_VALID
from miyano_erp.tbyt.doctype.tbyt_marketing_authorization.test_tbyt_marketing_authorization import (
	make_authorization,
	make_manufacturer,
)
from miyano_erp.tbyt.tests.test_vimda_tra_so import PhienGia, PhienHaiHoSo, bang_thu_hoi
from miyano_erp.tbyt.tests.tien_ich import CAI_DAT
from miyano_erp.tbyt.vimda.ket_noi import DangTraVimda, LoiVimda

BOM = "2602598ĐKLH/HTTB-ĐKKD"
HAI = "2100031ĐKLH/BYT-TB-CT"


class TestDienSo(FrappeTestCase):
	def setUp(self):
		super().setUp()
		self.addCleanup(frappe.db.rollback)
		frappe.db.set_single_value(CAI_DAT, "bat_tra_vimda", 1)
		frappe.db.delete("Manufacturer", {"name": ["like", "%AMPALL%"]})
		frappe.db.delete("TBYT Marketing Authorization", {"so_luu_hanh": ["in", (BOM, HAI)]})

	def _tra(self, phien, so=BOM):
		def mo():
			if isinstance(phien, Exception):
				raise phien
			return nullcontext(phien)

		with patch.object(dien_so, "PhienVimda", mo):
			return dien_so.tra_de_dien(so)

	def test_dien_du(self):
		kq = self._tra(PhienGia("c_bom_tiem_dien"), " 2602598 ĐKLH/HTTB-ĐKKD")
		(ho_so,) = kq["ho_so"]
		self.assertEqual(
			(ho_so["truong"]["trang_thai"], ho_so["truong"]["phan_loai"]), (AUTH_STATUS_VALID, "C")
		)
		self.assertRegex(ho_so["truong"]["ngay_cap"], r"^\d{4}-\d\d-\d\d$")
		self.assertEqual(ho_so["truong"]["miyano_la_chu_so_huu"], 0)
		self.assertEqual(ho_so["ten_hang"], "AMPALL Co., Ltd.")
		self.assertNotIn("chu_so_huu", ho_so["truong"])

	def test_hang_da_co_thi_dung_lai_chua_co_thi_tao(self):
		(ho_so,) = self._tra(PhienGia("c_bom_tiem_dien"))["ho_so"]
		hang = dien_so.hang_cua_ho_so(BOM, ho_so["ma_ho_so"])
		self.assertEqual(hang, "AMPALL Co., Ltd.")
		self.assertEqual(dien_so.hang_cua_ho_so(BOM, ho_so["ma_ho_so"]), hang)
		frappe.db.delete("Manufacturer", {"name": hang})
		make_manufacturer("Ampall")
		self.assertEqual(self._tra(PhienGia("c_bom_tiem_dien"))["ho_so"][0]["truong"]["chu_so_huu"], "Ampall")
		self.assertRaises(frappe.ValidationError, dien_so.hang_cua_ho_so, BOM, "ma-la")

	def test_hai_ho_so(self):
		kq = self._tra(PhienHaiHoSo(HAI), HAI)
		self.assertEqual([h["truong"]["phan_loai"] for h in kq["ho_so"]], ["D", "C"])

	def test_thu_hoi(self):
		ma = self._tra(PhienGia("c_bom_tiem_dien"))["ho_so"][0]["ma_ho_so"]
		kq = self._tra(PhienGia("c_bom_tiem_dien", thu_hoi=bang_thu_hoi(ma)))
		self.assertEqual(kq["ho_so"][0]["truong"]["trang_thai"], AUTH_STATUS_REVOKED)

	def test_khong_dien_duoc(self):
		self.assertEqual(self._tra(PhienGia())["buoc"], "khong_thay")
		self.assertEqual(self._tra(DangTraVimda("x"))["buoc"], "ban")
		self.assertEqual(self._tra(LoiVimda("x"))["buoc"], "loi")
		self.assertRaises(frappe.ValidationError, self._tra, PhienGia(), "2602598DKLH/HTTB-ĐKKD")
		frappe.db.set_single_value(CAI_DAT, "bat_tra_vimda", 0)
		self.assertEqual(self._tra(PhienGia())["buoc"], "tat")

	def test_so_da_co(self):
		so = make_authorization(so_luu_hanh=BOM, phan_loai="C").name
		self.assertEqual(self._tra(PhienGia("c_bom_tiem_dien")), {"buoc": "trung", "ban_ghi": so})
