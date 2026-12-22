# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Hai kiểm soát chứng từ — trước đây là Server Script của site chính:

- "Kế toán - Chặn Submit PI thiếu chứng từ" (Purchase Invoice, Before Submit)
- "Sales Order - Dong bo workflow khi Huy" (Sales Order, After Cancel)
"""

import frappe
from frappe import _
from frappe.utils import getdate

TRANG_THAI_DA_HUY = "Đã hủy"


def chan_duyet_hoa_don_mua_thieu_chung_tu(doc, method=None):
	"""Chặn duyệt Purchase Invoice khi thiếu Số/Ngày hóa đơn NCC, file hóa đơn GTGT (.pdf/.xml)
	hoặc Payment Terms Template. Loại trừ Debit Note (`is_return`) và Opening Invoice.

	Trong bộ test, quy định này mặc định TẮT: test của các module khác (hợp đồng, kho, HĐĐT…)
	duyệt hóa đơn mua không đính kèm file. Test của module này bật lại bằng
	`frappe.flags.chan_hoa_don_mua_thieu_chung_tu = True` (`tests/kich_ban.py`). Ngoài bộ test,
	cờ không có tác dụng gì.
	"""
	if frappe.flags.in_test and not frappe.flags.chan_hoa_don_mua_thieu_chung_tu:
		return
	if doc.is_return or doc.is_opening == "Yes":
		return
	missing = []
	if not (doc.bill_no or "").strip():
		missing.append(_("Supplier invoice number (Supplier Invoice No)"))
	if not doc.bill_date:
		missing.append(_("Supplier invoice date (Supplier Invoice Date)"))
	elif doc.posting_date and getdate(doc.bill_date) > getdate(doc.posting_date):
		missing.append(_("A valid supplier invoice date (must not be later than Posting Date)"))
	files = frappe.get_all(
		"File",
		filters={"attached_to_doctype": "Purchase Invoice", "attached_to_name": doc.name},
		fields=["file_name", "file_url"],
	)
	has_invoice_file = False
	for f in files:
		fn = ((f.file_name or "") + " " + (f.file_url or "")).lower()
		if fn.endswith(".pdf") or fn.endswith(".xml") or ".pdf " in fn or ".xml " in fn:
			has_invoice_file = True
			break
	if not has_invoice_file:
		missing.append(_("Attached VAT invoice file (.pdf or .xml)"))
	if not doc.payment_terms_template:
		missing.append("Payment Terms Template")
	if missing:
		frappe.throw(
			_("Cannot submit: please provide {0} before submitting the Purchase Invoice.").format(
				", ".join(missing)
			),
			title=_("Missing Purchase Invoice Information"),
		)


def dong_bo_workflow_don_ban_khi_huy(doc, method=None):
	"""Đồng bộ `workflow_state` khi đơn bán bị hủy bằng nút Cancel chuẩn hoặc hủy hàng loạt.

	`workflow_state` là trường do Workflow của Sales Order tạo ra; site chưa bật workflow đó
	thì không có trường này và không có gì để đồng bộ (script gốc chỉ chạy trên site đã có).
	"""
	if not doc.meta.has_field("workflow_state"):
		return
	if doc.workflow_state != TRANG_THAI_DA_HUY:
		frappe.db.set_value(
			"Sales Order", doc.name, "workflow_state", TRANG_THAI_DA_HUY, update_modified=False
		)
