# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Hệ thống tài khoản TT99 và mẫu thuế GTGT Việt Nam của app.

Trước khi tách app, hai thứ này nằm trong lõi erpnext:
- `erpnext/accounts/doctype/account/chart_of_accounts/verified/vn_chart_of_accounts.json`
- mục "Vietnam" của `erpnext/setup/setup_wizard/data/country_wise_tax.json`

Lõi ERPNext v15 chỉ đọc hai tệp đó trong thư mục của chính erpnext, không có hook cho
app khác thêm vào. Vì vậy tạo công ty VN dùng bản vá tập trung (`miyano_erp.vietnam_accounting.core_patches`),
còn danh sách tài khoản trên setup wizard / form Company dùng `override_whitelisted_methods`.
"""

import json
import os

import frappe

from miyano_erp.vietnam_accounting.constants import CHART_NAME

HERE = os.path.dirname(__file__)
TT99_CHART_PATH = os.path.join(HERE, "chart_of_accounts", "vn_chart_of_accounts.json")
VN_TAX_PATH = os.path.join(HERE, "data", "country_wise_tax_vietnam.json")
STANDARD_CHARTS = ("Standard", "Standard with Numbers")


def load_tt99_chart() -> dict:
	with open(TT99_CHART_PATH, encoding="utf-8") as f:
		return json.load(f)


def load_vn_tax_data() -> dict:
	"""Mẫu thuế GTGT VN trên tài khoản TT99 (dạng chi tiết của country_wise_tax.json)."""
	with open(VN_TAX_PATH, encoding="utf-8") as f:
		return json.load(f)


def app_charts_for_country(country) -> list[str]:
	"""Hệ thống tài khoản app cung cấp cho một nước — theo đúng luật lọc của lõi.

	Lõi chọn tệp theo mã nước (`vn…`) và bỏ tệp `"disabled": "Yes"` trừ khi bật
	`allow_unverified_charts`.
	"""
	country_code = frappe.get_cached_value("Country", country, "code")
	if not country_code:
		return []
	chart = load_tt99_chart()
	if (chart.get("country_code") or "").lower() != country_code.lower():
		return []
	if chart.get("disabled", "No") == "No" or frappe.local.flags.allow_unverified_charts:
		return [chart["name"]]
	return []


@frappe.whitelist()
def get_charts_for_country(country, with_standard=False):
	"""Thay API lõi `chart_of_accounts.get_charts_for_country` (override_whitelisted_methods).

	Setup wizard và form Company gọi API này để liệt kê hệ thống tài khoản theo nước.
	Lấy danh sách của lõi, thêm TT99 của app, rồi áp lại đúng luật của lõi: chỉ thêm
	"Standard…" khi không có đúng một hệ thống tài khoản riêng, hoặc khi được yêu cầu.
	"""
	from erpnext.accounts.doctype.account.chart_of_accounts.chart_of_accounts import (
		get_charts_for_country as core_get_charts_for_country,
	)

	charts = [c for c in core_get_charts_for_country(country, with_standard=True) if c not in STANDARD_CHARTS]
	charts += [c for c in app_charts_for_country(country) if c not in charts]

	if len(charts) != 1 or with_standard:
		charts += list(STANDARD_CHARTS)
	return charts


def is_tt99_chart(chart_template) -> bool:
	return chart_template == CHART_NAME
