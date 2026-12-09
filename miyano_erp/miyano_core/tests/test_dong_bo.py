# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Workspace / báo cáo / biểu đồ chép từ bản erpnext đã sửa vào `miyano_core/`.

Frappe chỉ nhập các tệp này khi `modified` trong tệp MỚI HƠN bản trong database (không so
nội dung). Khi ERPNext gốc ra bản mới hơn cho cùng một workspace, migrate nhập bản gốc và
bỏ qua bản của app — workspace Miyano mất mà không báo gì. Test này đỏ trước: người nâng
cấp gộp thay đổi của bản gốc vào tệp trong app rồi đặt `modified` mới hơn.
"""

import json
import os

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import get_datetime

THU_MUC = os.path.dirname(os.path.dirname(__file__))
LOAI = {"workspace": "Workspace", "report": "Report", "dashboard_chart": "Dashboard Chart"}


def tep_cua_app():
	for loai, doctype in LOAI.items():
		goc = os.path.join(THU_MUC, loai)
		for ten in sorted(os.listdir(goc)):
			duong_dan = os.path.join(goc, ten, f"{ten}.json")
			if os.path.isfile(duong_dan):
				with open(duong_dan, encoding="utf-8") as f:
					yield loai, doctype, ten, json.load(f)


def tep_erpnext(loai, doc):
	"""Tệp cùng tên trong app erpnext (theo module của bản ghi), nếu có."""
	if frappe.db.get_value("Module Def", doc["module"], "app_name") != "erpnext":
		return None
	duong_dan = os.path.join(
		frappe.get_module_path(doc["module"]),
		loai,
		frappe.scrub(doc["name"]),
		f"{frappe.scrub(doc['name'])}.json",
	)
	if not os.path.isfile(duong_dan):
		return None
	with open(duong_dan, encoding="utf-8") as f:
		return json.load(f)


class TestDongBo(FrappeTestCase):
	def test_co_du_tep(self):
		ten = {(doctype, doc["name"]) for _loai, doctype, _thu_muc, doc in tep_cua_app()}
		self.assertEqual(len([t for t in ten if t[0] == "Workspace"]), 14)
		self.assertIn(("Report", "Today task"), ten)
		self.assertIn(("Dashboard Chart", "Project Summary"), ten)

	def test_thu_muc_dung_ten(self):
		for _loai, doctype, thu_muc, doc in tep_cua_app():
			self.assertEqual(doc["doctype"], doctype)
			self.assertEqual(thu_muc, frappe.scrub(doc["name"]))

	def test_moi_hon_ban_erpnext_goc(self):
		for loai, _doctype, _thu_muc, doc in tep_cua_app():
			goc = tep_erpnext(loai, doc)
			if goc:
				self.assertGreater(
					get_datetime(doc["modified"]),
					get_datetime(goc["modified"]),
					f"{doc['name']}: ERPNext gốc có bản mới hơn — gộp vào tệp của app",
				)

	def test_site_dang_dung_ban_cua_app(self):
		for _loai, doctype, _thu_muc, doc in tep_cua_app():
			trong_db = frappe.db.get_value(doctype, doc["name"], "modified")
			self.assertTrue(trong_db, f"{doctype} {doc['name']} chưa có trên site")
			self.assertGreaterEqual(get_datetime(trong_db), get_datetime(doc["modified"]), doc["name"])
