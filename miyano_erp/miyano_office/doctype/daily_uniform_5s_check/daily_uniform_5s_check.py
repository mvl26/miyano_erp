# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

import frappe
from frappe.model.document import Document

VAI_TRO_XEM_TAT = ["System Manager", "HR Manager", "HR User"]


class DailyUniform5SCheck(Document):
	pass


def chi_xem_cua_minh(user=None):
	"""Nhân viên thường chỉ xem kết quả kiểm tra của chính mình; HR / System Manager xem tất cả.
	Trước đây là Server Script loại Permission Query "Kiểm tra đồng phục & 5S - Chỉ xem của mình"."""
	user = user or frappe.session.user
	privileged = user == "Administrator" or frappe.db.exists(
		"Has Role", {"parent": user, "parenttype": "User", "role": ["in", VAI_TRO_XEM_TAT]}
	)
	if privileged:
		return ""
	emp = frappe.db.get_value("Employee", {"user_id": user}, "name") or ""
	return f"`tabDaily Uniform 5S Check`.employee = {frappe.db.escape(emp)}"
