# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Bảng mã lỗi Fast → thông báo tiếng Việt — Phần G của đặc tả.

Kế toán không đọc được "836". Mỗi mã đi kèm một câu giải thích và một gợi ý
hành động, để người dùng biết phải sửa gì chứ không chỉ biết là hỏng.
"""

from dataclasses import dataclass

from frappe import _

# Đã phát hành rồi — gặp mã này thì tuyệt đối không phát hành lại, phải truy vấn
# (370) để lấy thông tin hóa đơn đã có.
DUPLICATE_INVOICE_CODES = frozenset({"809", "835"})

# Chứng thư số HSM chưa sẵn sàng — hỏng ở mức hệ thống, mọi hóa đơn đều tắc.
CERTIFICATE_CODES = frozenset({"500", "501", "502"})

# Trùng số do hai người phát hành cùng lúc — thử lại được (Phần G gợi ý sau 5 giây).
RETRYABLE_CODES = frozenset({"1002"})


@dataclass(frozen=True)
class ErrorInfo:
	code: str
	message: str
	hint: str = ""


def _catalogue():
	"""Từng dòng của bảng Phần G, tách ra theo mã."""
	rows = (
		(
			("152",),
			_("The amount in words does not match the currency."),
			_("The system will regenerate the amount in words — check the invoice currency."),
		),
		(
			("460",),
			_("There is a pending invoice on the Fast system."),
			_(
				"Use the Fetch Data from Fast (370) button to reconcile and clear the pending invoice before issuing further invoices."
			),
		),
		(
			tuple(CERTIFICATE_CODES),
			_("The HSM digital certificate is not ready (missing, not yet valid, or expired)."),
			_("Contact Fast — all invoice issuing is blocked; this is not a problem with this document."),
		),
		(
			("601", "808"),
			_("The invoice book has run out of numbers."),
			_(
				"Ask the chief accountant to register more numbers with the tax authority before issuing further invoices."
			),
		),
		(
			("800", "801"),
			_("Technical error while packaging the data sent to Fast."),
			_("Send this log code to the technical team — this is not a data entry error."),
		),
		(
			("802",),
			_("The API account does not have permission to perform this action."),
			_("Ask an administrator to check the API user's permissions on the Fast portal."),
		),
		(
			tuple(DUPLICATE_INVOICE_CODES),
			_("This invoice was already issued earlier."),
			_(
				"Click Fetch Data from Fast (370) to retrieve the existing invoice number. NEVER issue it again."
			),
		),
		(
			("812", "825"),
			_("The item name or customer details are too long, or contain line breaks."),
			_(
				"Item names can have at most 500 characters and no line breaks — correct the line that was reported."
			),
		),
		(
			("819", "730", "731"),
			_("The invoice date is invalid, or earlier than the date of the most recently issued invoice."),
			_("Reset the invoice date so it is not earlier than the previous invoice."),
		),
		(
			("836",),
			_("Required buyer information or item nature is missing."),
			_("Run the data check on the document again — the error table will point to the missing fields."),
		),
		(
			("888",),
			_("The invoice does not exist on the Fast system yet."),
			_("Never issued — it can be issued."),
		),
		(
			("900", "901"),
			_("The original invoice is not valid for adjustment or replacement."),
			_("The original invoice may already have been adjusted/replaced — check the adjustment chain."),
		),
		(
			tuple(RETRYABLE_CODES),
			_("Duplicate invoice number because several people issued at the same time."),
			_("Try again in a few seconds."),
		),
		(
			("3000",),
			_("The invoice exceeds 300 lines."),
			_("Split it into several invoices."),
		),
		(
			("78011", "78012"),
			_("The setup on the Fast portal is incorrect (certificate or invoice type not registered)."),
			_("Ask an administrator to check the setup on the Fast portal."),
		),
		(
			("78013",),
			_("The customer's tax ID is invalid."),
			_("The tax ID must be exactly 10 or 13 digits — correct it on the customer record."),
		),
		(
			("78016",),
			_("The invoice has been accepted by the tax authority, so it cannot be cancelled."),
			_("To make changes, create an adjustment or replacement invoice."),
		),
		(
			("78025",),
			_("The tax rate of an item line is invalid."),
			_("Code -9 is only for note lines or adjustment invoices."),
		),
		(
			("63505", "63503", "8031", "10000"),
			_("The digital signing system is having problems."),
			_("Try again in a few minutes. Check whether item names contain special characters (& < >)."),
		),
	)
	catalogue = {}
	for codes, message, hint in rows:
		for code in codes:
			catalogue[code] = ErrorInfo(code=code, message=message, hint=hint)
	return catalogue


ERROR_CATALOGUE = _catalogue()


def describe_error(code, fallback=""):
	"""Thông báo tiếng Việt cho một mã lỗi Fast."""
	code = (code or "").strip()
	if info := ERROR_CATALOGUE.get(code):
		return info
	return ErrorInfo(
		code=code,
		message=_("Fast returned error {0}{1}").format(
			code or _("unknown code"), f": {fallback}" if fallback else "."
		),
		hint=_("See the e-invoice log for what Fast returned."),
	)


def is_duplicate_invoice_error(code):
	return (code or "").strip() in DUPLICATE_INVOICE_CODES


def is_certificate_error(code):
	return (code or "").strip() in CERTIFICATE_CODES


def is_retryable_error(code):
	return (code or "").strip() in RETRYABLE_CODES
