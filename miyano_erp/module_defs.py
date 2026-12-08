# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Mỗi module trong `modules.txt` phải có Module Def trên site.

Frappe chỉ tự tạo Module Def ở hai chỗ: lúc cài app (`install_app` → `add_module_defs`) và
lúc nạp một DocType của module. Module thêm vào app SAU khi site đã cài, mà không có DocType
nào (Miyano Material Code, Miyano Buying Selling — chỉ có báo cáo, Custom Field, Property
Setter), thì migrate không bao giờ tạo. Hậu quả:

- lưu báo cáo của module (vd. "Vat Tu Chua Co NCC Mac Dinh") báo LinkValidationError vì
  trường `module` trỏ tới Module Def không có;
- Custom Field / Property Setter mà code dựng không gắn được module (`_module()` trả None).

`ensure` chạy ở `before_migrate` — trước patch và trước các `after_migrate` dựng Custom Field.
Chỉ tạo cái còn thiếu; Module Def đã có (kể cả còn ghi app erpnext trên site chạy fork, do
patch `tach_app` chuyển) thì để nguyên.
"""

import frappe

APP = "miyano_erp"


def ensure():
	for module in frappe.get_module_list(APP):
		if frappe.db.exists("Module Def", module):
			continue
		frappe.get_doc({"doctype": "Module Def", "module_name": module, "app_name": APP}).insert(
			ignore_permissions=True, ignore_if_duplicate=True
		)
