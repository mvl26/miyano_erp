# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Query Report "Báo giá chưa chốt" lưu trong database (gieo từ `du_lieu/reports.json`, hoặc tạo
tay trên site chính): chuyển thành Script Report chuẩn của module và lùi mốc `modified`, vì bước
đồng bộ BỎ QUA báo cáo nào có `modified` trong database mới hơn file JSON. Câu SQL cũ đã nằm
trong file `.py` của báo cáo, nay chỉ lấy cột "Bước duyệt" khi Quotation có `workflow_state`."""

import frappe

MODULE = "Miyano Reports"
BAO_CAO = "Báo giá chưa chốt"


def execute():
	if frappe.db.get_value("Report", BAO_CAO, "is_standard") == "No":
		frappe.db.set_value(
			"Report",
			BAO_CAO,
			{
				"is_standard": "Yes",
				"module": MODULE,
				"report_type": "Script Report",
				"query": None,
				"modified": "2000-01-01",
			},
			update_modified=False,
		)
