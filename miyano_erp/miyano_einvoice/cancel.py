# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Nút 13c — hủy nội bộ (method 330) — mục E10. **Không thể hoàn tác.**

Bối cảnh pháp lý: NĐ 70/2025 đã **bãi bỏ** thủ tục hủy hóa đơn thông thường.
Hàm 330 chỉ còn dùng cho đúng một tình huống: **hóa đơn bị Cơ quan Thuế từ
chối** — hủy trên hệ thống Fast để dữ liệu không lọt vào bảng kê bán ra.

Hóa đơn đã được CQT chấp nhận thì tuyệt đối không hủy: muốn thay đổi phải lập
hóa đơn điều chỉnh hoặc thay thế. Fast cũng chặn (78016, 900, 901) nhưng chặn ở
đây thì kế toán nhận được câu tiếng Việt đúng nghiệp vụ thay vì một mã lỗi.
"""

import frappe
from frappe import _
from frappe.utils import getdate, now_datetime

from miyano_erp.miyano_einvoice.actions import ACTION_EXECUTE, FEI, _explain, _mirror_status, _record_error
from miyano_erp.miyano_einvoice.builder import stamp_source_documents
from miyano_erp.miyano_einvoice.constants import STATUS_CANCELLED, STATUS_TAX_REJECTED
from miyano_erp.miyano_einvoice.fast_settings import check_enabled
from miyano_erp.miyano_einvoice.gateway import call_fast
from miyano_erp.miyano_einvoice.setup import is_chief_accountant

METHOD_CANCEL = 330


@frappe.whitelist()
def cancel_internally(fei, reason, minute_no=None, minute_date=None, client=None):
	"""Hủy hóa đơn bị Cơ quan Thuế từ chối, trên hệ thống Fast."""
	check_enabled()
	if not is_chief_accountant():
		raise frappe.PermissionError(
			_("Only the E-invoice Chief Accountant can cancel invoices — this action cannot be undone.")
		)

	doc = frappe.get_doc(FEI, fei)
	if doc.status != STATUS_TAX_REJECTED:
		frappe.throw(
			_(
				"Only invoices rejected by the tax authority can be cancelled. Invoice {0} is in status {1} — if changes are needed, create an adjustment or replacement invoice."
			).format(doc.name, doc.status)
		)

	reason = (reason or "").strip()
	if not reason:
		frappe.throw(
			_(
				"Enter the cancellation reason — it is the basis for explanations when reconciling with the tax authority."
			)
		)

	if not doc.fast_key_search:
		frappe.throw(_("The document has no lookup code (keySearch), so it cannot be cancelled on Fast."))

	response = call_fast(
		doc,
		action=ACTION_EXECUTE,
		method=METHOD_CANCEL,
		data={
			"key": doc.fast_key_search,
			"reason": reason,
			"minuteNo": minute_no or "",
			"minuteDate": getdate(minute_date).strftime("%Y%m%d") if minute_date else "",
		},
		purpose=_("Internally Cancel Invoice Rejected by Tax Authority"),
		client=client,
	)

	if not response.success:
		_record_error(doc, response)
		return {"ok": False, "message": _explain(response)}

	frappe.db.set_value(
		FEI,
		doc.name,
		{
			"status": STATUS_CANCELLED,
			"cancel_reason": reason,
			"cancelled_time": now_datetime(),
			"error_code": "",
			"error_message": "",
		},
		update_modified=False,
	)
	# Mở khóa chứng từ nguồn để lập lại hóa đơn: bản sao trên hóa đơn bán mất số
	# hóa đơn đã hủy, còn bản ghi này vẫn giữ `sales_invoice` làm lịch sử (mục E10).
	stamp_source_documents(doc.name)
	doc.add_comment("Comment", _("Internally cancelled on Fast. Reason: {0}").format(reason))
	return {"ok": True}
