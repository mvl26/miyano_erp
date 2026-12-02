# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Module `Miyano Einvoice` đã được app `miyano_erp` đăng ký.

Bản trong erpnext còn kiểm việc gỡ luồng HĐĐT cũ (SI-driven) khỏi erpnext —
phần đó là việc của erpnext nên không mang sang đây. Chỉ giữ lưới an toàn
"không tự phát hành khi submit Sales Invoice" (nguyên tắc A2 của đặc tả Fast).
"""

import frappe
from frappe.tests.utils import FrappeTestCase

MODULE = "Miyano Einvoice"


class TestEInvoiceModule(FrappeTestCase):
	def test_einvoice_module_is_registered_in_the_app(self):
		"""DocType HĐĐT nằm trong module này, nên nó phải được app khai báo."""
		self.assertIn(MODULE, frappe.get_module_list("miyano_erp"))

	def test_einvoice_module_path_resolves(self):
		"""frappe phải phân giải được module -> thư mục, nếu không migrate sẽ hỏng."""
		import os

		path = frappe.get_module_path(MODULE)
		self.assertTrue(os.path.isdir(path), f"Không thấy thư mục module: {path}")

	def test_sales_invoice_submit_does_not_trigger_issuance(self):
		"""Không hook nào được tự phát hành HĐĐT khi submit Sales Invoice."""
		handlers = frappe.get_hooks("doc_events").get("Sales Invoice", {}).get("on_submit") or []
		self.assertFalse(
			[h for h in handlers if "einvoice" in h or "e_invoice" in h],
			f"Có hook phát hành HĐĐT khi submit Sales Invoice: {handlers}",
		)
