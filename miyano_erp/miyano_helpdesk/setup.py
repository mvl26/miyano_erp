# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Cấu trúc mà phần helpdesk của Miyano cần, lấy từ bản xuất site chính (`du_lieu/tuy_bien.json`):

- 20 trường tuỳ biến trên HD Ticket (phân loại phiếu, liên kết ERP, bảo hành, thời gian xử lý)
  và trường "HD Ticket" trên Task — tạo khi còn thiếu, CHỈ trên site có cài app helpdesk;
- danh mục "Phan He ERP" (DocType của module) — 11 dòng, gieo một lần khi bảng còn trống.

HD Ticket thuộc app helpdesk nên không sửa schema của nó; site không cài helpdesk thì module
không tạo gì ngoài DocType "Phan He ERP".
"""

import json
import os

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_field

MODULE = "Miyano Helpdesk"


def _du_lieu():
	with open(os.path.join(os.path.dirname(__file__), "du_lieu", "tuy_bien.json"), encoding="utf-8") as f:
		return json.load(f)


def _module():
	return MODULE if frappe.db.exists("Module Def", MODULE) else None


def co_helpdesk() -> bool:
	return bool(frappe.db.exists("DocType", "HD Ticket"))


def before_install():
	"""`install-app` không chạy patch: làm ngay ở đây việc mà patch làm lúc migrate."""
	from miyano_erp.miyano_helpdesk.patches.v1_0 import chuyen_doctype_tuy_bien

	chuyen_doctype_tuy_bien.execute()


def after_install():
	from miyano_erp.miyano_helpdesk.patches.v1_0 import bo_cong_ty_co_dinh, tat_script_cu

	dam_bao_cau_truc()
	gieo_phan_he()
	tat_script_cu.execute()
	bo_cong_ty_co_dinh.execute()


def after_migrate():
	dam_bao_cau_truc()


def dam_bao_cau_truc():
	if not co_helpdesk():
		return
	for doctype, fields in _du_lieu()["custom_fields"].items():
		for df in fields:
			# Đọc meta từng lượt: trường sau chèn sau trường vừa tạo.
			if not frappe.get_meta(doctype).has_field(df["fieldname"]):
				create_custom_field(doctype, dict(df, module=_module()), ignore_validate=True)
	frappe.clear_cache()


def gieo_phan_he():
	if not frappe.db.exists("DocType", "Phan He ERP") or frappe.db.count("Phan He ERP"):
		return
	for dong in _du_lieu()["phan_he_erp"]:
		frappe.get_doc(dict(dong, doctype="Phan He ERP")).insert(ignore_permissions=True)
