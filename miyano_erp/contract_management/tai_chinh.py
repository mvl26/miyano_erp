# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Số liệu tài chính trên hợp đồng: Đã xuất hóa đơn / Đã thanh toán / Còn phải thanh toán /
Giá trị chưa xuất hóa đơn.

Chuyển NGUYÊN logic từ 7 Server Script "Hợp đồng - Tài chính - …" của site gốc: sáu script
After Submit / After Cancel trên Purchase Invoice, Sales Invoice, Payment Entry và một
script chạy hằng đêm (01:30) tính lại toàn bộ, đề phòng thanh toán qua Bút toán kế toán.
"""

import frappe


def tinh_lai(names):
	"""Tính lại số liệu tài chính cho các hợp đồng trong `names`."""
	for cn in names:
		if not cn:
			continue
		billed = 0.0
		outs = 0.0
		for dt in ("Purchase Invoice", "Sales Invoice"):
			for x in frappe.get_all(
				dt, filters={"contract": cn, "docstatus": 1}, fields=["grand_total", "outstanding_amount"]
			):
				billed = billed + (x.grand_total or 0)
				outs = outs + (x.outstanding_amount or 0)
		cv = frappe.db.get_value("Contract", cn, "contract_value") or 0
		frappe.db.set_value(
			"Contract",
			cn,
			{
				"billed_amount": billed,
				"paid_amount": billed - outs,
				"outstanding_amount": outs,
				"remaining_value": cv - billed,
			},
			update_modified=False,
		)


def tu_hoa_don(doc, method=None):
	"""Hóa đơn gắn hợp đồng được duyệt/hủy -> cập nhật số liệu trên hợp đồng."""
	tinh_lai({doc.get("contract")})


def tu_thanh_toan(doc, method=None):
	"""Thanh toán được duyệt/hủy -> cập nhật các hợp đồng của hóa đơn được thanh toán."""
	names = set()
	for r in doc.references:
		if r.reference_doctype in ("Purchase Invoice", "Sales Invoice") and r.reference_name:
			names.add(frappe.db.get_value(r.reference_doctype, r.reference_name, "contract"))
	tinh_lai(names)


def tinh_lai_hang_dem():
	tinh_lai(set(frappe.get_all("Contract", filters={"docstatus": ["!=", 2]}, pluck="name")))
