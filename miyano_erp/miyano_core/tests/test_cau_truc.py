# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Phần bản erpnext đã sửa ghi thẳng vào lõi, dựng lại bằng `miyano_core.setup`."""

import json
import os

import frappe
from frappe.email.email_body import get_footer
from frappe.modules.import_file import import_file_by_path
from frappe.tests.utils import FrappeTestCase

from miyano_erp.miyano_core import branding, setup


class TestCauTruc(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		setup.dam_bao_cau_truc()

	def test_truong_tuy_bien(self):
		for doctype, fields in setup._du_lieu()["custom_fields"].items():
			meta = frappe.get_meta(doctype)
			for df in fields:
				self.assertTrue(meta.has_field(df["fieldname"]), f"{doctype}.{df['fieldname']}")

	def test_property_setter_co_hieu_luc(self):
		for ps in setup._du_lieu()["property_setters"]:
			nhan = f"{ps['doc_type']}.{ps['field_name']}.{ps['property']}"
			ten = setup._co_property_setter(ps["doc_type"], ps["field_name"], ps["property"])
			self.assertTrue(ten, nhan)
			co_san = frappe.db.get_value("Property Setter", ten, ["module", "value"], as_dict=True)
			if str(co_san.value) != str(ps["value"]):
				# Tuỳ biến người dùng có từ trước: giữ giá trị, không nhận về module của app.
				self.assertNotEqual(co_san.module, setup.MODULE, nhan)
				continue
			meta = frappe.get_meta(ps["doc_type"])
			gia_tri = (
				meta.get_field(ps["field_name"]).get(ps["property"])
				if ps["field_name"]
				else meta.get(ps["property"])
			)
			self.assertEqual(str(gia_tri), str(ps["value"]), nhan)

	def test_khong_nhan_property_setter_cua_nguoi_dung(self):
		"""Property Setter người dùng tạo, khác giá trị bản đã sửa: giữ giá trị, không gắn module app."""
		ps = next(p for p in setup._du_lieu()["property_setters"] if p["property"] == "label")
		loc = {"doc_type": ps["doc_type"], "field_name": ps["field_name"], "property": ps["property"]}
		frappe.db.delete("Property Setter", loc)
		nguoi_dung = frappe.get_doc(
			{
				"doctype": "Property Setter",
				"doctype_or_field": "DocField",
				**loc,
				"value": "Nhãn người dùng tự đặt",
				"property_type": ps["property_type"],
			}
		).insert(ignore_permissions=True)
		frappe.db.set_value("Property Setter", nguoi_dung.name, "module", None, update_modified=False)
		setup.dam_bao_property_setter()
		self.assertEqual(
			frappe.db.get_value("Property Setter", nguoi_dung.name, ["value", "module"]),
			("Nhãn người dùng tự đặt", None),
		)
		self.assertEqual(frappe.db.count("Property Setter", loc), 1)
		frappe.db.rollback()
		frappe.clear_cache(doctype=ps["doc_type"])

	def test_share_balance_giu_cot_so_le(self):
		"""Gốc là Int; bản đã sửa là Currency. Cột phải là decimal, không phải int."""
		cot = frappe.db.sql(
			"show columns from `tabShare Balance` where Field in ('rate', 'amount')", as_dict=True
		)
		self.assertEqual(len(cot), 2)
		for c in cot:
			self.assertTrue(c.Type.startswith("decimal"), c)

	def test_task_phong_ban_ngay_sau_du_an(self):
		thu_tu = [df.fieldname for df in frappe.get_meta("Task").fields]
		self.assertEqual(thu_tu.index("department"), thu_tu.index("project") + 1)

	def test_so_cai_khong_co_dong_tong_tu_dong(self):
		self.assertEqual(frappe.db.get_value("Report", "General Ledger", "add_total_row"), 0)

	def test_chay_lai_khong_tao_them(self):
		def dem():
			return (
				frappe.db.count("Property Setter"),
				frappe.db.count("Custom Field"),
				frappe.db.get_value(
					"Property Setter", {"doc_type": "Task", "property": "field_order"}, "value"
				),
			)

		truoc = dem()
		setup.dam_bao_cau_truc()
		self.assertEqual(dem(), truoc)

	# ------------------------------------------------------------ workspace

	def test_khong_con_workspace_goc_thua(self):
		for ten in setup.WORKSPACE_BO:
			self.assertFalse(frappe.db.exists("Workspace", {"name": ten, "public": 1}), ten)
		self.assertTrue(frappe.db.exists("Workspace", "Bán hàng"))

	def test_an_workspace_nhu_ban_da_sua(self):
		setup.an_workspace()
		for ten in setup.WORKSPACE_AN:
			self.assertEqual(frappe.db.get_value("Workspace", ten, "is_hidden"), 1, ten)

	def test_xoa_lai_khi_migrate_tao_lai(self):
		"""Mỗi lần migrate, ERPNext gốc nhập lại "Selling" (chưa có trong DB)."""
		import_file_by_path(
			frappe.get_app_path("erpnext", "selling", "workspace", "selling", "selling.json"), force=True
		)
		self.assertTrue(frappe.db.exists("Workspace", "Selling"))
		setup.bo_workspace_goc()
		self.assertFalse(frappe.db.exists("Workspace", "Selling"))
		# Không đụng tệp của app erpnext.
		self.assertTrue(
			os.path.isfile(frappe.get_app_path("erpnext", "selling", "workspace", "selling", "selling.json"))
		)

	# ------------------------------------------------------------ nhận diện

	def test_ten_app_va_menu_tro_giup(self):
		self.assertEqual(frappe.db.get_single_value("System Settings", "app_name"), branding.TEN_APP)
		hien = [r.route for r in frappe.get_single("Navbar Settings").help_dropdown if not r.hidden]
		for route in branding.MUC_TRO_GIUP_ERPNEXT:
			self.assertNotIn(route, hien)

	def test_khong_de_ten_app_nguoi_dung_tu_dat(self):
		ten_cu = frappe.db.get_single_value("System Settings", "app_name")
		frappe.db.set_single_value("System Settings", "app_name", "ERP Nội bộ")
		try:
			branding.dam_bao_nhan_dien()
			self.assertEqual(frappe.db.get_single_value("System Settings", "app_name"), "ERP Nội bộ")
		finally:
			frappe.db.set_single_value("System Settings", "app_name", ten_cu)

	def test_chan_email_khong_con_quang_cao_erpnext(self):
		html = get_footer(None)
		self.assertIn("Công ty TNHH Miyano Việt Nam", html)
		self.assertNotIn("frappe.io/erpnext", html)

	def test_favicon_logo_email(self):
		self.assertEqual(
			frappe.get_hooks("website_context")["favicon"][-1], "/assets/miyano_erp/images/miyano-favicon.png"
		)
		self.assertEqual(
			frappe.get_hooks("email_brand_image")[-1], "assets/miyano_erp/images/miyano-logo.png"
		)

	# ------------------------------------------------------------ hook khác

	def test_hoa_don_ban_co_nhom_hddt(self):
		data = frappe.get_meta("Sales Invoice").get_dashboard_data()
		nhom = [t for t in data.transactions if t.get("label") == "Hóa đơn điện tử"]
		self.assertEqual(len(nhom), 1)
		self.assertEqual(nhom[0]["items"], ["Fast EInvoice Document"])

	def test_email_guard_dang_ky(self):
		doc_events = frappe.get_hooks("doc_events")
		self.assertIn(
			"miyano_erp.miyano_core.email_guard.block_unsubscribed_recipients",
			doc_events["Email Queue"]["before_insert"],
		)
		self.assertIn(
			"miyano_erp.miyano_core.email_guard.handle_bounce", doc_events["Communication"]["before_insert"]
		)

	def test_du_lieu_khong_trung(self):
		ps = setup._du_lieu()["property_setters"]
		khoa = [(p["doc_type"], p["field_name"], p["property"]) for p in ps]
		self.assertEqual(len(khoa), len(set(khoa)))
		self.assertEqual(json.loads(json.dumps(ps)), ps)
