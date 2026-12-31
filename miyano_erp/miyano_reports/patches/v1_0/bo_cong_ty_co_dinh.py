# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Báo cáo gieo sẵn: bộ lọc Công ty lấy công ty mặc định thay cho "Miyano" cố định.

Gieo chỉ tạo báo cáo còn thiếu, nên patch này cập nhật báo cáo đã có trên site, CHỈ khi bộ lọc còn
"Miyano" và `javascript` còn đúng bản gieo cũ (so sha1); báo cáo đã có người sửa thì giữ nguyên."""

import hashlib

import frappe

from miyano_erp.miyano_reports.setup import bao_cao

# sha1 của javascript bản gieo trước khi sửa ("da39…" = báo cáo không có javascript)
JS_CU = {
	"Doanh thu & lợi nhuận gộp theo khách hàng": "da39a3ee5e6b4b0d3255bfef95601890afd80709",
	"Doanh thu & lợi nhuận gộp theo mặt hàng": "da39a3ee5e6b4b0d3255bfef95601890afd80709",
	"Doanh thu & lợi nhuận gộp theo tháng": "da39a3ee5e6b4b0d3255bfef95601890afd80709",
	"Doanh thu & lợi nhuận gộp theo nhóm hàng": "da39a3ee5e6b4b0d3255bfef95601890afd80709",
	"Hóa đơn quá hạn thanh toán": "da39a3ee5e6b4b0d3255bfef95601890afd80709",
	"Đơn hàng chưa giao / chưa xuất hóa đơn": "da39a3ee5e6b4b0d3255bfef95601890afd80709",
	"Giao hàng đúng hạn theo tháng": "da39a3ee5e6b4b0d3255bfef95601890afd80709",
	"Chu kỳ đơn hàng & giao hàng đúng hạn": "dca2878a2a841d65e75213295c785d8f081b1c6c",
}


def execute():
	moi = {r["name"]: r.get("javascript") or "" for r in bao_cao()}
	for ten, sha in JS_CU.items():
		loc = frappe.db.get_value(
			"Report Filter",
			{"parenttype": "Report", "parent": ten, "fieldname": "company", "default": "Miyano"},
		)
		if not loc or ten not in moi:
			continue
		hien = frappe.db.get_value("Report", ten, "javascript") or ""
		if hien != moi[ten] and hashlib.sha1(hien.encode("utf-8")).hexdigest() != sha:
			continue
		frappe.db.set_value("Report", ten, "javascript", moi[ten], update_modified=False)
		frappe.db.set_value("Report Filter", loc, "default", None, update_modified=False)
		frappe.clear_document_cache("Report", ten)
