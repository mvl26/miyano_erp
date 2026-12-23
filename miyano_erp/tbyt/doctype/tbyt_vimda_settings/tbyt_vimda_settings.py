# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Cài đặt công cụ VIMDA. Mọi kiểu chạy tự động mặc định TẮT."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from miyano_erp.tbyt.vimda.client import KHOANG_TOI_THIEU


class TBYTVIMDASettings(Document):
	def validate(self):
		if flt(self.khoang_yeu_cau) < KHOANG_TOI_THIEU:
			self.khoang_yeu_cau = KHOANG_TOI_THIEU
		if (self.tra_lai_sau_ngay or 0) < 1:
			self.tra_lai_sau_ngay = 30
		for d in self.so_mau:
			if not (d.so or "").strip():
				frappe.throw(_("Sentinel row {0}: Number is required.").format(d.idx))
