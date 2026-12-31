# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Tự động duyệt và gửi biên bản theo ngày giờ trong Cài đặt."""

from datetime import datetime
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase

from miyano_erp.miyano_debt_reconciliation import auto_submit, tasks
from miyano_erp.miyano_debt_reconciliation import constants as C
from miyano_erp.miyano_debt_reconciliation.doctype.debt_reconciliation_settings import (
	debt_reconciliation_settings as cai_dat,
)
from miyano_erp.miyano_debt_reconciliation.generation import build_statement
from miyano_erp.miyano_debt_reconciliation.tests.utils import get_company, make_party, post

FROM, TO = "2026-03-01", "2026-03-31"


class TestSubmitPeriod(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.company = get_company("_Test DR Gen", "TDRG")

	def make(self, from_date=FROM, to_date=TO, **party_fields):
		party_fields.setdefault("reconciliation_email", "ncc@example.com")
		party = make_party("Supplier", **party_fields)
		post(self.company, "Supplier", party, 0, 500_000, from_date)
		name, _ = build_statement(self.company, "Supplier", party, from_date, to_date, C.SOURCE_AUTO)
		return frappe.get_doc(C.DOCTYPE, name)

	def test_submits_and_sends_only_safe_statements(self):
		ok = self.make()
		with_interest = self.make()
		with_interest.interest_in_period = 5_000
		with_interest.save()
		hold = self.make()
		hold.db_set("hold_auto_submit", 1)
		no_email = self.make(reconciliation_email=None)
		excluded = self.make()
		frappe.db.set_value("Supplier", excluded.party, "exclude_reconciliation", 1)
		changed = self.make()
		post(self.company, "Supplier", changed.party, 0, 1_000, "2026-03-20")
		old_period = self.make("2026-02-01", "2026-02-28")

		result = auto_submit.submit_period(FROM, TO)

		for doc in (ok, with_interest):
			self.assertIn(doc.name, result["submitted"])
			self.assertEqual(frappe.db.get_value(C.DOCTYPE, doc.name, "status"), C.STATUS_SENT)
		held = {r["name"] for r in result["held"]}
		for doc in (hold, no_email, excluded, changed):
			self.assertIn(doc.name, held)
			self.assertEqual(frappe.db.get_value(C.DOCTYPE, doc.name, "docstatus"), 0)
		self.assertEqual(frappe.db.get_value(C.DOCTYPE, old_period.name, "docstatus"), 0)


class TestSchedule(FrappeTestCase):
	def setUp(self):
		self.dat(auto_submit=1, auto_submit_day=3, auto_submit_hour=10, auto_submit_last_month=None)

	def dat(self, **values):
		frappe.db.set_single_value(C.SETTINGS, values)

	def chay(self, *gio):
		"""Scheduler gọi lúc ``gio``; trả về số lần đợt gửi thực sự chạy."""
		now = datetime(*gio)
		with (
			patch.object(tasks, "now_datetime", return_value=now),
			patch.object(auto_submit, "now_datetime", return_value=now),
			patch.object(auto_submit, "submit_period") as submit,
		):
			submit.return_value = {"submitted": [], "held": [], "failed": []}
			tasks.auto_submit()
		return submit.call_count

	def test_runs_once_a_month_from_the_configured_time(self):
		self.assertEqual(self.chay(2026, 4, 3, 9, 59), 0)
		self.assertEqual(self.chay(2026, 4, 3, 10, 2), 1)
		self.assertEqual(self.chay(2026, 4, 3, 11, 2), 0)
		self.assertEqual(self.chay(2026, 5, 1, 12, 0), 0)
		self.assertEqual(self.chay(2026, 5, 4, 8, 0), 1)  # scheduler dừng đúng giờ gửi: gửi bù

	def test_off_by_default_setting_does_nothing(self):
		self.dat(auto_submit=0)
		self.assertEqual(self.chay(2026, 4, 3, 10, 2), 0)

	def luu(self, now, **values):
		settings = frappe.get_doc(C.SETTINGS)
		settings.update({"reminder_recipients": "Administrator", **values})
		with patch.object(cai_dat, "now_datetime", return_value=now):
			settings.save()
		return settings

	def test_enabling_after_the_time_starts_next_month(self):
		self.dat(auto_submit=0)
		self.luu(datetime(2026, 4, 15, 9, 0), auto_submit=1)
		self.assertEqual(self.chay(2026, 4, 15, 10, 0), 0)
		self.assertEqual(self.chay(2026, 5, 3, 10, 0), 1)

	def test_invalid_schedule_is_rejected(self):
		now = datetime(2026, 4, 1, 9, 0)
		for values in (
			{"auto_submit_day": 0},
			{"auto_submit_day": 29},
			{"auto_generate": 1, "generation_day": 3, "generation_hour": 10},
			{"response_deadline_day": 2},
			{"reminder_recipients": ""},
		):
			with self.subTest(values):
				self.assertRaises(frappe.ValidationError, self.luu, now, **values)
