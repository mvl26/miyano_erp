# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Kết quả một lần tra VIMDA. CHỈ THÊM: không sửa, không xóa (prompt giao việc)."""

from frappe.model.document import Document

from miyano_erp.tbyt.vimda.chi_them import chan_sua, chan_xoa


class TBYTVIMDACheck(Document):
	def validate(self):
		chan_sua(self)

	def on_trash(self):
		chan_xoa(self)
