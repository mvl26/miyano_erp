# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam
# ruff: noqa: UP031 — giữ toán tử % như script gốc để nội dung email khớp từng ký tự

"""Lô hàng sắp hết hạn — trước đây là ba đoạn script trên site chính dùng chung một hàm
`get_expiry_rows` chép lại ba lần:

- Script Report "Lô hàng sắp hết hạn"
- Server Script API "Cảnh báo HSD - API đếm lô sắp hết hạn (thẻ số)" (`miyano_hsd_count_lo_sap_het_han`)
- Server Script lịch "Cảnh báo HSD - Lô hàng sắp hết hạn (7h T2, T5)"

Ngưỡng của từng lô: trường "HSD tối thiểu khi xuất (tháng)" trên Mã hàng; để trống thì lấy của
Nhóm hàng, rồi nhóm cha; không đâu khai thì 6 tháng. Logic và các giá trị viết cứng (vai trò
nhận, địa chỉ site trong đường dẫn, hộp thư loại trừ) giữ nguyên như script gốc.
"""

import frappe
from frappe.utils import add_months, date_diff, flt, formatdate, getdate, nowdate

DEFAULT_MONTHS = 6  # ngưỡng mặc định khi Mã hàng và Nhóm hàng đều để trống
URGENT_DAYS = 90  # dưới 90 ngày = Khẩn
ROLES = ["Sales Manager", "Sales User", "Stock Manager", "Purchase Manager"]
REPORT_NAME = "Lô hàng sắp hết hạn"
REPORT_URL = "https://erp.miyano.com.vn/app/query-report/" + REPORT_NAME
EXCLUDE_EMAILS = ["ai.agent@miyano.com.vn"]  # hộp thư không tồn tại, bị trả về 550 5.1.1


def get_expiry_rows():
	today = getdate(nowdate())
	stock = frappe.db.sql(
		"""
		select x.batch_no, x.warehouse, sum(x.qty) as qty from (
			select sbe.batch_no, sle.warehouse, sbe.qty as qty
			from `tabStock Ledger Entry` sle
			join `tabSerial and Batch Entry` sbe on sbe.parent = sle.serial_and_batch_bundle
			where sle.is_cancelled = 0 and ifnull(sbe.batch_no, '') != ''
			union all
			select sle.batch_no, sle.warehouse, sle.actual_qty as qty
			from `tabStock Ledger Entry` sle
			where sle.is_cancelled = 0 and ifnull(sle.batch_no, '') != ''
			  and ifnull(sle.serial_and_batch_bundle, '') = ''
		) x
		group by x.batch_no, x.warehouse
		having sum(x.qty) > 0.0001
		""",
		as_dict=True,
	)
	if not stock:
		return []

	batch_names = list(set([s.batch_no for s in stock]))
	batches = {}
	for b in frappe.get_all(
		"Batch",
		filters={"name": ["in", batch_names]},
		fields=["name", "item", "expiry_date"],
		limit_page_length=0,
	):
		if b.expiry_date:
			batches[b.name] = b
	if not batches:
		return []

	item_codes = list(set([b.item for b in batches.values()]))
	items = {}
	for it in frappe.get_all(
		"Item",
		filters={"name": ["in", item_codes]},
		fields=["name", "item_name", "item_group", "stock_uom", "custom_hsd_toi_thieu_thang"],
		limit_page_length=0,
	):
		items[it.name] = it

	groups = {}
	for g in frappe.get_all(
		"Item Group",
		fields=["name", "parent_item_group", "custom_hsd_toi_thieu_thang"],
		limit_page_length=0,
	):
		groups[g.name] = g

	def group_months(gname):
		n = 0
		while gname and n < 20:
			g = groups.get(gname)
			if not g:
				break
			if g.custom_hsd_toi_thieu_thang:
				return g.custom_hsd_toi_thieu_thang
			gname = g.parent_item_group
			n += 1
		return DEFAULT_MONTHS

	rows = []
	for s in stock:
		b = batches.get(s.batch_no)
		if not b:
			continue
		it = items.get(b.item) or {}
		if it.get("custom_hsd_toi_thieu_thang"):
			months = it.get("custom_hsd_toi_thieu_thang")
			source = "Mã hàng"
		else:
			months = group_months(it.get("item_group"))
			source = "Nhóm hàng"
		expiry = getdate(b.expiry_date)
		limit_date = getdate(add_months(today, months))
		if expiry >= limit_date:
			continue
		days_left = date_diff(expiry, today)
		if days_left < 0:
			level = "1. Đã hết hạn"
		elif days_left < URGENT_DAYS:
			level = "2. Khẩn (dưới 3 tháng)"
		else:
			level = f"3. Dưới ngưỡng {months} tháng"
		rows.append(
			{
				"muc_do": level,
				"item_code": b.item,
				"item_name": it.get("item_name"),
				"item_group": it.get("item_group"),
				"batch_no": s.batch_no,
				"warehouse": s.warehouse,
				"qty": s.qty,
				"uom": it.get("stock_uom"),
				"expiry_date": expiry,
				"days_left": days_left,
				"months_left": round(days_left / 30.0, 1),
				"nguong": months,
				"nguon_nguong": source,
			}
		)
	return sorted(rows, key=lambda r: (r["days_left"], r["item_code"]))


@frappe.whitelist()
def miyano_hsd_count_lo_sap_het_han():
	"""Số lô sắp hết hạn cho thẻ số "Lô hàng sắp hết hạn". Vẫn gọi được bằng tên cũ
	`miyano_hsd_count_lo_sap_het_han` nhờ `override_whitelisted_methods`."""
	return len(get_expiry_rows())


def gui_canh_bao():
	"""Email + chuông ERP lúc 7h00 thứ Hai và thứ Năm (`hooks.py`)."""
	rows = get_expiry_rows()
	if not rows:
		return
	role_users = frappe.get_all(
		"Has Role",
		filters={"role": ["in", ROLES], "parenttype": "User"},
		fields=["parent"],
		limit_page_length=0,
	)
	names = list(set([x.parent for x in role_users if x.parent not in ("Administrator", "Guest")]))
	users = []
	if names:
		users = frappe.get_all(
			"User",
			filters={"name": ["in", names], "enabled": 1, "user_type": "System User"},
			fields=["name", "email"],
			limit_page_length=0,
		)
	recipients = list(set([u.email for u in users if u.email and u.email not in EXCLUDE_EMAILS]))

	n_het = len([r for r in rows if r["muc_do"].startswith("1")])
	n_khan = len([r for r in rows if r["muc_do"].startswith("2")])
	n_sap = len(rows) - n_het - n_khan
	colors = {"1": "#f8d7da", "2": "#ffe5b4", "3": "#fff8d6"}

	trs = ""
	i = 0
	for r in rows:
		i += 1
		name = (r["item_name"] or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
		trs += (
			"<tr style='background:%s'><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td>"
			"<td style='text-align:right'>%s %s</td><td>%s</td><td style='text-align:right'>%s</td>"
			"<td style='text-align:right'>%s</td></tr>"
		) % (
			colors.get(r["muc_do"][:1], "#fff"),
			i,
			r["muc_do"][3:],
			r["item_code"],
			name,
			r["batch_no"],
			r["warehouse"],
			flt(r["qty"], 2),
			r["uom"] or "",
			formatdate(r["expiry_date"], "dd/MM/yyyy"),
			r["months_left"],
			r["nguong"],
		)

	html = "<p>Kính gửi Phòng Bán hàng và Phòng Kho vận – Cung ứng,</p>"
	html += (
		"<p>Hệ thống ERP phát hiện <b>%s lô hàng</b> còn tồn kho có hạn dùng còn lại thấp hơn ngưỡng tối thiểu: "
		% len(rows)
	)
	html += (
		"<b style='color:#b00020'>%s đã hết hạn</b>, <b style='color:#c25e00'>%s khẩn (dưới 3 tháng)</b>, "
		"<b>%s dưới ngưỡng</b>. " % (n_het, n_khan, n_sap)
	)
	html += "Đề nghị lên kế hoạch ưu tiên xuất bán / xử lý các lô này.</p>"
	html += (
		"<table border='1' cellpadding='4' cellspacing='0' style='border-collapse:collapse;font-size:12px'>"
	)
	html += (
		"<tr style='background:#e9ecef'><th>#</th><th>Mức độ</th><th>Mã hàng</th><th>Tên hàng</th><th>Số lô</th>"
		"<th>Kho</th><th>Tồn</th><th>Hạn dùng</th><th>Còn (tháng)</th><th>Ngưỡng (tháng)</th></tr>"
	)
	html += trs + "</table>"
	html += "<p>Xem chi tiết, lọc theo kho/nhóm hàng: <a href='%s'>Báo cáo %s</a></p>" % (
		REPORT_URL,
		REPORT_NAME,
	)
	html += (
		"<p style='color:#888;font-size:11px'>Ngưỡng khai báo tại trường 'HSD tối thiểu khi xuất (tháng)' trên "
		"Mã hàng hoặc Nhóm hàng (mặc định 6 tháng). Email tự động lúc 7h00 thứ 2 và thứ 5.</p>"
	)

	subject = "[ERP] Cảnh báo hạn dùng: %s lô hàng cần ưu tiên xuất (%s)" % (
		len(rows),
		formatdate(nowdate(), "dd/MM/yyyy"),
	)
	if recipients:
		frappe.sendmail(recipients=recipients, subject=subject, message=html)

	bell = "Cảnh báo hạn dùng: %s lô cần ưu tiên xuất (%s hết hạn, %s khẩn, %s dưới ngưỡng)" % (
		len(rows),
		n_het,
		n_khan,
		n_sap,
	)
	for u in users:
		frappe.get_doc(
			{
				"doctype": "Notification Log",
				"for_user": u.name,
				"type": "Alert",
				"subject": bell,
				"email_content": html,
				"document_type": "Report",
				"document_name": REPORT_NAME,
				"link": "/app/query-report/" + REPORT_NAME,
			}
		).insert(ignore_permissions=True)
