# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Cấu trúc mà phần nhân sự của Miyano cần, lấy từ bản xuất site chính (`du_lieu/tuy_bien.json`):

- vai trò "HĐLĐ - Xem lương" (xem phần lương trên hợp đồng lao động, nhận nhắc hết hạn);
- trường "Người duyệt" trên Attendance Request và "Trưởng bộ phận" trên Department — tạo khi
  còn thiếu; Attendance Request là DocType của app hrms nên chỉ tạo trên site có hrms;
- khối HTML "Lịch tháng dạng lưới" và mẫu in "HĐLĐ Miyano" — chỉ gieo khi site chưa có;
- bảy mẫu in trên chứng từ của hrms (tạm ứng, thanh toán tạm ứng, phiếu lương, bốn mẫu công tác)
  — gieo cái còn thiếu ở mọi lần migrate, vì hrms có thể được cài sau. Mẫu vừa gieo mà là mẫu
  in mặc định trên site chính thì đặt luôn làm mặc định; mẫu đã có sẵn thì không đụng tới.
"""

import json
import os

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_field

MODULE = "Miyano HR"
VAI_TRO = "HĐLĐ - Xem lương"


def _du_lieu():
	with open(os.path.join(os.path.dirname(__file__), "du_lieu", "tuy_bien.json"), encoding="utf-8") as f:
		return json.load(f)


def _module():
	return MODULE if frappe.db.exists("Module Def", MODULE) else None


def dam_bao_vai_tro():
	"""Vai trò phải có trước khi đồng bộ DocType "Employment Contract" (dòng quyền trỏ tới nó)."""
	if not frappe.db.exists("Role", VAI_TRO):
		frappe.get_doc({"doctype": "Role", "role_name": VAI_TRO, "desk_access": 1}).insert(
			ignore_permissions=True
		)


def before_install():
	"""`install-app` không chạy patch: làm ngay ở đây việc mà patch làm lúc migrate."""
	from miyano_erp.miyano_hr.patches.v1_0 import chuyen_doctype_tuy_bien

	dam_bao_vai_tro()
	chuyen_doctype_tuy_bien.execute()


def after_install():
	from miyano_erp.miyano_hr.patches.v1_0 import tat_script_cu

	dam_bao_cau_truc()
	gieo_du_lieu()
	tat_script_cu.execute()


def after_migrate():
	dam_bao_cau_truc()
	gieo_mau_in()


def dam_bao_cau_truc():
	dam_bao_vai_tro()
	for doctype, fields in _du_lieu()["custom_fields"].items():
		if not frappe.db.exists("DocType", doctype):
			continue
		for df in fields:
			if not frappe.get_meta(doctype).has_field(df["fieldname"]):
				create_custom_field(doctype, dict(df, module=_module()), ignore_validate=True)
	frappe.clear_cache()


def gieo_du_lieu():
	du_lieu = _du_lieu()
	khoi = du_lieu["custom_html_block"]
	if not frappe.db.exists("Custom HTML Block", khoi["name"]):
		doc = frappe.new_doc("Custom HTML Block")
		doc.update({k: khoi[k] for k in ("private", "html", "script", "style")})
		for role in khoi.get("roles") or []:
			doc.append("roles", {"role": role["role"] if isinstance(role, dict) else role})
		doc.insert(ignore_permissions=True, set_name=khoi["name"])
	mau = du_lieu["print_format"]
	if not frappe.db.exists("Print Format", mau["name"]):
		doc = frappe.get_doc(dict(mau, doctype="Print Format", module=_module() or mau["module"]))
		doc.flags.ignore_validate = True
		doc.insert(ignore_permissions=True, set_name=mau["name"])
	gieo_mau_in()


def gieo_mau_in() -> list:
	"""Mẫu in trên chứng từ của hrms. Trả về tên các mẫu vừa tạo."""
	du_lieu = _du_lieu()
	da_tao = []
	for mau in du_lieu["print_formats"]:
		if frappe.db.exists("Print Format", mau["name"]) or not frappe.db.exists("DocType", mau["doc_type"]):
			continue
		doc = frappe.get_doc(dict(mau, doctype="Print Format"))
		if not frappe.db.exists("Module Def", doc.module):
			doc.module = _module()
		doc.flags.ignore_validate = True
		doc.insert(ignore_permissions=True, set_name=mau["name"])
		da_tao.append(mau["name"])
	for doctype, ten in du_lieu["default_print_formats"].items():
		if ten not in da_tao or frappe.get_meta(doctype).default_print_format:
			continue
		frappe.make_property_setter(
			{
				"doctype": doctype,
				"doctype_or_field": "DocType",
				"property": "default_print_format",
				"value": ten,
				"property_type": "Data",
			},
			is_system_generated=False,
		)
	return da_tao
