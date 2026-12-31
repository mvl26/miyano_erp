# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Công ty mặc định của site (Global Defaults → Default Company).

Các script gốc của site chính viết cứng "Miyano"; app cài được trên site của công ty khác nên lấy
từ đây. Trên site chính kết quả vẫn là "Miyano"."""

import frappe


def cong_ty_mac_dinh() -> str | None:
	"""None khi site chưa chạy Setup Wizard, hoặc giá trị trỏ tới công ty không tồn tại."""
	cong_ty = frappe.db.get_single_value("Global Defaults", "default_company")
	return cong_ty if cong_ty and frappe.db.exists("Company", cong_ty) else None


def bootinfo(bootinfo):
	"""Tên và viết tắt cho JS của form: boot của ERPNext không gửi viết tắt công ty."""
	cong_ty = cong_ty_mac_dinh()
	bootinfo.miyano_cong_ty = (
		frappe.db.get_value("Company", cong_ty, ["name", "abbr"], as_dict=True) if cong_ty else None
	)
