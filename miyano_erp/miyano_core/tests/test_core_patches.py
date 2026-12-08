# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Bản vá địa chỉ chứng từ bán (`miyano_erp/miyano_core/core_patches.py`).

Luồng thật (thủ kho ghi lượt lấy trên phiếu giao của khách do người khác tạo) nằm ở
`warehouse_operations/tests/test_quyen_thu_kho.py`; ở đây là phần cơ chế.
"""

import inspect
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase

from miyano_erp.miyano_core import core_patches, dia_chi


class TestCorePatches(FrappeTestCase):
	def setUp(self):
		core_patches.apply()

	def test_va_du_ba_ham(self):
		from erpnext.accounts import party
		from erpnext.controllers.selling_controller import SellingController

		self.assertFalse(core_patches.FAILED)
		self.assertIn("chuoi_dia_chi_co_san", inspect.signature(party._get_party_details).parameters)
		self.assertIn("chuoi_dia_chi_co_san", inspect.signature(party.set_address_details).parameters)
		self.assertEqual(
			getattr(SellingController.set_missing_lead_customer_details, "_miyano_core_patch", None),
			"dia_chi_selling_controller",
		)

	def test_ma_bam_khop_erpnext_tren_bench(self):
		"""Đỏ khi nâng ERPNext: đọc lại hàm gốc, sửa đoạn neo, cập nhật mã băm."""
		for p in core_patches.PATCHES:
			_module, owner, name = core_patches._resolve(p)
			ham = getattr(owner, name)
			goc = getattr(ham, "_miyano_original", ham)
			self.assertEqual(core_patches.source_hash(goc), p.sha256, p.key)

	def test_chay_lai_khong_va_chong(self):
		from erpnext.accounts import party

		truoc = party._get_party_details
		core_patches.apply()
		self.assertIs(party._get_party_details, truoc)

	def test_doan_neo_phai_co_dung_mot_lan(self):
		with self.assertRaises(ValueError):
			core_patches.patched_source("def f():\n\tpass\n", (("khong co", "x"),))
		with self.assertRaises(ValueError):
			core_patches.patched_source("a\na\n", (("a\n", "b\n"),))

	def test_ma_bam_lech_thi_khong_va(self):
		lech = core_patches.CorePatch(
			key="thu", module="erpnext.accounts.party", attr="render_address", sha256="0" * 64, edits=()
		)
		with self.assertRaises(RuntimeError):
			core_patches._prepare(lech)

	def test_co_khoa_thi_dung_lai_ke_ca_chuoi_rong(self):
		with patch("erpnext.accounts.party.render_address") as render:
			self.assertEqual(
				dia_chi.chuoi_dia_chi(
					{"address_display": ""}, "address_display", "DC-1", ignore_permissions=False
				),
				"",
			)
		render.assert_not_called()

	def test_khong_co_khoa_thi_dung_nhu_goc(self):
		with patch("erpnext.accounts.party.render_address", return_value="X") as render:
			self.assertEqual(
				dia_chi.chuoi_dia_chi(None, "address_display", "DC-1", ignore_permissions=False), "X"
			)
			self.assertEqual(
				dia_chi.chuoi_dia_chi({}, "address_display", "DC-1", ignore_permissions=True), "X"
			)
		render.assert_any_call("DC-1", check_permissions=True)
		render.assert_any_call("DC-1", check_permissions=False)

	def test_hook_dang_ky(self):
		for hook in ("before_request", "before_job", "before_tests"):
			self.assertIn(
				"miyano_erp.miyano_core.core_patches.apply", frappe.get_hooks(hook, app_name="miyano_erp")
			)
