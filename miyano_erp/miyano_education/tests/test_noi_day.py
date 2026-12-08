# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Tám Client Script đào tạo của site chính nằm trong đúng file JS của DocType và kiểu màn hình
của nó, file được nối trong hooks, và patch tắt đúng các script cũ."""

import json
import os

import frappe
from frappe.tests.utils import FrappeTestCase

from miyano_erp.miyano_education.patches.v1_0 import tat_script_cu

GOC = os.path.join(os.path.dirname(__file__), "goc", "client_scripts_theo_file.json")


def _theo_file():
	with open(GOC, encoding="utf-8") as f:
		return json.load(f)


class TestNoiDay(FrappeTestCase):
	def test_js_tren_form_va_danh_sach(self):
		hook = {"Form": frappe.get_hooks("doctype_js"), "List": frappe.get_hooks("doctype_list_js")}
		tong = []
		for ten_file, mo_ta in _theo_file().items():
			duong_dan = "public/js/miyano_education/" + ten_file
			self.assertIn(duong_dan, hook[mo_ta["view"]].get(mo_ta["doctype"], []), ten_file)
			with open(frappe.get_app_path("miyano_erp", *duong_dan.split("/")), encoding="utf-8") as f:
				noi_dung = f.read()
			vi_tri = [noi_dung.find(f"// ---- Client Script gốc: {ten} ----") for ten in mo_ta["scripts"]]
			self.assertNotIn(-1, vi_tri, ten_file)
			self.assertEqual(vi_tri, sorted(vi_tri), ten_file)
			tong += mo_ta["scripts"]
		self.assertEqual(len(tong), 8)
		self.assertEqual(sorted(tong), sorted(tat_script_cu.CLIENT_SCRIPTS))

	def test_patch_tat_script_cu(self):
		ten = tat_script_cu.CLIENT_SCRIPTS[0]
		if not frappe.db.exists("Client Script", ten):
			frappe.get_doc(
				{"doctype": "Client Script", "name": ten, "dt": "ToDo", "enabled": 1, "script": "//"}
			).insert()
		frappe.db.set_value("Client Script", ten, "enabled", 1)
		tat_script_cu.execute()
		self.assertEqual(frappe.db.get_value("Client Script", ten, "enabled"), 0)
