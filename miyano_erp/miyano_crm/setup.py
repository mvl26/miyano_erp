# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Trường tuỳ biến mà phần chấm điểm Lead cần, lấy từ bản xuất site chính
(`du_lieu/tuy_bien.json`): 17 trường "Nguồn chiến dịch & Marketing" trên Lead và 19 trường trên
Campaign. Chỉ tạo trường còn thiếu; trường đã có trên site được giữ nguyên."""

import json
import os

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_field

MODULE = "Miyano CRM"


def _du_lieu():
	with open(os.path.join(os.path.dirname(__file__), "du_lieu", "tuy_bien.json"), encoding="utf-8") as f:
		return json.load(f)


def _module():
	return MODULE if frappe.db.exists("Module Def", MODULE) else None


def after_install():
	from miyano_erp.miyano_crm.patches.v1_0 import tat_script_cu

	dam_bao_cau_truc()
	tat_script_cu.execute()


def after_migrate():
	dam_bao_cau_truc()


def dam_bao_cau_truc():
	for doctype, fields in _du_lieu()["custom_fields"].items():
		for df in fields:
			# Đọc meta từng lượt: trường sau chèn sau trường vừa tạo.
			if not frappe.get_meta(doctype).has_field(df["fieldname"]):
				create_custom_field(doctype, dict(df, module=_module()), ignore_validate=True)
	frappe.clear_cache()
