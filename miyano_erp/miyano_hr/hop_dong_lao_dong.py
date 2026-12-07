# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Hợp đồng lao động (DocType "Employment Contract") — trước đây là ba Server Script của site chính:

- "HĐLĐ - Kiểm tra và trạng thái" (Before Save) → `kiem_tra_va_trang_thai`
- "HĐLĐ - Cập nhật hồ sơ nhân viên" (After Save) → `cap_nhat_ho_so_nhan_vien`
- "HĐLĐ - Trạng thái và nhắc hết hạn hằng ngày" (lịch 07:05) → `trang_thai_va_nhac_het_han`

Logic chép nguyên từ script gốc. Nhật ký nhắc dùng chung DocType "Contract Reminder Log" của
module Contract Management, khoá `EC::<hợp đồng>::<loại nhắc>`.
"""

import frappe
from frappe.utils import add_days, date_diff, formatdate, getdate, now, today

VAI_TRO_NHAN_NHAC = "HĐLĐ - Xem lương"


def _trang_thai(d, hom_nay):
	if d.termination_date and getdate(d.termination_date) <= hom_nay:
		return "Đã thanh lý"
	if not d.is_signed:
		return "Dự thảo"
	if d.end_date and getdate(d.end_date) < hom_nay:
		return "Hết hạn"
	if d.end_date and date_diff(d.end_date, hom_nay) <= (d.reminder_days or 30):
		return "Sắp hết hạn"
	return "Hiệu lực"


def kiem_tra_va_trang_thai(doc, method=None):
	d = doc
	if d.document_kind != "Hợp đồng" and not d.parent_contract:
		frappe.throw("Phụ lục / biên bản phải chọn Hợp đồng gốc.")
	if d.parent_contract and d.parent_contract == d.name:
		frappe.throw("Hợp đồng gốc không được là chính nó.")
	if d.is_signed and not d.signed_file and not d.legacy_import:
		frappe.throw("Phải đính kèm bản scan đã ký trước khi tick Đã ký.")
	if d.end_date and d.start_date and getdate(d.end_date) < getdate(d.start_date):
		frappe.throw("Ngày kết thúc phải sau ngày bắt đầu.")
	if d.contract_kind == "Không xác định thời hạn":
		d.end_date = None
	d.status = _trang_thai(d, getdate(today()))


def cap_nhat_ho_so_nhan_vien(doc, method=None):
	"""Ngày hết hạn hợp đồng trên hồ sơ nhân viên đi theo hợp đồng đang hiệu lực."""
	d = doc
	if d.document_kind == "Hợp đồng" and d.status in ("Hiệu lực", "Sắp hết hạn") and d.employee:
		frappe.db.set_value("Employee", d.employee, "contract_end_date", d.end_date, update_modified=False)


def trang_thai_va_nhac_het_han():
	if not frappe.db.exists("DocType", "Employment Contract"):
		return
	hom_nay = getdate(today())
	# 1. Cập nhật trạng thái theo ngày
	rows = frappe.get_all(
		"Employment Contract",
		filters={"docstatus": 0},
		fields=["name", "status", "is_signed", "end_date", "termination_date", "reminder_days"],
	)
	for r in rows:
		st = _trang_thai(r, hom_nay)
		if st != r.status:
			frappe.db.set_value("Employment Contract", r.name, "status", st, update_modified=False)
	# 2. Nhắc người có vai trò "HĐLĐ - Xem lương" trước khi hết hạn (bỏ qua ngày nghỉ, dồn về ngày
	# làm việc liền trước)
	hl = frappe.db.get_single_value("Global Defaults", "default_company")
	hl = frappe.db.get_value("Company", hl, "default_holiday_list") if hl else None
	holidays = set(frappe.get_all("Holiday", filters={"parent": hl}, pluck="holiday_date")) if hl else set()
	if hom_nay.weekday() >= 5 or hom_nay in holidays:
		return
	window = [hom_nay]
	nxt = add_days(hom_nay, 1)
	while nxt.weekday() >= 5 or nxt in holidays:
		window.append(nxt)
		nxt = add_days(nxt, 1)
	hr_users = []
	for u in frappe.get_all(
		"Has Role", filters={"role": VAI_TRO_NHAN_NHAC, "parenttype": "User"}, pluck="parent"
	):
		if u != "Administrator" and frappe.db.get_value("User", u, "enabled"):
			hr_users.append(u)
	ecs = frappe.get_all(
		"Employment Contract",
		filters={
			"docstatus": 0,
			"is_signed": 1,
			"end_date": ["is", "set"],
			"termination_date": ["is", "not set"],
			"document_kind": "Hợp đồng",
		},
		fields=["name", "employee_name", "contract_kind", "end_date", "reminder_days"],
	)
	for c in ecs:
		end = getdate(c.end_date)
		for days, rtype in [(c.reminder_days or 30, "REMIND"), (7, "7D"), (0, "DUE")]:
			if add_days(end, -days) not in window:
				continue
			if frappe.db.exists("Contract Reminder Log", {"key": "EC::" + c.name + "::" + rtype}):
				continue
			if not hr_users:
				continue
			left = date_diff(end, hom_nay)
			subject = (
				"[ERP] HĐLĐ "
				+ c.employee_name
				+ " ("
				+ c.contract_kind
				+ ") "
				+ ("hết hạn hôm nay" if left <= 0 else "còn " + str(left) + " ngày hết hạn")
			)
			msg = (
				"<p>Hợp đồng lao động <b>"
				+ c.name
				+ "</b> – "
				+ c.employee_name
				+ " ("
				+ c.contract_kind
				+ ")<br>Ngày hết hạn: <b>"
				+ formatdate(end)
				+ "</b></p><p>Vui lòng chuẩn bị gia hạn, ký mới hoặc thanh lý.</p><p><a href='/app/employment-contract/"
				+ c.name
				+ "'>Mở hợp đồng</a></p>"
			)
			frappe.sendmail(
				recipients=hr_users,
				subject=subject,
				message=msg,
				reference_doctype="Employment Contract",
				reference_name=c.name,
				now=False,
			)
			frappe.get_doc(
				{
					"doctype": "Contract Reminder Log",
					"key": "EC::" + c.name + "::" + rtype,
					"reminder_type": rtype,
					"recipient_user": hr_users[0],
					"end_date": c.end_date,
					"sent_on": now(),
				}
			).insert(ignore_permissions=True)
