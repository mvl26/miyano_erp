# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Script Report "Bảng theo dõi chứng từ Mua hàng - Bán hàng" viết bằng script lưu trong database
của site chính: chuyển thành báo cáo chuẩn của module và lùi mốc `modified`, vì bước đồng bộ BỎ
QUA báo cáo nào có `modified` trong database mới hơn file JSON. Script và đoạn JS cũ đã nằm trong
file `.py` / `.js` của báo cáo."""

import frappe

MODULE = "Miyano Buying Selling"
BAO_CAO = "Bảng theo dõi chứng từ Mua hàng - Bán hàng"


def execute():
	if frappe.db.get_value("Report", BAO_CAO, "is_standard") == "No":
		frappe.db.set_value(
			"Report",
			BAO_CAO,
			{
				"is_standard": "Yes",
				"module": MODULE,
				"report_script": None,
				"javascript": None,
				"modified": "2000-01-01",
			},
			update_modified=False,
		)
