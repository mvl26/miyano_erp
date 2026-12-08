# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Nhường chỗ cho bản trong code của module Bếp ăn, được tạo tay trên site gốc.

Trên site gốc (production), Bếp ăn KHÔNG nằm trong git: 6 DocType tạo tay (module HR, cờ
`custom`), 3 Query Report, 6 Number Card, 1 Dashboard Chart, Web Form "báo-ăn-trưa", Web Page
/bep-an và workspace "Bếp ăn". Patch:

- tạo Module Def "Bep An" (app miyano_erp) nếu thiếu — `bench migrate` của Frappe v15 không tự tạo;
- DocType: bỏ cờ `custom`, đổi module, để bước đồng bộ nhận JSON của app. Bảng dữ liệu không đổi;
- báo cáo, thẻ số, biểu đồ, web form: thành bản ghi chuẩn (`is_standard`) của module;
- web page, workspace: đổi module;
- người dùng / Module Profile đang chặn module HR thì chặn cả module mới (`chep_chan_module`): trên
  site gốc, chặn HR là ẩn luôn workspace, thẻ số, biểu đồ Bếp ăn; không chép thì sau khi lên app
  họ thấy chúng. Site gốc (04/12/2026) có 4 Module Profile chặn HR: "User project", "MVL PDA",
  "Sale-Classic-crmOnly", "Customer".

Chạy ở pre_model_sync (`execute`), và trong `before_install` (`chuyen`, vì install-app không chạy
patch; install-app tự tạo Module Def ngay sau `before_install` và báo trùng nếu đã có, nên
`before_install` không tạo; `chep_chan_module` chạy ở `after_install`, khi Module Def mới đã có). Chỉ đụng bản ghi chưa thuộc module; chạy lại không đổi gì. Không đổi `modified`: bản trong database mới bằng
hoặc mới hơn file JSON thì bước đồng bộ giữ nguyên bản trong database.
"""

import frappe

MODULE = "Bep An"
# Module của các bản ghi Bếp ăn trên site gốc.
MODULE_CU = "HR"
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
	chep_chan_module()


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


def chep_chan_module():
	"""Dòng "chặn module" (Block Module) của HR -> thêm dòng tương ứng cho module Bep An.

	Frappe ẩn workspace (thanh bên), thẻ số, biểu đồ theo module bị chặn của người dùng (Module
	Profile được Frappe chép sang người dùng khi lưu hồ sơ). Ghi thẳng dòng con, không lưu người
	dùng / hồ sơ: lưu Module Profile sẽ ghi đè danh sách chặn riêng của từng người.
	"""
	if not frappe.db.exists("Module Def", MODULE):
		return
	co_roi = {
		(r.parenttype, r.parent)
		for r in frappe.get_all("Block Module", filters={"module": MODULE}, fields=["parenttype", "parent"])
	}
	for r in frappe.get_all(
		"Block Module",
		filters={"module": MODULE_CU},
		fields=["parenttype", "parent", "parentfield"],
		order_by="parenttype, parent",
	):
		if (r.parenttype, r.parent) in co_roi:
			continue
		dong = frappe.new_doc("Block Module")
		dong.update(
			{"parenttype": r.parenttype, "parent": r.parent, "parentfield": r.parentfield, "module": MODULE}
		)
		dong.idx = frappe.db.count("Block Module", {"parenttype": r.parenttype, "parent": r.parent}) + 1
		dong.db_insert()
		co_roi.add((r.parenttype, r.parent))
		# Thanh bên đọc người dùng qua get_cached_doc: xoá bản đệm để dòng mới có hiệu lực ngay.
		frappe.clear_document_cache(r.parenttype, r.parent)
		if r.parenttype == "User":
			frappe.clear_cache(user=r.parent)


def _chuan_hoa(doctype, names, gia_tri):
	for name in names:
		if not frappe.db.exists(doctype, name):
			continue
		if frappe.db.get_value(doctype, name, "module") == MODULE:
			continue
		frappe.db.set_value(doctype, name, {"module": MODULE, **gia_tri}, update_modified=False)
