# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Tự động duyệt (Submit) và gửi biên bản theo lịch trong Cài đặt đối chiếu công nợ.

Chỉ xét biên bản Nháp của tháng liền trước. Bản không chắc đúng (thiếu email, sổ đã đổi sau khi
lấy số…) giữ nguyên Nháp để kế toán xử lý và gửi tay. Duyệt xong thì ``on_submit`` đưa việc gửi
email vào hàng đợi, như khi duyệt tay.
"""

import frappe
from frappe import _
from frappe.utils import cint, flt, now_datetime, validate_email_address

from miyano_erp.miyano_debt_reconciliation import constants as C
from miyano_erp.miyano_debt_reconciliation import figures
from miyano_erp.miyano_debt_reconciliation.generation import (
	get_reminder_recipients,
	make_notification,
	previous_month,
)


def run():
	"""Job nền. Cả đợt nằm trong một giao dịch: hỏng giữa chừng thì chưa bản nào được duyệt hay gửi."""
	month = now_datetime().strftime("%Y-%m")
	# Đọc lại từ DB: job có thể nằm chờ trong hàng đợi, trong lúc đó Cài đặt đã đổi
	settings = frappe.get_doc(C.SETTINGS)
	if not cint(settings.auto_submit) or settings.auto_submit_last_month == month:
		return
	from_date, to_date = previous_month()
	result = submit_period(from_date, to_date)
	frappe.db.set_single_value(C.SETTINGS, "auto_submit_last_month", month)
	notify_result(result, from_date, to_date)
	return result


def submit_period(from_date, to_date):
	result = {"submitted": [], "held": [], "failed": []}
	names = frappe.get_all(
		C.DOCTYPE,
		filters={"docstatus": 0, "from_date": from_date, "to_date": to_date},
		pluck="name",
		order_by="name",
	)
	for name in names:
		try:
			frappe.db.savepoint("dr_auto_submit")
			doc = frappe.get_doc(C.DOCTYPE, name)
			reason = get_hold_reason(doc)
			if reason:
				doc.add_comment("Info", _("Not sent automatically: {0}").format(reason))
				result["held"].append({"name": name, "party": doc.party_name, "reason": reason})
				continue
			doc.submit()
			result["submitted"].append(name)
		except Exception as e:
			frappe.db.rollback(save_point="dr_auto_submit")
			frappe.clear_last_message()
			result["failed"].append({"name": name, "party": "", "reason": str(e) or e.__class__.__name__})
			frappe.log_error(
				title=_("Automatic statement submission failed: {0}").format(name),
				reference_doctype=C.DOCTYPE,
				reference_name=name,
			)
	return result


def get_hold_reason(doc):
	"""Lý do không tự gửi biên bản; ``None`` là gửi được."""
	if doc.hold_auto_submit:
		return _("Automatic sending is on hold.")
	if frappe.db.get_value(doc.party_type, doc.party, "exclude_reconciliation"):
		return _('The party has "Exclude from Reconciliation" enabled.')
	email = (doc.reconciliation_email or "").strip()
	if not email:
		return _("The party has no reconciliation email.")
	if not validate_email_address(email):
		return _("Invalid reconciliation email format: {0}").format(email)
	if not doc.figures_fetched_on:
		return _("Figures have not been fetched from the ledger.")
	if ledger_changed(doc):
		return _("The ledger has changed since the figures were fetched.")
	return None


def ledger_changed(doc):
	"""Không tự lấy lại số: ``fetch_figures`` xoá phần lãi quá hạn kế toán đã nhập tay."""
	totals = figures.get_gl_totals(
		doc.company, doc.party_type, doc.from_date, doc.to_date, party=doc.party
	).get(doc.party)
	now = figures.compute_from_totals(doc.party_type, totals)
	return (
		flt(doc.signed_opening_principal(), 0),
		flt(doc.debit_in_period, 0),
		flt(doc.credit_in_period, 0),
	) != (flt(now.opening, 0), flt(now.debit_in_period, 0), flt(now.credit_in_period, 0))


def notify_result(result, from_date, to_date):
	subject = _(
		"Automatic sending of debt reconciliation statements for {0} - {1}: {2} submitted, {3} on hold, {4} failed"
	).format(
		frappe.utils.formatdate(from_date),
		frappe.utils.formatdate(to_date),
		len(result["submitted"]),
		len(result["held"]),
		len(result["failed"]),
	)
	lines = [
		frappe.utils.escape_html(" - ".join(p for p in (r["name"], r["party"], r["reason"]) if p))
		for r in result["held"] + result["failed"]
	]
	make_notification(get_reminder_recipients(), subject, "<br>".join(lines))
