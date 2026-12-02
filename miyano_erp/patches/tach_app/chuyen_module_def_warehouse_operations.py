# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Chuyển Module Def "Warehouse Operations" từ erpnext sang miyano_erp.

Module quản lý kho theo vị trí trước đây nằm trong bản erpnext đã sửa, với
`Module Def.app_name = erpnext`. Nay module nằm trong miyano_erp và GIỮ NGUYÊN tên
"Warehouse Operations", nên 14 DocType, 4 trang PDA, 4 báo cáo, workspace và dữ
liệu không đổi gì — chỉ đổi app sở hữu Module Def.

Chạy ở pre_model_sync: `bench migrate` của Frappe v15 không tự tạo Module Def cho
module mới thêm vào `modules.txt`, và DocType trỏ tới Module Def qua trường Link
`module`. Site chưa từng có module này thì tạo mới.
"""

import frappe

from miyano_erp.warehouse_operations.setup import kiem_erpnext_da_go_module

MODULE = "Warehouse Operations"
APP = "miyano_erp"


def execute():
	# Dừng migrate TRƯỚC khi sync nếu erpnext trên bench còn khai module này.
	kiem_erpnext_da_go_module()

	if frappe.db.exists("Module Def", MODULE):
		if frappe.db.get_value("Module Def", MODULE, "app_name") != APP:
			frappe.db.set_value("Module Def", MODULE, "app_name", APP, update_modified=False)
		return

	doc = frappe.new_doc("Module Def")
	doc.module_name = MODULE
	doc.app_name = APP
	doc.insert(ignore_permissions=True)
