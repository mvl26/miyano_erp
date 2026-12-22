# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""B09-DN — Thuyết minh báo cáo tài chính (VN notes to the financial statements).

Renders the standard note sections plus supplementary key figures pulled from the
GL that tie to B01/B02. Narrative content is RESEARCH-DERIVED from TT99 and should
be adapted/verified by a kế toán before filing.
"""

import frappe
from frappe import _

from miyano_erp.dich import N_
from miyano_erp.vietnam_accounting.utils import get_account_balances, sum_movement_by_prefix

# Dịch lúc chạy: _() ở cấp module chỉ dịch một lần theo ngôn ngữ của lần nạp đầu.
VERIFY_NOTE = N_("⚠️ Draft — The notes under Circular 99 must be reviewed by the accountant before filing.")


def execute(filters=None):
	filters = frappe._dict(filters or {})
	return get_columns(), get_data(filters), _(VERIFY_NOTE)


def get_columns():
	return [
		{"label": _("Line Item"), "fieldname": "chi_tieu", "fieldtype": "Data", "width": 320},
		{"label": _("Content"), "fieldname": "noi_dung", "fieldtype": "Data", "width": 460},
		{"label": _("Value"), "fieldname": "gia_tri", "fieldtype": "Currency", "width": 160},
	]


def get_data(filters):
	if not (filters.company and filters.from_date and filters.to_date):
		return []

	b = get_account_balances(filters.company, filters.from_date, filters.to_date)

	def closing(prefixes):
		return sum(x.closing for x in b.values() if (x.account_number or "").startswith(tuple(prefixes)))

	rows = [
		{"chi_tieu": _("I. Operating characteristics of the enterprise"), "is_header": 1},
		{
			"chi_tieu": _("Form of capital ownership"),
			"noi_dung": _("Limited liability company."),
		},
		{"chi_tieu": _("II. Accounting period and currency used"), "is_header": 1},
		{"chi_tieu": _("Annual accounting period"), "noi_dung": _("From 01/01 to 31/12.")},
		{"chi_tieu": _("Currency used"), "noi_dung": _("Vietnamese dong (VND).")},
		{"chi_tieu": _("III. Accounting standards and accounting regime applied"), "is_header": 1},
		{
			"chi_tieu": _("Accounting regime applied"),
			"noi_dung": _(
				"Circular No. 99/2025/TT-BTC dated 27/10/2025 of the Ministry of Finance on the enterprise accounting regime."
			),
		},
		{"chi_tieu": _("IV. Accounting policies applied"), "is_header": 1},
		{
			"chi_tieu": _("Inventory recognition principle"),
			"noi_dung": _("Historical cost; cost of goods issued by the weighted average method."),
		},
		{
			"chi_tieu": _("Fixed asset depreciation principle"),
			"noi_dung": _("Straight-line method."),
		},
		{
			"chi_tieu": _("V. Supplementary information for financial statement items"),
			"is_header": 1,
		},
		{
			"chi_tieu": _("Cash and cash equivalents"),
			"gia_tri": closing(["111", "112", "113"]),
		},
		{
			"chi_tieu": _("Short-term receivables"),
			"gia_tri": closing(["131", "136", "138", "141"]),
		},
		{
			"chi_tieu": _("Inventories"),
			"gia_tri": closing(["151", "152", "153", "154", "155", "156", "157", "158"]),
		},
		{"chi_tieu": _("Trade payables"), "gia_tri": -closing(["331"])},
		{
			"chi_tieu": _("Revenue from sales of goods and rendering of services"),
			"gia_tri": -sum_movement_by_prefix(b, ["511"]),
		},
		{"chi_tieu": _("Cost of Goods Sold"), "gia_tri": sum_movement_by_prefix(b, ["632"])},
		{"chi_tieu": _("VI. Other information"), "is_header": 1},
		{"chi_tieu": _("Events after the end of the accounting period"), "noi_dung": _("None.")},
	]
	return rows
