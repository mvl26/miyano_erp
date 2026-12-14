# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Field và thuộc tính mà quy tắc sinh mã vật tư cần trên DocType của erpnext.

Bên fork mvl26 các field này nằm thẳng trong JSON của Item Group, Brand, Item, Item
Supplier, Stock Settings; ở đây là Custom Field và Property Setter. Chạy được nhiều lần.

Site còn chạy erpnext của fork thì các field đó đã là field chuẩn: không dựng gì
(`erpnext_has_rule`). Tạo Custom Field trùng tên field chuẩn thì Frappe chặn, migrate hỏng.

Custom Field và Property Setter gắn module "Miyano Material Code" (Module Def do
`miyano_erp.module_defs.ensure` dựng ở before_migrate). Bản ghi dựng trước đó không có module:
`create_custom_fields(update=True)` và Property Setter dựng lại mỗi lần migrate tự gắn bù.
"""

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

from miyano_erp.miyano_material_code import erpnext_has_rule
from miyano_erp.miyano_material_code.item_code_rule import RULE_MODE

MODULE = "Miyano Material Code"

_RULE_MODE_EVAL = f'eval:frappe.defaults.get_default("item_naming_by")=="{RULE_MODE}"'

CUSTOM_FIELDS = {
	"Item Group": [
		{
			"fieldname": "item_group_code",
			"fieldtype": "Data",
			"label": "Mã nhóm (Item Group Code)",
			"insert_after": "item_group_name",
			"description": "Phần thứ nhất của mã vật tư, tách khỏi tên nhóm. Chỉ gồm chữ không dấu và số, giữ nguyên hoa/thường. Tối đa 3 ký tự; nhập dài hơn thì hệ thống lấy 3 ký tự đầu. Đã lưu thì không sửa được.",
			"in_list_view": 1,
			"unique": 1,
			"mandatory_depends_on": _RULE_MODE_EVAL,
		},
	],
	"Brand": [
		{
			"fieldname": "brand_code",
			"fieldtype": "Data",
			"label": "Mã thương hiệu (Brand Code)",
			"insert_after": "brand",
			"description": "Phần thứ hai của mã vật tư, tách khỏi tên thương hiệu. Chỉ gồm chữ không dấu và số, giữ nguyên hoa/thường. Tối đa 6 ký tự; nhập dài hơn thì hệ thống lấy 6 ký tự đầu. Đã lưu thì không sửa được.",
			"allow_in_quick_entry": 1,
			"in_list_view": 1,
			"unique": 1,
			"mandatory_depends_on": _RULE_MODE_EVAL,
		},
	],
	"Item": [
		{
			"fieldname": "item_code_by_rule",
			"fieldtype": "Check",
			"label": "Mã sinh theo quy tắc (Code By Rule)",
			"insert_after": "item_code",
			"description": "Mã do quy tắc mã vật tư sinh ra và tự đổi theo nhóm hàng, thương hiệu, mã hàng NCC. Hệ thống tự đặt.",
			"default": "0",
			"hidden": 1,
			"read_only": 1,
			"no_copy": 1,
		},
	],
	"Item Supplier": [
		{
			"fieldname": "is_default",
			"fieldtype": "Check",
			"label": "NCC mặc định (Default Supplier)",
			"insert_after": "supplier_part_no",
			"description": "Mã hàng của nhà cung cấp này được ghép vào mã vật tư. Mỗi vật tư chỉ một dòng.",
			"default": "0",
			"in_list_view": 1,
		},
		{
			"fieldname": "supplier_part_no_key",
			"fieldtype": "Data",
			"label": "Khóa so khớp mã hàng NCC",
			"insert_after": "is_default",
			"hidden": 1,
			"read_only": 1,
			"no_copy": 1,
			"print_hide": 1,
			"search_index": 1,
		},
	],
	"Stock Settings": [
		{
			"fieldname": "item_rename_role",
			"fieldtype": "Link",
			"label": "Vai trò được đổi mã vật tư (Item Rename Role)",
			"options": "Role",
			"insert_after": "item_naming_by",
			"description": "Ngoài System Manager, chỉ vai trò này được đổi tên hoặc gộp mã vật tư thuộc quy tắc, và sửa Mã nhóm, Mã thương hiệu đã lưu (việc này đổi mã mọi vật tư liên quan).",
			"depends_on": f'eval:doc.item_naming_by=="{RULE_MODE}"',
		},
	],
}


def after_migrate():
	if erpnext_has_rule():
		return
	module = _module()
	create_custom_fields(
		{dt: [dict(df, module=module) for df in fields] for dt, fields in CUSTOM_FIELDS.items()},
		update=True,
	)
	_make_property_setters()


def _make_property_setters():
	# Chế độ đặt tên thứ ba của Stock Settings.
	options = frappe.get_meta("Stock Settings").get_field("item_naming_by").options or ""
	choices = options.split("\n")
	if RULE_MODE not in choices:
		choices.append(RULE_MODE)
	# Ghi lại cả khi đã có lựa chọn: bản ghi dựng trước khi có Module Def thì nhận module.
	_property("Stock Settings", "item_naming_by", "options", "\n".join(choices), "Text")

	# Tìm nhóm hàng, thương hiệu theo mã.
	_property("Item Group", None, "search_fields", "parent_item_group,item_group_code", "Data")
	_property("Brand", None, "search_fields", "brand_code", "Data")

	# Hộp thoại tạo nhanh vật tư không có bảng Supplier Items, mà mã vật tư ghép từ đó.
	_property("Item", None, "quick_entry", 0, "Check")

	# `Item.item_code` không bắt nhập: dựng ở `events.stock_settings_validate` khi chọn chế độ
	# quy tắc, nên ở đây chỉ gắn module cho bản ghi đã có.
	module = _module()
	if module:
		frappe.db.set_value(
			"Property Setter",
			{"doc_type": "Item", "field_name": "item_code", "property": "reqd", "module": ["is", "not set"]},
			"module",
			module,
			update_modified=False,
		)


def _module():
	return MODULE if frappe.db.exists("Module Def", MODULE) else None


def _property(doctype, fieldname, prop, value, property_type):
	"""Như `make_property_setter` của Frappe (thay bản ghi cũ cùng thuộc tính), nhưng gắn module."""
	ps = frappe.get_doc(
		{
			"doctype": "Property Setter",
			"doctype_or_field": "DocField" if fieldname else "DocType",
			"doc_type": doctype,
			"field_name": fieldname,
			"property": prop,
			"value": value,
			"property_type": property_type,
			"is_system_generated": 1,
			"module": _module(),
		}
	)
	ps.flags.ignore_permissions = True
	ps.flags.validate_fields_for_doctype = False
	ps.insert()
	return ps
