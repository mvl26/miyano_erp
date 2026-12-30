# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, getdate, today

from miyano_erp.tbyt import cai_dat


class TBYTSettings(Document):
	def onload(self):
		# Site có từ trước ô này: hiện đúng số ngày đang chạy, không để trống
		self.so_ngay_tra_lai = cint(self.so_ngay_tra_lai) or cai_dat.SO_NGAY_TRA_LAI_MAC_DINH

	def validate(self):
		self._kiem_so_ngay_tra_lai()
		ngay_cu, da_kich_hoat = cai_dat.doc_ngay_chay()
		if bool(cint(self.da_kich_hoat)) != da_kich_hoat:
			frappe.throw(
				_(
					"Activated is set by the system from the Go-live Date and cannot be edited. Reload the form and try again."
				)
			)
		# Xoá trống là đường lùi khi có sự cố: không điều kiện nào được cản.
		if not self.ngay_chay:
			return

		ngay_chay = getdate(self.ngay_chay)
		if da_kich_hoat:
			if ngay_chay != ngay_cu:
				frappe.throw(
					_("The control is already active. The Go-live Date can only be cleared, not changed.")
				)
		elif ngay_chay < getdate(today()):
			frappe.throw(_("The Go-live Date cannot be in the past."))

		cai_dat.kiem_co_nguoi_duyet([dong.user for dong in self.nguoi_duyet])
		if not da_kich_hoat:
			cai_dat.kiem_ban_va()

	def _kiem_so_ngay_tra_lai(self):
		if not cint(self.so_ngay_tra_lai):
			self.so_ngay_tra_lai = cai_dat.SO_NGAY_TRA_LAI_MAC_DINH
		elif cint(self.so_ngay_tra_lai) < cai_dat.SO_NGAY_TRA_LAI_TOI_THIEU:
			frappe.throw(
				_("Days Between VIMDA Lookups must be at least {0}.").format(
					cai_dat.SO_NGAY_TRA_LAI_TOI_THIEU
				)
			)

	def on_update(self):
		if not self.ngay_chay:
			cai_dat.tat()
			self.da_kich_hoat = 0
		elif cai_dat.kich_hoat():
			self.da_kich_hoat = 1

	def on_trash(self):
		if cai_dat.doc_ngay_chay()[1]:
			frappe.throw(_("The control is active. Clear the Go-live Date before deleting these settings."))
