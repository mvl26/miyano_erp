# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Cấu trúc, DocType và patch của module nhân sự.

Người duyệt mặc định của yêu cầu chấm công, hợp đồng lao động, API lịch tháng và hai script Travel Request / Expense
Claim đã chuyển sang app `miyano_hrm` cùng test của chúng (tách hrms, Task 16). Phần ở lại đây là cấu hình, chờ bản
xuất cấu hình 04/12."""

import frappe
from frappe.tests.utils import FrappeTestCase

from miyano_erp.miyano_hr import setup
from miyano_erp.miyano_hr.patches.v1_0 import chuyen_doctype_tuy_bien, tat_script_cu
from miyano_erp.miyano_hr.tests.chung import script_goc


class TestChamCongVaNoiDay(FrappeTestCase):
	def test_cau_truc_nhu_site_chinh(self):
		du_lieu = setup._du_lieu()
		for doctype, fields in du_lieu["custom_fields"].items():
			if not frappe.db.exists("DocType", doctype):
				continue
			for f in fields:
				df = frappe.get_meta(doctype).get_field(f["fieldname"])
				self.assertTrue(df, f"{doctype}.{f['fieldname']}")
				for prop, gia_tri in f.items():
					if prop not in ("insert_after", "is_system_generated"):
						self.assertEqual(
							str(df.get(prop)), str(gia_tri), f"{doctype}.{f['fieldname']}.{prop}"
						)
		self.assertTrue(frappe.db.exists("Role", setup.VAI_TRO))
		khoi = du_lieu["custom_html_block"]
		self.assertEqual(frappe.db.get_value("Custom HTML Block", khoi["name"], "script"), khoi["script"])
		self.assertIn("mg_lich_thang", khoi["script"])
		mau = du_lieu["print_format"]
		self.assertEqual(
			frappe.db.get_value("Print Format", mau["name"], ["doc_type", "html"]),
			("Employment Contract", mau["html"]),
		)
		truoc = (
			frappe.db.count("Custom Field"),
			frappe.db.count("Custom HTML Block"),
			frappe.db.count("Print Format"),
		)
		setup.dam_bao_cau_truc()
		setup.gieo_du_lieu()
		sau = (
			frappe.db.count("Custom Field"),
			frappe.db.count("Custom HTML Block"),
			frappe.db.count("Print Format"),
		)
		self.assertEqual(truoc, sau)

	def test_hop_dong_lao_dong_la_doctype_cua_module(self):
		dt = "Employment Contract"
		self.assertEqual(frappe.db.get_value("DocType", dt, ["custom", "module"]), (0, "Miyano HR"))
		meta = frappe.get_meta(dt)
		self.assertEqual(meta.autoname, "HDLD-.YYYY.-.###")
		# Phần lương ở mức quyền 1: chỉ vai trò "HĐLĐ - Xem lương" có dòng quyền mức 1.
		luong = {f.fieldname for f in meta.fields if f.permlevel == 1}
		self.assertTrue({"basic_salary", "insurance_salary", "allowance_total", "salary_note"} <= luong)
		self.assertEqual([p.role for p in meta.permissions if p.permlevel == 1], [setup.VAI_TRO])
		frappe.db.set_value("DocType", dt, {"custom": 1, "module": "Core"}, update_modified=False)
		chuyen_doctype_tuy_bien.execute()
		self.assertEqual(frappe.db.get_value("DocType", dt, ["custom", "module"]), (0, "Miyano HR"))

	def test_patch_tat_script_cu(self):
		self.assertEqual(sorted(tat_script_cu.SERVER_SCRIPTS), sorted(script_goc()))
		self.assertEqual(len(tat_script_cu.CLIENT_SCRIPTS), 2)
