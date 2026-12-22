# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Nhóm Connections còn sót của bản erpnext đã sửa, gắn qua `override_doctype_dashboards`.

Sales Invoice: nhóm "Hóa đơn điện tử" liệt kê chứng từ HĐĐT (`Fast EInvoice Document`, module
Miyano Einvoice) lập từ hóa đơn bán. Liên kết hóa đơn bán ↔ chứng từ HĐĐT đi qua đây, không
qua một Link trỏ ngược (đặc tả Fast bản 3.0, mục C5). Bản erpnext đã sửa thêm thẳng vào
`sales_invoice_dashboard.py` (commit 0f08cd3); chứng từ HĐĐT trỏ về hóa đơn bằng trường
`sales_invoice`, trùng `fieldname` của dashboard nên không cần `non_standard_fieldnames`.
"""

from frappe import _

from miyano_erp.dich import N_

NHOM_HDDT = N_("E-Invoice")


def sales_invoice(data):
	for nhom in data.get("transactions") or []:
		if nhom.get("label") == _(NHOM_HDDT):
			if "Fast EInvoice Document" not in nhom["items"]:
				nhom["items"].append("Fast EInvoice Document")
			return data
	data.setdefault("transactions", []).append({"label": _(NHOM_HDDT), "items": ["Fast EInvoice Document"]})
	return data
