# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Chuyển Single "MVL Approval Limits" (hạn mức duyệt H1, H2, H3 của RBAC) từ module "Setup" của
erpnext sang module "Access" của miyano_erp.

Trên bản erpnext đã sửa, DocType này nằm trong `erpnext/setup/doctype` (module "Setup"). Nay nó
nằm trong `miyano_erp/access/doctype`, module "Access". Phải đổi module trong DB TRƯỚC khi đồng
bộ model: Frappe tìm tệp JSON và controller theo module của bản ghi DocType, và `bench migrate`
xoá DocType "mồ côi" (không còn tệp ở app sở hữu module). Tên DocType và giá trị hạn mức không
đổi. `bench migrate` của Frappe v15 không tự tạo Module Def cho module mới thêm vào
modules.txt, nên patch tạo nếu thiếu.
"""

import frappe

MODULE = "Access"
APP = "miyano_erp"
OLD_MODULE = "Setup"
DOCTYPES = ("MVL Approval Limits",)


def execute():
	ensure_module_def()
	for name in DOCTYPES:
		if frappe.db.get_value("DocType", name, "module") == OLD_MODULE:
			frappe.db.set_value("DocType", name, "module", MODULE, update_modified=False)
	frappe.clear_cache()


def ensure_module_def():
	if frappe.db.exists("Module Def", MODULE):
		if frappe.db.get_value("Module Def", MODULE, "app_name") != APP:
			frappe.db.set_value("Module Def", MODULE, "app_name", APP, update_modified=False)
		return

	doc = frappe.new_doc("Module Def")
	doc.module_name = MODULE
	doc.app_name = APP
	doc.insert(ignore_permissions=True)
