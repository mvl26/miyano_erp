# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Yêu cầu nhà cung cấp bổ sung số lưu hành, hồ sơ của một mặt hàng (FR-09)."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import escape_html

from miyano_erp.tbyt.constants import YC_DA_GUI, YC_DA_PHAN_HOI, YC_DONG, YC_HUY, YC_NHAP
from miyano_erp.tbyt.ho_so_ncc import email_lien_he
from miyano_erp.tbyt.trang_thai import khoa_va_doc_trang_thai

DUONG_DI = {
	YC_NHAP: (YC_DA_GUI, YC_HUY),
	YC_DA_GUI: (YC_DA_PHAN_HOI, YC_DONG, YC_HUY),
	YC_DA_PHAN_HOI: (YC_DONG,),
}


class TBYTSupplierRequest(Document):
	def validate(self):
		if self.is_new():
			self.trang_thai, self.ngay_gui, self.han_phan_hoi = YC_NHAP, None, None
			if not self.flags.tbyt_he_thong:
				self._chan_nhap_thu_hai()
		elif not self.flags.tbyt_chuyen:
			self._giu_trang_thai()
		if self.trang_thai == YC_NHAP:
			self._dien_email()

	def chuyen(self, den: str, **truong) -> None:
		"""Đổi trạng thái theo `DUONG_DI`, ghi cùng lúc `truong`. Không kiểm quyền: nơi gọi phải kiểm."""
		if den not in DUONG_DI.get(self.trang_thai, ()):
			frappe.throw(
				_("Request {0} is {1} and cannot be changed to {2}.").format(
					escape_html(self.name), _(self.trang_thai), _(den)
				)
			)
		self.update({"trang_thai": den, **truong})
		self.flags.tbyt_chuyen = True
		self.flags.ignore_links = True  # mặt hàng, NCC đã xoá thì yêu cầu vẫn đóng, huỷ được
		self.save(ignore_permissions=True)
		self.flags.tbyt_chuyen = False

	def _chan_nhap_thu_hai(self) -> None:
		# Khoá mặt hàng rồi mới tìm, như lúc hệ thống tạo nháp: hai phiên không cùng tạo được.
		khoa_va_doc_trang_thai(self.mat_hang)
		nhap = frappe.db.get_value(
			self.doctype, {"mat_hang": self.mat_hang, "trang_thai": YC_NHAP}, "name", for_update=True
		)
		if nhap:
			frappe.throw(
				_("Item {0} already has a draft request: {1}. Please edit that one.").format(
					escape_html(self.mat_hang), escape_html(nhap)
				)
			)

	def _giu_trang_thai(self) -> None:
		truoc = self.get_doc_before_save()
		if self.trang_thai != truoc.trang_thai:
			frappe.throw(
				_("The status of a request changes only through its Send, Close and Cancel buttons.")
			)
		self.ngay_gui, self.han_phan_hoi = truoc.ngay_gui, truoc.han_phan_hoi

	def _dien_email(self) -> None:
		"""Địa chỉ nhận đi theo NCC, trừ khi người dùng vừa tự nhập địa chỉ khác."""
		truoc = self.get_doc_before_save()
		doi_ncc = bool(truoc) and self.supplier != truoc.supplier and self.email_nhan == truoc.email_nhan
		if doi_ncc or not self.email_nhan:
			self.email_nhan = email_lien_he(self.supplier) if self.supplier else None
