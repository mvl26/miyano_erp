# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Mẫu in, mẫu in mặc định, dây nối hook và patch tắt script cũ của module mua bán."""

import json
import os

import frappe
from frappe.tests.utils import FrappeTestCase

from miyano_erp.miyano_buying_selling import setup
from miyano_erp.miyano_buying_selling.patches.v1_0 import (
	tat_script_cu,
	tat_script_cu_dot_2,
	tat_script_cu_dot_3,
)

MB = "miyano_erp.miyano_buying_selling."
GOC = os.path.join(os.path.dirname(__file__), "goc")
MAU_IN_CUA_PORTAL = {"Miyano - Xác nhận đơn hàng", "Miyano - Yêu cầu báo giá"}
# Mẫu in trên chứng từ kho không có khách / NCC: in thử ở `test_mau_in_kho_in_duoc_tren_erpnext_goc`.
MAU_IN_KHO = {"Stock Entry", "Stock Reconciliation", "Warehouse"}
BBBG = "Miyano - Phiếu xuất kho kiêm BBBG (V4)"
# Mẫu in mặc định thêm ở đợt mẫu in (bản xuất site chính 04/12/2026).
MAC_DINH_DOT_MAU_IN = {
	"Purchase Order": "Phiếu mua hàng Miyano",
	"Stock Reconciliation": "Biên bản kiểm kê MVL",
}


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
	def test_du_17_mau_in_noi_dung_nhu_site_goc(self):
		mau = setup._doc_json("print_format.json")
		self.assertEqual(len(mau), 17)
		for m in mau:
			db = frappe.db.get_value(
				"Print Format",
				m["name"],
				["doc_type", "html", "format_data", "css", "disabled", "module"],
				as_dict=True,
			)
			self.assertTrue(db, m["name"])
			for k in ("doc_type", "html", "format_data", "css"):
				self.assertEqual(m.get(k) or None, db.get(k) or None, f"{m['name']}.{k}")
			# "Phiếu xuất kho (02-VT)" còn được module Kế toán VN cài (đang bật) trong khi trên
			# site gốc mẫu này tắt. Site cài mới thì bản của Kế toán VN có trước và được giữ.
			if db.module == "Vietnam Accounting":
				continue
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
			if m.get("disabled") or m["doc_type"] in MAU_IN_KHO:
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

	def test_mau_in_kho_in_duoc_tren_erpnext_goc(self):
		cong_ty = frappe.db.get_value("Company", {"abbr": "M"}, "name")
		if not cong_ty:
			self.skipTest('Cần công ty viết tắt "M".')
		kho = frappe.db.get_value("Warehouse", {"company": cong_ty, "is_group": 0}, "name")
		hang = _tao(
			"Item",
			"_MB-IN-1",
			item_code="_MB-IN-1",
			item_name="Hàng in thử",
			item_group=_la("Item Group"),
			stock_uom="Nos",
			is_stock_item=1,
		)
		nhap = frappe.get_doc(
			{
				"doctype": "Stock Entry",
				"stock_entry_type": "Material Receipt",
				"company": cong_ty,
				"to_warehouse": kho,
				"items": [{"item_code": hang, "qty": 3, "basic_rate": 1000, "t_warehouse": kho}],
			}
		).insert()
		self.assertIn(
			"Hàng in thử", frappe.get_print("Stock Entry", nhap.name, print_format="PHIẾU NHẬP KHO")
		)
		# In từ chứng từ chưa lưu: kiểm kê đầu tiên của một kho đòi tài khoản chênh lệch riêng.
		kiem_ke = frappe.get_doc(
			{
				"doctype": "Stock Reconciliation",
				"name": "MB-KIEM-KE-IN-THU",
				"company": cong_ty,
				"purpose": "Stock Reconciliation",
				"posting_date": frappe.utils.today(),
				"items": [{"item_code": hang, "warehouse": kho, "qty": 5, "valuation_rate": 1000}],
			}
		)
		html = frappe.get_print(
			"Stock Reconciliation", kiem_ke.name, print_format="Biên bản kiểm kê MVL", doc=kiem_ke
		)
		self.assertIn("_MB-IN-1", html)
		self.assertIn(kho, frappe.get_print("Warehouse", kho, print_format="Print barcode"))

	def test_hai_ban_phieu_xuat_kho_kiem_bbbg(self):
		"""Tên gốc mang nội dung site chính ("PHIẾU GIAO HÀNG") và vẫn là mẫu in mặc định; bản lấy từ
		site thử ở đợt đầu (mẫu số 02-VT) được giữ dưới tên riêng."""
		mau = {m["name"]: m for m in setup._doc_json("print_format.json")}
		site_chinh, site_thu = BBBG, "Miyano - Phiếu xuất kho kiêm BBBG (02-VT)"
		self.assertIn("PHIẾU GIAO HÀNG</div>", mau[site_chinh]["html"])
		self.assertNotIn("Mẫu số: 02 - VT", mau[site_chinh]["html"])
		self.assertIn("PHIẾU XUẤT KHO KIÊM BIÊN BẢN BÀN GIAO</div>", mau[site_thu]["html"])
		self.assertIn("Mẫu số: 02 - VT", mau[site_thu]["html"])
		self.assertEqual((mau[site_chinh].get("disabled") or 0, mau[site_thu].get("disabled") or 0), (0, 0))
		self.assertEqual(frappe.get_meta("Delivery Note").default_print_format, site_chinh)

	def test_mau_in_mac_dinh_dot_mau_in(self):
		form = setup._form()["property_setters"]
		for doctype, ten in MAC_DINH_DOT_MAU_IN.items():
			self.assertEqual(frappe.get_meta(doctype).default_print_format, ten, doctype)
			self.assertIn((doctype, ten), [(p["doc_type"], p["value"]) for p in form])
		# Mẫu cũ của đơn mua đang tắt trên site chính (đã thay bằng "Phiếu mua hàng Miyano").
		tat = {m["name"] for m in setup._doc_json("print_format.json") if m.get("disabled")}
		self.assertIn("Phiếu mua hàng MVL", tat)

	def test_patch_gieo_mau_in_dot_2(self):
		"""Site đã cài module từ trước: patch tạo mẫu và mẫu in mặc định còn thiếu, không ghi đè cái đã có."""
		from miyano_erp.miyano_buying_selling.patches.v1_0 import gieo_mau_in_dot_2

		frappe.db.savepoint("mau_in_dot_2")
		self.addCleanup(frappe.clear_cache)
		self.addCleanup(frappe.db.rollback, save_point="mau_in_dot_2")
		ten = "Biên bản kiểm kê MVL"
		goc = next(m for m in setup._doc_json("print_format.json") if m["name"] == ten)
		frappe.delete_doc("Print Format", ten, force=True)
		frappe.db.delete(
			"Property Setter", {"doc_type": "Stock Reconciliation", "property": "default_print_format"}
		)
		frappe.db.set_value("Print Format", "Print barcode", "html", "<p>đã sửa</p>")
		frappe.clear_cache(doctype="Stock Reconciliation")
		truoc = frappe.db.count("Print Format")
		gieo_mau_in_dot_2.execute()
		self.assertEqual(frappe.db.count("Print Format"), truoc + 1)
		self.assertEqual(frappe.db.get_value("Print Format", ten, "html"), goc["html"])
		self.assertEqual(frappe.get_meta("Stock Reconciliation").default_print_format, ten)
		self.assertEqual(frappe.db.get_value("Print Format", "Print barcode", "html"), "<p>đã sửa</p>")
		# Mẫu mới đã có từ trước (site chính): patch không tự ý tắt mẫu cũ.
		frappe.db.set_value("Print Format", gieo_mau_in_dot_2.MAU_CU, "disabled", 0)
		ps = frappe.db.count("Property Setter")
		gieo_mau_in_dot_2.execute()
		self.assertEqual(frappe.db.get_value("Print Format", gieo_mau_in_dot_2.MAU_CU, "disabled"), 0)
		# Mẫu mới vừa được gieo (site do module gieo từ đợt đầu): tắt mẫu cũ như site chính.
		frappe.delete_doc("Print Format", gieo_mau_in_dot_2.MAU_MOI, force=True)
		gieo_mau_in_dot_2.execute()
		self.assertEqual(frappe.db.get_value("Print Format", gieo_mau_in_dot_2.MAU_CU, "disabled"), 1)
		self.assertEqual(
			(frappe.db.count("Print Format"), frappe.db.count("Property Setter")), (truoc + 1, ps)
		)


class TestNoiDay(FrappeTestCase):
	def test_email_gui_ngay_khi_duyet_dang_tat_nhu_site_chinh(self):
		"""Script "gửi ngay khi Submit" đang tắt trên site chính: code còn đó, không được nối."""
		tat = [s["name"] for s in _goc("server_scripts.json") if s.get("disabled")]
		self.assertEqual(tat, ["Hóa đơn mua đến hạn - gửi ngay khi Submit"])
		ham = frappe.get_hooks("doc_events").get("Purchase Invoice", {}).get("on_submit", [])
		self.assertNotIn(MB + "hoa_don_mua_den_han.gui_ngay_khi_duyet", ham)

	def test_lich_bao_cao_dau_ngay(self):
		lich = {
			s["cron_format"] for s in _goc("server_scripts.json") if s["cron_format"] and not s["disabled"]
		}
		self.assertEqual(lich, {"0 7 * * 1-6", "*/15 8-17 * * 1-5"})
		cron = frappe.get_hooks("scheduler_events")["cron"]
		self.assertIn(MB + "hoa_don_mua_den_han.bao_cao_dau_ngay", cron["0 7 * * 1-6"])

	def test_nhac_ncc_chua_duoc_noi_lich(self):
		"""Script nhắc NCC trên site chính lỗi ở `str.format` nên chưa từng nhắc được ai. Code đã
		chuyển và đã đối chứng, nhưng nối lịch là bật một việc mới: phải có quyết định trước."""
		goc = next(s for s in _goc("server_scripts.json") if s["cron_format"] == "*/15 8-17 * * 1-5")
		self.assertIn(".format(", goc["script"])
		da_noi = [h for ds in frappe.get_hooks("scheduler_events")["cron"].values() for h in ds]
		self.assertNotIn(MB + "don_mua.nhac_ncc_chua_phan_hoi", da_noi)

	def test_su_kien_chung_tu_noi_dung_thu_tu_script_goc(self):
		su_kien = frappe.get_hooks("doc_events")
		po = su_kien["Purchase Order"]
		self.assertEqual(po["before_validate"], [MB + "gia_mua.po_tra_gia_theo_bang_gia"])
		# Script sửa sau chạy trước: chặn trùng (05/11 17:55) → giá gồm VAT (05/11 15:54) → hợp đồng.
		cua_module = [h for h in po["validate"] if h.startswith(MB)]
		self.assertEqual(
			cua_module, [MB + "don_mua.chan_trung_tu_yeu_cau_vat_tu", MB + "don_mua.tinh_gia_gom_vat"]
		)
		hop_dong = [i for i, h in enumerate(po["validate"]) if ".contract_management." in h]
		self.assertLess(po["validate"].index(cua_module[-1]), min(hop_dong))
		self.assertEqual(po["before_submit"], [MB + "don_mua.tinh_gia_gom_vat"])
		self.assertEqual(
			po["before_update_after_submit"],
			[MB + "don_mua.ghi_nhan_ncc_phan_hoi", MB + "don_mua.tinh_gia_gom_vat"],
		)
		self.assertEqual(
			su_kien["Material Request"]["before_validate"], [MB + "gia_mua.mr_bo_gia_ban_tu_don_ban"]
		)
		self.assertIn(
			MB + "chung_tu.chan_duyet_hoa_don_mua_thieu_chung_tu",
			su_kien["Purchase Invoice"]["before_submit"],
		)
		self.assertIn(MB + "chung_tu.dong_bo_workflow_don_ban_khi_huy", su_kien["Sales Order"]["on_cancel"])

	def test_api_giu_ten_cu(self):
		"""Hai API trước là Server Script, form gọi bằng tên trần: tên đó phải còn gọi được."""
		doi = frappe.get_hooks("override_whitelisted_methods")
		api = {s["api_method"]: s["name"] for s in _goc("server_scripts.json") if s["api_method"]}
		self.assertEqual(sorted(api), ["get_item_buying_rate", "miyano_mr_po_status"])
		for ten in api:
			ham = frappe.get_attr(doi[ten][-1])
			self.assertIn(ham, frappe.whitelisted, ten)
			self.assertNotIn(ham, frappe.guest_methods, ten)

	def test_chan_hoa_don_mua_mac_dinh_tat_trong_bo_test(self):
		from miyano_erp.miyano_buying_selling import chung_tu

		hd = frappe._dict(is_return=0, is_opening="No", bill_no="", bill_date=None, name="x")
		hd.payment_terms_template = None
		self.assertFalse(frappe.flags.chan_hoa_don_mua_thieu_chung_tu)
		chung_tu.chan_duyet_hoa_don_mua_thieu_chung_tu(hd)  # cờ tắt: không chặn
		frappe.flags.chan_hoa_don_mua_thieu_chung_tu = True
		self.addCleanup(frappe.flags.pop, "chan_hoa_don_mua_thieu_chung_tu", None)
		self.assertRaises(frappe.ValidationError, chung_tu.chan_duyet_hoa_don_mua_thieu_chung_tu, hd)
		# Phiếu trả hàng và hóa đơn đầu kỳ được miễn.
		chung_tu.chan_duyet_hoa_don_mua_thieu_chung_tu(frappe._dict(hd, is_return=1))
		chung_tu.chan_duyet_hoa_don_mua_thieu_chung_tu(frappe._dict(hd, is_opening="Yes"))

	def test_dong_bo_workflow_don_ban_khi_huy(self):
		from unittest.mock import patch

		from miyano_erp.miyano_buying_selling import chung_tu

		def don(co_truong, trang_thai=None):
			meta = frappe._dict(has_field=lambda f: co_truong and f == "workflow_state")
			return frappe._dict(meta=meta, name="SO-1", workflow_state=trang_thai)

		with patch.object(frappe.db, "set_value") as ghi:
			chung_tu.dong_bo_workflow_don_ban_khi_huy(don(False))  # site chưa bật workflow đơn bán
			chung_tu.dong_bo_workflow_don_ban_khi_huy(don(True, "Đã hủy"))  # đã đúng
			ghi.assert_not_called()
			chung_tu.dong_bo_workflow_don_ban_khi_huy(don(True, "Đã duyệt"))
			ghi.assert_called_once_with(
				"Sales Order", "SO-1", "workflow_state", "Đã hủy", update_modified=False
			)

	def test_js_tren_form_va_danh_sach(self):
		"""Mỗi Client Script gốc nằm trong đúng file JS của DocType và kiểu màn hình của nó, theo
		đúng thứ tự Frappe từng nạp; file đó được nối trong hooks."""
		hook = {"Form": frappe.get_hooks("doctype_js"), "List": frappe.get_hooks("doctype_list_js")}
		tong = []
		for ten_file, mo_ta in _goc("client_scripts_theo_file.json").items():
			duong_dan = "public/js/miyano_buying_selling/" + ten_file
			self.assertIn(duong_dan, hook[mo_ta["view"]].get(mo_ta["doctype"], []), ten_file)
			with open(frappe.get_app_path("miyano_erp", *duong_dan.split("/")), encoding="utf-8") as f:
				noi_dung = f.read()
			vi_tri = [noi_dung.find(f"// ---- Client Script gốc: {ten} ----") for ten in mo_ta["scripts"]]
			self.assertNotIn(-1, vi_tri, ten_file)
			self.assertEqual(vi_tri, sorted(vi_tri), ten_file)
			self.assertEqual(noi_dung.count("// ---- Client Script gốc: "), len(vi_tri), ten_file)
			tong += mo_ta["scripts"]
		self.assertEqual(sorted(tong), sorted(_goc("client_scripts.json")))

	def test_patch_tat_dung_cac_script_goc(self):
		server = tat_script_cu.SERVER_SCRIPTS + tat_script_cu_dot_2.SERVER_SCRIPTS
		client = tat_script_cu.CLIENT_SCRIPTS + tat_script_cu_dot_2.CLIENT_SCRIPTS
		client += tat_script_cu_dot_3.CLIENT_SCRIPTS
		self.assertEqual(sorted(server), sorted(s["name"] for s in _goc("server_scripts.json")))
		self.assertEqual(sorted(client), sorted(_goc("client_scripts.json")))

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
