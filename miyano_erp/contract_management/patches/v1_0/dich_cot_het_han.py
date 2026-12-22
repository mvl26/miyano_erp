# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Cột "Hết hạn" trong bảng của khối "Dashboard quản trị hợp đồng" và "Block list contract" là ngày hết
hạn, nhưng dùng chung chuỗi với trạng thái "Hết hạn" nên tiếng Nhật ra 期限切れ (đã hết hạn). Tiêu đề cột
"Blanket Order" chưa qua __() nên người dùng tiếng Nhật thấy chữ tiếng Anh.

Áp bản sửa lên script đang có trên site (bản patch `dich_khoi_html` đã đặt). `gieo_khoi_html` không đụng
khối đã có, nên không có patch này thì site cũ giữ script cũ. Script đã khác bản cũ (ai đó đã sửa) thì để
nguyên và in ra để người triển khai xem.
"""

import frappe

from miyano_erp.contract_management import setup


def execute():
	for ten in setup._SUA_COT_HET_HAN:
		if not frappe.db.exists("Custom HTML Block", ten):
			continue
		script = frappe.db.get_value("Custom HTML Block", ten, "script") or ""
		moi = setup.sua_script_cot_het_han(ten, script)
		if moi is not None:
			frappe.db.set_value("Custom HTML Block", ten, "script", moi, update_modified=False)
		elif setup._COT_HET_HAN not in script:
			print(
				f"dich_cot_het_han: khối {ten!r} khác bản cũ nên KHÔNG sửa. "
				"Đối chiếu với miyano_erp/contract_management/du_lieu/custom_html_block.json."
			)
