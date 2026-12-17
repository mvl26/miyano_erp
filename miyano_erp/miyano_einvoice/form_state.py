# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Bảng trạng thái B2 dưới dạng dữ liệu — nút nào hiện ở trạng thái nào.

Logic nằm ở server chứ không nằm trong JS vì hai lý do: giao diện và chốt chặn
phía server không được phép lệch nhau (nút hiện ra mà server từ chối thì kế toán
không hiểu chuyện gì), và bảng B2 chỉ kiểm chứng được bằng test khi nó là dữ
liệu Python.

Ba cấp xác nhận của nguyên tắc A2:
- **0** bấm là chạy, không hỏi (Đồng bộ lại — Q7: chỉ lấy lại dữ liệu, chưa gửi đi đâu)
- **1** hộp thoại Có/Không
- **2** hộp thoại nhập/sửa thông tin rồi mới chạy
- **3** bảng tóm tắt toàn màn hình, phải **gõ đúng chữ** mới bật được nút
"""

import frappe
from frappe import _

from miyano_erp.dich import N_
from miyano_erp.miyano_einvoice.constants import (
	ADJUSTABLE_STATUSES,
	EDITABLE_STATUSES,
	INVOICE_TYPE_ORIGINAL,
	LIVE_STATUSES,
	RESYNC_STATUSES,
	SOURCE_DELIVERY_NOTE_V2,
	STATUS_ADJUSTED,
	STATUS_AWAITING_CUSTOMER,
	STATUS_COLOURS,
	STATUS_CUSTOMER_APPROVED,
	STATUS_DRAFT,
	STATUS_DRAFT_VIEWED,
	STATUS_ERROR,
	STATUS_ISSUED,
	STATUS_ISSUING,
	STATUS_NEEDS_RECONCILE,
	STATUS_REPLACED,
	STATUS_SENT,
	STATUS_TAX_ACCEPTED,
	STATUS_TAX_REJECTED,
)
from miyano_erp.miyano_einvoice.fast_settings import get_settings
from miyano_erp.miyano_einvoice.lineage import can_amend
from miyano_erp.miyano_einvoice.setup import is_chief_accountant
from miyano_erp.miyano_einvoice.validation import validate_before_send

FEI = "Fast EInvoice Document"

# Trạng thái còn được phép sửa và gửi lại vòng nháp.
_PREPARING = (STATUS_DRAFT, STATUS_DRAFT_VIEWED, STATUS_AWAITING_CUSTOMER, STATUS_CUSTOMER_APPROVED)
_FIXABLE = (*_PREPARING, STATUS_ERROR, STATUS_NEEDS_RECONCILE)
_HAS_NUMBER = (STATUS_ISSUED, STATUS_SENT, STATUS_TAX_ACCEPTED)

# Hai nút này gác thêm theo phán quyết CQT chứ không chỉ theo `status` — cùng một
# mệnh đề với chốt server, để giao diện và server không nói hai điều khác nhau.
_NEEDS_TAX_VERDICT = frozenset({"create_adjustment", "create_replacement"})

# Chỉ bản ghi bản 2.0 (nguồn phiếu giao) chưa gắn hóa đơn bán mới có nút này.
_ONLY_FOR_UNLINKED_LEGACY = frozenset({"link_sales_invoice"})

# Bật/tắt ghi đè là hai chiều của một công tắc — không bao giờ hiện cùng lúc.
_ONLY_WHILE_COMPUTING = frozenset({"override_totals"})
_ONLY_WHILE_OVERRIDDEN = frozenset({"clear_override"})

# (tên, nhãn, phương thức, cấp xác nhận, các trạng thái hiện nút, chỉ kế toán trưởng)
BUTTONS = (
	(
		"resync",
		N_("Resync from Source Document"),
		"miyano_erp.miyano_einvoice.builder.resync_from_source",
		0,
		tuple(RESYNC_STATUSES),
		False,
	),
	(
		"link_sales_invoice",
		N_("Link Sales Invoice"),
		"miyano_erp.miyano_einvoice.builder.link_sales_invoice",
		2,
		# Hóa đơn bản 2.0 đã có số vẫn gắn được: chính những hóa đơn đó cần hóa
		# đơn bán để bảng kê lấy đúng số. Chỉ trừ hóa đơn đã hủy nội bộ.
		(*_FIXABLE, *_HAS_NUMBER, STATUS_TAX_REJECTED, STATUS_ADJUSTED, STATUS_REPLACED),
		False,
	),
	(
		"preview_draft",
		N_("Preview Draft PDF"),
		"miyano_erp.miyano_einvoice.actions.preview_draft",
		1,
		_FIXABLE,
		False,
	),
	(
		"override_totals",
		N_("Override Totals"),
		"miyano_erp.miyano_einvoice.actions.enable_manual_override",
		2,
		_PREPARING,
		False,
	),
	(
		"clear_override",
		N_("Clear Override & Recalculate"),
		"miyano_erp.miyano_einvoice.actions.disable_manual_override",
		1,
		_PREPARING,
		False,
	),
	(
		"send_draft",
		N_("Email Draft to Customer"),
		"miyano_erp.miyano_einvoice.actions.send_draft_to_customer",
		2,
		(STATUS_DRAFT_VIEWED, STATUS_AWAITING_CUSTOMER, STATUS_CUSTOMER_APPROVED),
		False,
	),
	(
		"record_feedback",
		N_("Record Customer Feedback"),
		"miyano_erp.miyano_einvoice.actions.record_customer_feedback",
		2,
		(STATUS_AWAITING_CUSTOMER,),
		False,
	),
	(
		"mark_approved",
		N_("Customer Approved"),
		"miyano_erp.miyano_einvoice.actions.mark_customer_approved",
		2,
		(STATUS_AWAITING_CUSTOMER,),
		False,
	),
	(
		"issue",
		N_("ISSUE INVOICE"),
		"miyano_erp.miyano_einvoice.issue.issue_invoice",
		3,
		None,  # tính riêng theo cấu hình bắt buộc khách duyệt
		True,
	),
	(
		"download_pdf",
		N_("Download Official PDF"),
		"miyano_erp.miyano_einvoice.actions.download_official_pdf",
		1,
		_HAS_NUMBER,
		False,
	),
	(
		"download_converted_pdf",
		N_("Download Converted PDF"),
		"miyano_erp.miyano_einvoice.actions.download_converted_pdf",
		2,
		_HAS_NUMBER,
		False,
	),
	(
		"send_invoice",
		N_("Send Invoice to Customer"),
		"miyano_erp.miyano_einvoice.actions.send_invoice_to_customer",
		2,
		_HAS_NUMBER,
		False,
	),
	(
		"check_tax",
		N_("Check Tax Authority Status"),
		"miyano_erp.miyano_einvoice.tax_status.check_tax_status",
		1,
		(STATUS_ISSUED, STATUS_SENT),
		False,
	),
	(
		"reconcile",
		N_("Fetch Data from Fast (370)"),
		"miyano_erp.miyano_einvoice.reconcile.refresh_from_fast",
		1,
		# Mọi trạng thái trừ "đang phát hành" (có lệnh đang bay, khóa chống bấm đúp)
		# và các trạng thái đã hết hiệu lực. Hỏi Fast không bao giờ hại gì: bản nháp
		# cũng cần biết hóa đơn đã được phát hành ở nơi khác (portal) hay chưa.
		(*_FIXABLE, *_HAS_NUMBER, STATUS_TAX_REJECTED),
		False,
	),
	(
		"create_adjustment",
		N_("Create Adjustment Invoice"),
		"miyano_erp.miyano_einvoice.lineage.create_adjustment",
		2,
		tuple(ADJUSTABLE_STATUSES),
		True,
	),
	(
		"create_replacement",
		N_("Create Replacement Invoice"),
		"miyano_erp.miyano_einvoice.lineage.create_replacement",
		2,
		tuple(ADJUSTABLE_STATUSES),
		True,
	),
	(
		"cancel",
		N_("Cancel Internally"),
		"miyano_erp.miyano_einvoice.cancel.cancel_internally",
		3,
		(STATUS_TAX_REJECTED,),
		True,
	),
)

CONFIRM_WORDS = {"issue": "PHAT HANH", "cancel": "HUY"}


@frappe.whitelist()
def get_form_state(fei):
	"""Mọi thứ giao diện cần để vẽ form: nút khả dụng, kết quả kiểm tra, cờ chạy thử."""
	doc = frappe.get_doc(FEI, fei)
	settings = get_settings()
	_guarded(_release_stuck_issuance, doc)

	return {
		"status": doc.status,
		"status_colour": STATUS_COLOURS.get(doc.status, "grey"),
		"is_test_mode": settings.is_test_mode,
		"enabled": settings.enabled,
		"is_chief": is_chief_accountant(),
		"buttons": _guarded(_buttons_for, doc, settings, fallback=_fallback_buttons(doc)),
		"validation": _guarded(_validation_for, doc, fallback=_validation_crashed()),
	}


def _guarded(fn, *args, fallback=None):
	"""Một phần hỏng không được kéo cả form mất nút theo.

	Form vẽ mọi nút từ đúng một lời gọi này. Để một ngoại lệ ở phần kiểm tra dữ
	liệu (hay ở bất kỳ đâu) lọt ra là người dùng nhìn một chứng từ trống trơn,
	không đồng bộ lại, không xem nháp, không hỏi Fast được — mà lỗi thì nằm ở
	một chỗ chẳng liên quan. Ghi Error Log để còn sửa, rồi trả phần dự phòng.
	"""
	try:
		return fn(*args)
	except Exception:
		frappe.log_error(title=f"HĐĐT: dựng form lỗi ở {fn.__name__}")
		return fallback


def _fallback_buttons(doc):
	"""Khi không tính được bảng nút: vẫn để lại đường sửa và đường hỏi Fast."""
	names = {"reconcile"}
	if doc.status in EDITABLE_STATUSES:
		names |= {"preview_draft"}
	if doc.status in RESYNC_STATUSES:
		names |= {"resync"}
	return [
		{"name": name, "label": _(label), "method": method, "level": level, "confirm_word": None}
		for name, label, method, level, _statuses, _chief in BUTTONS
		if name in names
	]


def _validation_crashed():
	return {
		"ok": True,
		"issues": [
			{
				"rule": 0,
				"level": "warn",
				"field": "",
				"message": _(
					"Could not run the data check (see Error Log). The buttons can still be used; the system will check again when issuing."
				),
			}
		],
	}


def _release_stuck_issuance(doc):
	"""Chứng từ nằm ở "05 - Đang phát hành" mà không còn tiến trình nào đang phát hành.

	Xảy ra khi tiến trình phát hành chết giữa chừng (server khởi động lại, hoặc
	lỗi mà bản cũ chưa bắt). Trạng thái 05 không có nút nào và khóa dữ liệu, nên
	nếu để nguyên thì kế toán không làm gì tiếp được. Khóa phát hành trong Redis
	đã nhả nghĩa là không còn lệnh nào đang bay — đưa về "Cần đối soát", nơi còn
	đồng bộ lại, xem nháp, truy vấn 370 được.
	"""
	from miyano_erp.miyano_einvoice.actions import _mirror_status
	from miyano_erp.miyano_einvoice.issue import is_issuance_in_progress

	if doc.status != STATUS_ISSUING or is_issuance_in_progress(doc.name):
		return

	message = _(
		"The previous issuance stopped midway, and it is unclear whether Fast received it. Click Fetch Data from Fast (370) to check first — the system always queries Fast before issuing, so an invoice can never get two numbers."
	)
	frappe.db.set_value(
		FEI,
		doc.name,
		{"status": STATUS_NEEDS_RECONCILE, "error_message": message, "is_edit_locked": 0},
		update_modified=False,
	)
	_mirror_status(doc.name, STATUS_NEEDS_RECONCILE)
	doc.status = STATUS_NEEDS_RECONCILE
	doc.error_message = message
	doc.is_edit_locked = 0


def _buttons_for(doc, settings):
	"""Các nút dùng được ở trạng thái hiện tại.

	Lọc theo **trạng thái chứng từ**, không theo kết quả kiểm tra dữ liệu: lỗi dữ
	liệu chỉ chặn đúng nút phát hành, và chốt đó nằm ở `issue_invoice` chứ không
	nằm ở đây. Chứng từ đang có lỗi vẫn đồng bộ lại, vẫn xem nháp, vẫn gửi nháp
	cho khách được — đó là cách sửa được lỗi.
	"""
	chief = is_chief_accountant()
	buttons = []
	for name, label, method, level, statuses, needs_chief in BUTTONS:
		allowed = _issue_statuses(settings) if name == "issue" else statuses
		if doc.status not in allowed:
			continue
		if name in _NEEDS_TAX_VERDICT and not can_amend(doc):
			continue
		if name in _ONLY_WHILE_COMPUTING and doc.totals_manual_override:
			continue
		if name in _ONLY_WHILE_OVERRIDDEN and not doc.totals_manual_override:
			continue
		if name in _ONLY_FOR_UNLINKED_LEGACY and not _is_unlinked_legacy(doc):
			continue
		if needs_chief and not chief:
			continue
		if name == "send_invoice" and doc.invoice_send_count:
			# Tự gửi để hóa đơn ở 08 (mã CQT về cùng lúc với 08), không lên 07 — nhìn
			# trạng thái không biết đã gửi. Nút nói rõ là gửi LẠI để khách không nhận hai mail.
			label = _("Resend Invoice to Customer")
		buttons.append(
			{
				"name": name,
				"label": _(label),
				"method": method,
				"level": level,
				"confirm_word": CONFIRM_WORDS.get(name),
			}
		)
	return buttons


def _is_unlinked_legacy(doc):
	return (
		doc.source_doctype == SOURCE_DELIVERY_NOTE_V2
		and doc.invoice_type == INVOICE_TYPE_ORIGINAL
		and not doc.sales_invoice
	)


def _issue_statuses(settings):
	"""Bắt buộc khách duyệt thì chỉ trạng thái 04 mới được phát hành (mục E5)."""
	if settings.require_customer_approval:
		return (STATUS_CUSTOMER_APPROVED,)
	return (STATUS_DRAFT, STATUS_DRAFT_VIEWED, STATUS_CUSTOMER_APPROVED, STATUS_ERROR)


def _validation_for(doc):
	"""Hóa đơn đã khóa thì không chạy kiểm tra — không còn gì để sửa, chỉ gây nhiễu."""
	if doc.status not in EDITABLE_STATUSES:
		return {"ok": True, "issues": []}
	return validate_before_send(doc).as_dict()


# --- Trạng thái HĐĐT nhìn từ hóa đơn bán (Nút 1, mục E1) --------------------


@frappe.whitelist()
def get_sales_invoice_state(sales_invoice):
	"""Hóa đơn bán này có lập được hóa đơn điện tử không, và vì sao không."""
	from miyano_erp.miyano_einvoice.builder import (
		legacy_invoices_for_delivery_notes,
		legacy_refusal,
		live_invoice_for,
		sales_invoice_refusal,
	)

	if not frappe.db.exists("Sales Invoice", sales_invoice):
		return {"can_create": False, "reason": _("Sales Invoice not found.")}

	source = frappe.get_doc("Sales Invoice", sales_invoice)
	settings = get_settings()
	existing = live_invoice_for(sales_invoice)
	legacy = [] if existing else legacy_invoices_for_delivery_notes(sales_invoice)

	state = {
		"can_create": False,
		"reason": "",
		# Bản ghi bản 2.0 của phiếu giao trong hóa đơn bán cũng là "chứng từ HĐĐT
		# của lần bán này" — mở được nó từ đây là lối đi tới nút Gắn hóa đơn bán.
		"existing": existing or (legacy[0] if legacy else None),
		"customer_name": source.customer_name or source.customer,
		"grand_total": source.rounded_total or source.grand_total,
		"currency": source.currency,
	}

	if not settings.enabled:
		state["reason"] = _("E-invoice integration is disabled.")
	elif not frappe.has_permission("Sales Invoice", "read", source):
		state["reason"] = _("You do not have permission to view this Sales Invoice.")
	elif refusal := sales_invoice_refusal(source):
		state["reason"] = refusal
	elif existing:
		# Đã có chứng từ thì nút Mở là đủ — không phải lý do gì cần cảnh báo.
		pass
	elif legacy:
		state["reason"] = legacy_refusal(legacy)
	else:
		state["can_create"] = True

	return state


# --- Hóa đơn điện tử nhìn từ phiếu giao hàng — chỉ xem (mục C5) --------------


@frappe.whitelist()
def get_delivery_note_state(delivery_note):
	"""Hóa đơn điện tử của một phiếu giao, suy ra qua hóa đơn bán — phiếu giao không lưu bản sao mới.

	Hai nguồn: chứng từ bản 2.0 lập thẳng từ phiếu giao, và chứng từ của các hóa
	đơn bán lập từ phiếu giao này. Không có nút tạo: hóa đơn chỉ lập từ hóa đơn bán.
	"""
	if not frappe.db.exists("Delivery Note", delivery_note):
		return {"documents": [], "message": ""}
	# H6: get_all bên dưới không kiểm quyền — người gọi phải đọc được phiếu giao mình đang mở.
	frappe.has_permission("Delivery Note", "read", delivery_note, throw=True)

	sales_invoices = sorted(
		{
			row.parent
			for row in frappe.get_all(
				"Sales Invoice Item",
				filters={"delivery_note": delivery_note, "parenttype": "Sales Invoice", "docstatus": 1},
				fields=["parent"],
			)
		}
	)

	or_filters = [["delivery_note", "=", delivery_note]]
	if sales_invoices:
		or_filters.append(["sales_invoice", "in", sales_invoices])
	documents = frappe.get_all(
		FEI,
		or_filters=or_filters,
		filters={
			"status": ("in", list(LIVE_STATUSES | {STATUS_TAX_REJECTED, STATUS_ADJUSTED, STATUS_REPLACED}))
		},
		fields=["name", "status", "fast_invoice_no", "sales_invoice", "invoice_type"],
		order_by="creation asc",
	)

	if documents:
		parts = [
			_("{0} ({1}{2})").format(
				doc.name,
				doc.status,
				_(", no. {0}").format(doc.fast_invoice_no) if doc.fast_invoice_no else "",
			)
			for doc in documents
		]
		message = _("E-invoices: {0}").format(", ".join(parts))
		colour = "blue"
	elif sales_invoices:
		message = _("Sales Invoice {0} has no e-invoice yet — create it from the Sales Invoice.").format(
			", ".join(sales_invoices)
		)
		colour = "orange"
	else:
		message = _(
			"This Delivery Note has no Sales Invoice yet. E-invoices are created from the Sales Invoice: create a Sales Invoice for this Delivery Note on the delivery date."
		)
		colour = "orange"

	return {"documents": documents, "sales_invoices": sales_invoices, "message": message, "colour": colour}
