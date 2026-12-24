# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Nhập hàng TBYT: nhóm kiểm tra của mặt hàng, chứng từ cần có trên PO và Phiếu nhập (FR-16)."""

import frappe
from frappe import _
from frappe.utils import escape_html

from miyano_erp.tbyt.cai_dat import dang_kiem_soat
from miyano_erp.tbyt.constants import NHOM_NHAP_VAT_TU
from miyano_erp.tbyt.nhap_phu_luc import tep_doc_duoc

BANG_CHUNG_TU = "tbyt_chung_tu_can"
DONG_CHUNG_TU = "TBYT Required Document"


def nhom(item: dict) -> str:
	"""Nhóm kiểm tra nhập hàng của mặt hàng; để trống được coi là Vật tư tiêu hao."""
	return item.get("tbyt_nhom_nhap_hang") or NHOM_NHAP_VAT_TU


def dien_chung_tu_can(doc, method=None) -> None:
	"""Cuối `before_validate` của Purchase Receipt: phiếu mới lấy danh sách chứng từ của mọi PO nguồn.

	Chỉ điền khi phiếu mới và bảng còn trống: sau đó danh sách là của người giao nhận, kể cả trên phiếu
	sửa lại từ phiếu đã hủy (nút Amend đã chép danh sách của phiếu đó). Không mang tệp,
	số lô của PO sang, vì chứng từ phải là của lần nhập này. Đọc không theo quyền: người giao nhận có
	thể không đọc được PO.
	"""
	if not doc.is_new() or doc.get("is_return") or doc.get("amended_from") or doc.get(BANG_CHUNG_TU):
		return
	if not dang_kiem_soat():
		return
	cac_po = list(dict.fromkeys(dong.purchase_order for dong in doc.items if dong.get("purchase_order")))
	if not cac_po:
		return

	theo_po = {}
	for dong in frappe.get_all(
		DONG_CHUNG_TU,
		{"parenttype": "Purchase Order", "parentfield": BANG_CHUNG_TU, "parent": ("in", cac_po)},
		["parent", "loai_chung_tu", "mat_hang"],
		order_by="idx",
	):
		theo_po.setdefault(dong.parent, []).append((dong.loai_chung_tu, dong.mat_hang or None))
	for loai_chung_tu, mat_hang in dict.fromkeys(cap for po in cac_po for cap in theo_po.get(po, [])):
		doc.append(BANG_CHUNG_TU, {"loai_chung_tu": loai_chung_tu, "mat_hang": mat_hang})


def kiem_tep_chung_tu(doc, method=None) -> None:
	"""`validate` của Purchase Order, Purchase Receipt: tệp vừa đính phải riêng tư và người lưu đọc được.

	Phải kiểm trước khi lưu, như ở TBYT Supplier Catalogue. Tệp đã có trên phiếu, hoặc trên phiếu đã hủy
	mà phiếu này sửa lại, thì không xét lại: người lưu có thể không đọc được tệp đó.
	"""
	if not dang_kiem_soat():
		return
	truoc = doc.get_doc_before_save()
	if truoc:
		da_co = {dong.tep for dong in truoc.get(BANG_CHUNG_TU) or []}
	elif doc.get("amended_from"):
		da_co = set(
			frappe.get_all(
				DONG_CHUNG_TU, {"parenttype": doc.doctype, "parent": doc.amended_from}, pluck="tep"
			)
		)
	else:
		da_co = set()
	for dong in doc.get(BANG_CHUNG_TU) or []:
		if not dong.tep or dong.tep in da_co:
			continue
		if not tep_doc_duoc(dong.tep).is_private:
			frappe.throw(
				_(
					"Row {0} of Required Documents: file {1} is public. Please attach it as a private file."
				).format(dong.idx, escape_html(dong.tep))
			)
