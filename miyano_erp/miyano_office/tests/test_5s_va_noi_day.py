# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Phiếu kiểm tra đồng phục & 5S (lọc "chỉ xem của mình"), nút trên Event và patch chuyển đổi của
module hành chính."""

import json
import os
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils.safe_exec import safe_exec

from miyano_erp.miyano_office.doctype.daily_uniform_5s_check.daily_uniform_5s_check import chi_xem_cua_minh
from miyano_erp.miyano_office.patches.v1_0 import chuyen_doctype_tuy_bien, tat_script_cu
from miyano_erp.testing import nguoi_duyet_bat_buoc

GOC = os.path.join(os.path.dirname(__file__), "goc", "server_scripts.json")
DOCTYPE = "Daily Uniform 5S Check"
SCRIPT_LOC = "Kiểm tra đồng phục & 5S - Chỉ xem của mình"


def _script_goc():
	with open(GOC, encoding="utf-8") as f:
		return {s["name"]: s for s in json.load(f)}


def _nguoi_dung(email, *vai_tro):
	if not frappe.db.exists("User", email):
		d = frappe.get_doc(
			{
				"doctype": "User",
				"email": email,
				"first_name": email.split("@")[0],
				"send_welcome_email": 0,
				"roles": [{"role": r} for r in vai_tro],
			}
		)
		d.flags.no_welcome_mail = True
		d.insert(ignore_permissions=True)
	return email


class Test5SVaNoiDay(FrappeTestCase):
	def test_loc_chi_xem_cua_minh_nhu_script_goc(self):
		cong_ty = frappe.db.get_value("Company", {}, "name")
		nhan_vien = _nguoi_dung("5s.nhanvien@example.com", "Employee")
		frappe.get_doc(
			{
				**nguoi_duyet_bat_buoc(),
				"doctype": "Employee",
				"first_name": "5S O'Brien",
				"company": cong_ty,
				"date_of_birth": "1990-01-01",
				"date_of_joining": "2020-01-01",
				"gender": frappe.db.get_value("Gender", {}, "name"),
				"user_id": nhan_vien,
			}
		).insert(ignore_permissions=True)
		ds = [
			"Administrator",
			_nguoi_dung("5s.hr@example.com", "HR User"),
			_nguoi_dung("5s.quanly@example.com", "HR Manager"),
			_nguoi_dung("5s.hethong@example.com", "System Manager"),
			nhan_vien,
			_nguoi_dung("5s.khonghoso@example.com", "Employee"),
		]
		script = _script_goc()[SCRIPT_LOC]["script"]
		ket_qua = []
		for user in ds:
			with patch("frappe.utils.safe_exec.is_safe_exec_enabled", return_value=True):
				_, bien = safe_exec(script, None, {"user": user, "conditions": ""})
			self.assertEqual(bien["conditions"], chi_xem_cua_minh(user), user)
			ket_qua.append(chi_xem_cua_minh(user))
		self.assertEqual(ket_qua[:4], ["", "", "", ""])
		ma = frappe.db.get_value("Employee", {"user_id": nhan_vien}, "name")
		self.assertEqual(ket_qua[4], f"`tabDaily Uniform 5S Check`.employee = {frappe.db.escape(ma)}")
		self.assertEqual(ket_qua[5], "`tabDaily Uniform 5S Check`.employee = ''")

	def test_loc_duoc_noi_va_ap_vao_danh_sach(self):
		ham = frappe.get_hooks("permission_query_conditions")[DOCTYPE]
		self.assertEqual(frappe.get_attr(ham[-1]), chi_xem_cua_minh)
		# Người dùng chỉ đọc được phiếu 5S (ERPNext gỡ vai trò Employee của người chưa có hồ sơ nhân
		# viên, nên cấp quyền đọc qua một vai trò riêng của bài test).
		if not frappe.db.exists("Role", "5S Chỉ đọc"):
			frappe.get_doc({"doctype": "Role", "role_name": "5S Chỉ đọc"}).insert()
		frappe.get_doc(
			{"doctype": "Custom DocPerm", "parent": DOCTYPE, "role": "5S Chỉ đọc", "read": 1, "permlevel": 0}
		).insert()
		frappe.clear_cache(doctype=DOCTYPE)
		self.addCleanup(frappe.clear_cache, doctype=DOCTYPE)
		user = _nguoi_dung("5s.khonghoso2@example.com", "5S Chỉ đọc")
		frappe.set_user(user)
		self.addCleanup(frappe.set_user, "Administrator")
		cau = frappe.get_list(DOCTYPE, fields=["name"], run=False)
		self.assertIn("`tabDaily Uniform 5S Check`.employee = ''", str(cau))

	def test_doctype_la_cua_module(self):
		self.assertEqual(frappe.db.get_value("DocType", DOCTYPE, ["custom", "module"]), (0, "Miyano Office"))
		meta = frappe.get_meta(DOCTYPE)
		self.assertEqual(meta.autoname, "format:KT5S-{check_date}-{employee}")
		self.assertEqual(
			sorted(p.role for p in meta.permissions), ["Employee", "HR Manager", "HR User", "System Manager"]
		)
		frappe.db.set_value("DocType", DOCTYPE, {"custom": 1, "module": "Core"}, update_modified=False)
		chuyen_doctype_tuy_bien.execute()
		self.assertEqual(frappe.db.get_value("DocType", DOCTYPE, ["custom", "module"]), (0, "Miyano Office"))

	def test_nut_tren_event(self):
		duong_dan = "public/js/miyano_office/event.js"
		self.assertIn(duong_dan, frappe.get_hooks("doctype_js")["Event"])
		with open(frappe.get_app_path("miyano_erp", *duong_dan.split("/")), encoding="utf-8") as f:
			self.assertIn("// ---- Client Script gốc: Event - Xác nhận hoàn thành ----", f.read())

	def test_patch_tat_dung_cac_script_goc(self):
		self.assertEqual(sorted(tat_script_cu.SERVER_SCRIPTS), sorted(_script_goc()))
		self.assertEqual(tat_script_cu.CLIENT_SCRIPTS, ("Event - Xác nhận hoàn thành",))
