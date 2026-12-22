# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Nhãn các Number Card Helpdesk tạo tay trên site Miyano sang chuỗi gốc tiếng Anh.

Chỉ đổi khi nhãn còn đúng bản tiếng Việt ban đầu (thẻ đã có người đổi tên thì để nguyên); không đổi tên
bản ghi. Người dùng Việt vẫn thấy chữ cũ qua translations/vi.csv, tiếng Nhật qua translations/ja.csv."""

import frappe

NHAN = {
	"HD - Chưa giao người xử lý": "HD - Unassigned Tickets",
	"HD - Quá hạn hoàn thành": "HD - Past Completion Deadline",
	"HD - Tồn quá 7 ngày": "HD - Open More Than 7 Days",
	"HD - Phiếu mới 7 ngày qua": "HD - New Tickets (Last 7 Days)",
	"HD - Đã đóng": "HD - Closed",
	"HD - Đã giải quyết": "HD - Resolved",
	"HD - Tổng số phiếu": "HD - Total Tickets",
	"HD - Đã xử lý tháng này": "HD - Handled This Month",
	"HD - Ticket mới tháng này": "HD - New Tickets This Month",
	"HD - Trễ SLA chưa xử lý": "HD - SLA Breached, Unresolved",
	"HD - Chờ phản hồi": "HD - Awaiting Response",
	"HD - Ticket đang mở": "HD - Open Tickets",
}


def execute():
	for vi, en in NHAN.items():
		for name in frappe.get_all("Number Card", filters={"label": vi}, pluck="name"):
			frappe.db.set_value("Number Card", name, "label", en, update_modified=False)
