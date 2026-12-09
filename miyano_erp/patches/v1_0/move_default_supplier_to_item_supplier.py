from miyano_erp.miyano_material_code import erpnext_has_rule
from miyano_erp.miyano_material_code.default_supplier import migrate_default_suppliers


def execute():
	"""NCC mặc định của vật tư chuyển từ Item Defaults sang dòng tích mặc định ở Supplier Items.

	Chạy sau `mark_default_item_supplier` (cần field `is_default`). Site còn chạy erpnext
	của fork thì patch cùng tên bên erpnext đã làm việc này. Site đã chuyển rồi thì cột
	cũ đã trống: không làm gì.
	"""
	if erpnext_has_rule():
		return
	disagreeing = migrate_default_suppliers()
	if disagreeing:
		print(
			f"{len(disagreeing)} vật tư khai NCC mặc định khác nhau theo công ty — xem bình luận trên vật tư"
		)
