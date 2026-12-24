# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Đọc TBYT Settings: đang kiểm soát hay chưa, ai là người duyệt."""

import frappe
from frappe import _
from frappe.utils import cint

CAI_DAT = "TBYT Settings"
VAI_TRO_DUYET = "Item Manager"


def dang_kiem_soat() -> bool:
	"""Kiểm soát đã kích hoạt chưa. Chưa thì không chặn, không cảnh báo, không đổi cờ mua bán."""
	return bool(cint(frappe.get_cached_doc(CAI_DAT).da_kich_hoat))


def la_nguoi_duyet(user: str | None = None) -> bool:
	"""Người duyệt phải có vai trò Item Manager VÀ có tên trong danh sách ở TBYT Settings.

	Administrator có mọi vai trò nhưng vẫn phải có tên: quyền duyệt là việc phân công người.
	"""
	user = user or frappe.session.user
	if user not in {dong.user for dong in frappe.get_cached_doc(CAI_DAT).nguoi_duyet}:
		return False
	return VAI_TRO_DUYET in frappe.get_roles(user)


def kiem_nguoi_duyet() -> None:
	if not la_nguoi_duyet():
		frappe.throw(
			_("Only a medical device approver listed in TBYT Settings can do this."),
			frappe.PermissionError,
		)
