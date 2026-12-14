# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Form và cấu trúc dữ liệu trên site cài app phải giống site gốc.

`goc/meta_site_goc.json` là metadata có hiệu lực (DocType JSON của bản erpnext đã sửa + trường
tuỳ biến + Property Setter) của Contract, Blanket Order, Blanket Order Item chụp từ site gốc.
"""

import json
import os

import frappe
from frappe.tests.utils import FrappeTestCase

from miyano_erp.contract_management import setup

GOC = os.path.join(os.path.dirname(__file__), "goc")
# Thuộc tính của trường quyết định form hiển thị và kiểm tra dữ liệu thế nào.
THUOC_TINH = (
	"fieldtype",
	"label",
	"options",
	"reqd",
	"hidden",
	"read_only",
	"default",
	"depends_on",
	"mandatory_depends_on",
	"fetch_from",
	"fetch_if_empty",
	"in_list_view",
	"in_standard_filter",
	"allow_on_submit",
	"no_copy",
	"description",
	"collapsible",
	"ignore_user_permissions",
)
# Thuộc về thay đổi khác của bản erpnext đã sửa (tên hàng dài 500 ký tự), không thuộc module này.
NGOAI_PHAM_VI = {("Blanket Order Item", "item_name", "length")}


def _meta_goc():
	with open(os.path.join(GOC, "meta_site_goc.json"), encoding="utf-8") as f:
		return json.load(f)


class TestCauTruc(FrappeTestCase):
	def test_truong_va_thu_tu_truong_nhu_site_goc(self):
		for doctype, goc in _meta_goc().items():
			meta = frappe.get_meta(doctype)
			self.assertEqual(
				[f["fieldname"] for f in goc["fields"]],
				[f.fieldname for f in meta.fields],
				f"{doctype}: danh sách / thứ tự trường lệch site gốc",
			)
			for f in goc["fields"]:
				df = meta.get_field(f["fieldname"])
				for prop in THUOC_TINH:
					if (doctype, f["fieldname"], prop) in NGOAI_PHAM_VI:
						continue
					self.assertEqual(
						f.get(prop) or None,
						df.get(prop) or None,
						f"{doctype}.{f['fieldname']}.{prop} lệch site gốc",
					)

	def test_thuoc_tinh_doctype_nhu_site_goc(self):
		for doctype, goc in _meta_goc().items():
			meta = frappe.get_meta(doctype)
			for prop in (
				"autoname",
				"is_tree",
				"nsm_parent_field",
				"title_field",
				"search_fields",
				"is_submittable",
			):
				self.assertEqual(
					goc["props"].get(prop) or None, meta.get(prop) or None, f"{doctype}.{prop} lệch site gốc"
				)
			lien_ket = {(l.link_doctype, l.link_fieldname) for l in meta.links}
			for l in goc["links"]:
				self.assertIn(
					(l["link_doctype"], l["link_fieldname"]), lien_ket, f"{doctype}: thiếu liên kết"
				)

	def test_truong_hop_dong_tren_chung_tu(self):
		for doctype in (
			"Purchase Order",
			"Sales Order",
			"Purchase Receipt",
			"Delivery Note",
			"Purchase Invoice",
			"Sales Invoice",
		):
			df = frappe.get_meta(doctype).get_field("contract")
			self.assertTrue(df, f"{doctype} thiếu ô Hợp đồng")
			self.assertEqual((df.fieldtype, df.options, df.label), ("Link", "Contract", "Hợp đồng"))
			self.assertEqual(df.in_standard_filter, 1)

	def test_dam_bao_cau_truc_chay_lai_khong_ghi_gi(self):
		def dem():
			return (
				frappe.db.count("Custom Field"),
				frappe.db.count("Property Setter"),
				frappe.db.count("DocType Link", {"custom": 1}),
				frappe.db.get_value("Custom Field", {"dt": "Contract"}, "max(modified)"),
			)

		truoc = dem()
		setup.dam_bao_cau_truc()
		self.assertEqual(truoc, dem())

	def test_khong_ghi_de_property_setter_nguoi_dung_da_chinh(self):
		ten = frappe.db.get_value(
			"Property Setter", {"doc_type": "Contract", "field_name": "party_name", "property": "label"}
		)
		if not ten:
			self.skipTest("Site này khai nhãn ngay trong DocType JSON.")
		cu = frappe.db.get_value("Property Setter", ten, "value")

		def tra_lai():
			# FrappeTestCase chỉ rollback khi hết cả lớp, và metadata nằm trong cache.
			frappe.db.set_value("Property Setter", ten, "value", cu)
			frappe.clear_cache(doctype="Contract")

		self.addCleanup(tra_lai)
		frappe.db.set_value("Property Setter", ten, "value", "Bên ký")
		setup.dam_bao_cau_truc()
		self.assertEqual(frappe.db.get_value("Property Setter", ten, "value"), "Bên ký")

	def test_gieo_du_lieu_khong_ghi_de(self):
		self.addCleanup(frappe.db.set_value, "Contract Category", "Hợp đồng khác", "reminder_days", 30)
		frappe.db.set_value("Contract Category", "Hợp đồng khác", "reminder_days", 99)
		setup.gieo_loai_hop_dong()
		self.assertEqual(frappe.db.get_value("Contract Category", "Hợp đồng khác", "reminder_days"), 99)
		self.assertEqual(frappe.db.count("Contract Category"), 10)

	def test_vai_tro_duyet_hop_dong_khung(self):
		self.assertTrue(frappe.db.exists("Role", setup.VAI_TRO_DUYET))
