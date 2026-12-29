# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Danh mục 23 loại chứng từ TBYT và mức áp dụng của chúng theo phân loại."""

import frappe
from frappe import _
from frappe.model.document import Document

from miyano_erp.tbyt.constants import LEVEL_BB_STAR, LEVEL_TH


class TBYTDocumentType(Document):
	def validate(self):
		self._validate_one_rule_per_device_class()
		self._kiem_muc_co_dieu_kien()

	def _validate_one_rule_per_device_class(self):
		"""Hai dòng cùng phân loại làm mức áp dụng thành nhập nhằng."""
		seen = set()
		for row in self.rules:
			if row.device_class in seen:
				frappe.throw(
					_("Classification {0} is entered twice in the rules table.").format(row.device_class)
				)
			seen.add(row.device_class)

	def _kiem_muc_co_dieu_kien(self):
		"""Điều kiện chỉ có nghĩa với BB* và TH; gắn vào mức khác là nhập nhầm."""
		for row in self.rules:
			if row.condition and row.level not in (LEVEL_BB_STAR, LEVEL_TH):
				frappe.throw(
					_(
						"Classification row {0}: a condition is only used for level {1}, not for level {2}."
					).format(row.device_class, f"{LEVEL_BB_STAR}, {LEVEL_TH}", row.level)
				)

	def level_for(self, device_class: str) -> tuple[str | None, str | None]:
		"""Trả về (mức, điều kiện) của một phân loại, hoặc (None, None) nếu không khai."""
		for row in self.rules:
			if row.device_class == device_class:
				return row.level, row.condition
		return None, None
