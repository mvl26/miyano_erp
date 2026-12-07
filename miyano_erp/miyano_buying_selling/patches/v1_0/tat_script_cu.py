# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Tắt (không xoá) các Server Script / Client Script mua-bán của site gốc mà module đã thay
bằng code — để cùng chạy thì email đến hạn gửi hai lần và script form chạy đôi."""

import frappe

SERVER_SCRIPTS = (
	"Hóa đơn mua đến hạn - gửi ngay khi Submit",
	"Báo cáo đầu ngày - Hóa đơn mua đến hạn",
)

CLIENT_SCRIPTS = (
	"Purchase Order - Auto Shipping Address for Kho Himedic",
	"Purchase Order - Gia do dung van phong theo hoa don",
	"Material Request - Che do do dung van phong",
	"Purchase Invoice - Gia do dung van phong theo hoa don",
	"Purchase Receipt - Gia do dung van phong theo hoa don",
	"PO List - Can phai ten NCC",
	"Purchase Order List - Tong gia tri",
	"Purchase Receipt List - Hide ID & Widen Title",
	"Sales Order List - Tong gia tri",
)


def execute():
	tat(SERVER_SCRIPTS, CLIENT_SCRIPTS)


def tat(server_scripts, client_scripts):
	for name in server_scripts:
		if not frappe.db.exists("Server Script", name):
			continue
		frappe.db.set_value("Server Script", name, "disabled", 1)
		for job in frappe.get_all("Scheduled Job Type", filters={"server_script": name}, pluck="name"):
			frappe.db.set_value("Scheduled Job Type", job, "stopped", 1)
	for name in client_scripts:
		if frappe.db.exists("Client Script", name):
			frappe.db.set_value("Client Script", name, "enabled", 0)
	frappe.cache.delete_value("server_script_map")
	frappe.clear_cache()
