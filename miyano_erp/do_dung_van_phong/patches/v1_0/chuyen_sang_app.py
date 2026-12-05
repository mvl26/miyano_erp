# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Nhường workspace "Đồ dùng văn phòng" của site gốc cho module Do Dung Van Phong.

Trên site gốc workspace này tạo tay, mang module Stock của ERPNext. Patch:

- tạo Module Def "Do Dung Van Phong" (app miyano_erp) nếu thiếu — `bench migrate` của Frappe v15
  không tự tạo;
- đổi module của workspace sang module này. Không đổi `modified`: bản trong database mới bằng hoặc
  mới hơn file JSON thì bước đồng bộ giữ nguyên bản trong database.

Chạy ở pre_model_sync (`execute`), và trong `before_install` (`chuyen`: install-app không chạy patch,
và tự tạo Module Def ngay sau `before_install` — tạo trước thì nó báo trùng). Chạy lại không đổi gì.
"""

import frappe

MODULE = "Do Dung Van Phong"
APP = "miyano_erp"
WORKSPACES = ("Đồ dùng văn phòng",)


def execute():
	dam_bao_module_def()
	chuyen()


def chuyen():
	for name in WORKSPACES:
		if frappe.db.exists("Workspace", name) and frappe.db.get_value("Workspace", name, "module") != MODULE:
			frappe.db.set_value("Workspace", name, "module", MODULE, update_modified=False)


def dam_bao_module_def():
	if frappe.db.exists("Module Def", MODULE):
		if frappe.db.get_value("Module Def", MODULE, "app_name") != APP:
			frappe.db.set_value("Module Def", MODULE, "app_name", APP, update_modified=False)
		return
	doc = frappe.new_doc("Module Def")
	doc.module_name = MODULE
	doc.app_name = APP
	doc.insert(ignore_permissions=True)
