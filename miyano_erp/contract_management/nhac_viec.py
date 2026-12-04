# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Email nhắc việc của hợp đồng, chạy theo lịch (hooks.py `scheduler_events`).

Chuyển NGUYÊN logic từ ba Server Script loại Scheduler Event của site gốc:

| Hàm                    | Server Script gốc                          | Lịch (cron)  |
|------------------------|--------------------------------------------|--------------|
| `nhac_het_han`         | Hợp đồng - Nhắc hết hạn hằng ngày          | `0 7 * * *`  |
| `canh_bao_khung`       | Hợp đồng khung - Cảnh báo 80% / 100%       | `10 7 * * *` |
| `nhac_ky_thanh_toan`   | Hợp đồng định kỳ - Nhắc kỳ thanh toán      | `15 7 * * *` |

Mỗi lần nhắc ghi một dòng `Contract Reminder Log`; có dòng đó rồi thì không nhắc lại.
"""

import frappe

NGUONG = 80
BUOC_THANG = {"Hàng tháng": 1, "Hàng quý": 3, "6 tháng": 6, "Hàng năm": 12}


def _cua_so_hom_nay():
	"""Hôm nay và các ngày nghỉ liền sau: mốc nhắc rơi vào T7/CN/ngày lễ thì được nhắc vào
	ngày làm việc liền trước. Trả về `None` nếu hôm nay là ngày nghỉ (không nhắc)."""
	today = frappe.utils.getdate(frappe.utils.today())
	hl = frappe.db.get_single_value("Global Defaults", "default_company")
	hl = frappe.db.get_value("Company", hl, "default_holiday_list") if hl else None
	holidays = set(frappe.get_all("Holiday", filters={"parent": hl}, pluck="holiday_date")) if hl else set()
	if today.weekday() >= 5 or today in holidays:
		return today, None
	window = [today]
	nxt = frappe.utils.add_days(today, 1)
	while nxt.weekday() >= 5 or nxt in holidays:
		window.append(nxt)
		nxt = frappe.utils.add_days(nxt, 1)
	return today, window


def nhac_het_han():
	"""Nhắc 3 mốc: `reminder_days` ngày trước, 7 ngày trước, đúng ngày hết hạn (mục 3.9)."""
	today, window = _cua_so_hom_nay()
	if window is None:
		return
	role_map = {
		("Thương mại", "Supplier"): ["Purchase Manager"],
		("Thương mại", "Customer"): ["Sales Manager"],
		("Nhân sự", None): ["HR Manager"],
		("Vận hành văn phòng", None): ["HR Manager", "Accounts Manager"],
	}
	contracts = frappe.get_all(
		"Contract",
		filters={"status": "Active", "is_signed": 1, "end_date": ["is", "set"], "docstatus": ["!=", 2]},
		fields=[
			"name",
			"contract_title",
			"party_name",
			"end_date",
			"reminder_days",
			"contract_manager",
			"owner",
			"contract_group",
			"party_type",
			"contract_category",
		],
	)
	for c in contracts:
		end = frappe.utils.getdate(c.end_date)
		marks = [(c.reminder_days or 30, "REMIND"), (7, "7D"), (0, "DUE")]
		for days, rtype in marks:
			target = frappe.utils.add_days(end, -days)
			if target not in window:
				continue
			if frappe.db.exists(
				"Contract Reminder Log", {"contract": c.name, "reminder_type": rtype, "end_date": c.end_date}
			):
				continue
			recipients = set()
			if c.contract_manager:
				uid = frappe.db.get_value("Employee", c.contract_manager, "user_id")
				if uid:
					recipients.add(uid)
			if c.owner and c.owner != "Administrator":
				recipients.add(c.owner)
			roles = (
				role_map.get((c.contract_group, c.party_type)) or role_map.get((c.contract_group, None)) or []
			)
			for r in roles:
				for u in frappe.get_all(
					"Has Role", filters={"role": r, "parenttype": "User"}, pluck="parent"
				):
					if frappe.db.get_value("User", u, "enabled") and u != "Administrator":
						recipients.add(u)
			if not recipients:
				continue
			left = frappe.utils.date_diff(end, today)
			subject = (
				"[ERP] Hợp đồng "
				+ c.name
				+ " "
				+ ("hết hạn hôm nay" if left <= 0 else "còn " + str(left) + " ngày hết hạn")
			)
			msg = (
				"<p>Hợp đồng <b>"
				+ c.name
				+ "</b> – "
				+ (c.contract_title or "")
				+ "<br>Đối tác: "
				+ (c.party_name or "")
				+ "<br>Loại: "
				+ (c.contract_category or "")
				+ "<br>Ngày hết hạn: <b>"
				+ frappe.utils.formatdate(end)
				+ "</b></p><p>Vui lòng rà soát gia hạn, thanh lý hoặc ký mới.</p><p><a href='/app/contract/"
				+ c.name
				+ "'>Mở hợp đồng</a></p>"
			)
			frappe.sendmail(
				recipients=list(recipients),
				subject=subject,
				message=msg,
				reference_doctype="Contract",
				reference_name=c.name,
				now=False,
			)
			for u in recipients:
				frappe.get_doc(
					{
						"doctype": "Contract Reminder Log",
						"key": c.name + "::" + rtype + "::" + u,
						"contract": c.name,
						"reminder_type": rtype,
						"recipient_user": u,
						"end_date": c.end_date,
						"sent_on": frappe.utils.now(),
					}
				).insert(ignore_permissions=True)


def canh_bao_khung():
	"""Cảnh báo khi sử dụng đạt 80% / 100% số lượng hoặc giá trị thỏa thuận khung (mục 3.5)."""
	bos = frappe.get_all(
		"Blanket Order",
		filters={"docstatus": 1, "contract": ["is", "set"]},
		fields=["name", "contract", "blanket_order_type", "supplier", "customer", "to_date"],
	)
	for bo in bos:
		items = frappe.get_all(
			"Blanket Order Item",
			filters={"parent": bo.name, "parenttype": "Blanket Order"},
			fields=["item_code", "item_name", "qty", "rate", "ordered_qty"],
		)
		tv = 0.0
		tu = 0.0
		worst = 0.0
		lines = []
		for it in items:
			q = it.qty or 0
			o = it.ordered_qty or 0
			r = it.rate or 0
			tv = tv + q * r
			tu = tu + o * r
			pct = (o / q * 100) if q else 0
			if pct > worst:
				worst = pct
			if pct >= NGUONG:
				lines.append(
					"<li>"
					+ (it.item_name or it.item_code)
					+ ": đã đặt "
					+ str(o)
					+ "/"
					+ str(q)
					+ " ("
					+ str(round(pct))
					+ "%)</li>"
				)
		vpct = (tu / tv * 100) if tv else 0
		level = None
		if worst >= 100 or vpct >= 100:
			level = "BO100"
		elif worst >= NGUONG or vpct >= NGUONG:
			level = "BO80"
		if not level:
			continue
		key = "BO::" + bo.name + "::" + level
		if frappe.db.exists("Contract Reminder Log", {"key": key}):
			continue
		c = frappe.db.get_value(
			"Contract",
			bo.contract,
			[
				"contract_title",
				"contract_manager",
				"owner",
				"contract_group",
				"party_type",
				"party_name",
				"end_date",
			],
			as_dict=True,
		)
		if not c:
			continue
		recipients = set()
		if c.contract_manager:
			uid = frappe.db.get_value("Employee", c.contract_manager, "user_id")
			if uid:
				recipients.add(uid)
		if c.owner and c.owner != "Administrator":
			recipients.add(c.owner)
		role = "Purchase Manager" if bo.blanket_order_type == "Purchasing" else "Sales Manager"
		for u in frappe.get_all("Has Role", filters={"role": role, "parenttype": "User"}, pluck="parent"):
			if u != "Administrator" and frappe.db.get_value("User", u, "enabled"):
				recipients.add(u)
		if not recipients:
			continue
		subject = (
			"[ERP] Hợp đồng khung "
			+ bo.contract
			+ (
				" đã dùng hết khối lượng"
				if level == "BO100"
				else " đã dùng trên " + str(NGUONG) + "% khối lượng"
			)
		)
		msg = (
			"<p>Hợp đồng khung <b>"
			+ bo.contract
			+ "</b> – "
			+ (c.contract_title or "")
			+ "<br>Đối tác: "
			+ (c.party_name or "")
			+ "<br>Thỏa thuận khung: "
			+ bo.name
			+ " (hết hạn "
			+ frappe.utils.formatdate(bo.to_date)
			+ ")<br>Giá trị đã đặt: "
			+ frappe.utils.fmt_money(tu, currency="VND")
			+ " / "
			+ frappe.utils.fmt_money(tv, currency="VND")
			+ " ("
			+ str(round(vpct))
			+ "%)</p><ul>"
			+ "".join(lines)
			+ "</ul><p>Vui lòng rà soát: ký phụ lục bổ sung khối lượng, gia hạn hoặc ký hợp đồng khung mới.</p>"
			"<p><a href='/app/contract/" + bo.contract + "'>Mở hợp đồng</a></p>"
		)
		frappe.sendmail(
			recipients=list(recipients),
			subject=subject,
			message=msg,
			reference_doctype="Contract",
			reference_name=bo.contract,
			now=False,
		)
		frappe.get_doc(
			{
				"doctype": "Contract Reminder Log",
				"key": key,
				"contract": bo.contract,
				"reminder_type": level,
				"recipient_user": next(iter(recipients)),
				"end_date": c.end_date,
				"sent_on": frappe.utils.now(),
			}
		).insert(ignore_permissions=True)


def ky_den_han_ke_tiep(c, today):
	"""Ngày đến hạn của kỳ thanh toán kế tiếp (tính từ hôm nay), hoặc `None`."""
	step = BUOC_THANG.get(c.billing_frequency) or 1
	day = c.due_day or 1
	start = frappe.utils.getdate(c.start_date) if c.start_date else today
	next_due = None
	k = 0
	while k < 14 and not next_due:
		m = frappe.utils.add_months(frappe.utils.get_first_day(today), k)
		months_from_start = (m.year - start.year) * 12 + (m.month - start.month)
		if months_from_start >= 0 and months_from_start % step == 0:
			last = frappe.utils.get_last_day(m)
			due = frappe.utils.getdate(
				str(m.year) + "-" + str(m.month).rjust(2, "0") + "-" + str(min(day, last.day)).rjust(2, "0")
			)
			if due >= today and (not c.end_date or due <= frappe.utils.getdate(c.end_date)):
				next_due = due
		k = k + 1
	return next_due


def nhac_ky_thanh_toan():
	"""Nhắc kỳ thanh toán sắp đến hạn của hợp đồng định kỳ (mục 3.7)."""
	today, window = _cua_so_hom_nay()
	if window is None:
		return
	rows = frappe.get_all(
		"Contract",
		filters={
			"status": "Active",
			"is_recurring": 1,
			"docstatus": ["!=", 2],
			"termination_date": ["is", "not set"],
		},
		fields=[
			"name",
			"contract_title",
			"party_name",
			"party_full_name",
			"start_date",
			"end_date",
			"billing_frequency",
			"amount_type",
			"recurring_amount",
			"due_day",
			"payment_reminder_days",
			"contract_manager",
			"owner",
			"currency",
		],
	)
	for c in rows:
		next_due = ky_den_han_ke_tiep(c, today)
		if not next_due:
			continue
		remind_on = frappe.utils.add_days(next_due, -(c.payment_reminder_days or 5))
		if remind_on not in window:
			continue
		key = "PAY::" + c.name + "::" + str(next_due)
		if frappe.db.exists("Contract Reminder Log", {"key": key}):
			continue
		recipients = set()
		if c.contract_manager:
			uid = frappe.db.get_value("Employee", c.contract_manager, "user_id")
			if uid:
				recipients.add(uid)
		if c.owner and c.owner != "Administrator":
			recipients.add(c.owner)
		if not recipients:
			continue
		amt = (
			frappe.utils.fmt_money(c.recurring_amount or 0, currency=c.currency or "VND")
			if c.amount_type == "Cố định"
			else "theo hóa đơn thực tế"
		)
		subject = (
			"[ERP] Kỳ thanh toán " + frappe.utils.formatdate(next_due) + " – " + (c.contract_title or c.name)
		)
		msg = (
			"<p>Hợp đồng <b>"
			+ c.name
			+ "</b> – "
			+ (c.contract_title or "")
			+ "<br>Đối tác: "
			+ (c.party_full_name or c.party_name or "")
			+ "<br>Kỳ: "
			+ (c.billing_frequency or "")
			+ ", đến hạn <b>"
			+ frappe.utils.formatdate(next_due)
			+ "</b><br>Số tiền: "
			+ amt
			+ "</p><p>Kế toán vui lòng lập / kiểm tra hóa đơn mua hàng gắn hợp đồng này (nút Tạo → Tạo hóa "
			"đơn nháp kỳ này trên hợp đồng).</p><p><a href='/app/contract/" + c.name + "'>Mở hợp đồng</a></p>"
		)
		frappe.sendmail(
			recipients=list(recipients),
			subject=subject,
			message=msg,
			reference_doctype="Contract",
			reference_name=c.name,
			now=False,
		)
		frappe.get_doc(
			{
				"doctype": "Contract Reminder Log",
				"key": key,
				"contract": c.name,
				"reminder_type": "PAY",
				"recipient_user": next(iter(recipients)),
				"end_date": c.end_date,
				"sent_on": frappe.utils.now(),
			}
		).insert(ignore_permissions=True)
