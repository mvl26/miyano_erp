# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Property Setter và List View Settings nhân sự của site chính (bản xuất 04/12/2026): có hiệu lực
sau migrate, chỉ tạo cái còn thiếu, không đè chỉnh sửa của người dùng, không lấn sang phần do RBAC
hay app hrms quản lý. Năm trường tạo tay được `test_cau_truc_nhu_site_chinh` kiểm cùng các trường
khác của module."""

import json

import frappe
from frappe.tests.utils import FrappeTestCase

from miyano_erp.miyano_hr import setup


def _ten(ps):
	return f"{ps['doc_type']}-{ps['field_name'] or 'main'}-{ps['property']}"


class TestTuyBienConLai(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.du_lieu = setup._du_lieu()

	def _hoan_lai_sau_test(self):
		"""FrappeTestCase chỉ hoàn lại database sau cả lớp: test có xoá / sửa thì tự hoàn lại."""
		frappe.db.savepoint("tuy_bien_hr")
		self.addCleanup(frappe.clear_cache)
		self.addCleanup(frappe.db.rollback, save_point="tuy_bien_hr")

	@staticmethod
	def _co_tren_site(ps) -> bool:
		if not frappe.db.exists("DocType", ps["doc_type"]):
			return False
		return not ps["field_name"] or frappe.get_meta(ps["doc_type"]).has_field(ps["field_name"])

	def test_khong_lan_sang_phan_cua_noi_khac(self):
		khoa = {(ps["doc_type"], ps["field_name"], ps["property"]) for ps in self.du_lieu["property_setters"]}
		# permlevel, reqd / default của người duyệt: ma trận RBAC (access/permissions/schema.py) dựng.
		self.assertFalse([k for k in khoa if k[2] == "permlevel"])
		for k in (
			("Employee", "expense_approver", "reqd"),
			("Employee", "leave_approver", "reqd"),
			("Employee", "create_user_permission", "default"),
		):
			self.assertNotIn(k, khoa)
		# Mẫu in mặc định: `gieo_mau_in` đặt khi gieo mẫu.
		self.assertFalse([k for k in khoa if k[2] == "default_print_format"])
		# Của app hrms (bản đã sửa hoặc gốc): fixture lý do yêu cầu chấm công, Payroll Settings bật tắt
		# làm tròn phiếu lương, DocType Monthly Attendance Sheet.
		self.assertNotIn(("Attendance Request", "reason", "options"), khoa)
		self.assertNotIn(("Salary Slip", "rounded_total", "hidden"), khoa)
		self.assertNotIn("Monthly Attendance Sheet", {k[0] for k in khoa})
		# Hai trường nửa công của Shift Type đã bị bản hrms đã sửa bỏ (thay bằng luật giờ).
		self.assertNotIn("Shift Type", self.du_lieu["custom_fields"])

	def test_property_setter_co_hieu_luc(self):
		da_kiem = 0
		for ps in self.du_lieu["property_setters"]:
			if not self._co_tren_site(ps):
				continue
			if ps["field_name"]:
				df = frappe.get_meta(ps["doc_type"]).get_field(ps["field_name"])
				self.assertEqual(str(df.get(ps["property"]) or 0), str(ps["value"]), _ten(ps))
			else:
				self.assertEqual(
					json.loads(frappe.db.get_value("Property Setter", _ten(ps), "value")),
					json.loads(ps["value"]),
					_ten(ps),
				)
			da_kiem += 1
		self.assertGreater(da_kiem, 0)

	def test_chi_tao_cai_con_thieu_va_giu_chinh_sua_cua_nguoi_dung(self):
		self._hoan_lai_sau_test()
		cua_employee = [
			ps
			for ps in self.du_lieu["property_setters"]
			if ps["doc_type"] == "Employee" and self._co_tren_site(ps)
		]
		self.assertIn("designation", [ps["field_name"] for ps in cua_employee])
		for ps in cua_employee:
			frappe.db.delete(
				"Property Setter",
				{"doc_type": "Employee", "field_name": ps["field_name"], "property": ps["property"]},
			)
		# Người dùng hiện lại cột Chức danh (site chính ẩn): giữ nguyên lựa chọn đó.
		frappe.make_property_setter(
			{
				"doctype": "Employee",
				"fieldname": "designation",
				"property": "in_list_view",
				"value": "1",
				"property_type": "Check",
			},
			is_system_generated=False,
		)
		frappe.clear_cache(doctype="Employee")

		vua_tao = setup.dam_bao_property_setter()

		self.assertEqual(
			sorted(vua_tao), sorted(_ten(ps) for ps in cua_employee if ps["field_name"] != "designation")
		)
		self.assertEqual(
			frappe.db.get_value("Property Setter", "Employee-designation-in_list_view", "value"), "1"
		)
		self.assertEqual(
			{frappe.db.get_value("Property Setter", ten, "module") for ten in vua_tao}, {setup._module()}
		)
		self.assertEqual(setup.dam_bao_property_setter(), [])

	def test_bo_qua_truong_khong_co_tren_site(self):
		thieu = [ps for ps in self.du_lieu["property_setters"] if not self._co_tren_site(ps)]
		for ps in thieu:
			self.assertFalse(frappe.db.exists("Property Setter", _ten(ps)), _ten(ps))

	def test_list_view_settings(self):
		self._hoan_lai_sau_test()
		ds = {row["name"]: row for row in self.du_lieu["list_view_settings"]}
		self.assertEqual(
			sorted(ds),
			[
				"Attendance",
				"Department",
				"Employee",
				"Employee Checkin",
				"Expense Claim",
				"Leave Allocation",
				"Salary Slip",
			],
		)
		for ten, row in ds.items():
			if not frappe.db.exists("DocType", ten):
				self.assertFalse(frappe.db.exists("List View Settings", ten), ten)
				continue
			self.assertEqual(frappe.db.get_value("List View Settings", ten, "fields"), row["fields"], ten)
			self.assertIsInstance(json.loads(row["fields"]), list)

		frappe.delete_doc("List View Settings", "Employee", ignore_permissions=True)
		frappe.db.set_value("List View Settings", "Department", "disable_count", 1)

		self.assertEqual(setup.gieo_list_view_settings(), ["Employee"])
		self.assertEqual(
			frappe.db.get_value("List View Settings", "Employee", "fields"), ds["Employee"]["fields"]
		)
		self.assertEqual(frappe.db.get_value("List View Settings", "Department", "disable_count"), 1)
		self.assertEqual(setup.gieo_list_view_settings(), [])
