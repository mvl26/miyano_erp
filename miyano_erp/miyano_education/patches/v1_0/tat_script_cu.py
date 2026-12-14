# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Tắt (không xoá) các Client Script đào tạo của site chính mà module đã thay bằng file JS — để
cùng chạy thì mỗi sự kiện trên form chạy hai lần."""

import frappe

CLIENT_SCRIPTS = (
	"Total time course enrollment",
	"Tiến độ hoàn thành course percent",
	"Tiến độ hoàn thành course",
	"Hiển thị percent trên list",
	"Course Schedule - Tài liệu buổi học",
	"fillter theo course student đã chọn",
	"Program - Mac dinh chuong trinh dang bat",
	"Student Group - Mac dinh nhom da bat",
)


def execute():
	for name in CLIENT_SCRIPTS:
		if frappe.db.exists("Client Script", name):
			frappe.db.set_value("Client Script", name, "enabled", 0)
	frappe.clear_cache()
