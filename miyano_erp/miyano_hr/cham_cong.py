# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Người duyệt mặc định cho Yêu cầu chấm công — trước đây là Server Script "Yêu cầu chấm công -
Người duyệt mặc định Lan" (Attendance Request, Before Save) của site chính.

Áp dụng cho yêu cầu tạo từ mốc `CUTOFF` trở đi; yêu cầu của chính người duyệt giữ người duyệt tự
điền (không tự duyệt cho mình). Người duyệt và mốc thời gian viết cứng như script gốc.
"""

import frappe

APPROVER = "lan.ptt@miyano.com.vn"
CUTOFF = "2026-10-25 05:51:06"


def nguoi_duyet_mac_dinh(doc, method=None):
	approver_emp = frappe.db.get_value("Employee", {"user_id": APPROVER}, "name")
	is_new_doc = doc.is_new() or str(doc.creation or "") >= CUTOFF
	if is_new_doc and doc.employee and doc.employee != approver_emp:
		doc.custom_approver = APPROVER
