"""Nhãn / mô tả các Custom Field do patch kho tạo (Vị trí lấy, Phân bổ vị trí, Thông số in trên tem, Quản lý theo
vị trí, Số gọi, Ô đã in trên tem, Số lô; Quotation "phulucthongso") đổi sang chuỗi gốc tiếng Anh (bản Việt ở translations/vi.csv). Patch cũ đã
chạy nên sửa patch cũ không đổi được CSDL. Chỉ đổi khi giá trị trên site còn đúng chữ cũ (ai đã sửa tay thì giữ)."""

import frappe

DOI = (
	("Delivery Note Item", "custom_vi_tri_lay", "label", "Vị trí lấy", "Pick Location"),
	(
		"Delivery Note Item",
		"custom_vi_tri_lay",
		"description",
		"Ô đã lấy hàng (mã in trên tem ô × số lượng theo đơn vị tồn kho).",
		"Bins picked from (bin label code × quantity in stock UOM).",
	),
	("Delivery Note", "custom_phan_bo_vi_tri", "label", "Phân bổ vị trí", "Location Allocation"),
	(
		"Delivery Note",
		"custom_phan_bo_vi_tri",
		"description",
		"Ô đã lấy hàng, do trang Lấy hàng (PDA) ghi. Trống = hệ tự chọn ô theo hạn dùng.",
		"Bins picked from, written by the Picking page (PDA). Empty = the system picks bins by expiry date.",
	),
	("Item", "custom_thong_so_tem", "label", "Thông số in trên tem", "Label Print Specs"),
	(
		"Item",
		"custom_thong_so_tem",
		"description",
		"Ô F4 nhãn lô, ví dụ '7Fr – Loop 10cm – HD 200cm'. Tối đa 60 ký tự.",
		"Cell F4 of the batch label, e.g. '7Fr – Loop 10cm – HD 200cm'. Max 60 characters.",
	),
	("Warehouse", "custom_quan_ly_vi_tri", "label", "Quản lý theo vị trí", "Location Management"),
	(
		"Warehouse",
		"custom_quan_ly_vi_tri",
		"description",
		"Chỉ đặt qua 'Warehouse Location Setup'. Không sửa tay.",
		"Set only via 'Warehouse Location Setup'. Do not edit by hand.",
	),
	("Batch", "custom_so_goi", "label", "Số gọi", "Call Number"),
	(
		"Batch",
		"custom_so_goi",
		"description",
		"Số phiếu nhập (phần số cuối, VD MAT-PRE-2026-00027 → 00027) in to trên nhãn để gọi nhanh. Chỉ 'Batch Entry' đặt.",
		"Receipt number (last digits, e.g. MAT-PRE-2026-00027 → 00027), printed large on the label for quick calling. Set only by 'Batch Entry'.",
	),
	("Batch", "custom_o_in_tem", "label", "Ô đã in trên tem", "Bin Printed on Label"),
	(
		"Batch",
		"custom_o_in_tem",
		"description",
		"Ô đã in lên nhãn đang dán trên hàng. Gợi ý xếp sẽ ưu tiên ô này.",
		"Bin printed on the label stuck on the goods. Put-away suggestions prefer this bin.",
	),
	("Batch", "custom_so_lo", "label", "Số lô", "Batch No"),
	(
		"Batch",
		"custom_so_lo",
		"description",
		"Số lô in trên bao bì nhà cung cấp. Có thể trùng giữa các mặt hàng — mã lô (tên bản ghi) mới là khoá.",
		"Batch number printed on the supplier's packaging. It may repeat across items — the batch code (record name) is the key.",
	),
	("Quotation", "custom_phulucthongso", "label", "phulucthongso", "Specification Appendix"),
)


def execute():
	doctype_doi = set()
	for doctype, fieldname, thuoc_tinh, cu, moi in DOI:
		ten = frappe.db.get_value("Custom Field", {"dt": doctype, "fieldname": fieldname})
		if ten and frappe.db.get_value("Custom Field", ten, thuoc_tinh) == cu:
			frappe.db.set_value("Custom Field", ten, thuoc_tinh, moi, update_modified=False)
			doctype_doi.add(doctype)
	for doctype in doctype_doi:
		frappe.clear_cache(doctype=doctype)
