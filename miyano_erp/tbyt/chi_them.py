# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Lớp gốc của các bản ghi chỉ thêm: đã tạo thì không ai sửa, xoá được, kể cả Administrator.

Đổi mã mặt hàng vẫn kéo theo lịch sử, vì `rename_doc` cập nhật trường Link thẳng trong DB chứ
không lưu lại từng bản ghi. Xoá mặt hàng thì lịch sử ở lại: các DocType này nằm trong
`ignore_links_on_delete` của hooks.py.
"""

import frappe
from frappe import _
from frappe.model.document import Document


class ChiThem(Document):
	# Trường của phần duyệt: để trống lúc tạo, `ghi_quyet_dinh` điền đúng một lần.
	TRUONG_DUYET: tuple[str, ...] = ()

	def validate(self):
		if not self.is_new():
			frappe.throw(
				_("{0} records cannot be changed once created.").format(_(self.doctype)),
				frappe.PermissionError,
			)

	def before_cancel(self):
		# Huỷ không đi qua `validate`; bản ghi tạo qua API có thể mang docstatus = 1.
		frappe.throw(
			_("{0} records cannot be changed once created.").format(_(self.doctype)),
			frappe.PermissionError,
		)

	def on_trash(self):
		frappe.throw(
			_("{0} records cannot be deleted.").format(_(self.doctype)),
			frappe.PermissionError,
		)

	def ghi_quyet_dinh(self, **gia_tri) -> None:
		"""Ghi phần duyệt. Chỉ một lần: `quyet_dinh` đã có thì từ chối."""
		ngoai_phan_duyet = sorted(set(gia_tri) - set(self.TRUONG_DUYET))
		if ngoai_phan_duyet:
			frappe.throw(
				_("Not part of the approval section: {0}").format(", ".join(ngoai_phan_duyet)),
				frappe.PermissionError,
			)

		# Khoá dòng rồi mới đọc: hai người bấm cùng lúc thì người sau thấy quyết định của người trước.
		if frappe.db.get_value(self.doctype, self.name, "quyet_dinh", for_update=True):
			frappe.throw(_("A decision has already been recorded."), frappe.PermissionError)

		hop_le = (self.meta.get_field("quyet_dinh").options or "").split("\n")
		if not gia_tri.get("quyet_dinh") or gia_tri["quyet_dinh"] not in hop_le:
			frappe.throw(_("A valid decision is required."))

		self.db_set(gia_tri)
