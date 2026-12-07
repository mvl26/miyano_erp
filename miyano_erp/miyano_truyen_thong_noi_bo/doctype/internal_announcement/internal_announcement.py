# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam
# For license information, please see license.txt

from frappe.model.document import Document

from miyano_erp.miyano_truyen_thong_noi_bo import thong_bao


class InternalAnnouncement(Document):
	def validate(self):
		# Server Script gốc "Thông báo nội bộ - Tính người nhận" (Before Save)
		thong_bao.tinh_nguoi_nhan(self)

	def on_submit(self):
		# Server Script gốc "Thông báo nội bộ - Phát hành & gửi email" (After Submit)
		thong_bao.phat_hanh(self)
