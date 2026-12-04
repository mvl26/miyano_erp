# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Chuyển Module Def TBYT từ erpnext sang miyano_erp.

Module TBYT trước đây nằm trong bản erpnext đã sửa: patch
`erpnext.patches.v15_0.add_tbyt_module_def` tạo Module Def với `app_name = erpnext`.
Nay module nằm trong miyano_erp và GIỮ NGUYÊN tên "TBYT", nên 5 DocType, báo cáo
và dữ liệu không đổi gì — chỉ đổi app sở hữu Module Def.

Chạy ở pre_model_sync: `bench migrate` của Frappe v15 không tự tạo Module Def cho
module mới thêm vào `modules.txt`, và DocType trỏ tới Module Def qua trường Link
`module`. Site chưa từng có TBYT (miyano_erp đã cài từ trước, erpnext không có
TBYT) thì tạo mới.
"""

import frappe

MODULE = "TBYT"
APP = "miyano_erp"


def execute():
	if frappe.db.exists("Module Def", MODULE):
		if frappe.db.get_value("Module Def", MODULE, "app_name") != APP:
			frappe.db.set_value("Module Def", MODULE, "app_name", APP, update_modified=False)
		return

	doc = frappe.new_doc("Module Def")
	doc.module_name = MODULE
	doc.app_name = APP
	doc.insert(ignore_permissions=True)
