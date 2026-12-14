# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Cấu trúc, dây nối hook và patch chuyển đổi của module cảnh báo hạn dùng."""

import json
import os

import frappe
from frappe.tests.utils import FrappeTestCase

from miyano_erp.expiry_alert import lo_sap_het_han, setup
from miyano_erp.expiry_alert.patches.v1_0 import chuyen_bao_cao, tat_script_cu

EA = "miyano_erp.expiry_alert."
GOC = os.path.join(os.path.dirname(__file__), "goc")


def _goc(ten):
	with open(os.path.join(GOC, ten), encoding="utf-8") as f:
		return json.load(f)


class TestNoiDay(FrappeTestCase):
	def test_truong_nguong_nhu_site_chinh(self):
		for doctype, fields in setup._du_lieu()["custom_fields"].items():
			for f in fields:
				df = frappe.get_meta(doctype).get_field(f["fieldname"])
				self.assertTrue(df, doctype)
				for prop, gia_tri in f.items():
					if prop != "insert_after":
						self.assertEqual(str(df.get(prop)), str(gia_tri), f"{doctype}.{prop}")

	def test_chay_lai_khong_tao_them(self):
		truoc = frappe.db.count("Custom Field")
		setup.dam_bao_cau_truc()
		setup.gieo_the_so()
		self.assertEqual(frappe.db.count("Custom Field"), truoc)

	def test_bao_cao_la_bao_cao_chuan_cua_module(self):
		goc = _goc("report.json")
		bc = frappe.get_doc("Report", goc["name"])
		self.assertEqual(
			(bc.is_standard, bc.module, bc.report_type), ("Yes", "Expiry Alert", "Script Report")
		)
		self.assertFalse(bc.report_script)
		self.assertEqual(sorted(r.role for r in bc.roles), sorted(r["role"] for r in goc["roles"]))
		self.assertEqual(
			[(f.fieldname, f.label, f.fieldtype, f.options) for f in bc.filters],
			[(f["fieldname"], f["label"], f["fieldtype"], f["options"]) for f in goc["filters"]],
		)

	def test_the_so_goi_api_bang_ten_cu(self):
		the = setup._du_lieu()["number_card"]
		self.assertEqual(frappe.db.get_value("Number Card", the["name"], "method"), the["method"])
		doi = frappe.get_hooks("override_whitelisted_methods")[the["method"]][-1]
		self.assertEqual(doi, EA + "lo_sap_het_han.miyano_hsd_count_lo_sap_het_han")
		self.assertIn(frappe.get_attr(doi), frappe.whitelisted)
		self.assertNotIn(frappe.get_attr(doi), frappe.guest_methods)
		self.assertEqual(lo_sap_het_han.REPORT_NAME, _goc("report.json")["name"])

	def test_lich_nhu_script_dang_bat(self):
		bat = [s for s in _goc("server_scripts.json") if s["cron_format"] and not s["disabled"]]
		self.assertEqual([s["cron_format"] for s in bat], ["0 7 * * 1,4"])
		cron = frappe.get_hooks("scheduler_events")["cron"]
		self.assertIn(EA + "lo_sap_het_han.gui_canh_bao", cron["0 7 * * 1,4"])
		da_noi = [h for ds in cron.values() for h in ds if h.startswith(EA)]
		self.assertEqual(da_noi, [EA + "lo_sap_het_han.gui_canh_bao"])

	def test_patch_tat_dung_cac_script_goc(self):
		self.assertEqual(
			sorted(tat_script_cu.SERVER_SCRIPTS), sorted(s["name"] for s in _goc("server_scripts.json"))
		)

	def test_patch_tat_script_cu(self):
		ten = tat_script_cu.SERVER_SCRIPTS[0]
		if not frappe.db.exists("Server Script", ten):
			frappe.get_doc(
				{
					"doctype": "Server Script",
					"name": ten,
					"script_type": "DocType Event",
					"reference_doctype": "ToDo",
					"doctype_event": "Before Insert",
					"script": "pass",
				}
			).insert()
		frappe.db.set_value("Server Script", ten, "disabled", 0)
		tat_script_cu.execute()
		self.assertEqual(frappe.db.get_value("Server Script", ten, "disabled"), 1)

	def test_patch_chuyen_bao_cao_tu_script_trong_database(self):
		"""Site chính: báo cáo đang là Script Report không chuẩn, script nằm trong database."""
		ten = lo_sap_het_han.REPORT_NAME
		frappe.db.set_value(
			"Report", ten, {"is_standard": "No", "module": "Stock", "report_script": "data = [], []"}
		)
		chuyen_bao_cao.execute()
		bc = frappe.db.get_value(
			"Report", ten, ["is_standard", "module", "report_script", "modified"], as_dict=True
		)
		self.assertEqual((bc.is_standard, bc.module, bc.report_script), ("Yes", "Expiry Alert", None))
		self.assertLess(str(bc.modified), "2026-01-01")
