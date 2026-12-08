# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Module Do Dung Van Phong trên site: Module Def, và workspace "Đồ dùng văn phòng" GIỮ module Stock.

Trên site gốc workspace này tạo tay, mang module Stock của ERPNext. Module KHÔNG nhận nó về module
Do Dung Van Phong: Frappe chỉ cho người dùng (không phải Workspace Manager) mở workspace của module
mà họ đọc được ít nhất một DocType, Page hoặc Report thuộc module đó
(`frappe.desk.desktop.Workspace.__init__`). Do Dung Van Phong không có thứ nào như thế, nên đổi module
là workspace biến khỏi thanh bên của mọi người trừ Workspace Manager (đã kiểm trên frappe 15.120.1).
Giữ module Stock thì ai thấy / ai bị chặn (Block Module "Stock") vẫn y như site gốc.

Patch:

- tạo Module Def "Do Dung Van Phong" (app miyano_erp) nếu thiếu — `bench migrate` của Frappe v15
  không tự tạo;
- workspace đang mang module Do Dung Van Phong (site đã cài bản đầu của module này) thì trả về Stock.
  Không đổi `modified`. Site gốc (module Stock): không làm gì.

Chạy ở pre_model_sync (`execute`), và trong `before_install` (`chuyen`: install-app không chạy patch,
và tự tạo Module Def ngay sau `before_install` — tạo trước thì nó báo trùng). Chạy lại không đổi gì.
"""

import frappe

MODULE = "Do Dung Van Phong"
APP = "miyano_erp"
# Module của workspace trên site gốc, và là module nó giữ sau khi cài.
MODULE_WORKSPACE = "Stock"
WORKSPACES = ("Đồ dùng văn phòng",)


def execute():
	dam_bao_module_def()
	chuyen()


def chuyen():
	for name in WORKSPACES:
		if frappe.db.get_value("Workspace", name, "module") == MODULE:
			frappe.db.set_value("Workspace", name, "module", MODULE_WORKSPACE, update_modified=False)


def dam_bao_module_def():
	if frappe.db.exists("Module Def", MODULE):
		if frappe.db.get_value("Module Def", MODULE, "app_name") != APP:
			frappe.db.set_value("Module Def", MODULE, "app_name", APP, update_modified=False)
		return
	doc = frappe.new_doc("Module Def")
	doc.module_name = MODULE
	doc.app_name = APP
	doc.insert(ignore_permissions=True)
