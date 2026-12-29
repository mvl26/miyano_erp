# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Phụ lục danh mục thiết bị y tế kèm bản cam kết của một nhà cung cấp (FR-17 điểm 2)."""

import frappe
from frappe import _
from frappe.model.document import Document

from miyano_erp.tbyt.nhap_phu_luc import tep_doc_duoc


class TBYTSupplierCatalogue(Document):
	def validate(self):
		# Các dòng và kết quả ghép là của tệp cũ, NCC cũ: bỏ đi để `ghep` đọc lại.
		if not self.is_new() and (self.has_value_changed("tep") or self.has_value_changed("supplier")):
			self.set("dong", [])
		# Phải kiểm ở đây: sau khi lưu, Frappe chép bản ghi File cho người lưu và họ đọc được tệp.
		# Thiếu tệp thì để Frappe báo trường bắt buộc.
		if self.tep and self.has_value_changed("tep"):
			tep_doc_duoc(self.tep)
		self._chan_dong_them_tay()

	def _chan_dong_them_tay(self):
		"""Dòng chỉ do `ghep` đọc từ tệp; có dòng gõ tay thì tệp không được đọc nữa."""
		if self.flags.tu_tep:
			return
		truoc = self.get_doc_before_save()
		cu = {dong.name for dong in truoc.dong} if truoc else set()
		if any(dong.name not in cu for dong in self.dong):
			frappe.throw(_("Rows are read from the file and cannot be added by hand."))
