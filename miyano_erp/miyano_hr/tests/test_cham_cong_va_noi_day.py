# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Người duyệt mặc định của yêu cầu chấm công (so với script gốc), cấu trúc, hook và patch của
module nhân sự."""

import os

import frappe
from frappe.tests.utils import FrappeTestCase

from miyano_erp.miyano_hr import cham_cong, setup
from miyano_erp.miyano_hr.patches.v1_0 import chuyen_doctype_tuy_bien, tat_script_cu
from miyano_erp.miyano_hr.tests.chung import chay_goc, nguoi_dung, nhan_vien, script_goc

NGUOI_DUYET = "Yêu cầu chấm công - Người duyệt mặc định Lan"
HR = "miyano_erp.miyano_hr."


class TestChamCongVaNoiDay(FrappeTestCase):
	def test_nguoi_duyet_mac_dinh_nhu_script_goc(self):
		if not frappe.db.exists("DocType", "Attendance Request"):
			self.skipTest("Attendance Request là DocType của app hrms.")
		nguoi_duyet = nhan_vien("CC Người duyệt", nguoi_dung(cham_cong.APPROVER, "Người duyệt"))
		thuong = nhan_vien("CC Nhân viên thường")

		def yeu_cau(nv, creation=None, moi=True, san=None):
			d = frappe.get_doc({"doctype": "Attendance Request", "employee": nv, "custom_approver": san})
			# Lúc lưu thật, Frappe đánh dấu chứng từ chưa có trong database bằng `__islocal`.
			d.set("__islocal", 1 if moi else 0)
			if not moi:
				d.creation = creation
			return d

		tinh_huong = {
			"yêu cầu mới của nhân viên thường": dict(nv=thuong),
			"yêu cầu mới của chính người duyệt": dict(nv=nguoi_duyet, san="Administrator"),
			"yêu cầu mới, đã có người duyệt khác": dict(nv=thuong, san="Administrator"),
			"yêu cầu cũ trước mốc": dict(
				nv=thuong, moi=False, creation="2026-10-24 23:00:00", san="Administrator"
			),
			"yêu cầu cũ đúng mốc": dict(
				nv=thuong, moi=False, creation="2026-10-25 05:51:06", san="Administrator"
			),
			"yêu cầu cũ sau mốc": dict(nv=thuong, moi=False, creation="2026-11-01 08:00:00"),
			"chưa chọn nhân viên": dict(nv=None),
		}
		ket_qua = {}
		for ten, gia_tri in tinh_huong.items():
			goc, moi = yeu_cau(**gia_tri), yeu_cau(**gia_tri)
			chay_goc(NGUOI_DUYET, {"doc": goc})
			cham_cong.nguoi_duyet_mac_dinh(moi)
			self.assertEqual(goc.custom_approver, moi.custom_approver, ten)
			ket_qua[ten] = moi.custom_approver
		self.assertEqual(
			ket_qua,
			{
				"yêu cầu mới của nhân viên thường": cham_cong.APPROVER,
				"yêu cầu mới của chính người duyệt": "Administrator",
				"yêu cầu mới, đã có người duyệt khác": cham_cong.APPROVER,
				"yêu cầu cũ trước mốc": "Administrator",
				"yêu cầu cũ đúng mốc": cham_cong.APPROVER,
				"yêu cầu cũ sau mốc": cham_cong.APPROVER,
				"chưa chọn nhân viên": None,
			},
		)

	def test_su_kien_va_api(self):
		su_kien = frappe.get_hooks("doc_events")
		self.assertEqual(su_kien["Attendance Request"]["validate"], [HR + "cham_cong.nguoi_duyet_mac_dinh"])
		goc = script_goc()
		self.assertEqual(goc[NGUOI_DUYET]["doctype_event"], "Before Save")
		self.assertEqual(goc["HĐLĐ - Kiểm tra và trạng thái"]["doctype_event"], "Before Save")
		self.assertEqual(goc["HĐLĐ - Cập nhật hồ sơ nhân viên"]["doctype_event"], "After Save")
		self.assertEqual(goc["HĐLĐ - Trạng thái và nhắc hết hạn hằng ngày"]["cron_format"], "5 7 * * *")
		api = goc["Lịch tháng - dữ liệu theo người"]["api_method"]
		ham = frappe.get_attr(frappe.get_hooks("override_whitelisted_methods")[api][-1])
		self.assertEqual(ham.__name__, "mg_lich_thang")
		self.assertIn(ham, frappe.whitelisted)
		self.assertNotIn(ham, frappe.guest_methods)

	def test_cau_truc_nhu_site_chinh(self):
		du_lieu = setup._du_lieu()
		for doctype, fields in du_lieu["custom_fields"].items():
			if not frappe.db.exists("DocType", doctype):
				continue
			for f in fields:
				df = frappe.get_meta(doctype).get_field(f["fieldname"])
				self.assertTrue(df, f"{doctype}.{f['fieldname']}")
				for prop, gia_tri in f.items():
					if prop not in ("insert_after", "is_system_generated"):
						self.assertEqual(
							str(df.get(prop)), str(gia_tri), f"{doctype}.{f['fieldname']}.{prop}"
						)
		self.assertTrue(frappe.db.exists("Role", setup.VAI_TRO))
		khoi = du_lieu["custom_html_block"]
		self.assertEqual(frappe.db.get_value("Custom HTML Block", khoi["name"], "script"), khoi["script"])
		self.assertIn("mg_lich_thang", khoi["script"])
		mau = du_lieu["print_format"]
		self.assertEqual(
			frappe.db.get_value("Print Format", mau["name"], ["doc_type", "html"]),
			("Employment Contract", mau["html"]),
		)
		truoc = (
			frappe.db.count("Custom Field"),
			frappe.db.count("Custom HTML Block"),
			frappe.db.count("Print Format"),
		)
		setup.dam_bao_cau_truc()
		setup.gieo_du_lieu()
		sau = (
			frappe.db.count("Custom Field"),
			frappe.db.count("Custom HTML Block"),
			frappe.db.count("Print Format"),
		)
		self.assertEqual(truoc, sau)

	def test_hop_dong_lao_dong_la_doctype_cua_module(self):
		dt = "Employment Contract"
		self.assertEqual(frappe.db.get_value("DocType", dt, ["custom", "module"]), (0, "Miyano HR"))
		meta = frappe.get_meta(dt)
		self.assertEqual(meta.autoname, "HDLD-.YYYY.-.###")
		# Phần lương ở mức quyền 1: chỉ vai trò "HĐLĐ - Xem lương" có dòng quyền mức 1.
		luong = {f.fieldname for f in meta.fields if f.permlevel == 1}
		self.assertTrue({"basic_salary", "insurance_salary", "allowance_total", "salary_note"} <= luong)
		self.assertEqual([p.role for p in meta.permissions if p.permlevel == 1], [setup.VAI_TRO])
		frappe.db.set_value("DocType", dt, {"custom": 1, "module": "Core"}, update_modified=False)
		chuyen_doctype_tuy_bien.execute()
		self.assertEqual(frappe.db.get_value("DocType", dt, ["custom", "module"]), (0, "Miyano HR"))

	def test_js_va_patch_tat_script_cu(self):
		for hook, doctype, ten in (
			("doctype_js", "Travel Request", "travel_request"),
			("doctype_list_js", "Expense Claim", "expense_claim_list"),
		):
			duong_dan = f"public/js/miyano_hr/{ten}.js"
			self.assertIn(duong_dan, frappe.get_hooks(hook)[doctype])
			self.assertTrue(os.path.exists(frappe.get_app_path("miyano_erp", *duong_dan.split("/"))))
		self.assertEqual(sorted(tat_script_cu.SERVER_SCRIPTS), sorted(script_goc()))
		self.assertEqual(len(tat_script_cu.CLIENT_SCRIPTS), 2)
