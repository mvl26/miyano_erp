"""Thêm `Batch.custom_so_goi` và `Batch.custom_o_in_tem` (spec khối C §4.2).

Cả hai READ-ONLY có chủ đích, cùng lý do như `custom_quan_ly_vi_tri`: chúng là
KẾT QUẢ của một thao tác chứ không phải thứ để khai.

`custom_so_goi` là số người ta đọc cho nhau qua kho ("lấy giúp lô ba tám năm
sáu"). Sửa tay được nghĩa là hai lô có thể mang cùng một số gọi, và khi ấy câu
nói trong kho trỏ vào hai thùng hàng khác nhau.

`custom_o_in_tem` ghi lại MỘT SỰ KIỆN LỊCH SỬ: một tờ giấy đã in ra và đang dán
trên thùng hàng. Sửa nó không làm đổi tờ giấy đó — chỉ làm hệ thống nói khác
với vật thể.
"""

from frappe.custom.doctype.custom_field.custom_field import create_custom_field


def execute():
	create_custom_field(
		"Batch",
		{
			"fieldname": "custom_so_goi",
			"label": "Call Number",
			"fieldtype": "Data",
			"read_only": 1,
			"insert_after": "reference_name",
			"description": "Receipt number (last digits, e.g. MAT-PRE-2026-00027 → 00027), printed large on the label for quick calling. Set only by 'Batch Entry'.",
		},
	)
	create_custom_field(
		"Batch",
		{
			"fieldname": "custom_o_in_tem",
			"label": "Bin Printed on Label",
			"fieldtype": "Link",
			"options": "Storage Location",
			"read_only": 1,
			"insert_after": "custom_so_goi",
			"description": "Bin printed on the label stuck on the goods. Put-away suggestions prefer this bin.",
		},
	)
