# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Giữ cấu trúc mà module Warehouse Operations cần trên các DocType của ERPNext.

Khi module còn nằm trong bản erpnext đã sửa, custom field và unique index được tạo
bằng patch (`erpnext.warehouse_operations.patches.v1_0.*`). Site đang chạy đã chạy
các patch đó dưới tên cũ, nên chúng KHÔNG được khai lại trong `patches.txt` của
miyano_erp: khai lại là chạy lại cả patch chuyển dữ liệu cũ.

Thay vào đó `after_migrate` (hooks.py) gọi hàm dưới đây ở mọi lần migrate:

- Mỗi patch cấu trúc chỉ chạy khi custom field ĐÁNH DẤU của nó chưa có. Site đã
  có đủ field thì không ghi gì — kể cả Property Setter người dùng đã chỉnh.
- Site thiếu field (site cài mới, hoặc site chưa nhận các patch cuối của nhánh
  kho) thì được tạo bù.
- Lần đầu module xuất hiện trên một site, chọn lô theo hạn dùng (FEFO) như patch
  `chon_lo_theo_han_dung` đã làm trên site đang chạy. Site đã có module thì không
  đụng tới Stock Settings.

`bench install-app miyano_erp` không chạy patch và không gọi `after_migrate`, nên
hai hook cài đặt dưới đây lo phần đó:

- `before_install`: site đã từng chạy module trong erpnext thì Module Def
  "Warehouse Operations" đang thuộc app erpnext, và Frappe sẽ báo trùng khi tạo
  Module Def cho miyano_erp. Xoá đúng dòng Module Def đó để Frappe tạo lại;
  DocType và dữ liệu không bị đụng tới.
- `after_install`: dựng cấu trúc ngay, không phải chờ lần migrate đầu tiên.

Cả lúc cài lẫn lúc migrate đều DỪNG nếu erpnext trên bench vẫn còn khai module
này: hai app cùng khai thì mọi hook chạy hai lần, sổ vị trí bị ghi đôi.
"""

import frappe

MODULE = "Warehouse Operations"
APP = "miyano_erp"
PATCHES = "miyano_erp.warehouse_operations.patches.v1_0"

# (DocType, custom field đánh dấu, patch tạo ra nó) — theo đúng thứ tự patch gốc.
CAU_TRUC = (
	("Warehouse", "custom_quan_ly_vi_tri", "them_co_quan_ly_vi_tri"),
	("Batch", "custom_o_in_tem", "them_so_goi_va_o_in_tem"),
	("Item", "custom_thong_so_tem", "them_thong_so_tem_cho_item"),
	("Delivery Note", "custom_phan_bo_vi_tri", "them_phan_bo_vi_tri"),
	("Delivery Note Item", "custom_vi_tri_lay", "them_cot_vi_tri_lay"),
	("Batch", "custom_so_lo", "them_so_lo_ncc"),
)


def _chay(ten_patch: str):
	frappe.get_attr(f"{PATCHES}.{ten_patch}.execute")()


def _co_field(doctype: str, fieldname: str) -> bool:
	return bool(frappe.db.exists("Custom Field", {"dt": doctype, "fieldname": fieldname}))


def kiem_erpnext_da_go_module():
	"""Dừng nếu bản erpnext trên bench vẫn còn khai module "Warehouse Operations"."""
	if MODULE in frappe.get_module_list("erpnext"):
		frappe.throw(
			f'Bản erpnext trên bench vẫn còn module "{MODULE}" (erpnext/modules.txt). '
			"Cập nhật erpnext lên bản đã gỡ module kho trước, rồi mới cài hoặc migrate "
			"miyano_erp. Nếu hai app cùng khai module này thì mọi hook chạy hai lần và "
			"sổ vị trí bị ghi đôi.",
			title="Chưa gỡ module kho khỏi erpnext",
		)


def before_install():
	kiem_erpnext_da_go_module()

	app_cu = frappe.db.get_value("Module Def", MODULE, "app_name")
	if app_cu and app_cu != APP:
		frappe.db.delete("Module Def", {"name": MODULE})
		frappe.clear_cache()


def after_install():
	after_migrate()


def after_migrate():
	kiem_erpnext_da_go_module()

	lan_dau = not _co_field(*CAU_TRUC[0][:2])

	for doctype, fieldname, ten_patch in CAU_TRUC:
		if not _co_field(doctype, fieldname):
			_chay(ten_patch)

	# Tự kiểm ràng buộc đã có hay chưa, và chỉ sửa mô tả của field do module tạo.
	_chay("them_unique_location_balance")
	_chay("so_goi_theo_phieu_nhap")

	if lan_dau:
		_chay("chon_lo_theo_han_dung")
