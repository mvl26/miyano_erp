# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Trường tuỳ biến mà phần chấm điểm Lead cần, lấy từ bản xuất site chính
(`du_lieu/tuy_bien.json`): 17 trường "Nguồn chiến dịch & Marketing" trên Lead và 19 trường trên
Campaign. Chỉ tạo trường còn thiếu; trường đã có trên site được giữ nguyên."""

import json
import os

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_field

MODULE = "Miyano CRM"

# Trường neo (`insert_after`) của bản xuất site chính (v15) mà erpnext v16 đã bỏ → trường neo thay trên v16.
# Lead.campaign_name nhường chỗ cho nhóm "Analytics" (utm_source, utm_medium, utm_campaign, utm_content):
# nhóm "Nguồn chiến dịch & Marketing" đứng ngay sau nhóm đó, như trên v15 đứng ngay sau ô Campaign.
NEO_THAY = {("Lead", "campaign_name"): "utm_content"}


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


def _neo(doctype, insert_after):
	"""Trường neo dùng trên site này: `insert_after` của bản xuất, hoặc trường thay nếu site không có nó."""
	thay = NEO_THAY.get((doctype, insert_after))
	meta = frappe.get_meta(doctype)
	if thay and not meta.has_field(insert_after) and meta.has_field(thay):
		return thay
	return insert_after


def dam_bao_cau_truc():
	for doctype, fields in _du_lieu()["custom_fields"].items():
		for df in fields:
			neo = _neo(doctype, df.get("insert_after"))
			# Đọc meta từng lượt: trường sau chèn sau trường vừa tạo.
			if not frappe.get_meta(doctype).has_field(df["fieldname"]):
				create_custom_field(
					doctype, dict(df, insert_after=neo, module=_module()), ignore_validate=True
				)
			elif neo != df.get("insert_after"):
				# Site nâng từ v15: trường đã có nhưng neo đã mất, Frappe đẩy nó xuống cuối form. Chỉ sửa
				# khi neo vẫn là neo của bản xuất (chưa ai đổi tay).
				frappe.db.set_value(
					"Custom Field",
					{"dt": doctype, "fieldname": df["fieldname"], "insert_after": df["insert_after"]},
					"insert_after",
					neo,
				)
	frappe.clear_cache()
