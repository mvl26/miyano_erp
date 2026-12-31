# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Bỏ default "Miyano" cố định của trường Công ty trên HD Ticket ở site đã có trường này.

`dam_bao_cau_truc` chỉ tạo trường còn thiếu nên không sửa trường có sẵn. Từ nay công ty do
`ticket.dien_cong_ty` điền theo công ty mặc định của site. Default đã có người đổi thì để nguyên."""

import frappe


def execute():
	ten = frappe.db.get_value(
		"Custom Field", {"dt": "HD Ticket", "fieldname": "custom_company", "default": "Miyano"}
	)
	if ten:
		frappe.db.set_value("Custom Field", ten, "default", None)
		frappe.clear_cache(doctype="HD Ticket")
