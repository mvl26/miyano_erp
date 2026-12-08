# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""`bench install-app miyano_erp` trên site đã chạy TBYT trong bản erpnext đã sửa.

Lỗi thật (08/12/2026, site chép từ dữ liệu fork): install-app dừng với
`DuplicateEntryError: ('Module Def', 'TBYT')` vì dòng Module Def cũ thuộc erpnext.
"""

import frappe
from frappe.tests.utils import FrappeTestCase

from miyano_erp.tbyt import cai_dat


def _tao_lai_nhu_install_app():
	"""Đúng việc `frappe.installer.add_module_defs` làm với module TBYT: insert thường, không bỏ qua trùng."""
	d = frappe.new_doc("Module Def")
	d.app_name = "miyano_erp"
	d.module_name = "TBYT"
	d.insert(ignore_permissions=True, ignore_if_duplicate=False)


class TestCaiDatTBYT(FrappeTestCase):
	def tearDown(self):
		frappe.db.rollback()
		frappe.clear_cache()

	def test_hook_duoc_dang_ky(self):
		self.assertIn(
			"miyano_erp.tbyt.cai_dat.before_install",
			frappe.get_hooks("before_install", app_name="miyano_erp"),
		)

	def test_nhuong_module_def_cua_erpnext(self):
		"""Dòng cũ của erpnext bị xoá, rồi Frappe tạo lại được cho miyano_erp không lỗi trùng."""
		frappe.db.set_value("Module Def", "TBYT", "app_name", "erpnext", update_modified=False)

		cai_dat.before_install()
		self.assertFalse(frappe.db.exists("Module Def", "TBYT"))

		_tao_lai_nhu_install_app()
		self.assertEqual(frappe.db.get_value("Module Def", "TBYT", "app_name"), "miyano_erp")

	def test_giu_nguyen_khi_module_def_da_thuoc_app(self):
		truoc = frappe.db.get_value("Module Def", "TBYT", ["app_name", "creation"], as_dict=True)
		cai_dat.before_install()
		self.assertEqual(
			frappe.db.get_value("Module Def", "TBYT", ["app_name", "creation"], as_dict=True), truoc
		)

	def test_doctype_tbyt_van_tro_dung_module_sau_khi_nhuong(self):
		frappe.db.set_value("Module Def", "TBYT", "app_name", "erpnext", update_modified=False)
		so_ban_ghi = frappe.db.count("TBYT Document Type")
		cai_dat.before_install()
		_tao_lai_nhu_install_app()
		self.assertEqual(frappe.db.get_value("DocType", "TBYT Document Type", "module"), "TBYT")
		# Chỉ xoá dòng Module Def, không đụng DocType hay dữ liệu của module.
		self.assertEqual(frappe.db.count("TBYT Document Type"), so_ban_ghi)

	def test_khong_nhuong_thi_install_app_loi_trung(self):
		"""Khoá nguyên nhân: thiếu before_install thì install-app gặp đúng lỗi đã thấy."""
		frappe.db.set_value("Module Def", "TBYT", "app_name", "erpnext", update_modified=False)
		with self.assertRaises(frappe.DuplicateEntryError):
			_tao_lai_nhu_install_app()
