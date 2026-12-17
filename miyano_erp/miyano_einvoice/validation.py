# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Kiểm tra dữ liệu trước khi gửi Fast — các quy tắc Phần F.

Chỉ chặn thứ Fast **thật sự** từ chối mà hệ thống không tự sửa được. Những gì
tự sửa được thì sửa lúc lưu chứng từ (`FastEInvoiceDocument._fix_what_fast_would_reject`)
thay vì chặn: ngày hóa đơn luôn về hôm nay (từng là quy tắc 11 — lỗi 818/819),
xuống dòng gộp thành dấu cách (từng là quy tắc 6 — lỗi 825). Quy tắc 13 (ký tự
& < >) đã bỏ hẳn: dữ liệu gửi Fast là JSON mã hóa base64, không phải XML ghép
chuỗi, nên & trong tên khách hàng hay tên hàng không có gì phải lo.

Chạy ở ba thời điểm (mục F): khi tạo bản ghi (chỉ cảnh báo), khi xem bản nháp,
và **bắt buộc lại phía server ngay trước khi phát hành** — không tin dữ liệu do
client gửi lên.

Mỗi quy tắc chặn được ở đây là một lời gọi hỏng tiết kiệm được với Fast; với
lệnh phát hành thì còn là một số hóa đơn không bị tiêu oan.
"""

import re
import unicodedata
from dataclasses import dataclass, field

import frappe
from frappe import _
from frappe.utils import flt, getdate

from miyano_erp.dich import N_
from miyano_erp.miyano_einvoice.constants import (
	INVOICE_TYPE_ORIGINAL,
	ISSUED_STATUSES,
	LIVE_STATUSES,
	MAX_LEN,
	MAX_LINES_PER_INVOICE,
	PROCESS_TYPE_GOODS,
	PROCESS_TYPE_LABELS,
	PROCESS_TYPE_SPECIAL,
	SOURCE_DELIVERY_NOTE_V2,
	TAX_RATE_CODES,
)
from miyano_erp.miyano_einvoice.payload import (
	CURRENCY_WORDS,
	compute_tax_groups,
	mst_check_digit_ok,
	normalize_tax_code,
)
from miyano_erp.miyano_einvoice.totals import amount_precision, is_billable, summarise

BLOCK = "block"
WARN = "warn"

# Sai lệch nhỏ hơn mức này coi như bằng nhau (làm tròn tiền tệ).
AMOUNT_TOLERANCE = 1.0

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

# Chỉ dòng thực sự bán hàng mới phải trỏ tới danh mục. Dòng ghi chú (4), khuyến
# mại (2) và chiết khấu (3) không có mặt hàng nào tương ứng.
ITEM_CODE_REQUIRED_PROCESS_TYPES = frozenset({PROCESS_TYPE_GOODS, PROCESS_TYPE_SPECIAL})


@dataclass
class Issue:
	rule: int
	level: str
	field: str
	message: str


@dataclass
class ValidationResult:
	issues: list = field(default_factory=list)

	def add(self, rule, level, field_name, message):
		self.issues.append(Issue(rule=rule, level=level, field=field_name, message=message))

	@property
	def blocking(self):
		return [i for i in self.issues if i.level == BLOCK]

	@property
	def warnings(self):
		return [i for i in self.issues if i.level == WARN]

	@property
	def ok(self):
		"""Chỉ lỗi mức chặn mới ngăn gửi đi; cảnh báo thì cho qua."""
		return not self.blocking

	def as_dict(self):
		return {
			"ok": self.ok,
			"issues": [
				{"rule": i.rule, "level": i.level, "field": i.field, "message": i.message}
				for i in self.issues
			],
		}

	def throw_if_blocking(self):
		if self.ok:
			return
		lines = "".join(f"<li>{frappe.utils.escape_html(i.message)}</li>" for i in self.blocking)
		frappe.throw(
			_("Invoice data is invalid and was not sent to Fast:<ul>{0}</ul>").format(lines),
			title=_("Data Validation"),
		)


def validate_before_send(fei, check_source=True):
	"""Chạy toàn bộ Phần F. Thuần túy đọc — không sửa gì trên chứng từ."""
	result = ValidationResult()

	_rule_1_key(fei, result)
	_rule_2_buyer_identity(fei, result)
	_rule_3_tax_code(fei, result)
	_rule_4_id_card(fei, result)
	_rule_5_amount_in_words(fei, result)
	_rule_7_lengths(fei, result)
	_rule_8_line_basics(fei, result)
	_rule_9_totals(fei, result)
	_rule_10_line_count(fei, result)
	_rule_12_tax_rates(fei, result)
	_rule_14_email(fei, result)
	if check_source:
		_rule_15_source(fei, result)
	_rule_16_tax_groups(fei, result)
	if check_source:
		_rule_18_19_match_the_sales_invoice(fei, result)

	return result


# --- 1. Key -----------------------------------------------------------------


def _has_diacritics(value):
	return any(unicodedata.combining(c) for c in unicodedata.normalize("NFD", value or "")) or any(
		ord(c) > 127 for c in value or ""
	)


def _rule_1_key(fei, result):
	key = (fei.fast_key or "").strip()
	if not key:
		result.add(1, BLOCK, "fast_key", _("The duplicate-prevention Key is missing (error 813)."))
		return
	if len(key) > MAX_LEN["fast_key"]:
		result.add(
			1,
			BLOCK,
			"fast_key",
			_("Key is {0} characters long, maximum {1} (error 812).").format(len(key), MAX_LEN["fast_key"]),
		)
	if _has_diacritics(key):
		result.add(
			1,
			WARN,
			"fast_key",
			_(
				"The Key contains Vietnamese diacritics or special characters. Fast's documentation does not forbid this in the Key tag, so it is not blocked, but the Key is also the invoice lookup key — keep it ASCII to be safe."
			),
		)

	clash = frappe.get_all(
		"Fast EInvoice Document",
		filters={
			"fast_key": key,
			"status": ("in", list(ISSUED_STATUSES)),
			"name": ("!=", fei.name or ""),
		},
		pluck="name",
		limit=1,
	)
	if clash:
		result.add(
			1,
			BLOCK,
			"fast_key",
			_(
				"Key {0} is already used by issued invoice {1} — issuing again will fail with error 809/835."
			).format(key, clash[0]),
		)


# --- 2, 3, 4. Người mua ------------------------------------------------------


def _rule_2_buyer_identity(fei, result):
	if not (fei.customer_tax_code or "").strip():
		return
	if not (fei.customer_name or "").strip():
		result.add(
			2,
			BLOCK,
			"customer_name",
			_("When a tax ID is given, the buyer company name is required — Fast rejects it with error 836."),
		)
	if not (fei.address or "").strip():
		result.add(
			2,
			BLOCK,
			"address",
			_("When a tax ID is given, the address is required — Fast rejects it with error 836."),
		)


def _rule_3_tax_code(fei, result):
	if str(fei.customer_type) != "1":
		return
	# Bỏ mọi ký tự không phải số (dấu gạch, khoảng trắng, chấm) — MST chi nhánh 13
	# số thường được gõ kèm dấu phân tách. Kiểm tra đúng cái sẽ gửi cho Fast.
	code = normalize_tax_code(fei.customer_tax_code)
	if len(code) not in (10, 13):
		result.add(
			3,
			BLOCK,
			"customer_tax_code",
			_(
				"For a business customer, the tax ID must be exactly 10 or 13 digits (currently {0}) — Fast rejects it with error 78013."
			).format(fei.customer_tax_code or _("blank")),
		)
		return

	# Đúng độ dài nhưng sai số kiểm tra: cảnh báo, không chặn. MST sai số kiểm tra
	# gần như chắc chắn là gõ nhầm hoặc số giả — Fast sẽ trả lỗi 78013. Để cảnh
	# báo (không chặn) phòng khi có mã đặc biệt hợp lệ mà thuật toán chưa phủ.
	if not mst_check_digit_ok(code):
		result.add(
			3,
			WARN,
			"customer_tax_code",
			_(
				"Tax ID {0} has an invalid check digit — most likely a typo. Fast/the tax authority will reject it (error 78013) if the tax ID does not exist."
			).format(fei.customer_tax_code),
		)


def _rule_4_id_card(fei, result):
	code = (fei.id_card_no or "").strip()
	if not code:
		return
	if not code.isdigit() or len(code) not in (9, 12):
		result.add(
			4, BLOCK, "id_card_no", _("The citizen ID number must be exactly 9 or 12 digits (error 836).")
		)


# --- 5. Đọc tiền bằng chữ ----------------------------------------------------


def _rule_5_amount_in_words(fei, result):
	words = (fei.amount_in_words or "").lower()
	if not words:
		result.add(5, BLOCK, "amount_in_words", _("The amount in words is missing (error 813)."))
		return
	keyword = CURRENCY_WORDS.get((fei.currency or "").upper(), fei.currency or "")
	if keyword and keyword.lower() not in words:
		result.add(
			5,
			BLOCK,
			"amount_in_words",
			_("The amount in words must contain the currency keyword “{0}” (error 152).").format(keyword),
		)


# --- 7. Độ dài -------------------------------------------------------------


def _rule_7_lengths(fei, result):
	for fieldname, limit in (("buyer", MAX_LEN["buyer"]), ("human_name", MAX_LEN["human_name"])):
		value = fei.get(fieldname) or ""
		if len(value) > limit:
			result.add(
				7,
				BLOCK,
				fieldname,
				_("“{0}” is {1} characters long, maximum {2} (error 812).").format(
					fieldname, len(value), limit
				),
			)

	for line in fei.lines or []:
		if len(line.item_name or "") > MAX_LEN["item_name"]:
			result.add(
				7,
				BLOCK,
				"lines",
				_("Row {0}: item name is {1} characters long, maximum {2} (error 812).").format(
					line.idx, len(line.item_name), MAX_LEN["item_name"]
				),
			)
		if len(line.item_code or "") > MAX_LEN["item_code"]:
			result.add(
				7,
				BLOCK,
				"lines",
				_("Row {0}: item code is longer than {1} characters (error 812).").format(
					line.idx, MAX_LEN["item_code"]
				),
			)


# --- 8, 12. Dòng hàng --------------------------------------------------------


def _rule_8_line_basics(fei, result):
	"""Tính chất dòng, và mã hàng cho những dòng thực sự bán hàng.

	Mã hàng bắt buộc gác ở đây thay vì bằng ``reqd`` của DocType: dòng ghi chú
	(tính chất 4), khuyến mại (2) và chiết khấu (3) không trỏ tới hàng nào trong
	danh mục — nội dung của chúng nằm ở tên hàng. Chỉ dòng hàng hóa (1) và hàng
	đặc trưng (5) mới phải có mã.
	"""
	for line in fei.lines or []:
		process_type = (line.process_type or "").strip()
		if not process_type:
			result.add(8, BLOCK, "lines", _("Row {0}: line type not selected (error 836).").format(line.idx))
			continue

		if process_type in ITEM_CODE_REQUIRED_PROCESS_TYPES and not (line.item_code or "").strip():
			result.add(
				8,
				BLOCK,
				"lines",
				_(
					"Row {0}: item code not selected — a {1} row must point to an item in the item master. Fast rejects an empty ItemCode with error 813."
				).format(line.idx, _(PROCESS_TYPE_LABELS.get(process_type, process_type))),
			)


def _rule_12_tax_rates(fei, result):
	for line in fei.lines or []:
		if (line.tax_rate or "").strip() not in TAX_RATE_CODES:
			result.add(
				12,
				BLOCK,
				"lines",
				_("Row {0}: tax rate “{1}” is not a valid code (error 78025).").format(
					line.idx, line.tax_rate
				),
			)


# --- 9, 10. Số liệu ----------------------------------------------------------


# Số master phải khớp dòng hàng. Bốn ô nhóm thuế thuộc quy tắc 16, không kiểm ở đây.
_TOTAL_LABELS = {
	"amount": N_("Goods Amount (Before Tax)"),
	"tax_amount": N_("VAT Total"),
	"discount_amount": N_("Discount Total"),
	"promotion_amount": N_("Promotion Amount"),
	"total_amount": N_("Total Payable"),
}

_TAX_GROUP_LABELS = {
	"tax_amount_free": N_("non-taxable"),
	"tax_amount_0": "0%",
	"tax_amount_5": "5%",
	"tax_amount_10": "10%",
}


def _rule_9_totals(fei, result):
	"""Số tổng hợp phải đúng bằng cái công thức tính ra từ dòng hàng.

	Đối chiếu bằng **chính** hàm mà chứng từ dùng để tính (`einvoice.totals`), nên
	"số đúng" và "số được kiểm" không thể là hai định nghĩa khác nhau — trước đây
	quy tắc này có công thức riêng và không biết Tính chất dòng, nên hóa đơn có
	dòng khuyến mại luôn bị báo lệch.

	Đang ghi đè số bằng tay thì hạ xuống **cảnh báo**: chặn ở đây thì ghi đè trở
	nên vô nghĩa (không phát hành được), nhưng vẫn phải nói ra là số đã lệch.
	"""
	level = WARN if fei.get("totals_manual_override") else BLOCK

	if level == WARN:
		result.add(
			9,
			WARN,
			"totals_manual_override",
			_("The totals are being overridden manually by the user, not calculated by formula: {0}").format(
				fei.get("override_reason") or _("(no reason given)")
			),
		)

	expected = summarise(
		fei.lines,
		fei.currency,
		fei.deduction_amount,
		fei.deduction_amount_other,
	)
	for fieldname, label in _TOTAL_LABELS.items():
		if abs(flt(expected[fieldname]) - flt(fei.get(fieldname))) > AMOUNT_TOLERANCE:
			result.add(
				9,
				level,
				fieldname,
				_("{0} is {1}, but the item lines give {2} (error 836 — incorrect figures).").format(
					_(label), flt(fei.get(fieldname)), flt(expected[fieldname])
				),
			)

	_warn_about_lines_left_out_of_the_totals(fei, result)


def _warn_about_lines_left_out_of_the_totals(fei, result):
	"""Nói rõ khi hóa đơn có dòng không cộng vào Tiền hàng.

	Khuyến mại và ghi chú **cố ý** đứng ngoài Tiền hàng và Tiền thuế. Nhưng nếu
	Fast đối chiếu tổng của phần chi tiết với phần master ở đầu họ, chênh lệch này
	là thứ đầu tiên cần nhìn — nên ghi ra trước, đừng để đi tìm lúc bị từ chối.
	"""
	excluded = [line for line in (fei.lines or []) if not is_billable(line)]
	if not excluded:
		return
	result.add(
		9,
		WARN,
		"lines",
		_(
			"{0} lines (promotion / note) are not included in Amount and Tax Amount: rows {1}. The detail total is therefore larger than the summary figures."
		).format(len(excluded), ", ".join(str(line.idx) for line in excluded)),
	)


def _rule_10_line_count(fei, result):
	count = len(fei.lines or [])
	if count > MAX_LINES_PER_INVOICE:
		result.add(
			10,
			BLOCK,
			"lines",
			_("The invoice has {0} lines, maximum {1} (error 3000). Split the invoice.").format(
				count, MAX_LINES_PER_INVOICE
			),
		)


# --- 14. Email ---------------------------------------------------------------


def _rule_14_email(fei, result):
	raw = (fei.email_deliver or "").strip()
	if not raw:
		return
	if len(raw) > MAX_LEN["email_deliver"]:
		result.add(14, WARN, "email_deliver", _("The email list is longer than 256 characters."))
	for address in raw.split(","):
		address = address.strip()
		if address and not EMAIL_PATTERN.match(address):
			result.add(14, WARN, "email_deliver", _("“{0}” is not a valid email address.").format(address))


# --- 15. Chứng từ nguồn ------------------------------------------------------


def _rule_15_source(fei, result):
	"""Chứng từ nguồn phải có thật, đã submit, là doanh thu cần xuất hóa đơn, chưa có hóa đơn khác.

	Luật kế toán của Miyano chứ không phải luật của Fast — xem
	`TestNothingBlocksMoreThanFastDoes.ERP_BUSINESS_RULES`. Bản ghi bản 2.0 (nguồn
	phiếu giao) giữ luật cũ.
	"""
	if fei.get("source_doctype") == SOURCE_DELIVERY_NOTE_V2:
		_rule_15_legacy_delivery_note(fei, result)
	else:
		_rule_15_sales_invoice(fei, result)


def _rule_15_sales_invoice(fei, result):
	from miyano_erp.miyano_einvoice.builder import (
		legacy_invoices_for_delivery_notes,
		legacy_refusal,
		live_invoice_for,
		sales_invoice_refusal,
	)

	if not fei.sales_invoice:
		result.add(15, BLOCK, "sales_invoice", _("No Sales Invoice linked (source document)."))
		return
	if not frappe.db.exists("Sales Invoice", fei.sales_invoice):
		result.add(
			15, BLOCK, "sales_invoice", _("Sales Invoice {0} does not exist.").format(fei.sales_invoice)
		)
		return

	# Hóa đơn điều chỉnh / thay thế **cố ý** dùng chung hóa đơn bán với hóa đơn
	# gốc, và hóa đơn gốc có thể đã là chứng từ bị hủy rồi sửa lại — điều kiện
	# "là doanh thu cần xuất hóa đơn" chỉ áp cho hóa đơn gốc.
	if fei.invoice_type and fei.invoice_type != INVOICE_TYPE_ORIGINAL:
		return

	refusal = sales_invoice_refusal(frappe.get_doc("Sales Invoice", fei.sales_invoice))
	if refusal:
		result.add(15, BLOCK, "sales_invoice", refusal)

	if sibling := live_invoice_for(fei.sales_invoice, exclude=fei.name or ""):
		result.add(
			15,
			BLOCK,
			"sales_invoice",
			_("This Sales Invoice already has an active e-invoice document: {0}.").format(sibling.name),
		)

	legacy = [row for row in legacy_invoices_for_delivery_notes(fei.sales_invoice) if row.name != fei.name]
	if legacy:
		result.add(15, BLOCK, "sales_invoice", legacy_refusal(legacy))


def _rule_15_legacy_delivery_note(fei, result):
	if not fei.delivery_note:
		result.add(15, BLOCK, "delivery_note", _("No Delivery Note linked."))
		return

	source = frappe.db.get_value("Delivery Note", fei.delivery_note, ["docstatus", "is_return"], as_dict=True)
	if not source:
		result.add(
			15, BLOCK, "delivery_note", _("Delivery Note {0} does not exist.").format(fei.delivery_note)
		)
		return
	if source.docstatus != 1:
		result.add(15, BLOCK, "delivery_note", _("The Delivery Note has not been submitted."))
	if source.is_return:
		result.add(
			15,
			BLOCK,
			"delivery_note",
			_("A return Delivery Note cannot be invoiced directly — use a decrease adjustment invoice."),
		)

	# Hóa đơn điều chỉnh / thay thế **cố ý** dùng chung phiếu giao với hóa đơn gốc.
	if fei.invoice_type and fei.invoice_type != INVOICE_TYPE_ORIGINAL:
		return

	sibling = frappe.get_all(
		"Fast EInvoice Document",
		filters={
			"delivery_note": fei.delivery_note,
			"invoice_type": INVOICE_TYPE_ORIGINAL,
			"status": ("in", list(LIVE_STATUSES)),
			"name": ("!=", fei.name or ""),
		},
		pluck="name",
		limit=1,
	)
	if sibling:
		result.add(
			15,
			BLOCK,
			"delivery_note",
			_("This Delivery Note already has an active e-invoice document: {0}.").format(sibling[0]),
		)


# --- 16. Nhóm thuế -----------------------------------------------------------


def _rule_16_tax_groups(fei, result):
	"""Bốn ô nhóm thuế của Phần I phải khớp dòng hàng — **từng ô một**.

	Kiểm riêng từng ô chứ không chỉ kiểm tổng: hai ô 5% và 10% đổi chỗ nhau thì
	tổng vẫn đúng, mà tờ khai thì sai.

	Quy tắc này là **cảnh báo**, không chặn phát hành.

	Trước đây còn một quy tắc 17 đi kèm, cảnh báo mỗi khi có tiền thuế 8% nằm
	ngoài bốn ô nhóm. Đã bỏ hẳn: 8% là thuế suất phổ thông của giai đoạn giảm
	thuế, nên nó nổ ở gần như mọi hóa đơn, mà nội dung lại kết thúc bằng "không
	cần xử lý gì". Một cảnh báo luôn hiện và luôn bảo đừng làm gì thì chỉ dạy
	người dùng bỏ qua cả bảng cảnh báo — kéo theo cả những cảnh báo thật sự cần
	đọc (ngày hóa đơn lùi, MST sai số kiểm tra). Điều nó muốn nói đã nằm ở đây
	và ở `compute_tax_groups`, là chỗ đúng của một quyết định thiết kế.

	Đã đối chứng trên môi trường thử ngày 2026-09-08: hóa đơn một dòng 5% và một
	dòng 8% — tiền thuế 150.000 mà bốn ô chỉ cộng được 50.000, lệch 100.000 — vẫn
	phát hành trót lọt: Fast cấp số 4 ký hiệu C26TAA, rồi Cơ quan Thuế chấp nhận.
	Fast **không** dùng bốn ô này để dựng tờ khai; họ dựng từ thuế suất của từng
	dòng hàng, đúng như tài liệu của họ nói về giá trị -9 ("xml thẻ thuế suất bỏ
	trống"). Bốn ô chỉ là số tổng hợp phụ.

	Nên chặn ở đây là ERP từ chối gửi thứ mà Fast sẵn sàng nhận — chặn thừa, và
	cái giá là kế toán không phát hành được một hóa đơn hoàn toàn hợp lệ. Khác với
	quy tắc 9: ở đó là Tổng thanh toán, con số in trên chứng từ pháp lý và khách
	hàng phải trả, sai là hóa đơn tự mâu thuẫn — nên quy tắc 9 vẫn chặn.

	Ngoài ra hai ô này gần như không bao giờ lệch được: `compute_document_totals`
	tính lại chúng ở **mỗi lần Lưu**, bằng đúng hàm mà quy tắc này đem ra đối
	chiếu. Lệch chỉ xảy ra khi đang ghi đè tay, hoặc khi bản ghi còn giữ số cũ từ
	trước một lần đổi công thức — cả hai đều là chuyện cần nói ra, không phải
	chuyện cần khóa tay người dùng.
	"""
	groups = compute_tax_groups(fei.lines or [])
	precision = amount_precision(fei.currency)

	for fieldname, label in _TAX_GROUP_LABELS.items():
		expected = flt(groups[fieldname], precision)
		if abs(expected - flt(fei.get(fieldname))) > AMOUNT_TOLERANCE:
			result.add(
				16,
				WARN,
				fieldname,
				_(
					"Tax amount field {0} is {1}, but the item lines give {2}. Fast does not use these four fields for tax filing, so the invoice can still be issued; click Save and the figures are recalculated to match."
				).format(_(label), flt(fei.get(fieldname)), expected),
			)


# --- 18, 19. Đối chiếu với hóa đơn bán ---------------------------------------

_SALES_INVOICE_TOTALS = (
	("amount", N_("Goods Amount")),
	("tax_amount", N_("VAT Total")),
	("total_amount", N_("Total Payable")),
)


def _rule_18_19_match_the_sales_invoice(fei, result):
	"""Hóa đơn điện tử và sổ sách cùng đọc một hóa đơn bán — nói ra khi hai bên lệch nhau.

	Cả hai quy tắc là **cảnh báo**: Fast không biết hóa đơn bán là gì, và kế toán
	có lý do chính đáng để sửa dòng trên chứng từ HĐĐT. Chỉ hóa đơn gốc lập từ
	hóa đơn bán mới đối chiếu — hóa đơn điều chỉnh / thay thế có số tiền riêng.
	"""
	if (
		fei.get("source_doctype") == SOURCE_DELIVERY_NOTE_V2
		or not fei.sales_invoice
		or (fei.invoice_type and fei.invoice_type != INVOICE_TYPE_ORIGINAL)
	):
		return
	source = frappe.db.get_value(
		"Sales Invoice",
		fei.sales_invoice,
		["name", "company", "posting_date", "currency", "net_total", "grand_total"],
		as_dict=True,
	)
	if not source:
		return
	_rule_18_totals(fei, source, result)
	_rule_19_declaration_period(fei, source, result)


def _rule_18_totals(fei, source, result):
	"""Tiền hàng, tiền thuế GTGT, tổng thanh toán khớp hóa đơn bán trong **dung sai làm tròn**.

	Hai bên làm tròn khác nhau: chứng từ HĐĐT tính thuế từng dòng (`totals.py`),
	hóa đơn bán thường tính thuế trên tổng. Mỗi dòng lệch được tối đa một đồng
	làm tròn, nên dung sai tăng theo số dòng — không thì hóa đơn hoàn toàn đúng
	cũng bị báo lệch vài đồng, và cảnh báo hiện ở mọi hóa đơn thì không ai đọc.
	"""
	if (fei.currency or source.currency) != source.currency:
		return

	from miyano_erp.miyano_einvoice.builder import output_vat_accounts

	vat_accounts = output_vat_accounts(source.company)
	vat = sum(
		flt(row.tax_amount_after_discount_amount)
		for row in frappe.get_all(
			"Sales Taxes and Charges",
			filters={"parent": source.name, "parenttype": "Sales Invoice"},
			fields=["account_head", "tax_amount_after_discount_amount"],
		)
		if row.account_head in vat_accounts
	)
	expected = {"amount": source.net_total, "tax_amount": vat, "total_amount": source.grand_total}
	tolerance = AMOUNT_TOLERANCE * max(1, len(fei.lines or []))

	for fieldname, label in _SALES_INVOICE_TOTALS:
		mine, theirs = flt(fei.get(fieldname)), flt(expected[fieldname])
		if abs(mine - theirs) > tolerance:
			result.add(
				18,
				WARN,
				fieldname,
				_(
					"{0} on the e-invoice is {1}, Sales Invoice {2} shows {3} — a difference of {4}. The invoice and the books must show the same figure: correct the Sales Invoice, or click Resync if the lines here have been edited."
				).format(_(label), mine, source.name, theirs, flt(mine - theirs)),
			)


def _rule_19_declaration_period(fei, source, result):
	"""Ngày ghi sổ hóa đơn bán và ngày hóa đơn điện tử rơi vào hai kỳ kê khai khác nhau.

	Ngày hóa đơn luôn là ngày phát hành, nên lệch một vài ngày với `posting_date`
	là chuyện thường — **không** báo. Chỉ báo khi doanh thu đã ghi vào kỳ này mà
	hóa đơn lại thuộc kỳ sau (hoặc ngược lại): bảng kê và tờ khai hai kỳ sẽ lệch.
	"""
	from miyano_erp.miyano_einvoice.constants import DECLARATION_PERIOD_MONTH
	from miyano_erp.miyano_einvoice.fast_settings import get_settings

	if not fei.invoice_date or not source.posting_date:
		return
	monthly = get_settings().vat_declaration_period == DECLARATION_PERIOD_MONTH
	booked, invoiced = _period(source.posting_date, monthly), _period(fei.invoice_date, monthly)
	if booked == invoiced:
		return
	result.add(
		19,
		WARN,
		"invoice_date",
		_(
			"Sales Invoice {0} is posted in period {1}, while the e-invoice is dated in period {2}. Revenue and the invoice will fall into two different tax filing periods — the chief accountant must confirm before issuing."
		).format(source.name, booked, invoiced),
	)


def _period(value, monthly):
	day = getdate(value)
	if monthly:
		return f"{day.month:02d}/{day.year}"
	return f"Q{(day.month - 1) // 3 + 1}/{day.year}"
