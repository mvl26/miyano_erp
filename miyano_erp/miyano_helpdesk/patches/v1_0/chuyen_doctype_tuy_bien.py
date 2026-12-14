# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

""" "Phan He ERP" được tạo tay trên site chính (DocType tuỳ biến, module Helpdesk): bỏ cờ `custom`
để bước đồng bộ DocType nhận file JSON của app. Bảng dữ liệu không bị đụng tới."""

import frappe

MODULE = "Miyano Helpdesk"
DOCTYPE = "Phan He ERP"


def execute():
	if frappe.db.get_value("DocType", DOCTYPE, "custom"):
		frappe.db.set_value("DocType", DOCTYPE, {"custom": 0, "module": MODULE}, update_modified=False)
