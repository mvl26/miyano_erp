# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Ngày làm việc: thứ Hai đến thứ Sáu, trừ Holiday List mặc định của công ty mặc định.

Đếm nhiều ngày một lúc thì đọc `ngay_nghi()` một lần rồi đưa vào `nghi`.
"""

from datetime import date, timedelta

import frappe
from frappe.utils import getdate

THU_BAY = 5


def ngay_nghi() -> set[date]:
	"""Các ngày trong Holiday List; công ty chưa khai lịch thì rỗng."""
	cong_ty = frappe.db.get_single_value("Global Defaults", "default_company")
	lich = cong_ty and frappe.db.get_value("Company", cong_ty, "default_holiday_list")
	if not lich:
		return set()
	return {
		getdate(ngay)
		for ngay in frappe.get_all(
			"Holiday", {"parenttype": "Holiday List", "parent": lich}, pluck="holiday_date"
		)
	}


def la_ngay_lam_viec(ngay, nghi: set[date] | None = None) -> bool:
	ngay = getdate(ngay)
	return ngay.weekday() < THU_BAY and ngay not in (ngay_nghi() if nghi is None else nghi)


def so_ngay_lam_viec(tu, den, nghi: set[date] | None = None) -> int:
	"""Số ngày làm việc sau `tu`, tính cả `den`: thứ Sáu đến thứ Tư tuần sau là 3."""
	tu, den = getdate(tu), getdate(den)
	if den <= tu:
		return 0
	nghi = ngay_nghi() if nghi is None else nghi
	tuan, du = divmod((den - tu).days, 7)
	ngay_du = (den - timedelta(days=i) for i in range(du))
	so_ngay = tuan * 5 + sum(ngay.weekday() < THU_BAY for ngay in ngay_du)
	return so_ngay - sum(tu < ngay <= den and ngay.weekday() < THU_BAY for ngay in nghi)


def cong_ngay_lam_viec(ngay, n: int) -> date:
	"""Ngày làm việc thứ `n` sau `ngay`."""
	ngay, nghi = getdate(ngay), ngay_nghi()
	while n > 0:
		ngay += timedelta(days=1)
		n -= la_ngay_lam_viec(ngay, nghi)
	return ngay
