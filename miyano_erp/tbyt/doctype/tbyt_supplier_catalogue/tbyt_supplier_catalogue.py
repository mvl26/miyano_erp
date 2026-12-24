# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Phụ lục danh mục thiết bị y tế kèm bản cam kết của một nhà cung cấp (FR-17 điểm 2)."""

from frappe.model.document import Document


class TBYTSupplierCatalogue(Document):
	def validate(self):
		# Các dòng và kết quả ghép là của tệp cũ, NCC cũ: bỏ đi để `ghep` đọc lại.
		if not self.is_new() and (self.has_value_changed("tep") or self.has_value_changed("supplier")):
			self.set("dong", [])
