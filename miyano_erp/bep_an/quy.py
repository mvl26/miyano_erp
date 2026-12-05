# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Quỹ tiền mặt bếp ăn: logic chuyển NGUYÊN VĂN từ Server Script của site gốc (production).

| Hàm | Server Script gốc | Gắn vào | Trên site gốc (05/12/2026) |
|---|---|---|---|
| `kiem_tra_va_tinh_thu_thang` | Quỹ bếp ăn - Kiểm tra & tính thu tháng (Before Save) | Lunch Fund Entry.validate | bật |
| `chan_chi_vuot_ton` | Quỹ bếp ăn - Chặn chi vượt tồn (Before Submit) | Lunch Fund Entry.before_submit | bật |
| `cap_nhat_chi_thuc_te` | Quỹ bếp ăn - Cập nhật chi thực tế (After Submit) và (After Cancel), hai script cùng nội dung | Lunch Fund Entry.on_submit / on_cancel | bật |
| `lap_phieu_thu_dau_thang` | Quỹ bếp ăn - Lập phiếu thu đầu tháng (cron "5 8 1 * *") | KHÔNG gắn | TẮT |

`lap_phieu_thu_dau_thang` được giữ trong code nhưng không có trong `scheduler_events` vì script gốc
đang tắt (xem docs/bep_an/LUU_Y_QUAN_TRONG.md).
"""

import frappe
import frappe.utils


def kiem_tra_va_tinh_thu_thang(doc):
	"""Server Script gốc: Lunch Fund Entry - Before Save."""
	managers = ["System Manager", "HR Manager", "Accounts Manager"]
	roles = [
		x[0]
		for x in frappe.db.sql(
			"select role from `tabHas Role` where parenttype = 'User' and parent = %s", (frappe.session.user,)
		)
	]
	is_manager = frappe.session.user == "Administrator" or len([r for r in roles if r in managers]) > 0

	if doc.entry_type != "Chi" and not is_manager:
		frappe.throw("Chỉ HCNS / Kế toán được lập phiếu thu quỹ. Bếp chỉ lập phiếu Chi.")
	if doc.entry_type != "Chi":
		doc.category = None

	if doc.entry_type == "Thu bổ sung tháng":
		if not doc.month:
			doc.month = str(doc.posting_date)[:7]
		if len(doc.month) != 7 or doc.month[4] != "-":
			frappe.throw("Tháng phải có dạng YYYY-MM, ví dụ 2026-11")
		if frappe.db.exists(
			"Lunch Fund Entry",
			{
				"entry_type": "Thu bổ sung tháng",
				"month": doc.month,
				"docstatus": ["<", 2],
				"name": ["!=", doc.name or ""],
			},
		):
			frappe.throw("Tháng " + doc.month + " đã có phiếu thu bổ sung.")
		if doc.auto_calculate:
			s = frappe.get_doc("Lunch Settings")
			start = frappe.utils.getdate(doc.month + "-01")
			end = frappe.utils.get_last_day(start)
			company = frappe.db.get_single_value("Global Defaults", "default_company")
			hl = frappe.db.get_value("Company", company, "default_holiday_list") if company else None
			hols = []
			if hl:
				hols = [
					str(h.holiday_date)
					for h in frappe.get_all(
						"Holiday",
						filters={"parent": hl, "holiday_date": ["between", [str(start), str(end)]]},
						fields=["holiday_date"],
					)
				]
			days = 0
			for i in range(31):
				dd = frappe.utils.add_days(start, i)
				if dd > end:
					break
				if str(dd) not in hols:
					days = days + 1
			excluded = [r.employee for r in (s.fund_excluded_employees or [])]
			emps = frappe.get_all(
				"Employee",
				filters={"status": "Active", "date_of_joining": ["<=", str(end)]},
				fields=["name", "employee_name"],
				order_by="name asc",
			)
			apply = [e for e in emps if e.name not in excluded]
			rate = frappe.utils.flt(s.food_cost_per_meal) + frappe.utils.flt(s.fruit_cost_per_meal)
			doc.employee_count = len(apply)
			doc.working_days = days
			doc.rate_per_day = rate
			doc.amount = len(apply) * days * rate
			doc.employees_detail = ", ".join([e.employee_name for e in apply])
			if not doc.description:
				doc.description = "Bổ sung quỹ bếp ăn tháng " + doc.month[5:] + "/" + doc.month[:4]

	if frappe.utils.flt(doc.amount) <= 0:
		frappe.throw("Số tiền phải lớn hơn 0")
	doc.signed_amount = (
		-frappe.utils.flt(doc.amount) if doc.entry_type == "Chi" else frappe.utils.flt(doc.amount)
	)


def chan_chi_vuot_ton(doc):
	"""Server Script gốc: Lunch Fund Entry - Before Submit (chan chi vuot ton quy)."""
	if doc.entry_type == "Chi":
		bal = frappe.db.sql(
			"select ifnull(sum(signed_amount), 0) from `tabLunch Fund Entry` where docstatus = 1"
		)[0][0]
		if frappe.utils.flt(doc.amount) > frappe.utils.flt(bal):
			frappe.throw(
				"Tồn quỹ hiện còn "
				+ frappe.utils.fmt_money(bal, precision=0)
				+ " đ, không đủ để chi "
				+ frappe.utils.fmt_money(doc.amount, precision=0)
				+ " đ. Cần ghi Số dư đầu kỳ hoặc phiếu thu trước."
			)


def cap_nhat_chi_thuc_te(doc):
	"""Server Script gốc: Lunch Fund Entry - After Submit / After Cancel.

	Cap nhat "Chi phi thuc te" cua phieu suat an ngay tu cac phieu chi di cho + hoa qua trang mieng
	"""
	if doc.entry_type == "Chi" and doc.category in ["Đi chợ thực phẩm", "Hoa quả tráng miệng"]:
		d = str(doc.posting_date)
		name = "SA-" + d
		if frappe.db.exists("Daily Lunch Count", name):
			total = frappe.db.sql(
				"select ifnull(sum(amount), 0) from `tabLunch Fund Entry` where docstatus = 1 "
				"and entry_type = 'Chi' and category in ('Đi chợ thực phẩm', 'Hoa quả tráng miệng') "
				"and posting_date = %s",
				(d,),
			)[0][0]
			budget = frappe.db.get_value("Daily Lunch Count", name, "budget_total") or 0
			frappe.db.set_value(
				"Daily Lunch Count",
				name,
				{
					"actual_cost": total,
					"variance": (frappe.utils.flt(total) - frappe.utils.flt(budget)) if total else 0,
				},
				update_modified=False,
			)


def lap_phieu_thu_dau_thang():
	"""Server Script gốc: Scheduler Event - Cron 5 8 1 * * (lap phieu thu bo sung quy dau thang). ĐANG TẮT."""
	month = frappe.utils.today()[:7]
	if not frappe.db.exists(
		"Lunch Fund Entry", {"entry_type": "Thu bổ sung tháng", "month": month, "docstatus": ["<", 2]}
	):
		e = frappe.get_doc(
			{
				"doctype": "Lunch Fund Entry",
				"posting_date": frappe.utils.today(),
				"entry_type": "Thu bổ sung tháng",
				"month": month,
				"auto_calculate": 1,
			}
		)
		e.flags.ignore_permissions = True
		e.insert(ignore_permissions=True)
		s = frappe.get_doc("Lunch Settings")
		if s.fund_manager:
			frappe.get_doc(
				{
					"doctype": "Notification Log",
					"for_user": s.fund_manager,
					"type": "Alert",
					"document_type": "Lunch Fund Entry",
					"document_name": e.name,
					"subject": "Phiếu thu bổ sung quỹ bếp ăn tháng "
					+ month
					+ ": "
					+ frappe.utils.fmt_money(e.amount, precision=0)
					+ " đ ("
					+ str(e.employee_count)
					+ " NV x "
					+ str(e.working_days)
					+ " ngày). Kiểm tra và Gửi (Submit) khi đã nộp tiền.",
				}
			).insert(ignore_permissions=True)
