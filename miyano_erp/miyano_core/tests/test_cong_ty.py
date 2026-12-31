# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Công ty mặc định của site, và phần gửi xuống trình duyệt."""

import frappe
from frappe.tests.utils import FrappeTestCase

from miyano_erp.miyano_core import cong_ty


class TestCongTy(FrappeTestCase):
	def test_theo_global_defaults(self):
		c = frappe.db.get_value("Company", {}, ["name", "abbr"], as_dict=True)
		frappe.db.set_single_value("Global Defaults", "default_company", c.name)
		self.assertEqual(cong_ty.cong_ty_mac_dinh(), c.name)
		boot = frappe._dict()
		cong_ty.bootinfo(boot)
		self.assertEqual(boot.miyano_cong_ty, c)

	def test_site_chua_co_cong_ty(self):
		for gia_tri in (None, "Công ty không tồn tại"):
			frappe.db.set_single_value("Global Defaults", "default_company", gia_tri)
			self.assertIsNone(cong_ty.cong_ty_mac_dinh())
			boot = frappe._dict()
			cong_ty.bootinfo(boot)
			self.assertIsNone(boot.miyano_cong_ty)

	def test_hook(self):
		self.assertIn("miyano_erp.miyano_core.cong_ty.bootinfo", frappe.get_hooks("extend_bootinfo"))
