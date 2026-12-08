# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Tắt (không xoá) các Server Script / Client Script helpdesk của site chính mà module đã thay
bằng code — để cùng chạy thì mỗi lần giao phiếu gửi hai email và tạo hai Task.

Hai script vốn đã tắt trên site chính ("Tính bù thời gian xử lý (API 1 lần)", "Quyền đổi trạng
thái (giao/nhận việc)") không được chuyển và không bị đụng tới."""

import frappe

SERVER_SCRIPTS = (
	"Helpdesk - Dong bo Customer sang HD Customer",
	"Helpdesk - Dong bo Supplier sang HD Customer",
	"Helpdesk - Mac dinh khach hang Miyano",
	"HD Ticket - Tự tạo Task khi được giao",
	"HD Ticket - Tự hoàn thành Task khi xử lý xong",
	"HD Ticket - Đếm thời gian xử lý (khi lưu)",
	"HD Ticket - Email khi duoc giao viec",
	"HD Ticket - Đếm thời gian xử lý (mỗi giờ)",
)

CLIENT_SCRIPTS = (
	"HD Ticket - Miyano Tạo Task",
	"Maintenance Visit - Miyano HD Ticket",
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
