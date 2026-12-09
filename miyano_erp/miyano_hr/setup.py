# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Cấu trúc mà phần nhân sự của Miyano cần, lấy từ bản xuất site chính (`du_lieu/tuy_bien.json`):

- vai trò "HĐLĐ - Xem lương" (xem phần lương trên hợp đồng lao động, nhận nhắc hết hạn);
- trường "Người duyệt" trên Attendance Request và "Trưởng bộ phận" trên Department — tạo khi
  còn thiếu; Attendance Request là DocType của app hrms nên chỉ tạo trên site có hrms;
- khối HTML "Lịch tháng dạng lưới" và mẫu in "HĐLĐ Miyano" — chỉ gieo khi site chưa có;
- bảy mẫu in trên chứng từ của hrms (tạm ứng, thanh toán tạm ứng, phiếu lương, bốn mẫu công tác)
  — gieo cái còn thiếu ở mọi lần migrate, vì hrms có thể được cài sau. Mẫu vừa gieo mà là mẫu
  in mặc định trên site chính thì đặt luôn làm mặc định; mẫu đã có sẵn thì không đụng tới;
- (bản xuất 04/12/2026) năm trường tạo tay trên Employee / Expense Claim, các Property Setter cột
  danh sách, ẩn hiện và thứ tự trường trên DocType nhân sự, và List View Settings của bảy danh
  sách nhân sự — tạo cái còn thiếu ở mọi lần migrate, cái đã có thì giữ nguyên.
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
	gieo_list_view_settings()


def dam_bao_cau_truc():
	dam_bao_vai_tro()
	for doctype, fields in _du_lieu()["custom_fields"].items():
		if not frappe.db.exists("DocType", doctype):
			continue
		for df in fields:
			if not frappe.get_meta(doctype).has_field(df["fieldname"]):
				create_custom_field(doctype, dict(df, module=_module()), ignore_validate=True)
	frappe.clear_cache()
	dam_bao_property_setter()


def _co_property_setter(doctype, truong, thuoc_tinh) -> bool:
	return bool(
		frappe.db.exists(
			"Property Setter",
			{"doc_type": doctype, "field_name": truong or ["is", "not set"], "property": thuoc_tinh},
		)
	)


def dam_bao_property_setter() -> list:
	"""Thuộc tính form / danh sách của site chính trên DocType nhân sự. Trả về tên cái vừa tạo.

	Bỏ qua khi:
	- đã có Property Setter cùng DocType, trường, thuộc tính — kể cả khác giá trị: đó là chỉnh sửa
	  của người dùng (Customize Form, List Settings), phải giữ;
	- DocType hoặc trường không có trên site: site không cài hrms, hoặc trường của module / app
	  khác chưa được tạo (lương đóng BHXH, mã chính sách BHXH, ảnh xác thực chấm công);
	- trường đã mang đúng giá trị đó (trong DocType JSON hoặc Custom Field).
	"""
	da_tao = []
	for ps in _du_lieu()["property_setters"]:
		doctype, truong, thuoc_tinh = ps["doc_type"], ps["field_name"], ps["property"]
		if not frappe.db.exists("DocType", doctype) or _co_property_setter(doctype, truong, thuoc_tinh):
			continue
		if truong:
			df = frappe.get_meta(doctype).get_field(truong)
			if not df or str(df.get(thuoc_tinh) or 0) == str(ps["value"] or 0):
				continue
		doc = frappe.get_doc(
			{
				"doctype": "Property Setter",
				"doctype_or_field": "DocField" if truong else "DocType",
				"doc_type": doctype,
				"field_name": truong,
				"property": thuoc_tinh,
				"value": ps["value"],
				"property_type": ps["property_type"],
				"module": _module(),
			}
		).insert(ignore_permissions=True)
		da_tao.append(doc.name)
	if da_tao:
		frappe.clear_cache()
	return da_tao


def gieo_list_view_settings() -> list:
	"""Cột và tuỳ chọn danh sách của site chính (đi cùng các Property Setter `in_list_view`).

	Chỉ tạo khi DocType có trên site mà chưa có bản ghi; bản ghi đã có là cấu hình người dùng chọn,
	giữ nguyên. Chạy ở mọi lần migrate vì hrms có thể được cài sau. Trả về tên cái vừa tạo."""
	da_tao = []
	for row in _du_lieu()["list_view_settings"]:
		ten = row["name"]
		if frappe.db.exists("List View Settings", ten) or not frappe.db.exists("DocType", ten):
			continue
		frappe.get_doc({**row, "doctype": "List View Settings"}).insert(ignore_permissions=True, set_name=ten)
		da_tao.append(ten)
	return da_tao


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
	gieo_list_view_settings()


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
