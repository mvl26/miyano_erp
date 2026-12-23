# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Chặn sửa và xóa cho bản ghi chỉ thêm (Kết quả tra, Văn bản thu hồi, Lượt chạy).

Chặn ở controller nên áp cho cả biểu mẫu, API, Data Import và bench console. Không có cờ vượt.
"""

import frappe
from frappe import _


def chan_sua(doc):
	if not doc.is_new():
		frappe.throw(
			_("{0} is append-only and cannot be edited.").format(_(doc.doctype)), frappe.PermissionError
		)


def chan_xoa(doc):
	frappe.throw(
		_("{0} is append-only and cannot be deleted.").format(_(doc.doctype)), frappe.PermissionError
	)
