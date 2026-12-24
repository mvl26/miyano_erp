# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

from frappe.model.document import Document

from miyano_erp.tbyt.cai_dat import kiem_nguoi_duyet


class TBYTItemGroupOwner(Document):
	def validate(self):
		kiem_nguoi_duyet()

	def on_trash(self):
		kiem_nguoi_duyet()
