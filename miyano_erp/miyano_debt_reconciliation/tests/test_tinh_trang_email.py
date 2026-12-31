# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Cột "Tình trạng email" của báo cáo Tình trạng đối chiếu công nợ."""

import frappe
from frappe.tests.utils import FrappeTestCase

from miyano_erp.miyano_debt_reconciliation import constants as C
from miyano_erp.miyano_debt_reconciliation.report.tinh_trang_doi_chieu_cong_no.tinh_trang_doi_chieu_cong_no import (
	get_email_status,
)


class TestTinhTrangEmail(FrappeTestCase):
	def test_theo_hang_doi_email_khong_theo_trang_thai_bien_ban(self):
		for status, queue, trong_hang_doi, mong_doi in (
			(C.STATUS_DRAFT, None, {}, None),
			(C.STATUS_SENT, "q", {"q": "Not Sent"}, "Waiting to Send"),
			(C.STATUS_SENT, "q", {"q": "Sent"}, "Sent"),
			(C.STATUS_SENT, "q", {"q": "Error"}, "Error"),
			(C.STATUS_MATCHED, "q", {}, "Email Log Deleted"),
			# gửi lại bị lỗi: biên bản còn giữ mã hàng đợi của lần gửi trước
			(C.STATUS_SEND_FAILED, "q", {"q": "Sent"}, "Error"),
		):
			with self.subTest(status=status, trong_hang_doi=trong_hang_doi):
				row = frappe._dict(status=status, email_queue=queue)
				ket_qua = get_email_status(row, trong_hang_doi)
				self.assertEqual(ket_qua, frappe._(mong_doi) if mong_doi else None)
