# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Lượt chạy công cụ VIMDA. Chỉ công cụ ghi (cờ `tu_cong_cu`); không xóa."""

import frappe
from frappe import _
from frappe.model.document import Document

from miyano_erp.tbyt.vimda.chi_them import chan_xoa


class TBYTVIMDARun(Document):
	def validate(self):
		if not self.is_new() and not self.flags.tu_cong_cu:
			frappe.throw(_("VIMDA runs are written by the crawler only."), frappe.PermissionError)

	def on_trash(self):
		chan_xoa(self)
