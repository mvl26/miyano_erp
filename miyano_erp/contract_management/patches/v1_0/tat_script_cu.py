# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Tắt các Server Script / Client Script của nghiệp vụ hợp đồng trên site gốc.

Logic của chúng nay nằm trong code của module (`hop_dong.py`, `thoa_thuan_khung.py`,
`chung_tu.py`, `tai_chinh.py`, `nhac_viec.py`, `public/js/contract_management/`). Để cả hai
cùng chạy thì mỗi kiểm tra chạy hai lần và mỗi email nhắc gửi hai lần. Script chỉ bị TẮT,
không bị xoá: nội dung gốc vẫn còn trên site để đối chiếu.
"""

import frappe

SERVER_SCRIPTS = (
	"Hợp đồng - Trước khi tạo",
	"Hợp đồng - Kiểm tra khi lưu",
	"Hợp đồng - Lọc theo nhóm và vai trò",
	"Hợp đồng - Quyền sửa theo nhóm",
	"Hợp đồng - Gắn thỏa thuận khung",
	"Hợp đồng - Nhắc hết hạn hằng ngày",
	"Hợp đồng - Kiểm tra trên Purchase Invoice",
	"Hợp đồng - Kiểm tra trên Sales Invoice",
	"Hợp đồng - Kiểm tra trên Purchase Order",
	"Hợp đồng - Kiểm tra trên Sales Order",
	"Hợp đồng - Bắt buộc trên Purchase Order",
	"Hợp đồng - Bắt buộc trên Sales Order",
	"Hợp đồng - Khóa giá khung trên Purchase Order",
	"Hợp đồng - Khóa giá khung trên Sales Order",
	"Hợp đồng - Kế thừa trên Purchase Receipt",
	"Hợp đồng - Kế thừa trên Purchase Invoice",
	"Hợp đồng - Kế thừa trên Delivery Note",
	"Hợp đồng - Kế thừa trên Sales Invoice",
	"Hợp đồng - Tài chính - Purchase Invoice - After Submit",
	"Hợp đồng - Tài chính - Purchase Invoice - After Cancel",
	"Hợp đồng - Tài chính - Sales Invoice - After Submit",
	"Hợp đồng - Tài chính - Sales Invoice - After Cancel",
	"Hợp đồng - Tài chính - Payment Entry - After Submit",
	"Hợp đồng - Tài chính - Payment Entry - After Cancel",
	"Hợp đồng - Tài chính - tính lại hằng đêm",
	"Thỏa thuận khung - Kiểm tra hợp đồng",
	"Thỏa thuận khung - Duyệt - gắn vào hợp đồng",
	"Thỏa thuận khung - Hủy - gỡ khỏi hợp đồng",
	"Hợp đồng khung - Kiểm soát điều chỉnh sau duyệt",
	"Hợp đồng khung - Cảnh báo 80% / 100%",
	"Hợp đồng định kỳ - Nhắc kỳ thanh toán",
)

CLIENT_SCRIPTS = (
	"Script lấy taxid và tính period cho doctype contract",
	"Hợp đồng - Nút tạo nhanh, gia hạn, tiến độ khung",
	"Hợp đồng - Tự điền thông tin liên hệ đối tác",
	"Hợp đồng - Lọc trên Purchase Order",
	"Hợp đồng - Lọc trên Purchase Invoice",
	"Hợp đồng - Lọc trên Sales Order",
	"Hợp đồng - Lọc trên Sales Invoice",
	"Hợp đồng - Lọc trên Purchase Receipt",
	"Hợp đồng - Lọc trên Delivery Note",
)


def execute():
	for name in SERVER_SCRIPTS:
		if not frappe.db.exists("Server Script", name):
			continue
		frappe.db.set_value("Server Script", name, "disabled", 1)
		# Script chạy theo lịch còn một Scheduled Job Type đi kèm.
		for job in frappe.get_all("Scheduled Job Type", filters={"server_script": name}, pluck="name"):
			frappe.db.set_value("Scheduled Job Type", job, "stopped", 1)
	for name in CLIENT_SCRIPTS:
		if frappe.db.exists("Client Script", name):
			frappe.db.set_value("Client Script", name, "enabled", 0)
	frappe.cache.delete_value("server_script_map")
	frappe.clear_cache()
