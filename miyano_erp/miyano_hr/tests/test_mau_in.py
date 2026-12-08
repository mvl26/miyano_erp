# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Bảy mẫu in trên chứng từ của hrms (tạm ứng, thanh toán tạm ứng, phiếu lương, công tác): nội
dung như bản xuất site chính, gieo cái còn thiếu, không ghi đè, và in được trên hrms gốc."""

import frappe
from frappe.tests.utils import FrappeTestCase

from miyano_erp.miyano_hr import setup
from miyano_erp.miyano_hr.tests.chung import nhan_vien

# `doc.get_component_totals()` không truyền tham số bắt buộc của hrms gốc: mẫu này lỗi khi in ở đây
# (chưa kiểm được trên site chính; mẫu in mặc định của phiếu lương ở đó là "Phiếu lương MVL").
MAU_LOI_TREN_HRMS_GOC = {"Mẫu in lương"}


class TestMauInNhanSu(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		if not frappe.db.exists("DocType", "Travel Request"):
			raise cls.skipTest(cls, "Các mẫu in này nằm trên DocType của app hrms.")
		cls.du_lieu = setup._du_lieu()

	def _hoan_lai_sau_test(self):
		"""FrappeTestCase chỉ hoàn lại database sau cả lớp: test có xoá / sửa thì tự hoàn lại."""
		frappe.db.savepoint("mau_in_hr")
		self.addCleanup(frappe.clear_cache)
		self.addCleanup(frappe.db.rollback, save_point="mau_in_hr")

	def test_du_7_mau_in_noi_dung_nhu_site_chinh(self):
		mau = self.du_lieu["print_formats"]
		self.assertEqual(len(mau), 7)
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

	def test_mau_in_mac_dinh_nhu_site_chinh(self):
		mac_dinh = self.du_lieu["default_print_formats"]
		self.assertEqual(sorted(mac_dinh), ["Employee Advance", "Expense Claim", "Travel Request"])
		for doctype, ten in mac_dinh.items():
			self.assertEqual(frappe.get_meta(doctype).default_print_format, ten, doctype)

	def test_truong_cong_tac_nhu_site_chinh(self):
		meta = frappe.get_meta("Travel Request")
		for f in self.du_lieu["custom_fields"]["Travel Request"]:
			df = meta.get_field(f["fieldname"])
			self.assertTrue(df, f["fieldname"])
			self.assertEqual(
				(df.fieldtype, df.options, df.fetch_from),
				(f["fieldtype"], f.get("options"), f.get("fetch_from")),
			)

	def test_gieo_cai_con_thieu_khong_ghi_de(self):
		self._hoan_lai_sau_test()
		thieu, da_sua = "Giấy đề nghị tạm ứng", "Quyết định của ban giám đốc"
		frappe.delete_doc("Print Format", thieu, force=True)
		frappe.db.set_value("Print Format", da_sua, "css", "/* đã sửa */")
		# Người dùng đã chọn mẫu in mặc định khác: mẫu gieo lại không được giành lại chỗ đó.
		ps = frappe.db.get_value(
			"Property Setter", {"doc_type": "Employee Advance", "property": "default_print_format"}, "name"
		)
		frappe.db.set_value("Property Setter", ps, "value", "Standard")
		frappe.clear_cache(doctype="Employee Advance")
		self.assertEqual(setup.gieo_mau_in(), [thieu])
		self.assertEqual(frappe.db.get_value("Print Format", da_sua, "css"), "/* đã sửa */")
		self.assertEqual(frappe.get_meta("Employee Advance").default_print_format, "Standard")
		self.assertEqual(setup.gieo_mau_in(), [])

	def test_mau_vua_gieo_thanh_mac_dinh_khi_chua_co_mac_dinh(self):
		self._hoan_lai_sau_test()
		ten = "Giấy đề nghị tạm ứng"
		frappe.delete_doc("Print Format", ten, force=True)
		frappe.db.delete(
			"Property Setter", {"doc_type": "Employee Advance", "property": "default_print_format"}
		)
		frappe.clear_cache(doctype="Employee Advance")
		setup.gieo_mau_in()
		self.assertEqual(frappe.get_meta("Employee Advance").default_print_format, ten)

	def test_mau_in_dang_bat_in_duoc_tren_hrms_goc(self):
		nv = nhan_vien("MI Nhân viên in thử")
		cong_ty = frappe.db.get_value("Company", {"abbr": "M"}, "name")
		chung_tu = {
			"Travel Request": {"travel_type": "Domestic", "purpose_of_travel": None},
			"Employee Advance": {
				"advance_amount": 1500000,
				"purpose": "Tạm ứng in thử",
				"posting_date": frappe.utils.today(),
			},
			"Expense Claim": {"posting_date": frappe.utils.today()},
		}
		da_in = 0
		for m in self.du_lieu["print_formats"]:
			if m.get("disabled") or m["name"] in MAU_LOI_TREN_HRMS_GOC:
				continue
			doc = frappe.get_doc(
				dict(
					chung_tu[m["doc_type"]],
					doctype=m["doc_type"],
					employee=nv,
					company=cong_ty,
					name="MI-IN-THU",
				)
			)
			doc.employee_name = "MI Nhân viên in thử"
			html = frappe.get_print(m["doc_type"], doc.name, print_format=m["name"], doc=doc)
			self.assertIn("MI Nhân viên in thử", html, m["name"])
			da_in += 1
		self.assertEqual(da_in, 5)
