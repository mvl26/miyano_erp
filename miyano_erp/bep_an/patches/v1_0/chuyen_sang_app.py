# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Nhường chỗ cho bản trong code của module Bếp ăn, được tạo tay trên site gốc.

Trên site gốc (production), Bếp ăn KHÔNG nằm trong git: 6 DocType tạo tay (module HR, cờ
`custom`), 3 Query Report, 6 Number Card, 1 Dashboard Chart, Web Form "báo-ăn-trưa", Web Page
/bep-an và workspace "Bếp ăn". Patch:

- tạo Module Def "Bep An" (app miyano_erp) nếu thiếu — `bench migrate` của Frappe v15 không tự tạo;
- DocType: bỏ cờ `custom`, đổi module, để bước đồng bộ nhận JSON của app. Bảng dữ liệu không đổi;
- báo cáo, thẻ số, biểu đồ, web form: thành bản ghi chuẩn (`is_standard`) của module;
- web page, workspace: đổi module.

Chạy ở pre_model_sync (`execute`), và trong `before_install` (`chuyen`, vì install-app không chạy
patch; install-app tự tạo Module Def ngay sau `before_install` và báo trùng nếu đã có, nên
`before_install` không tạo). Chỉ đụng bản ghi chưa thuộc module; chạy lại không đổi gì. Không đổi `modified`: bản trong database mới bằng
hoặc mới hơn file JSON thì bước đồng bộ giữ nguyên bản trong database.
"""

import frappe

MODULE = "Bep An"
APP = "miyano_erp"
DOCTYPES = (
	"Daily Lunch Count Item",
	"Lunch Fund Excluded Employee",
	"Daily Lunch Count",
	"Lunch Adjustment",
	"Lunch Fund Entry",
	"Lunch Settings",
)
REPORTS = ("Sổ quỹ bếp ăn", "Suất ăn hôm nay", "Thống kê suất ăn trưa theo tháng")
NUMBER_CARDS = (
	"Chi quỹ tháng này",
	"Tồn quỹ bếp ăn",
	"Chi thực tế tháng này",
	"Định mức chi tháng này",
	"Điều chỉnh báo hôm nay",
	"Suất ăn hôm nay",
)
DASHBOARD_CHARTS = ("Suất ăn theo ngày",)
WEB_FORMS = ("báo-ăn-trưa",)
WEB_PAGES = ("bếp-ăn",)
WORKSPACES = ("Bếp ăn",)


def execute():
	dam_bao_module_def()
	chuyen()


def chuyen():
	for name in DOCTYPES:
		if frappe.db.get_value("DocType", name, "custom"):
			frappe.db.set_value("DocType", name, {"custom": 0, "module": MODULE}, update_modified=False)
	_chuan_hoa("Report", REPORTS, {"is_standard": "Yes"})
	_chuan_hoa("Number Card", NUMBER_CARDS, {"is_standard": 1})
	_chuan_hoa("Dashboard Chart", DASHBOARD_CHARTS, {"is_standard": 1})
	_chuan_hoa("Web Form", WEB_FORMS, {"is_standard": 1})
	_chuan_hoa("Web Page", WEB_PAGES, {})
	_chuan_hoa("Workspace", WORKSPACES, {})
	frappe.clear_cache()


def dam_bao_module_def():
	if frappe.db.exists("Module Def", MODULE):
		if frappe.db.get_value("Module Def", MODULE, "app_name") != APP:
			frappe.db.set_value("Module Def", MODULE, "app_name", APP, update_modified=False)
		return
	doc = frappe.new_doc("Module Def")
	doc.module_name = MODULE
	doc.app_name = APP
	doc.insert(ignore_permissions=True)


def _chuan_hoa(doctype, names, gia_tri):
	for name in names:
		if not frappe.db.exists(doctype, name):
			continue
		if frappe.db.get_value(doctype, name, "module") == MODULE:
			continue
		frappe.db.set_value(doctype, name, {"module": MODULE, **gia_tri}, update_modified=False)
