# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Văn bản thu hồi đã quét trên VIMDA. CHỈ THÊM: không sửa, không xóa."""

from frappe.model.document import Document

from miyano_erp.tbyt.vimda.chi_them import chan_sua, chan_xoa


class TBYTVIMDARecall(Document):
	def validate(self):
		chan_sua(self)

	def on_trash(self):
		chan_xoa(self)
