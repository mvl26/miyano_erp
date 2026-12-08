# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Tắt (không xoá) các Server Script / Client Script nhân sự của site chính mà module đã thay
bằng code — để cùng chạy thì email nhắc hết hạn hợp đồng lao động gửi hai lần."""

import frappe

SERVER_SCRIPTS = (
	"HĐLĐ - Kiểm tra và trạng thái",
	"HĐLĐ - Cập nhật hồ sơ nhân viên",
	"HĐLĐ - Trạng thái và nhắc hết hạn hằng ngày",
	"Yêu cầu chấm công - Người duyệt mặc định Lan",
	"Lịch tháng - dữ liệu theo người",
)

CLIENT_SCRIPTS = (
	"Action travel request",
	"Expense Claim List - Do rong cot",
)


def execute():
	for name in SERVER_SCRIPTS:
		if not frappe.db.exists("Server Script", name):
			continue
		frappe.db.set_value("Server Script", name, "disabled", 1)
		for job in frappe.get_all("Scheduled Job Type", filters={"server_script": name}, pluck="name"):
			frappe.db.set_value("Scheduled Job Type", job, "stopped", 1)
	for name in CLIENT_SCRIPTS:
		if frappe.db.exists("Client Script", name):
			frappe.db.set_value("Client Script", name, "enabled", 0)
	frappe.cache.delete_value("server_script_map")
	frappe.clear_cache()
