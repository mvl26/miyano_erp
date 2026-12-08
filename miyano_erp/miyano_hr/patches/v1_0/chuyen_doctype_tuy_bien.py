# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

""" "Employment Contract" được tạo tay trên site chính (DocType tuỳ biến, module HR): bỏ cờ `custom`
để bước đồng bộ DocType nhận file JSON của app. Bảng dữ liệu không bị đụng tới."""

import frappe

MODULE = "Miyano HR"
DOCTYPE = "Employment Contract"


def execute():
	from miyano_erp.miyano_hr import setup

	setup.dam_bao_vai_tro()
	if frappe.db.get_value("DocType", DOCTYPE, "custom"):
		frappe.db.set_value("DocType", DOCTYPE, {"custom": 0, "module": MODULE}, update_modified=False)
