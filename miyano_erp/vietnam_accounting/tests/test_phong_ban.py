# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Công ty mới nhận bộ phòng ban chuẩn tiếng Việt (`MiyanoCompany.create_default_departments`).

Không tạo công ty thật: `make_records` của Frappe tự commit từng bản ghi.
"""

from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase

from miyano_erp.supply_notification.department_catalog import CATALOG
from miyano_erp.vietnam_accounting.overrides.company import MiyanoCompany


class TestPhongBanMacDinh(FrappeTestCase):
	def test_company_dung_lop_cua_miyano(self):
		self.assertIsInstance(frappe.new_doc("Company"), MiyanoCompany)

	def test_tao_phong_ban_theo_danh_muc(self):
		doc = frappe.new_doc("Company")
		doc.name = "_Cty Thu Phong Ban"
		goi = []
		with (
			patch(
				"frappe.desk.page.setup_wizard.setup_wizard.make_records",
				side_effect=lambda records: goi.append(list(records)),
			),
			patch("frappe.utils.nestedset.rebuild_tree") as rebuild,
		):
			doc.create_default_departments()

		# Như bản gốc: lần đầu chỉ gốc cây, lần hai cả danh sách, rồi dựng lại cây.
		self.assertEqual(len(goi), 2)
		self.assertEqual(len(goi[0]), 1)
		self.assertEqual(goi[0][0]["is_group"], 1)
		self.assertEqual([r["department_name"] for r in goi[1][1:]], [row["name"] for row in CATALOG])
		self.assertTrue(all(r["company"] == doc.name for r in goi[1][1:]))
		rebuild.assert_called_once_with("Department", "parent_department")
