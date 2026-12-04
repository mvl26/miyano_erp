# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Bản vá lõi tập trung (miyano_erp/vietnam_accounting/core_patches.py) cho kế toán VN.

Test đỏ ở `test_every_patch_is_applied` sau khi nâng ERPNext nghĩa là một hàm gốc đã đổi:
đọc lại hàm đó, sửa bản vá tương ứng rồi cập nhật mã băm — đừng xoá test.
"""

import importlib

import frappe
from frappe.tests.utils import FrappeTestCase

from miyano_erp.vietnam_accounting import core_patches
from miyano_erp.vietnam_accounting.constants import CHART_NAME


def _current(patch):
	module = importlib.import_module(patch.module)
	*cls, name = patch.attr.split(".")
	owner = getattr(module, cls[0]) if cls else module
	return getattr(owner, name)


def sample_function():
	return "gốc"


class TestCorePatches(FrappeTestCase):
	def setUp(self):
		core_patches.apply()

	def test_every_patch_is_applied(self):
		self.assertEqual(core_patches.FAILED, {})
		self.assertEqual(set(core_patches.APPLIED), {p.key for p in core_patches.PATCHES})
		for patch in core_patches.PATCHES:
			self.assertEqual(getattr(_current(patch), "_miyano_core_patch", None), patch.key, patch.key)

	def test_original_source_still_matches_the_reviewed_hash(self):
		for patch in core_patches.PATCHES:
			original = _current(patch)._miyano_original
			self.assertEqual(core_patches.source_hash(original), patch.sha256, patch.key)

	def test_apply_twice_does_not_wrap_twice(self):
		before = {p.key: _current(p) for p in core_patches.PATCHES}
		core_patches.APPLIED.clear()
		core_patches.apply()
		for patch in core_patches.PATCHES:
			self.assertIs(_current(patch), before[patch.key])

	def test_company_module_uses_the_patched_tax_setup(self):
		from erpnext.setup.doctype.company import company
		from erpnext.setup.setup_wizard.operations import taxes_setup

		self.assertIs(company.setup_taxes_and_charges, taxes_setup.setup_taxes_and_charges)
		self.assertEqual(company.setup_taxes_and_charges._miyano_core_patch, "vn_tax_templates")

	def test_get_chart_serves_tt99_from_the_app_and_delegates_the_rest(self):
		from erpnext.accounts.doctype.account.chart_of_accounts.chart_of_accounts import get_chart

		tree = get_chart(CHART_NAME)
		self.assertTrue(tree)
		root_types = {node.get("root_type") for node in tree.values() if isinstance(node, dict)}
		self.assertEqual(root_types, {"Asset", "Liability", "Equity", "Income", "Expense"})
		self.assertTrue(get_chart("Standard"))

	def test_country_fixtures_delegate_for_other_countries(self):
		from erpnext.setup.doctype.company.company import install_country_fixtures

		# Nước không có erpnext.regional.<nước>: hàm gốc bỏ qua ImportError, không lỗi.
		install_country_fixtures("_Test Company", "Miyano Không Có Nước Này")

	def test_accounting_period_bootstraps_from_server(self):
		doc = frappe.new_doc("Accounting Period")
		doc.bootstrap_doctypes_for_closing()
		self.assertTrue(doc.closed_documents)
		self.assertTrue(all(row.document_type for row in doc.closed_documents))

	def test_changed_original_is_not_patched(self):
		patch = core_patches.CorePatch(
			key="_test_changed_original",
			module=__name__,
			attr="sample_function",
			sha256="0" * 64,
			factory="_wrap_get_chart",
			reason="test",
		)
		try:
			core_patches._apply(patch)
			self.assertIn(patch.key, core_patches.FAILED)
			self.assertNotIn(patch.key, core_patches.APPLIED)
			self.assertEqual(sample_function(), "gốc")
		finally:
			core_patches.FAILED.pop(patch.key, None)
