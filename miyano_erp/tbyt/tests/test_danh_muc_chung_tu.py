# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Site cài mới có đủ danh mục loại chứng từ TBYT.

Lỗi thật: trên site cài mới (CI, site trắng) bảng "TBYT Document Type" trống, mọi hồ sơ pháp lý
TBYT báo "Loại chứng từ … ở cấp None không gắn được vào bản ghi nào". Bản erpnext đã sửa gieo
danh mục bằng patch `seed_tbyt_document_types`; khi chuyển module sang app không ai nối lại, mà
`install-app` không chạy patch.
"""

import frappe
from frappe.tests.utils import FrappeTestCase

from miyano_erp.tbyt.setup import DOCTYPE, DOCUMENT_TYPES


class TestDanhMucChungTu(FrappeTestCase):
	def test_gieo_danh_muc_khi_cai_app(self):
		self.assertIn(
			"miyano_erp.tbyt.setup.setup_tbyt_masters",
			frappe.get_hooks("after_install", app_name="miyano_erp"),
		)

	def test_site_co_du_loai_chung_tu(self):
		co = set(frappe.get_all(DOCTYPE, pluck="name"))
		thieu = sorted({spec["document_key"] for spec in DOCUMENT_TYPES} - co)
		self.assertFalse(thieu, f"thiếu loại chứng từ: {thieu}")
