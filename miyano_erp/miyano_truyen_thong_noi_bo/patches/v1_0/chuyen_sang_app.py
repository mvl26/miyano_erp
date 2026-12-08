# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Nhường chỗ cho bản trong code của module Truyền thông nội bộ, được tạo tay trên site gốc.

Trên site gốc (production), Truyền thông nội bộ KHÔNG nằm trong git: Module Def tạo tay "Truyền
thông nội bộ" (app frappe, cờ `custom`) chứa 8 DocType tạo tay, 3 Number Card, 2 Dashboard Chart,
2 workspace; Web Page /mang-noi-bo không gắn module. Patch:

- tạo Module Def "Miyano Truyen Thong Noi Bo" (app miyano_erp) nếu thiếu — `bench migrate` của Frappe
  v15 không tự tạo;
- DocType: bỏ cờ `custom`, đổi module, để bước đồng bộ nhận JSON của app. Bảng dữ liệu không đổi;
- thẻ số, biểu đồ: thành bản ghi chuẩn (`is_standard`) của module;
- web page, workspace: đổi module;
- người dùng / Module Profile đang chặn module cũ thì chặn cả module mới (`chep_chan_module`), để
  ai không thấy workspace, thẻ số, biểu đồ trước đây vẫn không thấy.

Module Def cũ "Truyền thông nội bộ" được giữ (rỗng): xoá nó là việc riêng của quản trị, không cần
cho module chạy.

Tên module KHÔNG được là "Truyen Thong Noi Bo": database của Frappe dùng collation
`utf8mb4_unicode_ci` (không phân biệt dấu, hoa/thường), nên tên đó và "Truyền thông nội bộ" là CÙNG
một khoá: install-app báo trùng Module Def, còn migrate thì `exists` thấy bản cũ và gán nó sang app.

Chạy ở pre_model_sync (`execute`), và trong `before_install` (`chuyen`, vì install-app không chạy
patch; install-app tự tạo Module Def ngay sau `before_install` và báo trùng nếu đã có, nên
`before_install` không tạo; `chep_chan_module` chạy ở `after_install`, khi Module Def mới đã có).
Chỉ đụng bản ghi chưa thuộc module; chạy lại không đổi gì. Không đổi `modified`: bản trong
database mới bằng hoặc mới hơn file JSON thì bước đồng bộ giữ nguyên bản trong database.
"""

import frappe

MODULE = "Miyano Truyen Thong Noi Bo"
MODULE_CU = "Truyền thông nội bộ"
APP = "miyano_erp"
DOCTYPES = (
	"Internal Announcement Department",
	"Internal Announcement Employee",
	"Internal Announcement Recipient",
	"Internal Announcement",
	"Intranet Post",
	"Intranet Bookmark",
	"Intranet Poll Vote",
	"Intranet Reaction",
)
NUMBER_CARDS = ("Thông báo khẩn", "Phát hành trong tháng này", "Tổng thông báo đã phát hành")
DASHBOARD_CHARTS = ("Thông báo theo loại", "Thông báo phát hành theo tháng")
WEB_PAGES = ("mạng-nội-bộ-miyano",)
WORKSPACES = ("Mạng nội bộ", "Truyền thông nội bộ")


def execute():
	dam_bao_module_def()
	chuyen()
	chep_chan_module()


def chuyen():
	for name in DOCTYPES:
		if frappe.db.get_value("DocType", name, "custom"):
			frappe.db.set_value("DocType", name, {"custom": 0, "module": MODULE}, update_modified=False)
	_chuan_hoa("Number Card", NUMBER_CARDS, {"is_standard": 1})
	_chuan_hoa("Dashboard Chart", DASHBOARD_CHARTS, {"is_standard": 1})
	_chuan_hoa("Web Page", WEB_PAGES, {})
	_chuan_hoa("Workspace", WORKSPACES, {})
	frappe.clear_cache()


def dam_bao_module_def():
	ten = frappe.db.get_value("Module Def", MODULE, "name")
	if ten and ten != MODULE:
		# So khoá theo collation của database: tên khác hẳn trong Python vẫn có thể "bằng" MODULE.
		frappe.throw(f'Module Def "{ten}" trùng khoá với "{MODULE}" trong database; không nhận thay.')
	if ten:
		if frappe.db.get_value("Module Def", MODULE, "app_name") != APP:
			frappe.db.set_value("Module Def", MODULE, "app_name", APP, update_modified=False)
		return
	doc = frappe.new_doc("Module Def")
	doc.module_name = MODULE
	doc.app_name = APP
	doc.insert(ignore_permissions=True)


def chep_chan_module():
	"""Dòng "chặn module" (Block Module) của module cũ -> thêm dòng tương ứng cho module mới.

	Frappe ẩn workspace, thẻ số, biểu đồ theo module bị chặn của người dùng (và của Module Profile,
	Frappe chép sang người dùng khi lưu hồ sơ). Không chép thì người đang bị chặn "Truyền thông
	nội bộ" sẽ thấy hai workspace sau khi lên app.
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
