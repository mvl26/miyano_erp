# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Xung đột giữa hai phiên cùng sửa một mặt hàng, một số lưu hành."""

from collections.abc import Iterator
from contextlib import contextmanager

import frappe
from frappe import _


class PhienKhacVuaDoi(frappe.ValidationError):
	"""Phiên khác vừa đổi mặt hàng: MariaDB đã huỷ CẢ giao dịch, kể cả savepoint, nên không được làm tiếp."""


@contextmanager
def bao_phien_khac_vua_doi() -> Iterator[None]:
	"""Xung đột với phiên khác ở câu lệnh nào cũng thành một thông báo hiểu được, và cả yêu cầu hỏng."""
	try:
		yield
	except frappe.QueryDeadlockError:
		frappe.throw(
			_(
				"The data has just been changed by someone else. Nothing was saved. Please reload and try again."
			),
			PhienKhacVuaDoi,
		)
