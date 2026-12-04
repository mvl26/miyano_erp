# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Bản vá lõi của RBAC (miyano_erp/access/core_patches.py).

Test đỏ ở `test_every_patch_is_applied` sau khi nâng ERPNext nghĩa là một hàm gốc đã đổi:
đọc lại hàm đó, sửa đoạn neo của bản vá rồi cập nhật mã băm — đừng xoá test. Hành vi của các
hàm đã vá do test_workflow_guard (bút toán hệ thống) và test_pricing_guard (Update Items) kiểm.
"""

import hashlib
import importlib
import inspect
import sys

import frappe
from frappe.tests.utils import FrappeTestCase

from miyano_erp.access import core_patches

# sha256 mã nguồn hàm SAU khi vá. Bằng mã băm hàm tương ứng trong bản erpnext đã sửa (95890ea,
# nhánh feat/rbac-permissions) sau khi đổi `erpnext.access` / `erpnext/access/` sang đường dẫn
# của app: hàm đã vá giống từng ký tự với hàm RBAC từng sửa thẳng trong lõi.
PATCHED_SHA256 = {
	"je_he_thong_doanh_thu_phan_bo": "6d921bd9aaef50e14b4e539e2b867811212a8aece16f1516ec6c89368bfea181",
	"je_he_thong_doi_tru_cong_no": "1948f82a39ec4ae57de2e317709a6114651bb1225ef22afef24766d72f9a5e5d",
	"je_he_thong_chenh_lech_ty_gia": "481cf563afd3cd575a5b03f473c678c7cb13b9900d70c605ff626704af2184bb",
	"je_he_thong_phan_bo_tam_ung": "f26e5977b0d44440dcfc1ebe15488716bf311fe559fd204344e3969fbf305051",
	"h2_kiem_gia_update_items": "5b06fe6d2227d5b4580b4a656825b29d3cc424b0a3f6f04df48b699b1516bf52",
}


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

	def test_patched_source_equals_the_fork_function(self):
		self.assertEqual(set(PATCHED_SHA256), {p.key for p in core_patches.PATCHES})
		for patch in core_patches.PATCHES:
			original = _current(patch)._miyano_original
			source = core_patches.patched_source(inspect.getsource(original), patch.edits)
			self.assertEqual(
				hashlib.sha256(source.encode()).hexdigest(), PATCHED_SHA256[patch.key], patch.key
			)

	def test_apply_twice_does_not_patch_twice(self):
		before = {p.key: _current(p) for p in core_patches.PATCHES}
		core_patches.APPLIED.clear()
		core_patches.apply()
		for patch in core_patches.PATCHES:
			self.assertIs(_current(patch), before[patch.key])

	def test_name_bound_imports_use_the_patched_function(self):
		from erpnext.accounts import utils
		from erpnext.accounts.doctype.payment_reconciliation import payment_reconciliation
		from erpnext.controllers import accounts_controller

		patched = utils.create_gain_loss_journal
		self.assertIs(accounts_controller.create_gain_loss_journal, patched)
		self.assertIs(payment_reconciliation.create_gain_loss_journal, patched)

	def test_no_erpnext_module_keeps_an_original(self):
		originals = {}
		for patch in core_patches.PATCHES:
			original = _current(patch)._miyano_original
			originals[id(original)] = patch.key
		for name, module in list(sys.modules.items()):
			if not name.startswith("erpnext.") or ".test" in name:
				continue
			for value in list(vars(module).values()):
				self.assertNotIn(id(value), originals, f"{name} còn giữ hàm gốc {originals.get(id(value))}")

	def test_patched_functions_keep_their_identity(self):
		from erpnext.controllers.accounts_controller import AccountsController, update_child_qty_rate

		# vẫn là hàm whitelisted, gọi được từ client theo đường dẫn cũ
		frappe.is_whitelisted(update_child_qty_rate)
		self.assertIs(
			frappe.get_attr("erpnext.controllers.accounts_controller.update_child_qty_rate"),
			update_child_qty_rate,
		)
		method = AccountsController.create_advance_and_reconcile
		self.assertEqual(method.__qualname__, "AccountsController.create_advance_and_reconcile")
		self.assertEqual(method.__module__, "erpnext.controllers.accounts_controller")

	def test_hooks_apply_patches_for_requests_jobs_and_tests(self):
		for hook in ("before_request", "before_job", "before_tests"):
			self.assertIn(
				"miyano_erp.access.core_patches.apply", frappe.get_hooks(hook, app_name="miyano_erp")
			)

	def test_changed_original_is_not_patched(self):
		patch = core_patches.CorePatch(
			key="_test_changed_original",
			module=__name__,
			attr="sample_function",
			sha256="0" * 64,
			edits=(('"gốc"', '"đã vá"'),),
			reason="test",
		)
		try:
			core_patches._apply(patch)
			self.assertIn(patch.key, core_patches.FAILED)
			self.assertNotIn(patch.key, core_patches.APPLIED)
			self.assertEqual(sample_function(), "gốc")
		finally:
			core_patches.FAILED.pop(patch.key, None)

	def test_matching_original_is_patched_in_place(self):
		original = sample_function
		patch = core_patches.CorePatch(
			key="_test_matching_original",
			module=__name__,
			attr="sample_function",
			sha256=core_patches.source_hash(original),
			edits=(('"gốc"', '"đã vá"'),),
			reason="test",
		)
		module = sys.modules[__name__]
		try:
			core_patches._apply(patch)
			self.assertIn(patch.key, core_patches.APPLIED)
			self.assertEqual(module.sample_function(), "đã vá")
			self.assertIs(module.sample_function._miyano_original, original)
		finally:
			module.sample_function = original
			core_patches.APPLIED.pop(patch.key, None)

	def test_missing_anchor_is_an_error(self):
		with self.assertRaises(ValueError):
			core_patches.patched_source("def f():\n\treturn 1\n", (("không có", "x"),))
