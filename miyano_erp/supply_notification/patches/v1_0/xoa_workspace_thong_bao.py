# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Xoá workspace "Thong Bao" (tiêu đề "Thông báo") khỏi site.

Workspace bị lỗi nên đã bỏ khỏi app, nhưng `bench migrate` của Frappe v15 không xoá bản
ghi Workspace khi file JSON không còn: nó chỉ dọn DocType mồ côi. DocType, hai trang
(Thông báo của tôi, Hướng dẫn thiết lập thông báo) và hai báo cáo của module giữ nguyên.
"""

import frappe

WORKSPACE = "Thong Bao"


def execute():
	if not frappe.db.exists("Workspace", WORKSPACE):
		return

	# User chọn nó làm trang mở đầu thì lần đăng nhập sau sẽ vào một workspace không còn.
	frappe.db.set_value(
		"User", {"default_workspace": WORKSPACE}, "default_workspace", None, update_modified=False
	)
	frappe.delete_doc("Workspace", WORKSPACE, ignore_permissions=True, force=True)
