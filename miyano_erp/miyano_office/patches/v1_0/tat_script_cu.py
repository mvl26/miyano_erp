# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Tắt (không xoá) các script hành chính của site chính mà module đã thay bằng code — để cùng
chạy thì mỗi lần nhắc báo cáo gửi hai email và tạo hai việc."""

import frappe

SERVER_SCRIPTS = (
	"Nhắc báo cáo định kỳ - Lao động & ATVSLĐ",
	"Kiểm tra đồng phục & 5S - Chỉ xem của mình",
)

CLIENT_SCRIPTS = ("Event - Xác nhận hoàn thành",)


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
