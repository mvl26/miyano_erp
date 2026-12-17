# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Làm tròn VND, tên hàng 500 ký tự và form mua/bán trên site cài app phải như site gốc.

`goc/meta_site_goc.json`: metadata có hiệu lực của 28 DocType mua/bán chụp từ site gốc.
`du_lieu/lam_tron.json`: lấy từ chênh lệch DocType JSON giữa bản erpnext đã sửa và ERPNext gốc.
"""

import json
import os

import frappe
from frappe import _
from frappe.tests.utils import FrappeTestCase
from frappe.utils import flt

from miyano_erp.miyano_buying_selling import setup

GOC = os.path.join(os.path.dirname(__file__), "goc")
THUOC_TINH = (
	"fieldtype",
	"label",
	"options",
	"reqd",
	"hidden",
	"read_only",
	"default",
	"depends_on",
	"precision",
	"length",
	"in_list_view",
	"in_standard_filter",
	"allow_on_submit",
)
# Trường và thuộc tính do module / app khác quản: HĐĐT, RBAC, mã vật tư, Helpdesk.
# `workflow_state`: của Workflow RBAC (module Access), không phải của module này. Site gốc chụp lúc
# Workflow còn bật (cột trạng thái hiện ở danh sách); ma trận nay tắt Workflow (`workflows_enabled`).
BO_QUA_TRUONG = ("fast_", "workflow_state")
BO_QUA = {("Supplier", "naming_series")}
BO_QUA_THUOC_TINH = {"permlevel"}


def _meta_goc():
	with open(os.path.join(GOC, "meta_site_goc.json"), encoding="utf-8") as f:
		return json.load(f)


class TestCauTruc(FrappeTestCase):
	def test_thuoc_tinh_truong_chung_nhu_site_goc(self):
		"""Mọi trường có ở cả hai site phải cùng thuộc tính (trong đó có `precision`, `length`)."""
		lech = []
		# `meta_site_goc.json` chụp từ site thử; thuộc tính trong `form_dot_2.json` lấy theo site
		# chính (bản xuất 04/12/2026) và được kiểm ở `test_tuy_bien_dot_2_nhu_site_chinh`.
		theo_site_chinh = {
			(ps["doc_type"], ps["field_name"], ps["property"])
			for ps in setup._doc_json("form_dot_2.json")["property_setters"]
		}
		for doctype, goc in _meta_goc().items():
			meta = frappe.get_meta(doctype)
			for f in goc["fields"]:
				fn = f["fieldname"]
				df = meta.get_field(fn)
				if not df or fn.startswith(BO_QUA_TRUONG) or (doctype, fn) in BO_QUA:
					continue
				for prop in THUOC_TINH:
					if (doctype, fn, prop) in theo_site_chinh:
						continue
					gia_tri = df.get(prop)
					if prop == "label" and gia_tri and f.get(prop) != gia_tri:
						# Nhãn trường tuỳ biến nay gốc tiếng Anh: so bản tiếng Việt (vi.csv) với site gốc.
						gia_tri = _(gia_tri, lang="vi", context=doctype)
					if (f.get(prop) or None) != (gia_tri or None):
						lech.append(f"{doctype}.{fn}.{prop}: gốc={f.get(prop)!r} app={df.get(prop)!r}")
		self.assertFalse(lech, "\n".join(lech[:30]))

	def test_tuy_bien_dot_2_nhu_site_chinh(self):
		"""Trường tuỳ biến và thuộc tính form đợt 2 có hiệu lực đúng như bản xuất site chính."""
		dot_2 = setup._doc_json("form_dot_2.json")
		for doctype, fields in dot_2["custom_fields"].items():
			meta = frappe.get_meta(doctype)
			for f in fields:
				df = meta.get_field(f["fieldname"])
				self.assertTrue(df, f"{doctype}.{f['fieldname']}")
				for prop, gia_tri in f.items():
					if prop == "insert_after":
						continue
					self.assertEqual(str(df.get(prop)), str(gia_tri), f"{doctype}.{f['fieldname']}.{prop}")
		for ps in dot_2["property_setters"]:
			meta = frappe.get_meta(ps["doc_type"])
			co = meta.get_field(ps["field_name"]) if ps["field_name"] else meta
			self.assertEqual(
				str(co.get(ps["property"])),
				str(ps["value"]),
				f"{ps['doc_type']}.{ps['field_name']}.{ps['property']}",
			)

	def test_truong_site_goc_co_ma_app_chua_co_deu_thuoc_app_khac(self):
		"""Trường còn thiếu so với site gốc chỉ được là trường của app/module khác."""
		# `contract`: module Contract Management.
		cua_app_khac = (
			"custom_",
			"mvl_",
			"workflow_state",
			"student",
			"fee_schedule",
			"column_break_ejcc",
			"contract",
		)
		cua_module = {f["fieldname"] for fs in setup._form()["custom_fields"].values() for f in fs}
		for doctype, goc in _meta_goc().items():
			meta = frappe.get_meta(doctype)
			for f in goc["fields"]:
				fn = f["fieldname"]
				if meta.has_field(fn):
					continue
				self.assertNotIn(fn, cua_module, f"{doctype}.{fn}")
				self.assertTrue(fn.startswith(cua_app_khac), f"{doctype}.{fn} thiếu mà không rõ của ai")

	def test_sap_xep_danh_sach_nhu_site_goc(self):
		for doctype, goc in _meta_goc().items():
			self.assertEqual(goc["props"]["sort_field"], frappe.get_meta(doctype).sort_field, doctype)

	def test_du_530_truong_tien_va_58_ten_hang(self):
		lam_tron = setup._doc_json("lam_tron.json")
		self.assertEqual(sum(len(v) for v in lam_tron["precision"].values()), 530)
		self.assertEqual(len(lam_tron["length"]), 58)
		# erpnext v16 bỏ vài DocType, trường (Advance Tax, party_balance...) và đổi tên hai DocType
		# (`setup.DOCTYPE_DOI_TEN`): chỉ kiểm cái site có, sau khi đổi tên.
		for doctype_json, truong in lam_tron["precision"].items():
			doctype = setup._ten_tren_site(doctype_json)
			if not frappe.db.exists("DocType", doctype):
				continue
			meta = frappe.get_meta(doctype)
			for fn_json in truong:
				fn = setup._truong_tren_site(doctype_json, fn_json, meta.has_field)
				if meta.get_field(fn):
					self.assertEqual(str(meta.get_field(fn).precision), "0", f"{doctype}.{fn}")
		for doctype in lam_tron["length"]:
			doctype = setup._ten_tren_site(doctype)
			if not frappe.db.exists("DocType", doctype):
				continue
			self.assertEqual(frappe.get_meta(doctype).get_field("item_name").length, 500, doctype)
			if frappe.get_meta(doctype).issingle:
				continue  # DocType đơn (Quick Stock Balance) không có bảng riêng
			cot = frappe.db.sql(
				"select character_maximum_length from information_schema.columns "
				"where table_schema = database() and table_name = %s and column_name = 'item_name'",
				("tab" + doctype,),
			)
			self.assertEqual(cot[0][0], 500, f"cột item_name của {doctype} chưa được nới")

	def test_thanh_tien_ve_dong_nguyen_don_gia_giu_so_le(self):
		so = frappe.new_doc("Sales Order")
		so.append("items", {"qty": 3, "rate": 1000.37})
		dong = so.items[0]
		dong.amount = flt(dong.qty * dong.rate, dong.precision("amount"))
		self.assertEqual(dong.amount, 3001)
		self.assertEqual(flt(dong.rate, dong.precision("rate")), 1000.37)
		self.assertEqual(so.precision("grand_total"), 0)
		self.assertEqual(frappe.new_doc("Purchase Invoice").precision("grand_total"), 0)

	def test_chay_lai_khong_ghi_gi(self):
		truoc = (frappe.db.count("Property Setter"), frappe.db.count("Custom Field"))
		setup.dam_bao_cau_truc()
		self.assertEqual(truoc, (frappe.db.count("Property Setter"), frappe.db.count("Custom Field")))

	def test_khong_ghi_de_property_setter_da_chinh(self):
		ten = frappe.db.get_value(
			"Property Setter",
			{"doc_type": "Sales Order", "field_name": "grand_total", "property": "precision"},
		)
		if not ten:
			self.skipTest("Site này khai precision ngay trong DocType JSON.")

		def tra_lai():
			frappe.db.set_value("Property Setter", ten, "value", "0")
			frappe.clear_cache(doctype="Sales Order")

		self.addCleanup(tra_lai)
		frappe.db.set_value("Property Setter", ten, "value", "2")
		setup.dam_bao_cau_truc()
		self.assertEqual(frappe.db.get_value("Property Setter", ten, "value"), "2")
