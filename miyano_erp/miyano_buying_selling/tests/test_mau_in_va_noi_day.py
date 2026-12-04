# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Mẫu in, mẫu in mặc định, dây nối hook và patch tắt script cũ của module mua bán."""

import json
import os

import frappe
from frappe.tests.utils import FrappeTestCase

from miyano_erp.miyano_buying_selling import setup
from miyano_erp.miyano_buying_selling.patches.v1_0 import tat_script_cu

MB = "miyano_erp.miyano_buying_selling."
GOC = os.path.join(os.path.dirname(__file__), "goc")
MAU_IN_CUA_PORTAL = {"Miyano - Xác nhận đơn hàng", "Miyano - Yêu cầu báo giá"}


def _goc(ten):
	with open(os.path.join(GOC, ten), encoding="utf-8") as f:
		return json.load(f)


def _la(doctype):
	return frappe.db.get_value(doctype, {"is_group": 0}, "name")


def _tao(doctype, ten, **gia_tri):
	if not frappe.db.exists(doctype, ten):
		frappe.get_doc(dict(gia_tri, doctype=doctype)).insert()
	return ten


class TestMauIn(FrappeTestCase):
	def test_du_12_mau_in_noi_dung_nhu_site_goc(self):
		mau = setup._doc_json("print_format.json")
		self.assertEqual(len(mau), 12)
		for m in mau:
			db = frappe.db.get_value(
				"Print Format",
				m["name"],
				["doc_type", "html", "format_data", "css", "disabled"],
				as_dict=True,
			)
			self.assertTrue(db, m["name"])
			for k in ("doc_type", "html", "format_data", "css"):
				self.assertEqual(m.get(k) or None, db.get(k) or None, f"{m['name']}.{k}")
			self.assertEqual(m.get("disabled") or 0, db.disabled, m["name"])

	def test_mau_in_mac_dinh_nhu_site_goc(self):
		for doctype, goc in _goc("meta_site_goc.json").items():
			mac_dinh = goc["props"].get("default_print_format")
			# Mẫu in mặc định của đơn bán là mẫu của miyano_portal (cần hàm Jinja của app đó).
			if mac_dinh and mac_dinh not in MAU_IN_CUA_PORTAL:
				self.assertEqual(frappe.get_meta(doctype).default_print_format, mac_dinh, doctype)

	def test_gieo_mau_in_khong_ghi_de(self):
		ten = "Miyano - Hoá đơn"
		cu = frappe.db.get_value("Print Format", ten, "html")
		self.addCleanup(frappe.db.set_value, "Print Format", ten, "html", cu)
		frappe.db.set_value("Print Format", ten, "html", "<p>đã sửa</p>")
		setup.gieo_mau_in()
		self.assertEqual(frappe.db.get_value("Print Format", ten, "html"), "<p>đã sửa</p>")

	def test_mau_in_dang_bat_in_duoc_tren_erpnext_goc(self):
		"""Mẫu in của module không được phụ thuộc hàm Jinja hay trường của app khác."""
		cong_ty = frappe.db.get_value("Company", {"abbr": "M"}, "name")
		if not cong_ty:
			self.skipTest('Cần công ty viết tắt "M".')
		kho = frappe.db.get_value("Warehouse", {"company": cong_ty, "is_group": 0}, "name")
		ncc = _tao("Supplier", "_MB In NCC", supplier_name="_MB In NCC", supplier_group=_la("Supplier Group"))
		khach = _tao(
			"Customer",
			"_MB In KH",
			customer_name="_MB In KH",
			customer_group=_la("Customer Group"),
			territory=_la("Territory"),
		)
		hang = _tao(
			"Item",
			"_MB-IN-1",
			item_code="_MB-IN-1",
			item_name="Hàng in thử",
			item_group=_la("Item Group"),
			stock_uom="Nos",
			is_stock_item=1,
		)
		ngay = frappe.utils.today()
		chung_tu = {}
		for m in setup._doc_json("print_format.json"):
			if m.get("disabled"):
				continue
			doctype = m["doc_type"]
			if doctype not in chung_tu:
				d = {
					"doctype": doctype,
					"company": cong_ty,
					"transaction_date": ngay,
					"schedule_date": ngay,
					"delivery_date": ngay,
					"items": [
						{
							"item_code": hang,
							"qty": 3,
							"rate": 1000.37,
							"warehouse": kho,
							"schedule_date": ngay,
							"delivery_date": ngay,
						}
					],
				}
				if doctype == "Quotation":
					d.update(quotation_to="Customer", party_name=khach)
				elif doctype.startswith("Purchase"):
					d["supplier"] = ncc
				else:
					d["customer"] = khach
				chung_tu[doctype] = frappe.get_doc(d).insert()
			html = frappe.get_print(doctype, chung_tu[doctype].name, print_format=m["name"])
			self.assertIn("Hàng in thử", html, m["name"])


class TestNoiDay(FrappeTestCase):
	def test_email_den_han_khi_duyet_hoa_don_mua(self):
		ham = frappe.get_hooks("doc_events")["Purchase Invoice"]["on_submit"]
		self.assertIn(MB + "hoa_don_mua_den_han.gui_ngay_khi_duyet", ham)
		# Trên site gốc script này chạy SAU script cập nhật số liệu tài chính hợp đồng; khi có
		# module Contract Management thì thứ tự đó phải được giữ.
		hop_dong = "miyano_erp.contract_management.tai_chinh.tu_hoa_don"
		if hop_dong in ham:
			self.assertLess(ham.index(hop_dong), ham.index(MB + "hoa_don_mua_den_han.gui_ngay_khi_duyet"))

	def test_lich_bao_cao_dau_ngay(self):
		lich = {s["cron_format"] for s in _goc("server_scripts.json") if s["cron_format"]}
		self.assertEqual(lich, {"0 7 * * 1-6"})
		cron = frappe.get_hooks("scheduler_events")["cron"]
		self.assertIn(MB + "hoa_don_mua_den_han.bao_cao_dau_ngay", cron["0 7 * * 1-6"])

	def test_js_tren_form_va_danh_sach(self):
		form = frappe.get_hooks("doctype_js")
		danh_sach = frappe.get_hooks("doctype_list_js")
		for hook, doctype, ten in (
			(form, "Purchase Order", "purchase_order"),
			(form, "Purchase Invoice", "purchase_invoice"),
			(form, "Purchase Receipt", "purchase_receipt"),
			(form, "Material Request", "material_request"),
			(danh_sach, "Purchase Order", "purchase_order_list"),
			(danh_sach, "Purchase Receipt", "purchase_receipt_list"),
			(danh_sach, "Sales Order", "sales_order_list"),
		):
			duong_dan = f"public/js/miyano_buying_selling/{ten}.js"
			self.assertIn(duong_dan, hook.get(doctype, []), doctype)
			self.assertTrue(os.path.exists(frappe.get_app_path("miyano_erp", *duong_dan.split("/"))))

	def test_patch_tat_dung_cac_script_goc(self):
		self.assertEqual(
			sorted(tat_script_cu.SERVER_SCRIPTS), sorted(s["name"] for s in _goc("server_scripts.json"))
		)
		self.assertEqual(sorted(tat_script_cu.CLIENT_SCRIPTS), sorted(_goc("client_scripts.json")))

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
				{"doctype": "Client Script", "name": cs, "dt": "Purchase Order", "enabled": 1, "script": "//"}
			).insert()
		tat_script_cu.execute()
		self.assertEqual(frappe.db.get_value("Server Script", ten, "disabled"), 1)
		self.assertEqual(frappe.db.get_value("Client Script", cs, "enabled"), 0)
