# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Tắt (không xoá) Server Script / Client Script Truyền thông nội bộ của site gốc.

Logic của chúng nay nằm trong code của module (`api.py`, `thong_bao.py`, form script của Intranet
Post). Để cả hai cùng chạy thì mỗi lần phát hành thông báo gửi email, báo chuông hai lần; form bài
đăng chạy mã mở bài hai lần. Script chỉ bị TẮT, không bị xoá: nội dung gốc vẫn còn trên site để đối chiếu.
Đường dẫn `/api/method/mnb_api` đi vào hàm của app nhờ `override_whitelisted_methods` (hooks.py):
Frappe đổi tên lệnh trước khi tìm Server Script, nên script API dù còn bật cũng không chạy nữa; tắt
để trên site không còn hai bản trông như cùng có hiệu lực.
"""

import frappe

SERVER_SCRIPTS = (
	"Mạng nội bộ - API",
	"Thông báo nội bộ - Tính người nhận",
	"Thông báo nội bộ - Phát hành & gửi email",
)
CLIENT_SCRIPTS = ("Mạng nội bộ - mở bài trên giao diện web",)


def execute():
	if frappe.db.table_exists("Server Script"):
		for name in SERVER_SCRIPTS:
			if frappe.db.exists("Server Script", name):
				frappe.db.set_value("Server Script", name, "disabled", 1)
		frappe.cache.delete_value("server_script_map")
	if frappe.db.table_exists("Client Script"):
		for name in CLIENT_SCRIPTS:
			if frappe.db.exists("Client Script", name):
				frappe.db.set_value("Client Script", name, "enabled", 0)
	frappe.clear_cache()
