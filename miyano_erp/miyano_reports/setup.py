# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Báo cáo tạo tay trên site chính (Query Report, Report Builder, Custom Report lưu trong database).

`du_lieu/reports.json` chép nguyên từ bản xuất site chính: câu SQL, đoạn JS của bộ lọc, cấu hình
Report Builder, bộ lọc, vai trò. Module GIEO các báo cáo này dưới dạng bản ghi (không phải báo
cáo chuẩn của app), đúng như chúng đang tồn tại trên site chính:

- báo cáo đã có trên site (site chính) thì KHÔNG đụng tới, kể cả khi người dùng đã sửa;
- báo cáo có DocType tham chiếu không tồn tại trên site (thiếu app helpdesk, hrms, education…)
  thì bỏ qua, lần migrate sau khi cài app đó sẽ gieo;
- vai trò và module không có trên site thì bỏ dòng vai trò đó / dùng module của app.

Gieo ở mọi lần migrate (chỉ cái còn thiếu), nên cài thêm app sau này không phải làm gì thêm.

Riêng "Báo giá chưa chốt" là Script Report chuẩn của module (`report/báo_giá_chưa_chốt/`), không
gieo: cột "Bước duyệt" chỉ lấy khi Quotation có `workflow_state`. Patch `chuyen_bao_cao` chuyển
bản Query Report đã có trên site thành báo cáo của module.
"""

import json
import os

import frappe

MODULE = "Miyano Reports"


def bao_cao() -> list:
	with open(os.path.join(os.path.dirname(__file__), "du_lieu", "reports.json"), encoding="utf-8") as f:
		return json.load(f)


def _module(ten):
	"""Module của báo cáo trên site chính; site không có module đó thì dùng module của app."""
	for m in (ten, MODULE, "Miyano ERP"):
		if frappe.db.exists("Module Def", m):
			return m
	return "Core"


def before_install():
	"""`install-app` không chạy patch: Query Report của site chính nhường chỗ cho báo cáo của module."""
	from miyano_erp.miyano_reports.patches.v1_0 import chuyen_bao_cao

	chuyen_bao_cao.execute()


def after_install():
	gieo_bao_cao()


def after_migrate():
	gieo_bao_cao()


def gieo_bao_cao() -> list:
	"""Trả về tên các báo cáo vừa được tạo."""
	da_tao = []
	for r in bao_cao():
		if frappe.db.exists("Report", r["name"]) or not frappe.db.exists("DocType", r["ref_doctype"]):
			continue
		doc = frappe.get_doc(
			{
				"doctype": "Report",
				"report_name": r["name"],
				"is_standard": "No",
				"module": _module(r["module"]),
				**{k: v for k, v in r.items() if k not in ("name", "module", "filters", "columns", "roles")},
				"filters": r.get("filters") or [],
				"columns": r.get("columns") or [],
				"roles": [{"role": x} for x in r.get("roles") or [] if frappe.db.exists("Role", x)],
			}
		)
		doc.flags.ignore_validate = True
		doc.insert(ignore_permissions=True, set_name=r["name"])
		da_tao.append(r["name"])
	return da_tao
