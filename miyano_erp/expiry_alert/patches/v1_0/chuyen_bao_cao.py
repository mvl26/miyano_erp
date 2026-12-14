# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Script Report "Lô hàng sắp hết hạn" viết bằng script lưu trong database của site chính:
chuyển thành báo cáo chuẩn của module và lùi mốc `modified`, vì bước đồng bộ BỎ QUA báo cáo nào
có `modified` trong database mới hơn file JSON. Nội dung script cũ đã nằm trong file `.py`."""

import frappe

MODULE = "Expiry Alert"
BAO_CAO = "Lô hàng sắp hết hạn"


def execute():
	if frappe.db.get_value("Report", BAO_CAO, "is_standard") == "No":
		frappe.db.set_value(
			"Report",
			BAO_CAO,
			{"is_standard": "Yes", "module": MODULE, "report_script": None, "modified": "2000-01-01"},
			update_modified=False,
		)
