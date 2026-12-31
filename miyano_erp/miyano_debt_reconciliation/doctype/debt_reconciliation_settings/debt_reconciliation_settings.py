# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, now_datetime


class DebtReconciliationSettings(Document):
	def validate(self):
		for fieldname, low, high in (
			("generation_day", 1, 28),
			("generation_hour", 0, 23),
			("response_deadline_day", 1, 28),
		):
			value = cint(self.get(fieldname))
			if not low <= value <= high:
				frappe.throw(
					_("{0} must be in the range {1} to {2}.").format(
						_(self.meta.get_label(fieldname)), low, high
					)
				)

		self.validate_auto_submit()

	def validate_auto_submit(self):
		if not cint(self.auto_submit):
			return
		day, hour = cint(self.auto_submit_day), cint(self.auto_submit_hour)
		for fieldname, value, low, high in (
			("auto_submit_day", day, 1, 28),
			("auto_submit_hour", hour, 0, 23),
		):
			if not low <= value <= high:
				frappe.throw(
					_("{0} must be in the range {1} to {2}.").format(
						_(self.meta.get_label(fieldname)), low, high
					)
				)
		if cint(self.auto_generate) and (day, hour) <= (
			cint(self.generation_day),
			cint(self.generation_hour),
		):
			frappe.throw(_("The Submit & Send time must be after the statement generation time."))
		if day > cint(self.response_deadline_day):
			frappe.throw(_("Submit & Send Day cannot be later than the Response & Signed Copy Due Day."))
		if not (self.reminder_recipients or "").strip():
			frappe.throw(
				_(
					"Enter Deadline Reminder & Summary Recipients: they are told which statements were not sent automatically."
				)
			)
		self.skip_month_already_past()

	def skip_month_already_past(self):
		"""Bật hoặc đổi lịch sau giờ gửi của tháng này thì bắt đầu từ tháng sau, không gửi ngay lúc lưu."""
		if not any(self.has_value_changed(f) for f in ("auto_submit", "auto_submit_day", "auto_submit_hour")):
			return
		now = now_datetime()
		if (now.day, now.hour) > (cint(self.auto_submit_day), cint(self.auto_submit_hour)):
			self.auto_submit_last_month = now.strftime("%Y-%m")
			frappe.msgprint(
				_("This month's Submit & Send time has already passed; automatic sending starts next month.")
			)
		else:
			self.auto_submit_last_month = None
