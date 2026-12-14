# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Mọi module của app có Module Def; tuỳ biến do code dựng gắn đúng module."""

import frappe
from frappe.tests.utils import FrappeTestCase

from miyano_erp import module_defs
from miyano_erp.miyano_material_code import is_active
from miyano_erp.miyano_material_code import setup as material_setup


class TestModuleDefs(FrappeTestCase):
	def test_moi_module_co_module_def(self):
		module_defs.ensure()
		thieu = [m for m in frappe.get_module_list("miyano_erp") if not frappe.db.exists("Module Def", m)]
		self.assertFalse(thieu, thieu)

	def test_luu_duoc_bao_cao_cua_module_khong_co_doctype(self):
		"""Lỗi thật: lưu báo cáo "Vat Tu Chua Co NCC Mac Dinh" báo LinkValidationError."""
		module_defs.ensure()
		for name in frappe.get_all(
			"Report",
			filters={"module": ["in", ["Miyano Material Code", "Miyano Buying Selling"]]},
			pluck="name",
		):
			with self.subTest(name):
				# Đúng bước báo lỗi khi lưu; không `save()` thật để khỏi xuất JSON ra thư mục app.
				report = frappe.get_doc("Report", name)
				report._action = "save"
				report._validate_links()

	def test_tuy_bien_ma_vat_tu_gan_module(self):
		if not is_active():
			self.skipTest("erpnext của fork tự chạy quy tắc mã vật tư")
		module_defs.ensure()
		material_setup.after_migrate()
		for dt, fields in material_setup.CUSTOM_FIELDS.items():
			for df in fields:
				with self.subTest(f"{dt}.{df['fieldname']}"):
					self.assertEqual(
						frappe.db.get_value(
							"Custom Field", {"dt": dt, "fieldname": df["fieldname"]}, "module"
						),
						material_setup.MODULE,
					)
		khong_module = frappe.get_all(
			"Property Setter",
			filters={
				"doc_type": ["in", ["Stock Settings", "Item Group", "Brand", "Item"]],
				"property": ["in", ["options", "search_fields", "quick_entry"]],
				"module": ["is", "not set"],
			},
			pluck="name",
		)
		self.assertNotIn("Stock Settings-item_naming_by-options", khong_module)
		self.assertNotIn("Item Group-main-search_fields", khong_module)
		self.assertNotIn("Item-main-quick_entry", khong_module)
