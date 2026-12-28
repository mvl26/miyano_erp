# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

from frappe.model.document import Document


class TBYTVIMDAFile(Document):
	"""Một tệp trong hồ sơ VIMDA của một số lưu hành: máy đọc được gì, đã thành chứng từ hay chưa.

	Chỉ `tep_ho_so` ghi. Người dùng xử lý trên form số lưu hành.
	"""
