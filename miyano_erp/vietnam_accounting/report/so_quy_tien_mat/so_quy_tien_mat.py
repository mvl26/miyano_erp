# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Sổ quỹ tiền mặt (S07-DN) — Thông tư 99/2025/TT-BTC.

Cash book over the TT99 111* accounts: thu (debit), chi (credit) and the running
tồn quỹ, with opening/period-total/closing rows. Read-only over the GL; the
closing tồn ties to the 111* GL balance for the same range. An optional account
filter narrows the book to one quỹ.
"""

import frappe
from frappe import _

from miyano_erp.vietnam_accounting.utils import get_cash_bank_book_rows

CASH_PREFIX = "111"


def execute(filters=None):
	filters = frappe._dict(filters or {})
	return get_columns(), get_data(filters)


def get_columns():
	return [
		{"label": _("Date"), "fieldname": "posting_date", "fieldtype": "Date", "width": 100},
		{
			"label": _("Slip No"),
			"fieldname": "voucher_no",
			"fieldtype": "Dynamic Link",
			"options": "voucher_type",
			"width": 160,
		},
		{"label": _("Narration"), "fieldname": "remarks", "fieldtype": "Data", "width": 240},
		{"label": _("Contra Account"), "fieldname": "against", "fieldtype": "Data", "width": 120},
		{"label": _("Receipts"), "fieldname": "thu", "fieldtype": "Currency", "width": 130},
		{
			"label": _("Payments", context="miyano_erp"),
			"fieldname": "chi",
			"fieldtype": "Currency",
			"width": 130,
		},
		{"label": _("Cash Balance"), "fieldname": "balance", "fieldtype": "Currency", "width": 130},
	]


def get_data(filters):
	if not (filters.company and filters.from_date and filters.to_date):
		return []
	return get_cash_bank_book_rows(
		filters.company, filters.from_date, filters.to_date, CASH_PREFIX, filters.get("account")
	)
