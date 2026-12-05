# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Tắt (không xoá) các Server Script Bếp ăn của site gốc.

Logic của chúng nay nằm trong code của module (`suat_an.py`, `quy.py`, `api.py`). Để cả hai cùng
chạy thì mỗi lần lưu gửi thông báo cho bếp hai lần, phiếu suất ăn 9:30 tạo/lưu hai lần. Script chỉ
bị TẮT, không bị xoá: nội dung gốc vẫn còn trên site để đối chiếu. Hai script vốn đã tắt trên site
gốc (Tính suất & chi phí, Lập phiếu thu đầu tháng) vẫn tắt.
"""

import frappe

SERVER_SCRIPTS = (
	"Suất ăn trưa - Tính suất & chi phí (Before Save)",
	"Suất ăn trưa - Gửi thông báo bếp (After Save)",
	"Suất ăn trưa - Kiểm tra điều chỉnh",
	"Suất ăn trưa - Chốt 9h30 hằng ngày",
	"Quỹ bếp ăn - Kiểm tra & tính thu tháng (Before Save)",
	"Quỹ bếp ăn - Chặn chi vượt tồn (Before Submit)",
	"Quỹ bếp ăn - Cập nhật chi thực tế (After Submit)",
	"Quỹ bếp ăn - Cập nhật chi thực tế (After Cancel)",
	"Quỹ bếp ăn - Lập phiếu thu đầu tháng",
	"Bếp ăn - API dữ liệu ngày (trang /bep-an)",
)


def execute():
	if not frappe.db.table_exists("Server Script"):
		return
	for name in SERVER_SCRIPTS:
		if not frappe.db.exists("Server Script", name):
			continue
		frappe.db.set_value("Server Script", name, "disabled", 1)
		# Script chạy theo lịch còn một Scheduled Job Type đi kèm.
		for job in frappe.get_all("Scheduled Job Type", filters={"server_script": name}, pluck="name"):
			frappe.db.set_value("Scheduled Job Type", job, "stopped", 1)
	frappe.cache.delete_value("server_script_map")
	frappe.clear_cache()
