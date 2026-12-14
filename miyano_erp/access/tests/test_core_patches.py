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

# sha256 mã nguồn hàm SAU khi vá, theo mã băm hàm gốc: {bản vá: {gốc: sau khi vá}}.
# Gốc v15.83.0: bằng mã băm hàm tương ứng trong bản erpnext đã sửa (95890ea, nhánh
# feat/rbac-permissions) sau khi đổi `erpnext.access` / `erpnext/access/` sang đường dẫn của app:
# hàm đã vá giống từng ký tự với hàm RBAC từng sửa thẳng trong lõi.
# Gốc v15.128.0, v16.63.0: không có bản fork để so; mã băm khoá kết quả đã đọc lại.
PATCHED_SHA256 = {
	"je_he_thong_doanh_thu_phan_bo": {
		"c66da74eabaab4f3492869691b1e127292c24e28003056691556dcee12677e83": "6d921bd9aaef50e14b4e539e2b867811212a8aece16f1516ec6c89368bfea181",
		"da11297ed40f73e713f6e0ab16245a943c34699262054089b5ef77919e0ccb9d": "6efc9967976f1dd3aba7853e78aed7d3ec7bf2707e6472972f7144d0e3ece35f",
	},
	"je_he_thong_doi_tru_cong_no": {
		"a8dc5bc49a965fef0608e046e245dc4eb5fb8c192ab7a4b403bcac780a9bb72b": "1948f82a39ec4ae57de2e317709a6114651bb1225ef22afef24766d72f9a5e5d",
		"c86d15615aa8af0aa3f6fbb811bc981a4cd932f62d5bee96e0a03e6dddff3bfc": "5fd6f8f0670817f3cf3cc3c65bb3550cb44496c4f2377d8231b69f5636b940f0",
	},
	"je_he_thong_chenh_lech_ty_gia": {
		"b795a325655128d3f1c16679953270abf51a0bb6d2144c89cf0b7447f6df3d75": "481cf563afd3cd575a5b03f473c678c7cb13b9900d70c605ff626704af2184bb",
		"9d6d5f60235d3f495f9b1d1d7b18d29337f30d5c1fc46a717a5cafe8db23ac7e": "446a5de6880d7e292483f36d49578166d65fbbb82f3ccc9c6694e1d280f9892e",
	},
	"je_he_thong_phan_bo_tam_ung": {
		"5062b084cd2b89d06210d3d563440c1dc768b07c719e38d6c2406938f19659d3": "f26e5977b0d44440dcfc1ebe15488716bf311fe559fd204344e3969fbf305051",
		"fa1c55dc0bcfb4c3acc78c8ed60c96537f49a9fc8acf12b16f20f64bca3ef437": "d6ab8461c73a6a46a2fcd3d7199c9d17b995e579e8f9ed696aa22015d8707fc7",
	},
	"h2_kiem_gia_update_items": {
		"44ed404b6c5dd6305c9f672dd289dc098db9af88f0eadffdc138158cd03f1b64": "5b06fe6d2227d5b4580b4a656825b29d3cc424b0a3f6f04df48b699b1516bf52",
		"e04987d10c87be79771865f943b8d76f9f7c1ef34ea9aa037793ab64760727f0": "05a4b7f70005f1f7b6c86fae292aea9aead1d76b9c1621a37f466608c6ef63f7",
		"3b8acf416730669235f95cec7c524313b6bc7ac5e4b6f18c19bb1b205d606d84": "8ce55a63d43e344ad6da2c4732b84ae7977458c5e82c543a5b7170e34aed6b73",
	},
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
			self.assertIn(core_patches.source_hash(original), patch.sha256, patch.key)

	def test_every_reviewed_original_has_a_locked_result(self):
		self.assertEqual(set(PATCHED_SHA256), {p.key for p in core_patches.PATCHES})
		for patch in core_patches.PATCHES:
			self.assertEqual(set(PATCHED_SHA256[patch.key]), set(patch.sha256), patch.key)

	def test_patched_source_equals_the_reviewed_result(self):
		"""Trên v15.83.0 kết quả là hàm của bản erpnext đã sửa."""
		for patch in core_patches.PATCHES:
			original = _current(patch)._miyano_original
			source = core_patches.patched_source(inspect.getsource(original), patch.edits)
			self.assertEqual(
				hashlib.sha256(source.encode()).hexdigest(),
				PATCHED_SHA256[patch.key][core_patches.source_hash(original)],
				patch.key,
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
			sha256=("0" * 64,),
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
			sha256=(core_patches.source_hash(original),),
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
