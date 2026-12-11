# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""R-2 qua Frappe thật: hook `has_permission` của app không được khoá người dùng đã có DocPerm.

frappe v16 coi hook trả giá trị falsy là từ chối, nên hook trả `None` (đúng trên v15) khoá mọi người
dùng trừ Administrator trên các DocType có khai hook (Employee, Attendance, Leave Application,
Salary Slip…). Bài này gọi `frappe.has_permission`, không gọi thẳng hook, nên bắt được cả cách Frappe
đọc giá trị hook trả về. `test_scope` kiểm giá trị trả về của chính hook.
"""

import frappe
from frappe.tests.utils import FrappeTestCase

from miyano_erp.access.permissions.sync import is_enabled
from miyano_erp.access.scope import KHONG_Y_KIEN
from miyano_erp.access.tests.helpers import make_user
from miyano_erp.access.tests.test_scope import memdoc

# DocType có hook `miyano_erp.access.scope.has_permission` mà "HR User" đọc được theo DocPerm chuẩn.
DOCTYPE_NHAN_SU = ("Employee", "Attendance", "Leave Application", "Salary Slip")


class TestHookQuyenQuaFrappe(FrappeTestCase):
	def setUp(self):
		if is_enabled():
			# RBAC bật thì sync ghi đè DocPerm theo ma trận: "HR User" không còn quyền chuẩn.
			self.skipTest("chỉ chạy khi RBAC tắt")

	def test_khong_y_kien_dung_theo_ban_frappe(self):
		ban_chinh = int(frappe.__version__.split(".")[0])
		self.assertIs(KHONG_Y_KIEN, True if ban_chinh >= 16 else None)

	def test_rbac_tat_nguoi_dung_co_docperm_mo_duoc_ho_so_nhan_su(self):
		user = make_user("HR User", prefix="hook-quyen")
		for doctype in DOCTYPE_NHAN_SU:
			if not frappe.db.exists("DocType", doctype):
				continue
			self.assertIn(
				"miyano_erp.access.scope.has_permission",
				frappe.get_hooks("has_permission").get(doctype, []),
				doctype,
			)
			self.assertTrue(frappe.has_permission(doctype, "read", doc=memdoc(doctype), user=user), doctype)

	def test_hook_khong_cap_quyen_ngoai_docperm(self):
		"""Trả `True` trên v16 không mở thêm quyền: người không có DocPerm vẫn bị chặn."""
		user = make_user("Stock User", prefix="hook-quyen")
		for doctype in DOCTYPE_NHAN_SU:
			if not frappe.db.exists("DocType", doctype):
				continue
			self.assertFalse(frappe.has_permission(doctype, "read", doc=memdoc(doctype), user=user), doctype)
