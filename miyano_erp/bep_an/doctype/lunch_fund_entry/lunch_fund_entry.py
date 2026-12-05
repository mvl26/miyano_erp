# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam
# For license information, please see license.txt

from frappe.model.document import Document

from miyano_erp.bep_an import quy


class LunchFundEntry(Document):
	def validate(self):
		quy.kiem_tra_va_tinh_thu_thang(self)

	def before_submit(self):
		quy.chan_chi_vuot_ton(self)

	def on_submit(self):
		quy.cap_nhat_chi_thuc_te(self)

	def on_cancel(self):
		quy.cap_nhat_chi_thuc_te(self)
