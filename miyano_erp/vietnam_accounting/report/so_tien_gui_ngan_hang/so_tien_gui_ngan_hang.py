# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Sổ tiền gửi ngân hàng (S08-DN) — Thông tư 99/2025/TT-BTC.

Bank book over the TT99 112* accounts: gửi vào (debit), rút ra (credit) and the
running còn lại, with opening/period-total/closing rows. Read-only over the GL.
An optional account filter narrows the book to one bank account (một tài khoản
tại một ngân hàng), which is how the statutory book is kept per account.
"""

import frappe
from frappe import _

from miyano_erp.vietnam_accounting.utils import get_cash_bank_book_rows

BANK_PREFIX = "112"


def execute(filters=None):
	filters = frappe._dict(filters or {})
	return get_columns(), get_data(filters)


def get_columns():
	return [
		{"label": _("Date"), "fieldname": "posting_date", "fieldtype": "Date", "width": 100},
		{
			"label": _("Voucher No"),
			"fieldname": "voucher_no",
			"fieldtype": "Dynamic Link",
			"options": "voucher_type",
			"width": 160,
		},
		{"label": _("Narration"), "fieldname": "remarks", "fieldtype": "Data", "width": 220},
		{"label": _("Ledger Account"), "fieldname": "account", "fieldtype": "Data", "width": 150},
		{"label": _("Contra Account"), "fieldname": "against", "fieldtype": "Data", "width": 120},
		{"label": _("Deposits"), "fieldname": "thu", "fieldtype": "Currency", "width": 130},
		{"label": _("Withdrawals"), "fieldname": "chi", "fieldtype": "Currency", "width": 130},
		{"label": _("Remaining"), "fieldname": "balance", "fieldtype": "Currency", "width": 130},
	]


def get_data(filters):
	if not (filters.company and filters.from_date and filters.to_date):
		return []
	return get_cash_bank_book_rows(
		filters.company, filters.from_date, filters.to_date, BANK_PREFIX, filters.get("account")
	)
