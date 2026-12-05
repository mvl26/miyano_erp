# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam
# For license information, please see license.txt

from frappe.model.document import Document

from miyano_erp.bep_an import suat_an


class LunchAdjustment(Document):
	def validate(self):
		suat_an.kiem_tra_dieu_chinh(self)
