from miyano_erp.miyano_material_code import erpnext_has_rule, setup
from miyano_erp.miyano_material_code.item_code_rule import backfill_default_supplier_rows


def execute():
	"""Đánh dấu NCC mặc định cho Item có từ trước (kế hoạch sinh mã vật tư, mục 8).

	Patch chạy trước `after_migrate` nên dựng field trước (`is_default`,
	`supplier_part_no_key` trên Item Supplier). Site còn chạy erpnext của fork thì patch
	cùng tên bên erpnext đã làm việc này.

	Không đổi mã Item nào. Item không tự xác định được thì để nguyên; báo cáo
	"Vat Tu Chua Co NCC Mac Dinh" liệt kê chúng để xử lý tay.
	"""
	if erpnext_has_rule():
		return
	setup.after_migrate()
	unresolved = backfill_default_supplier_rows()
	if unresolved:
		print(
			f"{len(unresolved)} Item chưa xác định được NCC mặc định — xem báo cáo Vat Tu Chua Co NCC Mac Dinh"
		)
