# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Cấu trúc, dây nối hook và patch chuyển đổi của module helpdesk."""

import json
import os
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase

from miyano_erp.miyano_helpdesk import giao_viec, setup, ticket
from miyano_erp.miyano_helpdesk.patches.v1_0 import (
	bo_cong_ty_co_dinh,
	chuyen_doctype_tuy_bien,
	tat_script_cu,
)

HD = "miyano_erp.miyano_helpdesk."
GOC = os.path.join(os.path.dirname(__file__), "goc")


def _script_goc():
	with open(os.path.join(GOC, "server_scripts.json"), encoding="utf-8") as f:
		return json.load(f)


class TestNoiDay(FrappeTestCase):
	def test_truong_tuy_bien_nhu_site_chinh(self):
		if not setup.co_helpdesk():
			self.skipTest("Trường nằm trên HD Ticket của app helpdesk.")
		for doctype, fields in setup._du_lieu()["custom_fields"].items():
			meta = frappe.get_meta(doctype)
			for f in fields:
				df = meta.get_field(f["fieldname"])
				self.assertTrue(df, f"{doctype}.{f['fieldname']}")
				for prop, gia_tri in f.items():
					if prop != "insert_after":
						self.assertEqual(
							str(df.get(prop)), str(gia_tri), f"{doctype}.{f['fieldname']}.{prop}"
						)

	def test_site_khong_co_helpdesk_thi_khong_tao_gi(self):
		truoc = frappe.db.count("Custom Field")
		with patch.object(setup, "co_helpdesk", return_value=False):
			setup.dam_bao_cau_truc()
		self.assertEqual(frappe.db.count("Custom Field"), truoc)
		with patch.object(ticket, "co_helpdesk", return_value=False):
			ticket.dong_bo_khach_hang(frappe._dict(customer_name="Không có helpdesk"))
			ticket.dem_thoi_gian_moi_gio()

	def test_chay_lai_khong_tao_them(self):
		truoc = frappe.db.count("Custom Field"), frappe.db.count("Phan He ERP")
		setup.dam_bao_cau_truc()
		setup.gieo_phan_he()
		self.assertEqual((frappe.db.count("Custom Field"), frappe.db.count("Phan He ERP")), truoc)

	def _tao_phieu(self):
		frappe.local.new_doc_templates.pop("HD Ticket", None)
		phieu = frappe.new_doc("HD Ticket")
		phieu.update({"subject": "Phiếu thử công ty mặc định", "description": "x"})
		with patch("frappe.sendmail"):
			return phieu.insert(ignore_permissions=True)

	def test_phieu_moi_lay_cong_ty_mac_dinh_cua_site(self):
		if not setup.co_helpdesk():
			self.skipTest("Cần app helpdesk.")
		cong_ty = frappe.db.get_value("Company", {"name": ["!=", "Miyano"]})
		frappe.db.set_single_value("Global Defaults", "default_company", cong_ty)
		phieu = self._tao_phieu()
		self.assertEqual((phieu.custom_company, phieu.customer), (cong_ty, cong_ty))

	def test_site_chua_co_cong_ty_van_tao_duoc_phieu(self):
		"""Site trắng: helpdesk tạo phiếu chào mừng lúc cài, trước Setup Wizard."""
		if not setup.co_helpdesk():
			self.skipTest("Cần app helpdesk.")
		frappe.db.set_single_value("Global Defaults", "default_company", None)
		self.assertFalse(self._tao_phieu().custom_company)

	def test_site_khong_co_du_an_van_giao_duoc_phieu(self):
		if not setup.co_helpdesk():
			self.skipTest("Cần app helpdesk.")
		phieu = self._tao_phieu()
		viec = frappe._dict(
			reference_type="HD Ticket", reference_name=phieu.name, status="Open", allocated_to="Guest"
		)
		with patch.object(giao_viec, "PROJECT", "PROJ-KHONG-CO"):
			giao_viec.tao_task_khi_duoc_giao(viec)
		task = frappe.db.get_value(
			"Task", {"custom_hd_ticket": phieu.name}, ["name", "project"], as_dict=True
		)
		self.assertTrue(task)
		self.assertFalse(task.project)

	def test_khong_viet_cung_cong_ty_trong_truong(self):
		for doctype, fields in setup._du_lieu()["custom_fields"].items():
			for f in fields:
				if f.get("options") == "Company":
					self.assertNotIn("default", f, f"{doctype}.{f['fieldname']}")

	def test_patch_bo_cong_ty_co_dinh(self):
		if not setup.co_helpdesk():
			self.skipTest("Cần app helpdesk.")
		ten = "HD Ticket-custom_company"
		for cu, moi in (("Miyano", None), ("Công ty khác", "Công ty khác")):
			frappe.db.set_value("Custom Field", ten, "default", cu)
			bo_cong_ty_co_dinh.execute()
			self.assertEqual(frappe.db.get_value("Custom Field", ten, "default"), moi)

	def test_danh_muc_phan_he_erp(self):
		self.assertEqual(
			frappe.db.get_value("DocType", "Phan He ERP", ["custom", "module"]), (0, "Miyano Helpdesk")
		)
		ten = {d["ten_phan_he"] for d in setup._du_lieu()["phan_he_erp"]}
		self.assertEqual(len(ten), 11)
		self.assertTrue(ten <= set(frappe.get_all("Phan He ERP", pluck="name")))

	def test_su_kien_noi_dung_thu_tu_script_goc(self):
		su_kien = frappe.get_hooks("doc_events")
		self.assertEqual(
			su_kien["HD Ticket"]["before_insert"],
			[HD + "ticket.mac_dinh_khach_hang", HD + "ticket.dien_cong_ty"],
		)
		self.assertEqual(su_kien["HD Ticket"]["validate"], [HD + "ticket.dem_thoi_gian_khi_luu"])
		# Script sửa sau chạy trước: email (16/11) rồi mới tạo Task (25/10).
		cua_module = [h for h in su_kien["ToDo"]["after_insert"] if h.startswith(HD)]
		self.assertEqual(
			cua_module, [HD + "giao_viec.email_khi_duoc_giao", HD + "giao_viec.tao_task_khi_duoc_giao"]
		)
		self.assertIn(HD + "ticket.dong_bo_khach_hang", su_kien["Customer"]["on_update"])
		self.assertIn(HD + "ticket.dong_bo_nha_cung_cap", su_kien["Supplier"]["on_update"])
		self.assertIn(HD + "ticket.dem_thoi_gian_moi_gio", frappe.get_hooks("scheduler_events")["hourly"])

	def test_tu_hoan_thanh_task_chua_duoc_noi(self):
		"""Script gốc lỗi ở `frappe.parse_json` nên trên site chính Task chưa từng tự hoàn thành.
		Code đã chuyển và đã đối chứng, nhưng nối hook là bật một việc mới: phải có quyết định."""
		goc = next(s for s in _script_goc() if s["name"] == "HD Ticket - Tự hoàn thành Task khi xử lý xong")
		self.assertIn("frappe.parse_json(", goc["script"])
		self.assertNotIn(
			HD + "ticket.tu_hoan_thanh_task", frappe.get_hooks("doc_events")["HD Ticket"].get("on_update", [])
		)

	def test_js_tren_form(self):
		form = frappe.get_hooks("doctype_js")
		for doctype, ten in (("HD Ticket", "hd_ticket"), ("Maintenance Visit", "maintenance_visit")):
			duong_dan = f"public/js/miyano_helpdesk/{ten}.js"
			self.assertIn(duong_dan, form.get(doctype, []), doctype)
			self.assertTrue(os.path.exists(frappe.get_app_path("miyano_erp", *duong_dan.split("/"))))

	def test_patch_tat_dung_cac_script_goc(self):
		self.assertEqual(sorted(tat_script_cu.SERVER_SCRIPTS), sorted(s["name"] for s in _script_goc()))
		self.assertFalse([s["name"] for s in _script_goc() if s["disabled"]])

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
		cs = tat_script_cu.CLIENT_SCRIPTS[0]
		if not frappe.db.exists("Client Script", cs):
			frappe.get_doc(
				{"doctype": "Client Script", "name": cs, "dt": "ToDo", "enabled": 1, "script": "//"}
			).insert()
		tat_script_cu.execute()
		self.assertEqual(frappe.db.get_value("Server Script", ten, "disabled"), 1)
		self.assertEqual(frappe.db.get_value("Client Script", cs, "enabled"), 0)

	def test_patch_chuyen_doctype_tao_tay(self):
		frappe.db.set_value("DocType", "Phan He ERP", {"custom": 1, "module": "Core"}, update_modified=False)
		chuyen_doctype_tuy_bien.execute()
		self.assertEqual(
			frappe.db.get_value("DocType", "Phan He ERP", ["custom", "module"]), (0, "Miyano Helpdesk")
		)
