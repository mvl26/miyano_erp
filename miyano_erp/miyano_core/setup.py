# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Dựng trên ERPNext gốc phần bản erpnext đã sửa ghi thẳng vào lõi mà không thuộc module
nghiệp vụ nào.

Nguồn đều lấy từ bản erpnext đã sửa (commit 95890ea), không viết tay:

- `du_lieu/tuy_bien.json` — trường và thuộc tính bản đã sửa ghi thẳng vào DocType JSON:
  4 trường (mã vạch Batch, Warehouse; mô tả tham số mẫu phản hồi chất lượng) và 35 Property
  Setter (nhãn tiếng Việt Project/Task/Timesheet, Task bắt buộc mô tả, Lead, Share Balance
  tiền tệ...). Phần Employee (4 trường, 2 Property Setter) đã chuyển sang app `miyano_hrm`
  (`seed_data/hr_customizations.json`)
- Thư mục `dashboard_chart/` — biểu đồ "Project Summary", Frappe tự đồng bộ khi migrate (so
  `modified`). Tệp giữ `modified` của bản đã sửa nên site đang chạy không bị ghi đè;
  `tests/test_dong_bo.py` canh khi ERPNext gốc ra bản mới hơn.

Workspace (kể cả bỏ "ERPNext Settings" / "ERPNext Integrations", Support ẩn) và báo cáo "Today
task" KHÔNG ở đây: module Miyano Workspace / Miyano Reports gieo chúng theo bản xuất site chính
04/12/2026, mới hơn bản đã sửa (site chính giữ "Selling" đang hiện, "Bán hàng" đang ẩn).

`dam_bao_cau_truc` chạy khi cài app và mỗi lần migrate, CHỈ TẠO CÁI CÒN THIẾU; cái đã có
(kể cả do người dùng chỉnh qua Customize Form) thì không ghi đè.
"""

import json
import os

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_field

from miyano_erp.miyano_core import branding

MODULE = "Miyano Core"
THU_MUC = os.path.dirname(__file__)

# Thuộc tính đổi kiểu / độ dài cột: tạo Property Setter xong phải cập nhật bảng.
THUOC_TINH_DOI_COT = ("fieldtype", "length")


def _du_lieu() -> dict:
	with open(os.path.join(THU_MUC, "du_lieu", "tuy_bien.json"), encoding="utf-8") as f:
		return json.load(f)


def _module():
	return MODULE if frappe.db.exists("Module Def", MODULE) else None


def after_install():
	from miyano_erp.miyano_core.patches.v1_0 import tat_script_email_cu

	dam_bao_cau_truc()
	tat_script_email_cu.execute()


def before_migrate():
	"""Property Setter phải có TRƯỚC khi migrate đồng bộ DocType JSON của ERPNext gốc.

	Share Balance `rate`, `amount`: gốc là Int, bản đã sửa là Currency (cột decimal). Lần
	migrate đầu tiên sau khi đổi sang ERPNext gốc mà chưa có Property Setter thì Frappe đổi
	cột về int — mất phần lẻ. Có Property Setter thì meta vẫn là Currency, cột giữ nguyên.
	"""
	dam_bao_property_setter()


def after_migrate():
	dam_bao_cau_truc()


def dam_bao_cau_truc():
	dam_bao_truong()
	dam_bao_property_setter()
	dam_bao_thu_tu_task()
	tat_dong_tong_so_cai()
	branding.dam_bao_nhan_dien()
	frappe.clear_cache()


# ---------------------------------------------------------------- trường, thuộc tính


def dam_bao_truong():
	"""Trường bản đã sửa thêm thẳng vào DocType JSON, ở đây là Custom Field.

	Site đang chạy: cột và dữ liệu còn nguyên (Frappe không xoá cột khi DocField biến mất),
	Custom Field cùng tên trỏ lại đúng cột đó.
	"""
	for doctype, fields in _du_lieu()["custom_fields"].items():
		meta = frappe.get_meta(doctype)
		for df in fields:
			if meta.has_field(df["fieldname"]):
				continue
			create_custom_field(doctype, dict(df, module=_module()), ignore_validate=True)


def _co_property_setter(doc_type, field_name, prop):
	return frappe.db.get_value(
		"Property Setter",
		{"doc_type": doc_type, "field_name": field_name or ["is", "not set"], "property": prop},
	)


def dam_bao_property_setter():
	"""Tạo Property Setter còn thiếu, không so với DocField đang có.

	Không so vì trước khi đổi sang ERPNext gốc, DocField còn mang giá trị của bản đã sửa:
	bỏ qua lúc đó thì sau khi đổi sẽ thiếu (xem `before_migrate`).

	Property Setter đã có (người dùng tạo bằng Customize Form) thì giữ nguyên giá trị: nó đang có
	hiệu lực trên site. Chỉ nhận về module khi cùng giá trị với bản đã sửa; khác giá trị là tuỳ biến
	của người dùng, gắn module của app thì `uninstall-app` sẽ xoá nó. Site gốc (sao lưu 04/12/2026)
	có 3 cái như thế: nhãn tiếng Anh của Task exp_start_date / exp_end_date / expected_time.
	"""
	module = _module()
	doi_cot = set()
	for ps in _du_lieu()["property_setters"]:
		if ten := _co_property_setter(ps["doc_type"], ps["field_name"], ps["property"]):
			co_san = frappe.db.get_value("Property Setter", ten, ["module", "value"], as_dict=True)
			if module and not co_san.module and str(co_san.value) == str(ps["value"]):
				frappe.db.set_value("Property Setter", ten, "module", module, update_modified=False)
			continue
		frappe.get_doc(
			{
				"doctype": "Property Setter",
				"doctype_or_field": "DocField" if ps["field_name"] else "DocType",
				"doc_type": ps["doc_type"],
				"field_name": ps["field_name"],
				"property": ps["property"],
				"value": ps["value"],
				"property_type": ps["property_type"],
				"module": module,
			}
		).insert(ignore_permissions=True)
		if ps["property"] in THUOC_TINH_DOI_COT:
			doi_cot.add(ps["doc_type"])

	for doctype in sorted(doi_cot):
		frappe.clear_cache(doctype=doctype)
		frappe.db.updatedb(doctype)


def dam_bao_thu_tu_task():
	"""Task: `department` ngay sau `project` như bản đã sửa (Property Setter `field_order`,
	giống Customize Form). Tính lại từ meta nên trường ERPNext gốc thêm sau này vẫn có mặt."""
	thu_tu = [df.fieldname for df in frappe.get_meta("Task").fields]
	if "department" not in thu_tu or "project" not in thu_tu:
		return
	if thu_tu.index("department") == thu_tu.index("project") + 1:
		return
	thu_tu.remove("department")
	thu_tu.insert(thu_tu.index("project") + 1, "department")
	frappe.make_property_setter(
		{
			"doctype": "Task",
			"doctype_or_field": "DocType",
			"property": "field_order",
			"value": json.dumps(thu_tu),
			"property_type": "Data",
		},
		is_system_generated=False,
	)
	if module := _module():
		frappe.db.set_value(
			"Property Setter",
			_co_property_setter("Task", None, "field_order"),
			"module",
			module,
			update_modified=False,
		)


def tat_dong_tong_so_cai():
	"""General Ledger: bản đã sửa tắt dòng tổng tự động của Frappe (`add_total_row`,
	general_ledger.json). Báo cáo chuẩn không có Property Setter nên đặt thẳng giá trị."""
	if frappe.db.get_value("Report", "General Ledger", "add_total_row"):
		frappe.db.set_value("Report", "General Ledger", "add_total_row", 0, update_modified=False)
