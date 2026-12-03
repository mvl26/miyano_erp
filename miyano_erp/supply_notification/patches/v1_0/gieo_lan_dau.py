# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Gieo dữ liệu mặc định của thông báo chuỗi cung ứng cho site CHƯA TỪNG có module.

Ba đường đưa module vào một site, mỗi đường gieo đúng một lần:

- Tạo công ty đầu tiên: `Company.on_update` (hooks.py).
- `bench install-app miyano_erp` trên site đã có công ty: `setup.after_install`.
- `bench migrate` trên site đã cài miyano_erp từ trước khi có module: patch này.

Site đã chạy module trong bản erpnext đã sửa thì KHÔNG gieo lại: nhật ký patch của site
còn dòng gieo cũ của erpnext, và người dùng có thể đã sửa hay xoá điểm, mẫu câu (quyết
định 10/11/2026). Site đã có điểm thông báo nào đó cũng bỏ qua.
"""

import frappe

from miyano_erp.supply_notification import setup

PATCH_GIEO_CU = (
	"erpnext.patches.v15_0.seed_supply_notification_points",
	"erpnext.patches.v15_0.migrate_supply_notification_v2",
)


def execute():
	if frappe.db.exists("Patch Log", {"patch": ("in", PATCH_GIEO_CU)}):
		return
	if frappe.db.count(setup.POINT_DOCTYPE):
		return
	if not setup.default_company():
		return
	setup.setup_supply_notification()
