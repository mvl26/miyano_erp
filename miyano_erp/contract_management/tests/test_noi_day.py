# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Dây nối trong hooks.py và bước chuyển từ Server Script sang code.

Mất một dòng hook thì form vẫn mở, chứng từ vẫn lưu, chỉ là một kiểm tra âm thầm biến mất.
"""

import json
import os

import frappe
from frappe.tests.utils import FrappeTestCase

from miyano_erp.contract_management.patches.v1_0 import chuyen_doctype_tuy_bien, tat_script_cu

CM = "miyano_erp.contract_management."
GOC = os.path.join(os.path.dirname(__file__), "goc")

# (DocType, sự kiện) -> các hàm của module, ĐÚNG THỨ TỰ chạy của Server Script gốc.
DAY_NOI = {
	("Contract", "autoname"): ["hop_dong.dat_ten"],
	("Contract", "before_insert"): ["hop_dong.truoc_khi_tao"],
	("Contract", "validate"): ["hop_dong.quyen_sua_theo_nhom"],
	("Blanket Order", "validate"): ["thoa_thuan_khung.kiem_tra_hop_dong"],
	("Blanket Order", "on_submit"): ["thoa_thuan_khung.duyet_gan_vao_hop_dong"],
	("Blanket Order", "on_cancel"): ["thoa_thuan_khung.huy_go_khoi_hop_dong"],
	("Blanket Order", "before_update_after_submit"): ["thoa_thuan_khung.kiem_soat_dieu_chinh_sau_duyet"],
	("Purchase Order", "validate"): ["chung_tu.khoa_gia_khung_tren_don", "chung_tu.kiem_tra_tren_don"],
	("Sales Order", "before_validate"): ["chung_tu.bat_buoc_tren_don"],
	("Sales Order", "validate"): ["chung_tu.khoa_gia_khung_tren_don", "chung_tu.kiem_tra_tren_don"],
	("Purchase Receipt", "before_validate"): ["chung_tu.ke_thua_tu_don"],
	("Delivery Note", "before_validate"): ["chung_tu.ke_thua_tu_don"],
	("Purchase Invoice", "before_validate"): ["chung_tu.ke_thua_tu_don"],
	("Purchase Invoice", "validate"): ["chung_tu.kiem_tra_tren_hoa_don"],
	("Purchase Invoice", "on_submit"): ["tai_chinh.tu_hoa_don"],
	("Purchase Invoice", "on_cancel"): ["tai_chinh.tu_hoa_don"],
	("Sales Invoice", "before_validate"): ["chung_tu.ke_thua_tu_don"],
	("Sales Invoice", "validate"): ["chung_tu.kiem_tra_tren_hoa_don"],
	("Sales Invoice", "on_submit"): ["tai_chinh.tu_hoa_don"],
	("Sales Invoice", "on_cancel"): ["tai_chinh.tu_hoa_don"],
	("Payment Entry", "on_submit"): ["tai_chinh.tu_thanh_toan"],
	("Payment Entry", "on_cancel"): ["tai_chinh.tu_thanh_toan"],
}

LICH = {
	"30 1 * * *": "tai_chinh.tinh_lai_hang_dem",
	"0 7 * * *": "nhac_viec.nhac_het_han",
	"10 7 * * *": "nhac_viec.canh_bao_khung",
	"15 7 * * *": "nhac_viec.nhac_ky_thanh_toan",
}

# Sự kiện của Server Script -> tên hook của Frappe.
SU_KIEN = {
	"Before Insert": "before_insert",
	"Before Validate": "before_validate",
	"Before Save": "validate",
	"After Submit": "on_submit",
	"After Cancel": "on_cancel",
	"Before Save (Submitted Document)": "before_update_after_submit",
}


def _moi_script_goc():
	with open(os.path.join(GOC, "server_scripts.json"), encoding="utf-8") as f:
		return json.load(f)


def _script_goc():
	"""Chỉ các script đang BẬT trên site chính: script đang tắt thì không được nối hook."""
	return [s for s in _moi_script_goc() if not s.get("disabled")]


class TestNoiDay(FrappeTestCase):
	def test_hook_chung_tu_dung_ham_dung_thu_tu(self):
		hooks = frappe.get_hooks("doc_events")
		for (doctype, su_kien), ham in DAY_NOI.items():
			cua_module = [h for h in hooks.get(doctype, {}).get(su_kien, []) if h.startswith(CM)]
			self.assertEqual([CM + h for h in ham], cua_module, f"{doctype}.{su_kien}")
			for h in cua_module:
				self.assertTrue(callable(frappe.get_attr(h)), h)

	def test_moi_server_script_goc_deu_co_hook_thay_the(self):
		"""Không script nào của site gốc bị bỏ quên khi chuyển sang code."""
		lich_goc = set()
		for s in _script_goc():
			if s["script_type"] == "DocType Event":
				khoa = (s["reference_doctype"], SU_KIEN[s["doctype_event"]])
				self.assertIn(khoa, DAY_NOI, s["name"])
			elif s["script_type"] == "Scheduler Event":
				lich_goc.add(s["cron_format"])
			else:
				self.assertEqual((s["script_type"], s["reference_doctype"]), ("Permission Query", "Contract"))
		self.assertEqual(lich_goc, set(LICH))
		# Số script cùng (DocType, sự kiện) trên site gốc = số hàm của module ở hook đó.
		dem = {}
		for s in _script_goc():
			if s["script_type"] == "DocType Event":
				khoa = (s["reference_doctype"], SU_KIEN[s["doctype_event"]])
				dem[khoa] = dem.get(khoa, 0) + 1
		for khoa, so in dem.items():
			self.assertEqual(so, len(DAY_NOI[khoa]), khoa)

	def test_thu_tu_validate_theo_thu_tu_script_goc(self):
		"""Frappe chạy các script cùng sự kiện theo `modified` giảm dần."""
		ten_ham = {
			"Hợp đồng - Gắn thỏa thuận khung": "hop_dong.gan_thoa_thuan_khung",
			"Hợp đồng - Kiểm tra khi lưu": "hop_dong.kiem_tra_khi_luu",
			"Hợp đồng - Quyền sửa theo nhóm": "hop_dong.quyen_sua_theo_nhom",
			"Hợp đồng - Khóa giá khung trên Purchase Order": "chung_tu.khoa_gia_khung_tren_don",
			"Hợp đồng - Kiểm tra trên Purchase Order": "chung_tu.kiem_tra_tren_don",
		}
		for doctype in ("Contract", "Purchase Order"):
			goc = sorted(
				(
					s
					for s in _script_goc()
					if s["reference_doctype"] == doctype and s["doctype_event"] == "Before Save"
				),
				key=lambda s: s["modified"],
				reverse=True,
			)
			self.assertEqual([ten_ham[s["name"]] for s in goc], DAY_NOI[(doctype, "validate")])

	def test_quy_dinh_bat_buoc_chi_tat_trong_bo_test(self):
		"""Ngoài bộ test (`in_test` tắt), không cờ nào tắt được quy định bắt buộc hợp đồng."""
		from miyano_erp.contract_management import chung_tu

		don = frappe._dict(creation="2026-12-01 08:00:00")
		don_cu = frappe._dict(creation="2026-10-01 08:00:00")
		self.assertFalse(chung_tu._tu_ngay_hieu_luc(don), "trong bộ test mặc định tắt")
		frappe.flags.bat_buoc_hop_dong = True
		self.addCleanup(frappe.flags.pop, "bat_buoc_hop_dong", None)
		self.assertTrue(chung_tu._tu_ngay_hieu_luc(don))
		self.assertFalse(chung_tu._tu_ngay_hieu_luc(don_cu))
		frappe.flags.bat_buoc_hop_dong = False
		frappe.flags.in_test = False
		self.addCleanup(setattr, frappe.flags, "in_test", True)
		self.assertTrue(chung_tu._tu_ngay_hieu_luc(don), "ngoài bộ test luôn áp dụng")
		self.assertFalse(chung_tu._tu_ngay_hieu_luc(don_cu))

	def test_script_dang_tat_tren_site_chinh_khong_duoc_noi(self):
		"""Ba script hợp đồng đang tắt trên site chính: code còn đó nhưng không được chạy."""
		tat = {s["name"] for s in _moi_script_goc() if s.get("disabled")}
		self.assertEqual(
			tat,
			{
				"Hợp đồng - Gắn thỏa thuận khung",
				"Hợp đồng - Kiểm tra khi lưu",
				"Hợp đồng - Bắt buộc trên Purchase Order",
			},
		)
		hooks = frappe.get_hooks("doc_events")
		da_noi = {h for su_kien in hooks.values() for ds in su_kien.values() for h in ds}
		self.assertNotIn(CM + "hop_dong.gan_thoa_thuan_khung", da_noi)
		self.assertNotIn(CM + "hop_dong.kiem_tra_khi_luu", da_noi)
		self.assertNotIn(
			CM + "chung_tu.bat_buoc_tren_don", hooks.get("Purchase Order", {}).get("before_validate", [])
		)
		self.assertIn(CM + "chung_tu.bat_buoc_tren_don", hooks["Sales Order"]["before_validate"])

	def test_loc_danh_sach_hop_dong(self):
		self.assertIn(
			CM + "hop_dong.loc_theo_nhom_va_vai_tro",
			frappe.get_hooks("permission_query_conditions").get("Contract", []),
		)

	def test_lich_chay_dung_gio_cua_script_goc(self):
		cron = frappe.get_hooks("scheduler_events").get("cron", {})
		for bieu_thuc, ham in LICH.items():
			self.assertIn(CM + ham, cron.get(bieu_thuc, []), bieu_thuc)

	def test_js_tren_form(self):
		js = frappe.get_hooks("doctype_js")
		for doctype, ten in (
			("Contract", "contract"),
			("Purchase Order", "purchase_order"),
			("Sales Order", "sales_order"),
			("Purchase Receipt", "purchase_receipt"),
			("Delivery Note", "delivery_note"),
			("Purchase Invoice", "purchase_invoice"),
			("Sales Invoice", "sales_invoice"),
		):
			duong_dan = f"public/js/contract_management/{ten}.js"
			self.assertIn(duong_dan, js.get(doctype, []), doctype)
			self.assertTrue(
				os.path.exists(frappe.get_app_path("miyano_erp", *duong_dan.split("/"))), duong_dan
			)

	def test_patch_tat_dung_cac_script_cua_site_goc(self):
		self.assertEqual(sorted(tat_script_cu.SERVER_SCRIPTS), sorted(s["name"] for s in _moi_script_goc()))

	def test_patch_tat_script_cu(self):
		"""Site gốc: script cũ bị tắt (không xoá), script không liên quan giữ nguyên."""
		goc = _moi_script_goc()[0]
		for ten in (goc["name"], "_HD script khac"):
			if frappe.db.exists("Server Script", ten):
				frappe.delete_doc("Server Script", ten, force=True)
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
		cs = tat_script_cu.CLIENT_SCRIPTS[0]
		if not frappe.db.exists("Client Script", cs):
			frappe.get_doc(
				{"doctype": "Client Script", "name": cs, "dt": "Contract", "enabled": 1, "script": "//"}
			).insert()

		tat_script_cu.execute()

		self.assertEqual(frappe.db.get_value("Server Script", goc["name"], "disabled"), 1)
		self.assertEqual(frappe.db.get_value("Server Script", "_HD script khac", "disabled"), 0)
		self.assertEqual(frappe.db.get_value("Client Script", cs, "enabled"), 0)

	def test_bao_cao_cua_module_la_bao_cao_chuan(self):
		"""Script Report lưu script trong database chỉ chạy khi bench bật Server Script."""
		chuyen_doctype_tuy_bien.execute()
		for report in (
			*chuyen_doctype_tuy_bien.SCRIPT_REPORTS,
			"Công nợ theo hợp đồng",
			"Sổ đăng ký hợp đồng",
		):
			self.assertEqual(
				frappe.db.get_value("Report", report, ["is_standard", "module", "report_script"]),
				("Yes", "Contract Management", None),
				report,
			)

	def test_doctype_cua_module_khong_con_la_doctype_tuy_bien(self):
		chuyen_doctype_tuy_bien.execute()
		for doctype in chuyen_doctype_tuy_bien.DOCTYPES:
			self.assertEqual(
				frappe.db.get_value("DocType", doctype, ["custom", "module"]), (0, "Contract Management")
			)
