# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Chứng từ hóa đơn điện tử Fast — vòng đời 14 trạng thái của bảng B2.

`is_submittable = 0`: vòng đời hóa đơn không khớp mô hình Draft/Submitted/
Cancelled của Frappe, nên trạng thái do trường ``status`` tự quản lý và việc
khóa sửa dựa trên trạng thái chứ không dựa trên docstatus.
"""

import re

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate, nowdate

from miyano_erp.miyano_einvoice.constants import (
	EDITABLE_STATUSES,
	INVOICE_TYPE_ADJUSTMENT,
	INVOICE_TYPE_ORIGINAL,
	INVOICE_TYPE_REPLACEMENT,
	ISSUED_STATUSES,
	LIVE_STATUSES,
	SOURCE_DELIVERY_NOTE_V2,
	SOURCE_SALES_INVOICE,
	STATUS_DRAFT,
	STATUS_ISSUING,
)

FEI = "Fast EInvoice Document"

# Dữ liệu sẽ gửi lên Fast (nhóm C2.3). Khi hóa đơn đã tiêu số thật thì đây là nội
# dung của một chứng từ pháp lý — sửa được nghĩa là chứng từ trên ERP lệch với
# chứng từ Cơ quan Thuế đang giữ.
PROTECTED_MASTER_FIELDS = (
	"fast_key",
	"invoice_date",
	"customer_code",
	"buyer",
	"customer_name",
	"customer_tax_code",
	"customer_type",
	"address",
	"phone_number",
	"fax_number",
	"id_card_no",
	"passport_no",
	"buyer_unit",
	"email_deliver",
	"bank_account",
	"bank_name",
	"payment_method",
	"currency",
	"exchange_rate",
	"amount",
	"total_amount",
	"tax_rate",
	"tax_amount",
	"tax_amount_free",
	"tax_amount_0",
	"tax_amount_5",
	"tax_amount_10",
	"discount_amount",
	"promotion_amount",
	"deduction_amount",
	"deduction_amount_other",
	"amount_in_words",
	"human_name",
	"release_type",
	"source_doctype",
	"sales_invoice",
	"delivery_note",
	"invoice_type",
)

PROTECTED_LINE_FIELDS = (
	"process_type",
	"item_code",
	"item_name",
	"uom",
	"is_promotion",
	"qty",
	"price",
	"amount",
	"discount_rate",
	"discount_amount",
	"tax_rate",
	"tax_amount",
	"note",
)

# Không gửi lên Fast, nhưng đổi hai trường này là đổi cách số tiền hình thành —
# nên chứng từ đã khóa cũng phải chặn y như chặn số tiền.
PROTECTED_CONTROL_FIELDS = ("totals_manual_override", "override_reason")

# Trường text nằm trong dữ liệu gửi Fast mà Fast từ chối nếu có xuống dòng (lỗi
# 825). Hệ thống tự gộp thành một dòng khi lưu, không bắt kế toán đi sửa tay.
SINGLE_LINE_MASTER_FIELDS = (
	"buyer",
	"customer_name",
	"address",
	"phone_number",
	"fax_number",
	"email_deliver",
	"bank_account",
	"bank_name",
	"amount_in_words",
	"human_name",
	"external_1",
	"external_2",
	"external_3",
)
SINGLE_LINE_LINE_FIELDS = ("item_name", "item_code", "uom", "note")

_LINE_BREAK = re.compile(r"\s*[\r\n]+\s*")


def _one_line(value):
	if not isinstance(value, str) or not ("\n" in value or "\r" in value):
		return value
	return _LINE_BREAK.sub(" ", value).strip()


def _frozen_values(doc):
	"""Giá trị các trường đóng băng, quy về cùng một dạng để so sánh được.

	Chứng từ do giao diện gửi lên đi qua JSON nên Date là chuỗi ``"2026-08-12"``,
	còn bản nạp từ cơ sở dữ liệu là ``datetime.date``. So thẳng thì trường ngày
	luôn "khác" kể cả khi không ai đụng tới — chứng từ đã khóa sẽ không lưu nổi
	dù chỉ ghi thêm số biên bản, và thông báo lỗi đổ oan cho ``invoice_date``.
	"""
	master = doc.get_valid_dict(convert_dates_to_str=True)
	lines = [row.get_valid_dict(convert_dates_to_str=True) for row in (doc.lines or [])]
	return (
		{field: master.get(field) for field in (*PROTECTED_MASTER_FIELDS, *PROTECTED_CONTROL_FIELDS)},
		[tuple(row.get(field) for field in PROTECTED_LINE_FIELDS) for row in lines],
	)


# Lệnh gọi Fast thật sự làm ra một hóa đơn: phát hành (310/320/350, action 0),
# hoặc truy vấn 370 kéo số hóa đơn về khi đối soát.
_ISSUING_METHODS = (310, 320, 350, 370)


class FastEInvoiceDocument(Document):
	def before_insert(self):
		self._refuse_duplicate_record()

	def validate(self):
		if not self.status:
			self.status = STATUS_DRAFT
		self.is_edit_locked = 0 if self.status in EDITABLE_STATUSES else 1

		self._fix_what_fast_would_reject()
		self._validate_manual_override()
		self._compute_totals()
		self._validate_fast_key_is_immutable()
		self._validate_source()
		self._validate_lineage()
		self._guard_locked_data()
		self._validate_official_xml()

	def on_update(self):
		if self.official_xml and self.has_value_changed("official_xml"):
			from miyano_erp.miyano_einvoice.folders import place_attached_file

			place_attached_file(self, self.official_xml)

	def _validate_official_xml(self):
		"""XML hóa đơn: chỉ nhận file ``.xml``, và chỉ khi hóa đơn đã có số.

		API Fast không có lệnh tải XML (tài liệu API chỉ có PDF 380/385), nên kế
		toán tải XML trên portal Fast rồi đính vào đây. Hóa đơn chưa phát hành thì
		chưa có XML thật nào — chặn để khỏi đính nhầm file khác.
		"""
		if not self.official_xml:
			return
		if not self.fast_invoice_no:
			frappe.throw(_("The invoice has not been issued (no number yet), so there is no XML to attach."))
		if not self.official_xml.split("?")[0].lower().endswith(".xml"):
			frappe.throw(_("The invoice XML file must have the .xml extension."))

	def _refuse_duplicate_record(self):
		"""Một lần bán, một hóa đơn, một bản ghi — không bao giờ có bản ghi thứ hai.

		Bản ghi mới chỉ sinh ra từ hóa đơn bán (`builder`) hoặc từ hóa đơn gốc
		(`lineage`), luôn ở trạng thái Nháp và có Key riêng. Mọi đường khác — nút
		Duplicate, import, API — mà chép kèm Key, số hóa đơn hay trạng thái đã
		phát hành là đẻ ra một hóa đơn "ma": nhìn y như hóa đơn thật, cộng trùng
		vào báo cáo, lại không xóa được vì mang số hóa đơn. Đã xảy ra thật:
		FEI-2026-00007 là bản chép của FEI-2026-00006 ngay sau khi phát hành.
		"""
		if self.fast_invoice_no or self.fast_key_search or self.status in (*ISSUED_STATUSES, STATUS_ISSUING):
			frappe.throw(
				_(
					"Cannot create a new invoice record that already carries an invoice number / issued status (no. {0}, status {1}). Invoices are created only from a Sales Invoice, or as an adjustment / replacement of an original invoice."
				).format(self.fast_invoice_no or "—", self.status or "—"),
				frappe.DuplicateEntryError,
			)

		if self.fast_key:
			clash = frappe.db.get_value(FEI, {"fast_key": self.fast_key}, ["name", "status"], as_dict=True)
			if clash:
				frappe.throw(
					_(
						"Key {0} already belongs to document {1} ({2}). One Key per invoice — a second record with the same Key is a duplicate invoice."
					).format(self.fast_key, clash.name, clash.status),
					frappe.DuplicateEntryError,
				)

		if self.invoice_type != INVOICE_TYPE_ORIGINAL:
			return

		# Chốt theo **hóa đơn bán**. Chốt cũ viết `if self.delivery_note and …`:
		# bản ghi nguồn hóa đơn bán không có phiếu giao nên chốt đó tự bỏ qua mà
		# không báo gì.
		if self.sales_invoice:
			from miyano_erp.miyano_einvoice.builder import live_invoice_for

			if live := live_invoice_for(self.sales_invoice):
				frappe.throw(
					_("Sales Invoice {0} already has e-invoice document {1} ({2}).").format(
						self.sales_invoice, live.name, live.status
					),
					frappe.DuplicateEntryError,
				)

		if self.source_doctype == SOURCE_DELIVERY_NOTE_V2 and self.delivery_note:
			live = frappe.db.get_value(
				FEI,
				{
					"delivery_note": self.delivery_note,
					"invoice_type": INVOICE_TYPE_ORIGINAL,
					"status": ("in", list(LIVE_STATUSES)),
				},
				["name", "status"],
				as_dict=True,
			)
			if live:
				frappe.throw(
					_("Delivery Note {0} already has e-invoice document {1} ({2}).").format(
						self.delivery_note, live.name, live.status
					),
					frappe.DuplicateEntryError,
				)

	def is_duplicate_copy(self):
		"""Bản chép rác: có bản ghi khác cùng Key lập **trước**, còn bản này chưa từng tự gọi Fast.

		Hóa đơn thật luôn để lại nhật ký lệnh phát hành (hoặc truy vấn 370 kéo số
		về) của chính nó. Bản chép bằng nút Duplicate thì mang số hóa đơn mà không
		có dòng nhật ký nào — nó không phải chứng từ pháp lý, chỉ là dữ liệu lặp.
		"""
		if not self.fast_key:
			return False
		earlier = frappe.db.exists(
			FEI,
			{"fast_key": self.fast_key, "name": ("!=", self.name), "creation": ("<", self.creation)},
		)
		if not earlier:
			return False
		return not frappe.db.exists(
			"Fast EInvoice Log",
			{
				"fei_document": self.name,
				"action": 0,
				"method": ("in", _ISSUING_METHODS),
				"status": "Thành công",
			},
		)

	def on_trash(self):
		"""Gỡ chứng từ ra khỏi mọi thứ đang trỏ tới nó, rồi mới để Frappe xóa.

		Hóa đơn đã tiêu số thật thì không xóa: đó là chứng từ pháp lý Cơ quan Thuế
		đang giữ, xóa bản ghi ERP chỉ làm mất dấu vết chứ không làm hóa đơn biến
		mất. Sai nội dung thì lập hóa đơn điều chỉnh hoặc thay thế.

		Ngoại lệ: bản chép rác (`is_duplicate_copy`) — mang số hóa đơn của bản ghi
		khác nhưng chưa bao giờ tự phát hành gì, nên xóa được.
		"""
		if (self.status in ISSUED_STATUSES or self.fast_invoice_no) and not self.is_duplicate_copy():
			frappe.throw(
				_(
					"Invoice {0} has been issued (no. {1}), so it cannot be deleted — it is a legal document. To change its content, create an adjustment or replacement invoice."
				).format(self.name, self.fast_invoice_no or self.status),
				frappe.PermissionError,
			)

		self._release_source_documents()
		self._drop_own_logs()

	def _release_source_documents(self):
		"""Xóa bản sao HĐĐT của chứng từ này trên chứng từ nguồn.

		Sales Invoice không có Link trỏ ngược về đây (mục C5), nên chỉ biết bản sao
		là của ai qua `sales_invoice`: còn chứng từ HĐĐT gốc khác đang sống thì bản
		sao thuộc về nó, không đụng vào.

		Phiếu giao của bản 2.0 có trường `fast_einvoice` trỏ ngược về đây, còn chứng
		từ này lại trỏ sang phiếu giao — hai Link vòng vào nhau nên Frappe từ chối
		xóa cả hai đầu. Frappe chạy `on_trash` **trước** `check_if_doc_is_linked`
		(frappe/model/delete_doc.py:126 rồi 133), nên dọn ở đây là vừa kịp.

		Giữ lại `fast_key_search` — trường đó vốn là bản sao dự phòng "phòng khi
		chứng từ HĐĐT bị xóa", nên đây đúng là lúc nó có việc để làm.
		"""
		from miyano_erp.miyano_einvoice.builder import clear_source_stamp, live_invoice_for

		if (
			self.sales_invoice
			and self.invoice_type == INVOICE_TYPE_ORIGINAL
			and not live_invoice_for(self.sales_invoice, exclude=self.name)
		):
			clear_source_stamp("Sales Invoice", self.sales_invoice)

		if not self.delivery_note or not frappe.db.exists("Delivery Note", self.delivery_note):
			return
		if not frappe.get_meta("Delivery Note").has_field("fast_einvoice"):
			return
		if frappe.db.get_value("Delivery Note", self.delivery_note, "fast_einvoice") != self.name:
			# Phiếu giao đang trỏ tới một chứng từ khác — không đụng vào.
			return
		clear_source_stamp("Delivery Note", self.delivery_note)

	def _drop_own_logs(self):
		"""Nhật ký là hội thoại **của riêng** chứng từ này, đi cùng nó.

		Để lại thì thành hàng mồ côi trỏ tới một bản ghi không còn tồn tại, mà
		hàng mồ côi kiểu đó về sau làm hỏng những form chẳng liên quan gì.
		"""
		for name in frappe.get_all("Fast EInvoice Log", filters={"fei_document": self.name}, pluck="name"):
			frappe.delete_doc("Fast EInvoice Log", name, ignore_permissions=True, delete_permanently=True)

	def _fix_what_fast_would_reject(self):
		"""Tự sửa những thứ hệ thống sửa được, thay vì để đến lúc gửi mới chặn.

		- **Ngày hóa đơn = hôm nay.** Ngày hóa đơn luôn là ngày phát hành, và Fast
		  từ chối ngày ngoài giới hạn so với ngày hiện tại (lỗi 818/730) hoặc nhỏ
		  hơn hóa đơn đã phát hành (lỗi 819). Chứng từ lập hôm qua, hôm nay mới
		  bấm, thì chỉ cần đổi ngày — không có gì để kế toán phải quyết.
		- **Xuống dòng gộp thành dấu cách** (lỗi 825).

		Chỉ chạy khi chứng từ còn sửa được: hóa đơn đã có số là chứng từ pháp lý.
		"""
		if self.is_edit_locked:
			return

		today = getdate(nowdate())
		if not self.invoice_date or getdate(self.invoice_date) != today:
			self.invoice_date = today

		for fieldname in SINGLE_LINE_MASTER_FIELDS:
			self.set(fieldname, _one_line(self.get(fieldname)))
		for line in self.lines or []:
			for fieldname in SINGLE_LINE_LINE_FIELDS:
				line.set(fieldname, _one_line(line.get(fieldname)))

	def _compute_totals(self):
		"""Tính lại dòng hàng và tổng hợp — công thức nằm ở `einvoice.totals`.

		Chứng từ tự tính như hóa đơn thật, không chỉ giữ số copy của chứng từ nguồn:
		sửa hay thêm một dòng thì thành tiền, tiền thuế, các ô nhóm thuế, chiết
		khấu, khuyến mại, tổng thanh toán và số tiền bằng chữ đều đổi theo và luôn
		khớp nhau. Hóa đơn bán đã submit không sửa được, nên đây là chỗ duy nhất
		sửa được nội dung hóa đơn trước lúc phát hành.

		Hai trường hợp **không** tính:

		- hóa đơn đã rời vùng còn sửa được: số liệu là chứng từ pháp lý đã lên Cơ
		  quan Thuế, tính lại là làm nó lệch với bản Thuế đang giữ;
		- kế toán đang ghi đè số tổng hợp bằng tay.
		"""
		if self.is_edit_locked or self.totals_manual_override:
			return

		from miyano_erp.miyano_einvoice.totals import compute_document_totals

		compute_document_totals(self)

	def _validate_manual_override(self):
		"""Ghi đè số tổng hợp phải nói rõ vì sao.

		Đây là con đường duy nhất để số trên chứng từ khác số công thức tính ra.
		Không có lý do ghi lại thì ba tháng sau không ai giải thích được với cơ
		quan thuế vì sao hóa đơn này không khớp dòng hàng của chính nó.
		"""
		if not self.totals_manual_override:
			self.override_reason = None
			return

		if not (self.override_reason or "").strip():
			frappe.throw(
				_("A reason is required when overriding the totals manually."),
				frappe.MandatoryError,
			)

	def _validate_fast_key_is_immutable(self):
		"""Đặc tả A4: Key sinh một lần và không đổi.

		Đổi Key trên bản ghi đã gửi đi làm mất khả năng truy vấn 370 để biết hóa
		đơn đã phát hành hay chưa — đúng cái sinh ra lỗi 809/835 phát hành trùng.
		"""
		if self.is_new():
			return
		before = self.get_doc_before_save()
		if before and before.fast_key and before.fast_key != self.fast_key:
			frappe.throw(
				_(
					"Key ({0}) cannot be changed once the record exists — it is the code that prevents duplicate issuing."
				).format(before.fast_key)
			)

	def _validate_source(self):
		"""Chứng từ nguồn tường minh, đặt một lần lúc tạo, không sửa được (C2.1 #1, #1a).

		Bản ghi có cả `delivery_note` lẫn `sales_invoice` thì phải luôn biết cái nào
		là nguồn — đoán là cách hai nguồn sự thật sinh ra. Và đổi chứng từ nguồn
		sau khi đã sinh Key là làm Key lệch hẳn với nguồn (lỗi `be92ff1`): gắn hóa
		đơn bán vào bản ghi bản 2.0 phải đi qua `link_sales_invoice`, có kiểm tra.
		"""
		if not self.source_doctype:
			frappe.throw(_("An e-invoice document must have a Source Document Type."), frappe.MandatoryError)
		if self.source_doctype == SOURCE_SALES_INVOICE and not self.sales_invoice:
			frappe.throw(
				_("An e-invoice created from a Sales Invoice must be linked to that Sales Invoice."),
				frappe.MandatoryError,
			)
		if self.source_doctype == SOURCE_DELIVERY_NOTE_V2 and not self.delivery_note:
			frappe.throw(
				_("A record created under version 2.0 must still have its source Delivery Note."),
				frappe.MandatoryError,
			)

		if self.is_new():
			return
		before = self.get_doc_before_save()
		if not before:
			return
		allowed = {"sales_invoice"} if self.flags.get("allow_sales_invoice_link") else set()
		changed = [
			self.meta.get_label(field)
			for field in ("source_doctype", "sales_invoice", "delivery_note")
			if field not in allowed and (before.get(field) or "") != (self.get(field) or "")
		]
		if changed:
			frappe.throw(
				_("The source document ({0}) cannot be changed once the record exists.").format(
					", ".join(changed)
				)
			)

	def _validate_lineage(self):
		"""Hóa đơn điều chỉnh / thay thế phải chỉ rõ hóa đơn gốc và lý do (C2.1)."""
		if self.invoice_type == INVOICE_TYPE_ORIGINAL:
			return

		missing = []
		if not self.original_document:
			missing.append(_("Original Invoice"))
		if not self.adjustment_reason:
			missing.append(_("Adjustment / Replacement Reason"))
		if self.invoice_type == INVOICE_TYPE_ADJUSTMENT and not self.adjustment_type:
			missing.append(_("Adjustment Type"))
		if missing:
			frappe.throw(
				_("{0} requires: {1}").format(self.invoice_type, ", ".join(missing)),
				frappe.MandatoryError,
			)

		if self.original_document == self.name:
			frappe.throw(_("An invoice cannot adjust or replace itself."))

	def _guard_locked_data(self):
		"""Chặn sửa dữ liệu khi hóa đơn đã rời khỏi vùng còn sửa được (bảng B2).

		``read_only_depends_on`` chỉ khóa ở giao diện. Đây là chốt phía server để
		sửa qua API, script hay import cũng không lọt. Các hàm chuyển trạng thái
		của luồng nghiệp vụ đặt cờ ``ignore_status_lock`` để đi qua.
		"""
		if self.is_new() or self.flags.get("ignore_status_lock"):
			return
		before = self.get_doc_before_save()
		if not before or before.status in EDITABLE_STATUSES:
			return

		mine_master, mine_lines = _frozen_values(self)
		their_master, their_lines = _frozen_values(before)

		changed = [f for f in PROTECTED_MASTER_FIELDS if mine_master.get(f) != their_master.get(f)]
		if mine_lines != their_lines:
			changed.append(_("item lines"))
		if changed:
			frappe.throw(
				_(
					"The invoice is in status <b>{0}</b>, so its data cannot be edited ({1}). To make changes, create an adjustment or replacement invoice."
				).format(before.status, ", ".join(changed))
			)

	@property
	def is_replacement(self):
		return self.invoice_type == INVOICE_TYPE_REPLACEMENT
