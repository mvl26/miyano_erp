# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

import frappe
from frappe.model.document import Document


class IncomingEInvoice(Document):
	"""Hóa đơn điện tử đầu vào. Dữ liệu do `dau_vao/nhan.py` ghi từ file XML; kế toán chỉ ghi chú và
	đánh dấu đã xử lý."""

	def validate(self):
		if not self.processed:
			self.processed_by = self.processed_on = None
		elif not self.processed_by:
			self.processed_by = frappe.session.user
			self.processed_on = frappe.utils.now_datetime()
