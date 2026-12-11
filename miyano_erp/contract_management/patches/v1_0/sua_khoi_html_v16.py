# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Khối "Dashboard quản trị hợp đồng" đã có trên site cộng tiền hoá đơn bằng `sum(...)` dạng chuỗi
trong `fields`. frappe v16 chặn cách viết đó, nên workspace "Hợp đồng" hiện popup lỗi (ERP-07,
`docs/loi-v16-miyano-erp.md`).

Áp bản sửa (chạy cả v15 lẫn v16) lên script đang có trên site. `gieo_khoi_html` không đụng khối đã
có, nên không có patch này thì site cũ giữ script lỗi. Script đã khác bản gốc (ai đó đã sửa) thì
để nguyên và in ra để người triển khai xem.
"""

import frappe

from miyano_erp.contract_management import setup


def execute():
	ten = setup.KHOI_HTML_TONG_HOA_DON
	if not frappe.db.exists("Custom HTML Block", ten):
		return
	script = frappe.db.get_value("Custom HTML Block", ten, "script") or ""
	moi = setup.sua_script_khoi_html_v16(script)
	if moi is not None:
		frappe.db.set_value("Custom HTML Block", ten, "script", moi, update_modified=False)
	elif "sum(base_grand_total) as g" in script:
		print(
			f"sua_khoi_html_v16: khối {ten!r} khác bản gốc nên KHÔNG sửa. "
			"Đối chiếu với miyano_erp/contract_management/du_lieu/custom_html_block.json."
		)
