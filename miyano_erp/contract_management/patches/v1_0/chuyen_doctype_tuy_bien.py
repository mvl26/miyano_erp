# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Nhường chỗ cho bản trong code của những thứ được tạo tay trên site gốc.

- Hai DocType của nghiệp vụ hợp đồng là DocType tuỳ biến (module CRM): bỏ cờ `custom` để bước
  đồng bộ DocType nhận file JSON của app. Bảng dữ liệu không bị đụng tới.
- Hai Script Report viết bằng script lưu trong database: chuyển thành báo cáo chuẩn của
  module và lùi mốc `modified`, vì bước đồng bộ BỎ QUA báo cáo nào có `modified` trong
  database mới hơn file JSON. Nội dung script cũ đã nằm trong file `.py` của báo cáo.
"""

import frappe

MODULE = "Contract Management"
DOCTYPES = ("Contract Category", "Contract Reminder Log")
SCRIPT_REPORTS = ("Lịch hết hạn và thanh toán hợp đồng", "Tiến độ hợp đồng khung")


def execute():
	for doctype in DOCTYPES:
		if frappe.db.get_value("DocType", doctype, "custom"):
			frappe.db.set_value("DocType", doctype, {"custom": 0, "module": MODULE}, update_modified=False)
	for report in SCRIPT_REPORTS:
		if frappe.db.get_value("Report", report, "is_standard") == "No":
			frappe.db.set_value(
				"Report",
				report,
				{"is_standard": "Yes", "module": MODULE, "report_script": None, "modified": "2000-01-01"},
				update_modified=False,
			)
