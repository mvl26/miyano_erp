# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Field bot Telegram cần trên DocType của Frappe/ERPNext — chạy lại nhiều lần không lỗi.

Hai field này đã có sẵn trên site `miyano` (tạo trên giao diện). Giữ nguyên tên field nên
`create_custom_fields(update=True)` chỉ cập nhật Custom Field cũ, dữ liệu đã nhập còn nguyên.
"""

from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

from miyano_erp.dich import N_

MODULE = "Miyano Telegram"

CUSTOM_FIELDS = {
	"Contact": [
		{
			"fieldname": "custom_telegram_id",
			"fieldtype": "Data",
			"label": "Telegram ID",
			"insert_after": "full_name",
			"description": N_(
				"Used by the Telegram bot to tell which company the sender of an order belongs to."
			),
		},
	],
	"Item": [
		{
			"fieldname": "custom_ten_hay_goi",
			"fieldtype": "Small Text",
			"label": N_("Common Names"),
			"insert_after": "item_name",
			"in_global_search": 1,
			"description": N_(
				"Names customers / suppliers often write on orders and invoices (e.g. Cup, Thùng cup). Separate with commas. The Telegram bot uses them to match item names."
			),
		},
	],
}


def after_migrate():
	fields = {dt: [{**field, "module": MODULE} for field in rows] for dt, rows in CUSTOM_FIELDS.items()}
	create_custom_fields(fields, update=True)
