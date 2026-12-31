# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Báo cáo tạo tay của site chính được gieo đúng như bản xuất, chạy được trên site, và việc gieo
không đụng tới báo cáo đã có. "Báo giá chưa chốt" không gieo nữa: xem `test_bao_gia_chua_chot.py`."""

import re

import frappe
from frappe.desk.query_report import run
from frappe.tests.utils import FrappeTestCase

from miyano_erp.miyano_reports import setup
from miyano_erp.miyano_reports.patches.v1_0 import bo_cong_ty_co_dinh


class TestBaoCao(FrappeTestCase):
	def _co_tren_site(self):
		return [r for r in setup.bao_cao() if frappe.db.exists("DocType", r["ref_doctype"])]

	def test_du_41_bao_cao_va_khong_co_script_report(self):
		ds = setup.bao_cao()
		self.assertEqual(len(ds), 41)
		self.assertEqual(len({r["name"] for r in ds}), 41)
		self.assertNotIn("Báo giá chưa chốt", {r["name"] for r in ds})
		self.assertEqual({r["report_type"] for r in ds}, {"Query Report", "Report Builder"})
		for r in ds:
			noi_dung = r.get("query") if r["report_type"] == "Query Report" else r.get("json")
			self.assertTrue(noi_dung, r["name"])

	def test_ban_ghi_nhu_ban_xuat_site_chinh(self):
		self.assertGreater(len(self._co_tren_site()), 30)
		for r in self._co_tren_site():
			bc = frappe.get_doc("Report", r["name"])
			self.assertEqual(bc.is_standard, "No", r["name"])
			for k in ("report_type", "ref_doctype", "query", "javascript", "json"):
				self.assertEqual(bc.get(k) or None, r.get(k) or None, f"{r['name']}.{k}")
			self.assertEqual(bc.add_total_row or 0, r.get("add_total_row") or 0, r["name"])
			self.assertEqual(
				[(f.fieldname, f.label, f.fieldtype, f.options, f.default) for f in bc.filters],
				[
					(f["fieldname"], f["label"], f["fieldtype"], f.get("options"), f.get("default"))
					for f in r.get("filters") or []
				],
				r["name"],
			)
			self.assertEqual(
				sorted(x.role for x in bc.roles),
				sorted(x for x in r["roles"] if frappe.db.exists("Role", x)),
				r["name"],
			)

	def test_moi_bao_cao_sql_chay_duoc(self):
		cong_ty = frappe.db.get_value("Company", {}, "name")
		gia_tri = {"company": cong_ty, "from_date": "2026-01-01", "to_date": "2026-12-31"}
		da_chay = 0
		for r in self._co_tren_site():
			if r["report_type"] != "Query Report":
				continue
			# Bộ lọc khai trong JS của báo cáo luôn gửi đủ mọi tham số, để trống thì là chuỗi rỗng.
			loc = {k: gia_tri.get(k, "") for k in set(re.findall(r"%\((\w+)\)s", r["query"]))}
			kq = run(r["name"], filters=loc, ignore_prepared_report=True)
			self.assertTrue(kq["columns"], r["name"])
			da_chay += 1
		self.assertGreater(da_chay, 25)

	def test_gieo_lai_khong_tao_them_khong_ghi_de(self):
		ten = self._co_tren_site()[0]["name"]
		frappe.db.set_value("Report", ten, "query", "select 1 as `Đã sửa:Int:80`")
		self.assertEqual(setup.gieo_bao_cao(), [])
		self.assertEqual(frappe.db.get_value("Report", ten, "query"), "select 1 as `Đã sửa:Int:80`")

	def test_bao_cao_thieu_thi_duoc_gieo_lai_va_bo_qua_khi_thieu_doctype(self):
		r = self._co_tren_site()[0]
		frappe.delete_doc("Report", r["name"], force=True)
		self.assertEqual(setup.gieo_bao_cao(), [r["name"]])
		self.assertEqual(frappe.db.get_value("Report", r["name"], "query") or None, r.get("query") or None)
		thieu = [x["name"] for x in setup.bao_cao() if not frappe.db.exists("DocType", x["ref_doctype"])]
		for ten in thieu:
			self.assertFalse(frappe.db.exists("Report", ten), ten)

	def test_bo_loc_cong_ty_khong_co_dinh(self):
		for r in setup.bao_cao():
			for f in r.get("filters") or []:
				if f.get("options") == "Company":
					self.assertNotIn("default", f, r["name"])
					self.assertIn('get_user_default("Company")', r["javascript"], r["name"])

	def test_patch_bo_cong_ty_co_dinh(self):
		"""Báo cáo còn đúng bản gieo cũ thì được sửa; JS đã có người sửa thì giữ nguyên."""
		ten = "Hóa đơn quá hạn thanh toán"
		moi = next(r["javascript"] for r in setup.bao_cao() if r["name"] == ten)
		loc = frappe.db.get_value("Report Filter", {"parent": ten, "fieldname": "company"})
		for js, js_sau, default_sau in (("", moi, None), ("// tự sửa", "// tự sửa", "Miyano")):
			frappe.db.set_value("Report", ten, "javascript", js)
			frappe.db.set_value("Report Filter", loc, "default", "Miyano")
			bo_cong_ty_co_dinh.execute()
			self.assertEqual(frappe.db.get_value("Report", ten, "javascript"), js_sau)
			self.assertEqual(frappe.db.get_value("Report Filter", loc, "default"), default_sau)

	def test_gieo_o_moi_lan_migrate(self):
		self.assertIn("miyano_erp.miyano_reports.setup.after_migrate", frappe.get_hooks("after_migrate"))
		self.assertIn("miyano_erp.miyano_reports.setup.after_install", frappe.get_hooks("after_install"))
