# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Cấu trúc mà cảnh báo lô sắp hết hạn cần, lấy từ bản xuất site chính (`du_lieu/tuy_bien.json`):

- trường "HSD tối thiểu khi xuất (tháng)" trên Item và Item Group — tạo khi còn thiếu, ở mọi
  lần migrate;
- thẻ số "Lô hàng sắp hết hạn" — chỉ gieo khi site chưa có (site chính đã có sẵn, giữ nguyên).
"""

import json
import os

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_field

MODULE = "Expiry Alert"


def _du_lieu():
	with open(os.path.join(os.path.dirname(__file__), "du_lieu", "tuy_bien.json"), encoding="utf-8") as f:
		return json.load(f)


def _module():
	return MODULE if frappe.db.exists("Module Def", MODULE) else None


def before_install():
	"""`install-app` không chạy patch: làm ngay ở đây việc mà patch làm lúc migrate."""
	from miyano_erp.expiry_alert.patches.v1_0 import chuyen_bao_cao

	chuyen_bao_cao.execute()


def after_install():
	from miyano_erp.expiry_alert.patches.v1_0 import tat_script_cu

	dam_bao_cau_truc()
	gieo_the_so()
	tat_script_cu.execute()


def after_migrate():
	dam_bao_cau_truc()


def dam_bao_cau_truc():
	for doctype, fields in _du_lieu()["custom_fields"].items():
		meta = frappe.get_meta(doctype)
		for df in fields:
			if not meta.has_field(df["fieldname"]):
				create_custom_field(doctype, dict(df, module=_module()), ignore_validate=True)
	frappe.clear_cache()


def gieo_the_so():
	the = _du_lieu()["number_card"]
	if frappe.db.exists("Number Card", the["name"]):
		return
	doc = frappe.get_doc(dict(the, doctype="Number Card", module=_module()))
	doc.insert(ignore_permissions=True, set_name=the["name"])
