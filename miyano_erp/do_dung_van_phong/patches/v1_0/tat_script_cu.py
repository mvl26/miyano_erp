# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Tắt (không xoá) 3 Client Script đồ dùng văn phòng của site gốc mà module đã thay bằng file JS.

Để cả script lẫn file JS cùng chạy thì mỗi sự kiện trên form chạy hai lần (thêm hai dòng nhà cung
cấp, đặt lại kho hai lần...). Script chỉ bị TẮT: nội dung gốc vẫn còn trên site để đối chiếu.

Bốn Client Script đồ dùng văn phòng còn lại (Material Request, Purchase Order, Purchase Receipt,
Purchase Invoice) do module Miyano Buying Selling thay và tắt.
"""

import frappe

CLIENT_SCRIPTS = (
	"Item - Mac dinh do dung van phong",
	"Stock Entry - Che do do dung van phong",
	"Stock Reconciliation - Che do do dung van phong",
)


def execute():
	if not frappe.db.table_exists("Client Script"):
		return
	for name in CLIENT_SCRIPTS:
		if frappe.db.exists("Client Script", name):
			frappe.db.set_value("Client Script", name, "enabled", 0)
	frappe.clear_cache()
