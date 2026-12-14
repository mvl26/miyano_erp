# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Tắt (không xoá) Server Script "HĐĐT - Hàng khuyến mại đơn giá 0" của site chính: logic đã vào
`miyano_einvoice/khuyen_mai.py`."""

import frappe

SERVER_SCRIPTS = ("HĐĐT - Hàng khuyến mại đơn giá 0",)


def execute():
	for name in SERVER_SCRIPTS:
		if frappe.db.exists("Server Script", name):
			frappe.db.set_value("Server Script", name, "disabled", 1)
	frappe.cache.delete_value("server_script_map")
