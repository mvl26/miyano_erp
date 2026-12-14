# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Hàng tặng / khuyến mại trên hóa đơn điện tử — trước đây là Server Script "HĐĐT - Hàng khuyến
mại đơn giá 0" (Fast EInvoice Document, Before Validate) của site chính.

Dòng hàng có đơn giá thực thu = 0 → gửi HĐĐT với đơn giá 0, không chiết khấu, Tính chất = 2
(Khuyến mại) và ghi chú "Hàng khuyến mại không thu tiền". Chỉ áp dụng cho hóa đơn gốc / thay
thế đang ở trạng thái 01 - Nháp hoặc 02 - Đã xem nháp."""

from frappe.utils import flt

NOTE = "Hàng khuyến mại không thu tiền"


def danh_dau_hang_khuyen_mai(doc, method=None):
	if not (
		doc.invoice_type in ("Hóa đơn gốc", "Hóa đơn thay thế")
		and not doc.is_edit_locked
		and (doc.status or "01")[:2] in ("01", "02")
	):
		return
	for line in doc.lines:
		if str(line.process_type or "1") not in ("1", "2"):
			continue
		qty = flt(line.qty)
		net = qty * flt(line.price) - flt(line.discount_amount)
		if qty <= 0 or not (abs(net) < 1 or flt(line.discount_rate) >= 100):
			continue
		line.price = 0
		line.discount_rate = 0
		line.discount_amount = 0
		line.amount = 0
		line.tax_amount = 0
		line.is_promotion = 1
		line.process_type = "2"
		line.note = NOTE
		name = line.item_name or ""
		if NOTE not in name:
			line.item_name = (name + " (" + NOTE + ")")[:140]
