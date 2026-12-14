# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Tắt (không xoá) Server Script cảnh báo hạn dùng của site chính mà module đã thay bằng code —
để cùng chạy thì email cảnh báo gửi hai lần. Bản "(7h T2-T7)" vốn đã tắt trên site chính."""

import frappe

SERVER_SCRIPTS = (
	"Cảnh báo HSD - API đếm lô sắp hết hạn (thẻ số)",
	"Cảnh báo HSD - Lô hàng sắp hết hạn (7h T2, T5)",
	"Cảnh báo HSD - Lô hàng sắp hết hạn (7h T2-T7)",
)


def execute():
	for name in SERVER_SCRIPTS:
		if not frappe.db.exists("Server Script", name):
			continue
		frappe.db.set_value("Server Script", name, "disabled", 1)
		for job in frappe.get_all("Scheduled Job Type", filters={"server_script": name}, pluck="name"):
			frappe.db.set_value("Scheduled Job Type", job, "stopped", 1)
	frappe.cache.delete_value("server_script_map")
