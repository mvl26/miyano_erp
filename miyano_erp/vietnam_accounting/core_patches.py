# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Vá hàm lõi ERPNext tập trung — bậc 3 của thang thay sửa lõi.

Chỉ dùng khi bậc 1 (Custom Field, Property Setter…) và bậc 2 (hook, override) không làm
được. Mọi bản vá của app nằm trong tệp này. Mỗi bản vá có:

- lý do (`reason`) và test (`vietnam_accounting/tests/test_core_patches.py`);
- các mã băm sha256 mã nguồn hàm gốc (`inspect.getsource`) đã xem lại: ERPNext v15.83.0,
  v15.128.0 (production từ 10/12/2026), v16.63.0. Hàm gốc khác mọi mã băm (nâng ERPNext, ai
  đó sửa lõi) thì bản vá KHÔNG được áp và lỗi được ghi lại: người nâng cấp phải đọc lại hàm
  gốc, sửa bản vá rồi thêm mã băm.

`apply()` chạy lại nhiều lần không sao. Nó được gọi ở mọi điểm vào cần bản vá: khi nạp
controller Company của app (`overrides/company.py`) và khi nạp module kế toán VN.
"""

import hashlib
import importlib
import inspect
import sys
from dataclasses import dataclass, field

import frappe
from frappe import _


@dataclass(frozen=True)
class CorePatch:
	key: str
	module: str
	attr: str  # "ham" hoặc "Lop.phuong_thuc"
	sha256: tuple[str, ...]  # mã nguồn hàm gốc đã xem lại
	factory: str  # hàm trong tệp này: nhận hàm gốc, trả hàm thay thế
	reason: str
	also_bound_in: tuple[str, ...] = field(default_factory=tuple)


PATCHES = (
	CorePatch(
		key="tt99_get_chart",
		module="erpnext.accounts.doctype.account.chart_of_accounts.chart_of_accounts",
		attr="get_chart",
		sha256=(
			"f3f6847b4834c7bee2cda75e4d5ff5e4c5865791a334a52ca5566a1d29bff145",  # v15.83.0
			# v15.128.0 = v16.63.0: nhánh `existing_company` thêm `frappe.has_permission("Company",
			# ..., throw=True)`, thêm chú thích nosemgrep. `_wrap_get_chart` chuyển nhánh đó cho hàm
			# gốc nên giữ được bước kiểm quyền mới.
			"92140a64a37246c0e10f7ff3b5e37be820c67aca82e5c02b684672ac5c7856c0",
		),
		factory="_wrap_get_chart",
		reason=(
			"Lõi chỉ đọc hệ thống tài khoản trong thư mục của erpnext. Tạo công ty theo "
			"TT99 (create_charts) cần đọc được tệp TT99 nằm trong app."
		),
	),
	CorePatch(
		key="vn_tax_templates",
		module="erpnext.setup.setup_wizard.operations.taxes_setup",
		attr="setup_taxes_and_charges",
		sha256=(
			"fae8bd20bfb58b3588db8efee79a5ac52f6bdc4d57e255c5e49fe55353b36b8c",  # v15.83.0
			# v15.128.0 = v16.63.0: chỉ thêm chú thích nosemgrep. Các bước `_wrap_setup_taxes_and_charges`
			# chép (kiểm công ty, from_detailed_data, update_regional_tax_settings) không đổi.
			"727dc78777022f988afe7281af187e10569e132d95ab4ab7bbee6d8d6e77818f",
		),
		factory="_wrap_setup_taxes_and_charges",
		reason=(
			"Lõi đọc mẫu thuế theo nước từ country_wise_tax.json của erpnext; mục Vietnam "
			"của bản gốc không khớp tài khoản TT99. Công ty VN lấy mẫu GTGT TT99 của app."
		),
		# company.py import thẳng hàm này bằng tên ở đầu tệp.
		also_bound_in=("erpnext.setup.doctype.company.company",),
	),
	CorePatch(
		key="vn_country_fixtures",
		module="erpnext.setup.doctype.company.company",
		attr="install_country_fixtures",
		sha256=(
			"5a2f130b4b5c359f930589876dfd646120948ae4ada166128653515c01d467fc",
		),  # v15.83 = v15.128 = v16.63
		factory="_wrap_install_country_fixtures",
		reason=(
			"Khi tạo công ty, lõi chỉ gọi erpnext.regional.<nước>.setup.setup — đúng chỗ, "
			"đúng thứ tự (sau tạo tài khoản, trước mẫu thuế và tài khoản mặc định). Thiết "
			"lập công ty VN nay nằm trong app nên phải được gọi ở cùng vị trí đó."
		),
	),
	CorePatch(
		key="accounting_period_bootstrap",
		module="erpnext.accounts.doctype.accounting_period.accounting_period",
		attr="AccountingPeriod.bootstrap_doctypes_for_closing",
		sha256=(
			"413553b67a960121eb8919f55cab9348a11b407ef2c575d3a1a5dff2f62c6043",
		),  # v15.83 = v15.128 = v16.63
		factory="_wrap_bootstrap_doctypes_for_closing",
		reason=(
			"Lỗi lõi: get_doctypes_for_closing trả dict (vì whitelisted cho client) nhưng "
			"bootstrap đọc như object, nên tạo Accounting Period từ server (kết chuyển 911 "
			"khoá kỳ) hỏng. Nên gửi PR sửa lên ERPNext rồi bỏ bản vá này."
		),
	),
)

APPLIED: dict[str, bool] = {}
FAILED: dict[str, str] = {}


def source_hash(func) -> str:
	return hashlib.sha256(inspect.getsource(func).encode()).hexdigest()


def apply():
	for patch in PATCHES:
		if patch.key in APPLIED or patch.key in FAILED:
			continue
		try:
			_apply(patch)
		except Exception as e:
			_fail(patch, f"lỗi khi vá: {e!r}")


def _resolve(patch: CorePatch):
	module = importlib.import_module(patch.module)
	*cls, name = patch.attr.split(".")
	owner = getattr(module, cls[0]) if cls else module
	return module, owner, name


def _apply(patch: CorePatch):
	_module, owner, name = _resolve(patch)
	original = getattr(owner, name)
	if getattr(original, "_miyano_core_patch", None) == patch.key:
		APPLIED[patch.key] = True
		return

	actual = source_hash(original)
	if actual not in patch.sha256:
		_fail(
			patch, f"hàm gốc {patch.module}.{patch.attr} đã đổi (sha256 {actual}), bản vá chưa được xem lại"
		)
		return

	replacement = globals()[patch.factory](original)
	replacement._miyano_core_patch = patch.key
	replacement._miyano_original = original
	setattr(owner, name, replacement)
	for other in patch.also_bound_in:
		other_module = importlib.import_module(other)
		if getattr(other_module, name, None) is original:
			setattr(other_module, name, replacement)
	APPLIED[patch.key] = True


def _fail(patch: CorePatch, message: str):
	FAILED[patch.key] = message
	print(f"miyano_erp.vietnam_accounting.core_patches: KHÔNG vá {patch.key}: {message}", file=sys.stderr)


# --- Hàm thay thế ------------------------------------------------------------------------


def _wrap_get_chart(original):
	def get_chart(chart_template, existing_company=None):
		from miyano_erp.vietnam_accounting.chart import is_tt99_chart, load_tt99_chart

		if not existing_company and is_tt99_chart(chart_template):
			return load_tt99_chart().get("tree")
		return original(chart_template, existing_company)

	return get_chart


def _wrap_setup_taxes_and_charges(original):
	def setup_taxes_and_charges(company_name: str, country: str):
		if country != "Vietnam":
			return original(company_name, country)

		from erpnext.setup.setup_wizard.operations import taxes_setup

		from miyano_erp.vietnam_accounting.chart import load_vn_tax_data

		# Cùng các bước của hàm gốc, chỉ khác nguồn dữ liệu (dạng chi tiết sẵn).
		if not frappe.db.exists("Company", company_name):
			frappe.throw(_("Company {} does not exist yet. Taxes setup aborted.").format(company_name))
		taxes_setup.from_detailed_data(company_name, load_vn_tax_data())
		taxes_setup.update_regional_tax_settings(country, company_name)

	return setup_taxes_and_charges


def _wrap_install_country_fixtures(original):
	def install_country_fixtures(company, country):
		if country != "Vietnam":
			return original(company, country)

		from miyano_erp.vietnam_accounting.setup import setup as setup_vietnam

		# Cùng cách xử lý lỗi của hàm gốc.
		try:
			setup_vietnam(company, False)
		except Exception:
			frappe.log_error("Unable to set country fixtures")
			frappe.throw(
				_("Failed to setup defaults for country {0}. Please contact support.").format(
					frappe.bold(country)
				)
			)

	return install_country_fixtures


def _wrap_bootstrap_doctypes_for_closing(original):
	def bootstrap_doctypes_for_closing(self):
		# Như hàm gốc, chỉ đọc khoá dict thay vì thuộc tính.
		if len(self.closed_documents) == 0:
			for doctype_for_closing in self.get_doctypes_for_closing():
				self.append(
					"closed_documents",
					{
						"document_type": doctype_for_closing.get("document_type"),
						"closed": doctype_for_closing.get("closed"),
					},
				)

	return bootstrap_doctypes_for_closing
