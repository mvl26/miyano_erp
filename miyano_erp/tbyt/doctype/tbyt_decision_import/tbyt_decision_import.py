# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Một tệp quyết định phân loại đã có, và kết quả nhập từng dòng (SRS mục 10)."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cstr

from miyano_erp.tbyt.cai_dat import kiem_nguoi_duyet, la_nguoi_duyet
from miyano_erp.tbyt.nhap_phu_luc import tep_doc_duoc


class TBYTDecisionImport(Document):
	def onload(self):
		self.set_onload("co_the_duyet", la_nguoi_duyet())

	def validate(self):
		"""Các dòng là vết của tệp đã nhập: chỉ `chuyen_du_lieu.nhap` ghi, và tệp không thay được nữa."""
		if self.flags.tbyt_he_thong:
			return
		truoc = self.get_doc_before_save()
		if _cac_dong(self) != _cac_dong(truoc) or cstr(self.ma_bam) != cstr(truoc and truoc.ma_bam):
			frappe.throw(_("Rows are read from the file and cannot be changed by hand."))
		if self.has_value_changed("tep"):
			kiem_nguoi_duyet()
			if self.dong:
				frappe.throw(_("The file has already been read. Create a new import for another file."))
			# Phải kiểm ở đây: sau khi lưu, Frappe chép bản ghi File cho người lưu và họ đọc được tệp.
			if self.tep:
				tep_doc_duoc(self.tep)


def _cac_dong(doc) -> list[dict]:
	if not doc:
		return []
	truong = [df.fieldname for df in frappe.get_meta("TBYT Decision Import Item").fields]
	return [{ten: cstr(dong.get(ten)) for ten in ("name", *truong)} for dong in doc.dong]
