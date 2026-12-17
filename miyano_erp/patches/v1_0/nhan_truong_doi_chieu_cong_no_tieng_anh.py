"""Nhãn trường đối chiếu công nợ trên Khách hàng / NCC đổi sang chuỗi gốc tiếng Anh (bản Việt ở
translations/vi.csv). Module không có after_migrate nên cập nhật Custom Field bằng patch."""

from frappe.custom.doctype.custom_field.custom_field import create_custom_fields


def execute():
	from miyano_erp.miyano_debt_reconciliation.setup import CUSTOM_FIELDS

	create_custom_fields(CUSTOM_FIELDS, update=True)
