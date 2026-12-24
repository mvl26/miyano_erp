# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Người phụ trách theo nhóm hàng và khung gửi email (FR-18). Kiểm thư qua Email Queue."""

from unittest.mock import patch

import frappe
from frappe.email.doctype.email_account.email_account import EmailAccount
from frappe.model.rename_doc import rename_doc
from frappe.tests.utils import FrappeTestCase

from miyano_erp.tbyt import thu
from miyano_erp.tbyt.tests.tien_ich import chup_cai_dat, dat_nguoi_duyet, tao_nguoi, tra_cai_dat
from miyano_erp.testing import _ensure_outgoing_email_account

CHU = "TBYT Item Group Owner"
CHA = "_Test TBYT Nhom Cha"
CON = "_Test TBYT Nhom Con"

MAC_DINH = "_test_tbyt_mac_dinh@example.com"
CHINH = "_test_tbyt_chinh@example.com"
DU_PHONG = "_test_tbyt_du_phong@example.com"
DUYET = "_test_tbyt_duyet@example.com"
KHONG_DUYET = "_test_tbyt_khong_duyet@example.com"


def _tao_nhom(ten, cha, la_nhom):
	if not frappe.db.exists("Item Group", ten):
		frappe.get_doc(
			{"doctype": "Item Group", "item_group_name": ten, "parent_item_group": cha, "is_group": la_nhom}
		).insert(ignore_permissions=True)


class TestNguoiPhuTrach(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		_ensure_outgoing_email_account()
		_tao_nhom(CHA, "All Item Groups", 1)
		_tao_nhom(CON, CHA, 0)
		for email in (MAC_DINH, CHINH, DU_PHONG):
			tao_nguoi(email)
		tao_nguoi(DUYET, "Item Manager")
		tao_nguoi(KHONG_DUYET, "Item Manager")

	def setUp(self):
		self.addCleanup(tra_cai_dat, chup_cai_dat())
		self.addCleanup(frappe.set_user, "Administrator")
		frappe.db.delete(CHU)
		for email in (MAC_DINH, CHINH, DU_PHONG, DUYET):
			frappe.db.set_value("User", email, "enabled", 1)
		dat_nguoi_duyet(DUYET)
		self._dat("nguoi_nhan_mac_dinh", MAC_DINH)
		self._dat("bat_email", 1)

	def _dat(self, truong, gia_tri):
		frappe.db.set_single_value("TBYT Settings", truong, gia_tri)
		frappe.clear_document_cache("TBYT Settings", "TBYT Settings")

	def _giao(self, nhom, chinh=CHINH, du_phong=None):
		frappe.set_user(DUYET)
		doc = frappe.get_doc(
			{"doctype": CHU, "item_group": nhom, "nguoi_chinh": chinh, "du_phong": du_phong}
		).insert()
		frappe.set_user("Administrator")
		return doc

	def _nghi(self, *users):
		for user in users:
			frappe.db.set_value("User", user, "enabled", 0)

	def _thu_moi(self, ham):
		"""Chạy `ham`, trả về (kết quả, người nhận của từng Email Queue mới)."""
		truoc = set(frappe.get_all("Email Queue", pluck="name"))
		ket_qua = ham()
		moi = [
			frappe.get_doc("Email Queue", ten)
			for ten in set(frappe.get_all("Email Queue", pluck="name")) - truoc
		]
		return ket_qua, [(sorted(q.recipient for q in m.recipients), m) for m in moi]

	def test_nhom_chua_co_nguoi(self):
		self.assertEqual(thu.nguoi_nhan(CON), {"to": MAC_DINH, "cc": []})

	def test_chua_dat_nguoi_mac_dinh(self):
		self._dat("nguoi_nhan_mac_dinh", None)
		self.assertEqual(thu.nguoi_nhan(CON), {"to": None, "cc": []})

	def test_du_phong_nhan_ban_sao(self):
		self._giao(CON, du_phong=DU_PHONG)
		self.assertEqual(thu.nguoi_nhan(CON), {"to": CHINH, "cc": [DU_PHONG]})

	def test_lay_theo_nhom_cha(self):
		self._giao(CHA)
		self.assertEqual(thu.nguoi_nhan(CON)["to"], CHINH)
		self._giao(CON, chinh=DU_PHONG)
		self.assertEqual(thu.nguoi_nhan(CON)["to"], DU_PHONG)

	def test_nguoi_chinh_da_nghi(self):
		self._giao(CON, du_phong=DU_PHONG)
		self._nghi(CHINH)
		self.assertEqual(thu.nguoi_nhan(CON), {"to": DU_PHONG, "cc": []})
		self._nghi(DU_PHONG)
		self.assertEqual(thu.nguoi_nhan(CON), {"to": MAC_DINH, "cc": []})
		self._nghi(MAC_DINH)
		self.assertEqual(thu.nguoi_nhan(CON), {"to": None, "cc": []})

	def test_gui_vao_hang_doi(self):
		company = frappe.db.get_value("Company", {})
		ket_qua, cac_thu = self._thu_moi(
			lambda: thu.gui(
				[CHINH], "Thu thu", "<p>noi dung</p>", cc=[DU_PHONG], tham_chieu=("Company", company)
			)
		)
		self.assertIs(ket_qua, True)
		((nguoi, hang_doi),) = cac_thu
		self.assertEqual(nguoi, sorted([CHINH, DU_PHONG]))
		self.assertEqual(hang_doi.status, "Not Sent")
		self.assertEqual((hang_doi.reference_doctype, hang_doi.reference_name), ("Company", company))

	def test_gui_bo_nguoi_da_nghi(self):
		self._nghi(CHINH)
		ket_qua, cac_thu = self._thu_moi(lambda: thu.gui([CHINH, DU_PHONG, None], "Thu", "<p>x</p>"))
		self.assertIs(ket_qua, True)
		self.assertEqual([nguoi for nguoi, _ in cac_thu], [[DU_PHONG]])
		ket_qua, cac_thu = self._thu_moi(lambda: thu.gui([CHINH], "Thu", "<p>x</p>"))
		self.assertEqual((ket_qua, cac_thu), (False, []))

	def test_tat_cong_tac(self):
		self._dat("bat_email", 0)
		ket_qua, cac_thu = self._thu_moi(lambda: thu.gui([CHINH], "Thu", "<p>x</p>"))
		self.assertEqual((ket_qua, cac_thu), (False, []))

	def test_thieu_tai_khoan_gui(self):
		# Site đang tắt tiếng nên Frappe tự dựng tài khoản giả; bỏ cả tài khoản đó để sendmail ném
		# OutgoingEmailError thật.
		viec = frappe.get_doc({"doctype": "ToDo", "description": "thay doi truoc khi gui"}).insert()
		frappe.msgprint("thong bao co tu truoc")
		truoc = list(frappe.local.message_log)
		loi_truoc = frappe.db.count("Error Log")
		with (
			patch.object(EmailAccount, "find_default_outgoing", return_value=None),
			patch.object(frappe.local, "outgoing_email_account", {}, create=True),
		):
			ket_qua, cac_thu = self._thu_moi(lambda: thu.gui([CHINH], "Thu", "<p>x</p>"))
		self.assertEqual((ket_qua, cac_thu), (False, []))
		self.assertEqual(frappe.db.count("Error Log"), loi_truoc + 1)
		self.assertEqual(list(frappe.local.message_log), truoc)
		self.assertTrue(frappe.db.exists("ToDo", viec.name))

	def test_gui_hong_giua_chung_khong_de_ghi_do(self):
		def ghi_do_roi_hong(**kwargs):
			frappe.get_doc({"doctype": "ToDo", "description": "_test ghi do"}).insert()
			frappe.throw("hong giua chung")

		with patch("frappe.sendmail", side_effect=ghi_do_roi_hong):
			self.assertIs(thu.gui([CHINH], "Thu", "<p>x</p>"), False)
		self.assertFalse(frappe.db.exists("ToDo", {"description": "_test ghi do"}))

	def test_loi_db_van_nem_ra(self):
		for loi in (frappe.QueryDeadlockError, frappe.QueryTimeoutError):
			with patch("frappe.sendmail", side_effect=loi), self.assertRaises(loi):
				thu.gui([CHINH], "Thu", "<p>x</p>")

	def test_quyen_sua(self):
		frappe.set_user(KHONG_DUYET)
		with self.assertRaises(frappe.PermissionError):
			frappe.get_doc({"doctype": CHU, "item_group": CON, "nguoi_chinh": CHINH}).insert()
		doc = self._giao(CON)
		self.assertEqual(doc.name, CON)
		frappe.set_user(KHONG_DUYET)
		self.assertTrue(frappe.has_permission(CHU, "read"))
		sua = frappe.get_doc(CHU, CON)
		sua.du_phong = DU_PHONG
		with self.assertRaises(frappe.PermissionError):
			sua.save()
		with self.assertRaises(frappe.PermissionError):
			frappe.delete_doc(CHU, CON)
		frappe.set_user(DUYET)
		frappe.delete_doc(CHU, CON)
		self.assertFalse(frappe.db.exists(CHU, CON))

	def _nhom(self, *duoi):
		ten = [f"_Test TBYT {d}" for d in duoi]
		for t in ten:
			_tao_nhom(t, "All Item Groups", 0)
		return ten

	def _ban_ghi(self):
		return {d.item_group: (d.name, d.nguoi_chinh) for d in frappe.get_all(CHU, fields="*")}

	def test_doi_ten_nhom(self):
		(cu,) = self._nhom("Doi Cu")
		moi = "_Test TBYT Doi Moi"
		self._giao(cu)
		# Người quản lý danh mục không cần là người duyệt.
		frappe.set_user(KHONG_DUYET)
		rename_doc("Item Group", cu, moi, ignore_permissions=True, rebuild_search=False)
		frappe.set_user("Administrator")
		self.assertEqual(self._ban_ghi(), {moi: (moi, CHINH)})
		# Lập lại nhóm mang tên cũ vẫn giao người được.
		self._nhom("Doi Cu")
		self.assertEqual(self._giao(cu, chinh=DU_PHONG).name, cu)

	def _gop(self, nguon, dich):
		frappe.set_user(KHONG_DUYET)
		rename_doc("Item Group", nguon, dich, merge=True, ignore_permissions=True, rebuild_search=False)
		frappe.set_user("Administrator")

	def test_gop_chi_nguon_co_nguoi(self):
		nguon, dich = self._nhom("Gop1 Nguon", "Gop1 Dich")
		self._giao(nguon)
		self._gop(nguon, dich)
		self.assertEqual(self._ban_ghi(), {dich: (dich, CHINH)})

	def test_gop_chi_dich_co_nguoi(self):
		nguon, dich = self._nhom("Gop2 Nguon", "Gop2 Dich")
		self._giao(dich, chinh=DU_PHONG)
		self._gop(nguon, dich)
		self.assertEqual(self._ban_ghi(), {dich: (dich, DU_PHONG)})

	def test_gop_ca_hai_co_nguoi(self):
		nguon, dich = self._nhom("Gop3 Nguon", "Gop3 Dich")
		self._giao(nguon)
		self._giao(dich, chinh=DU_PHONG)
		self._gop(nguon, dich)
		self.assertEqual(self._ban_ghi(), {dich: (dich, DU_PHONG)})

	def test_xoa_nhom(self):
		(nhom,) = self._nhom("Xoa")
		self._giao(nhom)
		frappe.set_user(KHONG_DUYET)
		frappe.delete_doc("Item Group", nhom, ignore_permissions=True)
		self.assertFalse(frappe.db.exists("Item Group", nhom))
		self.assertEqual(self._ban_ghi(), {})

	def test_email_nguoi_duyet(self):
		# Có tên trong danh sách nhưng thiếu vai trò Item Manager thì không phải người duyệt.
		dat_nguoi_duyet(DUYET, CHINH)
		self.assertEqual(thu.email_nguoi_duyet(), [DUYET])
		self._nghi(DUYET)
		self.assertEqual(thu.email_nguoi_duyet(), [])

	def test_bang_html_thoat_ky_tu(self):
		html = thu.bang_html(["Tên <b>"], [["<script>alert(1)</script>", None, 0]])
		self.assertNotIn("<script>", html)
		self.assertNotIn("<b>", html)
		self.assertIn("&lt;script&gt;", html)
		self.assertIn(">0</td>", html)
		self.assertNotIn("None", html)
