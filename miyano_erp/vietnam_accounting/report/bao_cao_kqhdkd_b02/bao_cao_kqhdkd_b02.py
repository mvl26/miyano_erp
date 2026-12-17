# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""B02-DN — Báo cáo kết quả hoạt động kinh doanh (VN income statement).

Mã-số → account mapping is RESEARCH-DERIVED from the TT99/TT200 lineage and must
be verified by a kế toán before filing. Computed read-only over the period
movement of the P&L accounts (income = credit-net, expense = debit-net).
"""

import frappe
from frappe import _
from frappe.utils import flt

from miyano_erp.dich import N_
from miyano_erp.vietnam_accounting.utils import get_account_balances, sum_movement_by_prefix

# Dịch lúc chạy: _() ở cấp module chỉ dịch một lần theo ngôn ngữ của lần nạp đầu.
VERIFY_NOTE = N_(
	"⚠️ Draft — The codes under Circular 99/2025/TT-BTC must be checked by an accountant before filing."
)

# (mã số, chỉ tiêu, kind, spec)
#   income  -> credit-net movement of the prefixes  (= -Σ(debit-credit))
#   expense -> debit-net movement of the prefixes   (=  Σ(debit-credit))
#   memo    -> fixed value (needs a dedicated sub-account to populate)
#   formula -> function of previously computed mã số values
B02_LINES = [
	("01", N_("Revenue from sales of goods and rendering of services"), "income", ["511"]),
	("02", N_("Revenue deductions"), "expense", ["521"]),
	(
		"10",
		N_("Net revenue from sales of goods and rendering of services"),
		"formula",
		lambda v: v["01"] - v["02"],
	),
	("11", N_("Cost of goods sold"), "expense", ["632"]),
	(
		"20",
		N_("Gross profit from sales of goods and rendering of services"),
		"formula",
		lambda v: v["10"] - v["11"],
	),
	("21", N_("Financial income"), "income", ["515"]),
	("22", N_("Financial expenses"), "expense", ["635"]),
	("23", N_("Of which: Interest expense"), "memo", 0.0),
	("25", N_("Selling expenses"), "expense", ["641"]),
	("26", N_("General and administrative expenses"), "expense", ["642"]),
	(
		"30",
		N_("Net operating profit"),
		"formula",
		lambda v: v["20"] + v["21"] - v["22"] - v["25"] - v["26"],
	),
	("31", N_("Other income"), "income", ["711"]),
	("32", N_("Other expenses"), "expense", ["811"]),
	("40", N_("Other profit"), "formula", lambda v: v["31"] - v["32"]),
	("50", N_("Total accounting profit before tax"), "formula", lambda v: v["30"] + v["40"]),
	("51", N_("Current corporate income tax expense"), "expense", ["8211"]),
	("52", N_("Deferred corporate income tax expense"), "expense", ["8212"]),
	("60", N_("Profit after corporate income tax"), "formula", lambda v: v["50"] - v["51"] - v["52"]),
]
# Dòng "Trong đó" thụt vào như mẫu B02 (khoảng trắng ngoài _()).
THUT_DONG = {"23": "     "}


def execute(filters=None):
	filters = frappe._dict(filters or {})
	columns = get_columns()
	data = get_data(filters)
	return columns, data, _(VERIFY_NOTE)


def get_columns():
	return [
		{"label": _("Line Item"), "fieldname": "chi_tieu", "fieldtype": "Data", "width": 420},
		{"label": _("Line Code"), "fieldname": "ma_so", "fieldtype": "Data", "width": 80},
		{"label": _("Amount"), "fieldname": "so_tien", "fieldtype": "Currency", "width": 180},
	]


def get_data(filters):
	if not (filters.company and filters.from_date and filters.to_date):
		return []

	balances = get_account_balances(filters.company, filters.from_date, filters.to_date)
	values = {}
	data = []
	for ma_so, chi_tieu, kind, spec in B02_LINES:
		if kind == "income":
			val = -sum_movement_by_prefix(balances, spec)
		elif kind == "expense":
			val = sum_movement_by_prefix(balances, spec)
		elif kind == "memo":
			val = flt(spec)
		else:
			val = spec(values)
		values[ma_so] = val
		data.append({"chi_tieu": THUT_DONG.get(ma_so, "") + _(chi_tieu), "ma_so": ma_so, "so_tien": val})
	return data
