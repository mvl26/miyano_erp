# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

import frappe
from frappe.model.document import Document
from frappe.model.rename_doc import rename_doc

from miyano_erp.tbyt.cai_dat import kiem_nguoi_duyet


class TBYTItemGroupOwner(Document):
	def validate(self):
		kiem_nguoi_duyet()

	def on_trash(self):
		kiem_nguoi_duyet()


# Bản ghi mang tên nhóm hàng nên phải đi theo nhóm khi nhóm đổi tên, gộp, xoá (hook của Item Group).
# Đây là dọn theo danh mục, không phải phân công lại: không đòi quyền người duyệt.

DOCTYPE = "TBYT Item Group Owner"


def truoc_khi_doi_ten_nhom(doc, method=None, old=None, new=None, merge=False):
	"""Gộp vào nhóm đã có người phụ trách thì giữ người của nhóm đích (`item_group` là unique)."""
	if merge and frappe.db.exists(DOCTYPE, {"item_group": new}):
		_xoa(old)


def sau_khi_doi_ten_nhom(doc, method=None, old=None, new=None, merge=False):
	# Lúc này Frappe đã đổi giá trị `item_group`, còn tên bản ghi vẫn là tên nhóm cũ.
	ten = frappe.db.get_value(DOCTYPE, {"item_group": new})
	if ten and ten != new:
		rename_doc(
			DOCTYPE,
			ten,
			new,
			force=True,
			ignore_permissions=True,
			show_alert=False,
			rebuild_search=False,
		)


def khi_xoa_nhom(doc, method=None):
	"""Chạy trước lúc Frappe kiểm liên kết; xoá nhóm không thành thì giao dịch hoàn tác cả việc này."""
	_xoa(doc.name)


def _xoa(nhom):
	ten = frappe.db.get_value(DOCTYPE, {"item_group": nhom})
	if ten:
		# ignore_on_trash bỏ qua kiểm người duyệt của `on_trash` ở trên.
		frappe.delete_doc(DOCTYPE, ten, ignore_on_trash=True, ignore_permissions=True)
