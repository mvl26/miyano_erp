# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Quyền trong các báo cáo kiểm soát (FR-22).

Vai trò được mở báo cáo không nhất thiết đọc được Supplier, số lưu hành hay mặt hàng. Frappe v15
ném `PermissionError` cho cả báo cáo khi một cột Link trỏ tới DocType người xem không đọc được, và
chỉ lọc User Permission theo các cột Link. Nên báo cáo tự lọc dòng ở đây, cột đó hiện dạng chữ.
"""

from collections.abc import Callable

import frappe
from frappe.permissions import get_allowed_docs_for_doctype, get_role_permissions, get_user_permissions


def bo_link_khong_doc_duoc(cac_cot: list[dict]) -> list[dict]:
	for cot in cac_cot:
		if cot["fieldtype"] == "Link":
			quyen = get_role_permissions(frappe.get_meta(cot["options"]))
			if not (quyen.get("read") or quyen.get("select")):
				cot.update(fieldtype="Data", options=None)
	return cac_cot


def trong_pham_vi(doctype: str, nguon: str | None = None) -> Callable[[str | None], bool]:
	"""Hàm cho biết người dùng hiện tại được thấy bản ghi `doctype` nào theo User Permission.

	Theo luật danh sách của Frappe (theo chính bản ghi và các trường Link của nó, gồm cây nhóm,
	`applicable_for`, chế độ nghiêm ngặt), nhưng áp cả khi vai trò không đọc được DocType. Khác một chỗ:
	người có cả quyền chung lẫn quyền áp riêng cho `nguon` thì báo cáo lấy giao của hai quyền.
	Dòng không ghi bản ghi nào thì theo chế độ nghiêm ngặt.

	`nguon` là DocType mà dòng báo cáo lấy ra: quyền trên `doctype` áp riêng (Apply To) cho `nguon`
	cũng phải thoả, vì cột hiện dạng chữ thì Frappe không xét quyền đó.
	"""
	quyen = get_user_permissions(frappe.session.user)
	truong = [("name", doctype)] + [
		(df.fieldname, df.options)
		for df in frappe.get_meta(doctype).get_link_fields()
		if not df.ignore_user_permissions
	]
	dieu_kien = {}
	for ten, dich in truong:
		duoc_phep = get_allowed_docs_for_doctype(quyen.get(dich, []), doctype)
		if duoc_phep:
			dieu_kien[ten] = set(duoc_phep)
	cho_nguon = set(get_allowed_docs_for_doctype(quyen.get(doctype, []), nguon)) if nguon else set()
	if not (dieu_kien or cho_nguon):
		return lambda ten: True

	cho_trong = not frappe.get_system_settings("apply_strict_user_permissions")
	duoc_xem = None
	if dieu_kien:
		duoc_xem = {
			dong.name
			for dong in frappe.get_all(doctype, fields=list({"name", *dieu_kien}))
			if all(dong[t] in gia_tri or (cho_trong and not dong[t]) for t, gia_tri in dieu_kien.items())
		}

	def thay_duoc(ten: str | None) -> bool:
		if not ten:
			return cho_trong
		return (duoc_xem is None or ten in duoc_xem) and (not cho_nguon or ten in cho_nguon)

	return thay_duoc
