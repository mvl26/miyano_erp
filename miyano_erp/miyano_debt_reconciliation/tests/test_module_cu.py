# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Migrate trên site từng có module dưới tên cũ "Debt Reconciliation".

Lỗi thật (31/12/2026): module đổi tên thành "Miyano Debt Reconciliation" nhưng file JSON giữ
`modified` cũ. Migrate bỏ qua file không mới hơn DB, nên mẫu in, báo cáo, number card trong DB
vẫn trỏ về module cũ, và in biên bản báo "Module Debt Reconciliation not found".
"""

import glob

import frappe
from frappe.modules.import_file import import_file_by_path, read_doc_from_file
from frappe.tests.utils import FrappeTestCase

MODULE = "Miyano Debt Reconciliation"
# `modified` của các bản ghi trên site khi còn mang tên module cũ.
MODIFIED_CU = {
	("Print Format", "BB DCCN - KH 131"): "2026-09-30 16:00:00",
	("Print Format", "BB DCCN - NCC 331"): "2026-09-30 16:00:00",
	("Report", "Doi Chieu Tong Cong No"): "2026-09-21 10:00:00",
	("Report", "Tinh Trang Doi Chieu Cong No"): "2026-09-21 10:00:00",
	("Number Card", "DCCN Chenh Lech"): "2026-09-21 10:00:00",
	("Number Card", "DCCN Qua Han"): "2026-09-21 10:00:00",
}


def _file_theo_ban_ghi():
	goc = frappe.get_app_path("miyano_erp", "miyano_debt_reconciliation")
	ket_qua = {}
	for loai in ("print_format", "report", "number_card"):
		for duong_dan in glob.glob(f"{goc}/{loai}/*/*.json"):
			doc = read_doc_from_file(duong_dan)
			ket_qua[(doc["doctype"], doc["name"])] = duong_dan
	return ket_qua


class TestModuleCu(FrappeTestCase):
	def tearDown(self):
		frappe.db.rollback()
		frappe.clear_cache()

	def test_migrate_dua_ban_ghi_ve_module_moi(self):
		files = _file_theo_ban_ghi()
		for (doctype, name), modified in MODIFIED_CU.items():
			with self.subTest(name):
				frappe.db.set_value(
					doctype,
					name,
					{"module": "Debt Reconciliation", "modified": modified},
					update_modified=False,
				)
				import_file_by_path(files[(doctype, name)])
				self.assertEqual(frappe.db.get_value(doctype, name, "module"), MODULE)
