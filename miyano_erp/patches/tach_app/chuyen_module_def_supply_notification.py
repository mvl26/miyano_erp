# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Chuyển Module Def "Supply Notification" từ erpnext sang miyano_erp.

Module thông báo chuỗi cung ứng trước đây nằm trong bản erpnext đã sửa: patch
`erpnext.patches.v15_0.add_supply_notification_module_def` tạo Module Def với
`app_name = erpnext`. Nay module nằm trong miyano_erp và GIỮ NGUYÊN tên, nên 12 DocType,
2 trang, 2 báo cáo, workspace "Thông báo" và dữ liệu không đổi gì — chỉ đổi app sở hữu.

Chạy ở pre_model_sync: `bench migrate` của Frappe v15 không tự tạo Module Def cho module
mới thêm vào `modules.txt`. Site chưa từng có module này thì tạo mới.
"""

import frappe

from miyano_erp.supply_notification.setup import APP, MODULE, kiem_erpnext_da_go_module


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
