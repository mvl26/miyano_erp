# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Tắt (không xoá) Server Script chấm điểm Lead của site chính mà module đã thay bằng code."""

import frappe

SERVER_SCRIPTS = ("CRM - Lead: gắn chiến dịch, chống trùng, chấm điểm",)


def execute():
	for name in SERVER_SCRIPTS:
		if frappe.db.exists("Server Script", name):
			frappe.db.set_value("Server Script", name, "disabled", 1)
	frappe.cache.delete_value("server_script_map")
