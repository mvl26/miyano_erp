# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Móc `doc_events` của quy tắc sinh mã vật tư (khai trong hooks.py).

Bên fork mvl26 các lời gọi này nằm thẳng trong controller của erpnext (`Item.autoname`,
`Item.validate`, `Brand.validate`...). Ở đây erpnext giữ nguyên, nên:

- Sinh mã ở `before_naming` thay cho `autoname`: `Item.autoname` của erpnext đặt
  `name = item_code`, chỉ cần điền `item_code` trước đó.
- Các bước khác chạy SAU method cùng tên của controller — đúng chỗ fork đặt chúng
  (cuối `validate`, cuối `on_update`), trừ `ItemGroup.before_rename` / `after_rename`
  vốn cũng gọi `super()` trước.

Site còn chạy erpnext của fork thì erpnext đã tự chạy quy tắc: mọi móc ở đây đứng ngoài
(`is_active`), không thì mỗi lần lưu chạy quy tắc hai lần.
"""

from frappe import _

from miyano_erp.miyano_material_code import is_active, item_code_rule
from miyano_erp.miyano_material_code.default_supplier import take_default_supplier_from_item_defaults


def item_before_naming(doc, method=None):
	if is_active() and item_code_rule.applies_to(doc):
		item_code_rule.set_item_code(doc)


def item_validate(doc, method=None):
	if is_active():
		# NCC mặc định chỉ khai ở Supplier Items (V1.7): giá trị còn tới qua ô cũ của Item
		# Defaults (Data Import, API, Nhóm hàng) được chuyển sang trước khi ghép mã.
		take_default_supplier_from_item_defaults(doc)
		item_code_rule.validate_item(doc)


def item_on_update(doc, method=None):
	# Để sau cùng: từ đây bản ghi mang mã mới.
	if is_active():
		item_code_rule.apply_code_change(doc)


def item_before_rename(doc, method=None, old=None, new=None, merge=False):
	if is_active():
		item_code_rule.guard_rename(doc)


def item_after_rename(doc, method=None, old=None, new=None, merge=False):
	if is_active():
		item_code_rule.after_item_rename(new, merge)


def item_group_validate(doc, method=None):
	if is_active():
		_validate_component(
			doc, "item_group_code", _("Mã nhóm (Item Group Code)"), item_code_rule.GROUP_CODE_LENGTH
		)
		item_code_rule.guard_item_group_code(doc)


def brand_validate(doc, method=None):
	if is_active():
		_validate_component(
			doc, "brand_code", _("Mã thương hiệu (Brand Code)"), item_code_rule.BRAND_CODE_LENGTH
		)
		item_code_rule.guard_brand_code(doc)


def _validate_component(doc, fieldname, label, max_length):
	item_code_rule.validate_component_code(doc, fieldname, label, max_length)
	item_code_rule.require_component_code(doc, fieldname, label)


def master_on_update(doc, method=None):
	"""`on_update` của Item Group và Brand: đổi mã các vật tư đã lên kế hoạch lúc validate."""
	if is_active():
		item_code_rule.apply_cascade(doc)


def item_group_before_rename(doc, method=None, old=None, new=None, merge=False):
	if is_active():
		item_code_rule.guard_item_group_merge(old, new, merge)


def brand_before_rename(doc, method=None, old=None, new=None, merge=False):
	if is_active():
		item_code_rule.guard_brand_merge(old, new, merge)


def master_after_rename(doc, method=None, old=None, new=None, merge=False):
	"""`after_rename` của Item Group và Brand."""
	if is_active():
		item_code_rule.apply_merge_cascade(merge)


def item_manufacturer_validate(doc, method=None):
	if is_active():
		item_code_rule.warn_duplicate_manufacturer_part_no(doc)


def stock_settings_validate(doc, method=None):
	"""Chạy sau `StockSettings.validate`, nơi erpnext đặt lại `reqd` của `Item.item_code`.

	Mã do hệ thống sinh nên không bắt nhập, nhưng vẫn hiện: vật tư ngoài phạm vi quy
	tắc (dịch vụ, tài sản) vẫn gõ mã tay ở chính ô này.
	"""
	if not is_active() or doc.get("item_naming_by") != item_code_rule.RULE_MODE:
		return
	from miyano_erp.miyano_material_code.setup import _property

	_property("Item", "item_code", "reqd", 0, "Check")


def bootinfo(bootinfo):
	"""JS của module chỉ chạy khi chính miyano_erp chạy quy tắc (xem `is_active`)."""
	bootinfo.miyano_material_code = is_active()
