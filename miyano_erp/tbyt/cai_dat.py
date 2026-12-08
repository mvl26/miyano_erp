# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Cài miyano_erp lên site đã chạy TBYT trong bản erpnext đã sửa.

Site production có Module Def "TBYT" với `app_name = erpnext` (patch
`erpnext.patches.v15_0.add_tbyt_module_def` của bản erpnext đã sửa). Khi cài app,
`install_app` của Frappe tạo Module Def cho mọi module trong `modules.txt` bằng
`insert` thường, không bỏ qua bản ghi trùng, nên dòng cũ làm `bench install-app
miyano_erp` dừng với `DuplicateEntryError: ('Module Def', 'TBYT')` và hoàn tác cả
lần cài.

Patch `chuyen_module_def_tbyt` không cứu được đường này: `install-app` chỉ đánh dấu
patch của app là đã chạy, không chạy chúng. Patch chỉ có tác dụng với site đã cài
miyano_erp từ trước rồi mới nhận module TBYT qua `bench migrate`.

Cách làm giống Warehouse Operations và Thông báo chuỗi cung ứng: xoá dòng Module
Def cũ để Frappe tạo lại cho miyano_erp. DocType, báo cáo và dữ liệu TBYT giữ
nguyên, vì chúng trỏ tới module bằng tên.
"""

import frappe

MODULE = "TBYT"
APP = "miyano_erp"


def before_install():
	if MODULE in frappe.get_module_list("erpnext"):
		frappe.throw(
			f'Bản erpnext trên bench vẫn còn module "{MODULE}" (erpnext/modules.txt). '
			"Cập nhật erpnext lên bản đã gỡ module TBYT trước, rồi mới cài miyano_erp. "
			"Nếu hai app cùng khai module này thì hook kiểm hồ sơ vật tư chạy hai lần.",
			title="Chưa gỡ module TBYT khỏi erpnext",
		)

	app_cu = frappe.db.get_value("Module Def", MODULE, "app_name")
	if app_cu and app_cu != APP:
		frappe.db.delete("Module Def", {"name": MODULE})
		frappe.clear_cache()
