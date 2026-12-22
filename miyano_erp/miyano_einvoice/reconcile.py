# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Nút 12 — truy vấn đối soát với Fast (method 370) — mục E8.

Dùng khi nghi phát hành trùng, sau một lần timeout, hoặc để dọn "hóa đơn treo".
Đây là công cụ **thoát hiểm** của nhánh 7c: sau timeout, chỉ có 370 mới cho biết
hóa đơn thực ra đã ra số hay chưa.

Mặc định chỉ **so sánh và báo cáo**. Ghi đè dữ liệu hóa đơn theo Fast là hành
động cần người dùng xác nhận (cấp 2), nên phải truyền ``apply=True``.
"""

import frappe
from frappe import _
from frappe.utils import getdate, now_datetime

from miyano_erp.dich import N_
from miyano_erp.miyano_einvoice.actions import ACTION_EXECUTE, FEI, _explain, _mirror_status
from miyano_erp.miyano_einvoice.builder import stamp_source_documents
from miyano_erp.miyano_einvoice.constants import (
	ISSUED_STATUSES,
	STATUS_DRAFT,
	STATUS_ISSUED,
	STATUS_NEEDS_RECONCILE,
	TAX_STATUS_PENDING,
)
from miyano_erp.miyano_einvoice.fast_settings import check_enabled
from miyano_erp.miyano_einvoice.folders import move_invoice_files
from miyano_erp.miyano_einvoice.gateway import call_fast
from miyano_erp.miyano_einvoice.issue import ERROR_NOT_FOUND, METHOD_QUERY, parse_issue_result

# Các trường Fast là nguồn sự thật khi đối soát.
COMPARED_FIELDS = (
	("fast_invoice_no", N_("Invoice No")),
	("fast_pattern", N_("Invoice Template Code")),
	("fast_serial", N_("Invoice Serial")),
	("fast_key_search", N_("Lookup Code")),
	("fast_signed_date", N_("Date Issued")),
)


@frappe.whitelist()
def refresh_from_fast(fei, client=None):
	"""Nút "Lấy dữ liệu từ Fast" — hỏi Fast bằng 370 rồi áp kết quả về chứng từ.

	Fast là nguồn sự thật về hóa đơn: có hóa đơn với Key này thì số, ký hiệu, mã
	tra cứu, ngày ký phải theo Fast; không có thì chứng từ đang treo được trả về
	Nháp. Nút luôn trả một câu nói rõ đã thấy gì — trước đây nút đối soát chỉ
	so sánh rồi im lặng, người dùng bấm xong không biết có gì xảy ra.
	"""
	result = reconcile_invoice(fei, apply=True, client=client)
	if result.get("message"):
		return result

	fast = result.get("fast") or {}
	summary = _("no. {0}, series {1}, lookup code {2}").format(
		fast.get("fast_invoice_no") or "?", fast.get("fast_serial") or "?", fast.get("fast_key_search") or "?"
	)
	if result.get("applied"):
		changed = ", ".join(row["label"] for row in result["differences"])
		result["message"] = _("Updated from Fast ({0}): {1}.").format(changed, summary)
	else:
		result["message"] = _("ERP data already matches Fast: {0}.").format(summary)
	return result


@frappe.whitelist()
def reconcile_invoice(fei, apply=False, client=None):
	"""Hỏi Fast xem hóa đơn này thực sự đang thế nào."""
	check_enabled()
	doc = frappe.get_doc(FEI, fei)

	response = call_fast(
		doc,
		action=ACTION_EXECUTE,
		method=METHOD_QUERY,
		data={"key": doc.fast_key, "period": getdate(doc.invoice_date).strftime("%Y%m")},
		purpose=_("Invoice reconciliation query"),
		client=client,
	)

	if not response.success:
		if response.error_code == ERROR_NOT_FOUND:
			return _handle_not_found(doc, apply)
		return {"ok": False, "found": False, "message": _explain(response)}

	found = parse_issue_result(response.message)
	differences = _differences(doc, found)

	if apply and differences:
		_apply_from_fast(doc, found)

	return {
		"ok": True,
		"found": True,
		"applied": bool(apply and differences),
		"differences": differences,
		"fast": {key: str(found.get(key) or "") for key, _label in COMPARED_FIELDS},
	}


def _differences(doc, found):
	"""So sánh từng trường; chỉ báo lệch khi Fast thực sự trả về giá trị."""
	rows = []
	for fieldname, label in COMPARED_FIELDS:
		theirs = found.get(fieldname)
		if theirs in (None, ""):
			continue
		ours = doc.get(fieldname)
		if str(ours or "") != str(theirs):
			rows.append({"field": fieldname, "label": _(label), "erp": str(ours or ""), "fast": str(theirs)})
	return rows


def _apply_from_fast(doc, found):
	"""Ghi đè theo Fast — chỉ chạy khi người dùng đã xác nhận."""
	values = {
		fieldname: found.get(fieldname)
		for fieldname, _label in COMPARED_FIELDS
		if found.get(fieldname) not in (None, "")
	}
	# Fast có hóa đơn này nghĩa là nó đã ra số thật. Chứng từ đã ở trạng thái sau
	# phát hành (đã gửi khách, CQT đã xét…) thì giữ nguyên — kéo về 06 là mất dấu
	# phán quyết CQT và khóa mất quyền điều chỉnh/thay thế.
	if doc.status not in ISSUED_STATUSES:
		values["status"] = STATUS_ISSUED
	values.setdefault("tax_status", doc.tax_status or TAX_STATUS_PENDING)
	values["error_code"] = ""
	values["error_message"] = ""

	frappe.db.set_value(FEI, doc.name, values, update_modified=False)
	stamp_source_documents(doc.name)
	# Số hóa đơn vừa khôi phục từ Fast: file của chứng từ về đúng thư mục số hóa đơn.
	move_invoice_files(doc.name)

	doc.add_comment("Comment", _("Invoice details updated from the Fast query result."))


def _handle_not_found(doc, apply):
	"""Fast không có hóa đơn này — chưa tiêu số nào.

	Với chứng từ đang treo ở "Cần đối soát" thì đây là tin tốt: lệnh phát hành
	trước đó không tới nơi, đưa về Nháp để phát hành lại một cách an toàn.
	"""
	message = _("Fast has no invoice with this Key — the document has not used up an invoice number.")

	if apply and doc.status == STATUS_NEEDS_RECONCILE:
		frappe.db.set_value(
			FEI,
			doc.name,
			{
				"status": STATUS_DRAFT,
				"error_code": "",
				"error_message": "",
				"tax_status": "",
			},
			update_modified=False,
		)
		_mirror_status(doc.name, STATUS_DRAFT)
		doc.add_comment(
			"Comment",
			_(
				"The Fast query confirms the invoice has not been issued — moved back to Draft; it can be issued again."
			),
		)
		message = _(
			"Confirmed not issued. The document has been moved back to Draft and can be issued again."
		)

	return {"ok": True, "found": False, "applied": bool(apply), "differences": [], "message": message}
