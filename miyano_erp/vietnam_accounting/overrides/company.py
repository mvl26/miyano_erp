# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Company của Miyano: các sửa đổi kế toán VN (TT99) trước đây nằm thẳng trong
`erpnext/setup/doctype/company/company.py` của bản erpnext đã sửa.

Mỗi phương thức gọi phương thức gốc rồi thêm đúng phần Miyano đã sửa, ở cùng vị trí:
- `validate`: điền tiền tệ theo nước trước khi validate (commit d7b5ee2).
- `set_default_accounts`: TK 413 chênh lệch tỷ giá chưa thực hiện (fcad8ea) và tài
  khoản HR/lương 141, 334 (b341a73) — cuối phương thức như bản cũ.
- `_set_default_account`: chọn theo số hiệu tài khoản để kết quả cố định (4a144fe).
- `on_trash`: xoá dòng Asset Category Account của công ty bị xoá (0c56b01).
- `create_default_departments`: bộ phòng ban chuẩn tiếng Việt thay bộ tiếng Anh (74c0e2f).
  Không phải kế toán, nhưng Company chỉ có MỘT lớp override nên đặt ở đây.

Nạp controller này cũng áp các bản vá lõi của app (tạo công ty theo TT99 cần chúng).
"""

import frappe
from erpnext.setup.doctype.company.company import Company

from miyano_erp.vietnam_accounting import core_patches

core_patches.apply()

#: Tài khoản HR / lương theo TT99. Ba trường này do hrms thêm vào Company.
VN_HR_DEFAULT_ACCOUNTS = (
	("default_employee_advance_account", "141"),
	("default_expense_claim_payable_account", "334"),
	("default_payroll_payable_account", "334"),
)


class MiyanoCompany(Company):
	def validate(self):
		self.set_default_currency_from_country()
		super().validate()

	def set_default_currency_from_country(self):
		"""Default the company currency from its country when unset.

		``default_currency`` is mandatory, so a localized company (e.g. a Vietnam
		company -> VND) would otherwise fail to insert without a manual currency.
		Only runs when the field is empty, so it never overrides an explicit choice.
		"""
		if self.default_currency or not self.country:
			return

		from frappe.geo.country_info import get_country_info

		try:
			currency = (get_country_info(self.country) or {}).get("currency")
		except Exception:
			currency = None
		if currency and frappe.db.exists("Currency", currency):
			self.default_currency = currency

	def set_default_accounts(self):
		super().set_default_accounts()

		if not self.unrealized_exchange_gain_loss_account:
			# VN (TT99): đánh giá lại tỷ giá cuối kỳ hạch toán vào TK 413. Only the
			# Vietnam chart defines account 413, so this is naturally VN-scoped.
			unrealized_fx_acct = frappe.db.get_value(
				"Account", {"account_number": "413", "company": self.name, "is_group": 0}
			)
			if unrealized_fx_acct:
				self.db_set("unrealized_exchange_gain_loss_account", unrealized_fx_acct)

		# VN (TT99) HR/Payroll defaults: tạm ứng -> 141, phải trả người lao động
		# (lương + hoàn ứng chi phí) -> 334. Accounts 141/334 exist only on the
		# Vietnam chart, so this is naturally VN-scoped. Uses db_set so the value
		# survives the rest of the insert flow; re-points stale links too.
		for fieldname, account_number in VN_HR_DEFAULT_ACCOUNTS:
			# Trường do hrms thêm: site không cài hrms thì không có cột để ghi.
			if not self.meta.has_field(fieldname):
				continue
			current = self.get(fieldname)
			if current and frappe.db.get_value("Account", current, "company") == self.name:
				continue
			hr_account = frappe.db.get_value(
				"Account", {"account_number": account_number, "company": self.name, "is_group": 0}
			)
			if hr_account:
				self.db_set(fieldname, hr_account)

	def _set_default_account(self, fieldname, account_type):
		if self.get(fieldname):
			return

		# Order by account_number so the chosen default is deterministic when several
		# accounts share a type (e.g. VN hao mòn 2141/2142/2143/2147 -> picks 2141).
		account = frappe.db.get_value(
			"Account",
			{"account_type": account_type, "is_group": 0, "company": self.name},
			order_by="account_number asc, name asc",
		)

		if account:
			self.db_set(fieldname, account)

	def create_default_departments(self):
		"""Thay hẳn phương thức gốc (bản đã sửa cũng thay danh sách bản ghi, giữ cách tạo):
		cấu hình theo phòng ban (thông báo chuỗi cung ứng...) tra phòng theo danh mục chuẩn.

		Đã so với hàm gốc erpnext v15.128.0 và v16.63.0: gốc cây lấy theo `get_root_of` (trong
		`default_department_records`), `rebuild_tree` chỉ truyền doctype (frappe v16 bỏ tham số
		`parent_field`, v15 bỏ qua nó)."""
		from frappe.desk.page.setup_wizard.setup_wizard import make_records
		from frappe.utils.nestedset import rebuild_tree

		from miyano_erp.supply_notification.department_catalog import default_department_records

		records = default_department_records(self.name)

		# Như bản gốc: gốc cây trước, có cập nhật nested set; phần còn lại tắt rồi dựng lại cây.
		make_records(records[:1])

		frappe.local.flags.ignore_update_nsm = True
		make_records(records)
		frappe.local.flags.ignore_update_nsm = False
		rebuild_tree("Department")

	def on_trash(self):
		super().on_trash()

		# Asset Category is a global doc with a per-company child table (keyed on
		# company_name, hence not in the loop above). A row left behind points at
		# accounts deleted with the company, so it fails link validation on EVERY
		# later save of that category — including the one that wires up a new company.
		frappe.db.sql("delete from `tabAsset Category Account` where company_name = %s", self.name)
