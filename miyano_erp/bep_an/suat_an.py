# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Suất ăn trưa: logic chuyển NGUYÊN VĂN từ Server Script của site gốc (production).

Không cải tiến, không sửa lỗi: thân mỗi hàm là thân script gốc, chỉ đổi cách gọi cho chạy được
ngoài sandbox (`frappe.make_post_request` -> `frappe.integrations.utils.make_post_request`).

| Hàm | Server Script gốc | Gắn vào | Trên site gốc (05/12/2026) |
|---|---|---|---|
| `tinh_suat_va_chi_phi` | Suất ăn trưa - Tính suất & chi phí (Before Save) | KHÔNG gắn | TẮT từ 10/11/2026 |
| `gui_thong_bao_bep` | Suất ăn trưa - Gửi thông báo bếp (After Save) | Daily Lunch Count.on_update | bật |
| `kiem_tra_dieu_chinh` | Suất ăn trưa - Kiểm tra điều chỉnh | Lunch Adjustment.validate | bật |
| `chot_suat_an_hang_ngay` | Suất ăn trưa - Chốt 9h30 hằng ngày | hooks cron "30 9 * * *" | bật |

`tinh_suat_va_chi_phi` được giữ trong code để không mất logic, nhưng không gắn vào sự kiện nào vì
script gốc đang tắt: cài app không được làm thay đổi cách site gốc đang chạy. Muốn bật lại thì gọi
hàm này trong `DailyLunchCount.validate` (xem docs/bep_an/LUU_Y_QUAN_TRONG.md).
"""

import frappe
import frappe.integrations.utils
import frappe.utils


def tinh_suat_va_chi_phi(doc):
	"""Server Script gốc: Daily Lunch Count - Before Save (tinh suat an + chi phi). ĐANG TẮT trên site gốc."""
	s = frappe.get_doc("Lunch Settings")
	d = str(doc.date)
	cut = str(frappe.utils.get_time(s.cutoff_time or "09:30:00"))[:8]
	if len(cut) < 8:
		cut = "0" + cut
	doc.cutoff_time = cut

	adjs = frappe.get_all(
		"Lunch Adjustment",
		filters={"date": d},
		fields=["adjustment_type", "employee", "employee_name", "qty", "reason"],
	)
	opt_out = {}
	extra = {}
	guests = 0
	for a in adjs:
		if a.adjustment_type == "Không ăn" and a.employee:
			opt_out[a.employee] = a.reason or "Báo không ăn"
		elif a.adjustment_type == "Ăn thêm (nhân viên)" and a.employee:
			extra[a.employee] = a.reason or "Đăng ký ăn thêm"
		elif a.adjustment_type == "Khách":
			guests = guests + frappe.utils.cint(a.qty)

	if doc.auto_calculate:
		devices = [x.strip() for x in (s.office_device_ids or "").splitlines() if x.strip()]
		flt = [["time", ">=", d + " 00:00:00"], ["time", "<", d + " " + cut]]
		if devices:
			flt.append(["device_id", "in", devices])
		logs = frappe.get_all(
			"Employee Checkin", filters=flt, fields=["employee", "time"], order_by="time asc"
		)
		first = {}
		for lg in logs:
			if lg.employee not in first:
				first[lg.employee] = lg.time

		# Loai nhan vien khong ap dung (Lunch Settings) khoi so suat an
		excl_emps = [r.employee for r in (s.fund_excluded_employees or [])]
		first = {k: v for k, v in first.items() if k not in excl_emps}
		extra = {k: v for k, v in extra.items() if k not in excl_emps}

		emp_ids = list(first.keys()) + [e for e in extra.keys() if e not in first]
		info = {}
		if emp_ids:
			for e in frappe.get_all(
				"Employee", filters={"name": ["in", emp_ids]}, fields=["name", "employee_name", "department"]
			):
				info[e.name] = e

		doc.set("items", [])
		for emp in first:
			e = info.get(emp) or {}
			eats = 0 if emp in opt_out else 1
			doc.append(
				"items",
				{
					"employee": emp,
					"employee_name": e.get("employee_name"),
					"department": e.get("department"),
					"source": "Check-in",
					"checkin_time": first[emp],
					"eats": eats,
					"note": opt_out.get(emp) or "",
				},
			)
		for emp in extra:
			if emp in first:
				continue
			e = info.get(emp) or {}
			doc.append(
				"items",
				{
					"employee": emp,
					"employee_name": e.get("employee_name"),
					"department": e.get("department"),
					"source": "Đăng ký thêm",
					"eats": 0 if emp in opt_out else 1,
					"note": extra.get(emp),
				},
			)

	# Dem lai tu bang chi tiet (dung ca khi sua tay)
	ck = 0
	oo = 0
	ex = 0
	for r in doc.items:
		if r.source == "Check-in":
			ck = ck + 1
			if not r.eats:
				oo = oo + 1
		elif r.eats:
			ex = ex + 1
	doc.checkin_count = ck
	doc.opt_out_count = oo
	doc.extra_count = ex
	doc.guest_count = guests
	doc.total_meals = ck - oo + ex + guests

	# Chot dinh muc tai thoi diem lap phieu (khong doi khi dinh muc moi ban hanh)
	if not doc.food_cost_per_meal:
		doc.food_cost_per_meal = s.food_cost_per_meal or 0
	if not doc.fruit_cost_per_meal:
		doc.fruit_cost_per_meal = s.fruit_cost_per_meal or 0
	if not doc.fruit_grams_per_meal:
		doc.fruit_grams_per_meal = s.fruit_grams_per_meal or 0

	n = doc.total_meals
	doc.food_cost_total = n * frappe.utils.flt(doc.food_cost_per_meal)
	doc.fruit_cost_total = n * frappe.utils.flt(doc.fruit_cost_per_meal)
	doc.fruit_qty_kg = frappe.utils.flt(n * frappe.utils.flt(doc.fruit_grams_per_meal) / 1000.0, 2)
	doc.budget_total = doc.food_cost_total + doc.fruit_cost_total
	doc.variance = (frappe.utils.flt(doc.actual_cost) - doc.budget_total) if doc.actual_cost else 0


def gui_thong_bao_bep(doc):
	"""Server Script gốc: Daily Lunch Count - After Save (gui thong bao cho bep)."""
	if doc.send_notification:
		s = frappe.get_doc("Lunch Settings")

		def money(v):
			return frappe.utils.fmt_money(v or 0, precision=0) + " đ"

		n = doc.total_meals or 0
		bal = frappe.db.sql(
			"select ifnull(sum(signed_amount), 0) from `tabLunch Fund Entry` where docstatus = 1"
		)[0][0]
		ngay = frappe.utils.formatdate(doc.date, "dd/MM/yyyy")
		gio = str(doc.cutoff_time or "")[:5]
		subject = "Suất ăn trưa " + ngay + ": " + str(n) + " suất"
		lines = [
			"SUẤT ĂN TRƯA NGÀY " + ngay + " (chốt " + gio + ")",
			"TỔNG: " + str(n) + " suất",
			"- NV check-in: "
			+ str(doc.checkin_count or 0)
			+ " | Báo không ăn: "
			+ str(doc.opt_out_count or 0)
			+ " | Ăn thêm: "
			+ str(doc.extra_count or 0)
			+ " | Khách: "
			+ str(doc.guest_count or 0),
			"Ngân sách theo định mức (chi từ quỹ tiền mặt):",
			"- Thực phẩm: "
			+ str(n)
			+ " x "
			+ money(doc.food_cost_per_meal)
			+ " = "
			+ money(doc.food_cost_total),
			"- Hoa quả: "
			+ str(n)
			+ " x "
			+ money(doc.fruit_cost_per_meal)
			+ " = "
			+ money(doc.fruit_cost_total)
			+ ((" (~" + str(doc.fruit_qty_kg) + " kg)") if doc.fruit_qty_kg else ""),
			"- TỔNG: " + money(doc.budget_total),
			"Tồn quỹ tiền mặt hiện tại: " + money(bal),
			"Chi tiết: " + frappe.utils.get_url_to_form(doc.doctype, doc.name),
		]
		text = "\n".join(lines)
		html = "<br>".join(lines)
		log = []

		# 1) Chuong thong bao tren ERP
		if s.chef_user:
			try:
				frappe.get_doc(
					{
						"doctype": "Notification Log",
						"for_user": s.chef_user,
						"type": "Alert",
						"document_type": doc.doctype,
						"document_name": doc.name,
						"subject": subject,
						"email_content": html,
					}
				).insert(ignore_permissions=True)
				log.append("ERP: OK")
			except Exception as e:
				log.append("ERP: lỗi " + str(e))

		# 2) Email
		emails = [x.strip() for x in (s.notify_emails or "").splitlines() if x.strip()]
		if emails:
			try:
				frappe.sendmail(recipients=emails, subject=subject, message=html)
				log.append("Email: OK (" + ", ".join(emails) + ")")
			except Exception as e:
				log.append("Email: lỗi " + str(e))

		# 3) Raven (tu kich hoat khi Raven duoc cai)
		if s.raven_channel:
			if frappe.db.exists("DocType", "Raven Message"):
				try:
					frappe.get_doc(
						{
							"doctype": "Raven Message",
							"channel_id": s.raven_channel,
							"message_type": "Text",
							"text": html,
						}
					).insert(ignore_permissions=True)
					log.append("Raven: OK")
				except Exception as e:
					log.append("Raven: lỗi " + str(e))
			else:
				log.append("Raven: chưa cài app Raven")

		# 4) Zalo Bot
		if s.zalo_enabled:
			token = s.get_password("zalo_bot_token", raise_exception=False)
			ids = [x.strip() for x in (s.zalo_chat_ids or "").splitlines() if x.strip()]
			if token and ids:
				for cid in ids:
					try:
						frappe.integrations.utils.make_post_request(
							"https://bot-api.zaloplatforms.com/bot" + token + "/sendMessage",
							json={"chat_id": cid, "text": text},
						)
						log.append("Zalo " + cid + ": OK")
					except Exception as e:
						log.append("Zalo " + cid + ": lỗi " + str(e)[:200])
			else:
				log.append("Zalo: thiếu token hoặc chat_id")

		if not log:
			log.append("Chưa cấu hình người nhận trong Lunch Settings")

		frappe.db.set_value(
			doc.doctype,
			doc.name,
			{
				"send_notification": 0,
				"notified_at": frappe.utils.now_datetime(),
				"notify_log": "\n".join(log),
			},
			update_modified=False,
		)


def kiem_tra_dieu_chinh(doc):
	"""Server Script gốc: Lunch Adjustment - Before Save.

	Tu gan nhan vien theo tai khoan dang nhap (dung cho trang bao an tren dien thoai)
	"""
	if doc.adjustment_type != "Khách" and not doc.employee:
		emp = frappe.db.get_value(
			"Employee",
			{"user_id": frappe.session.user, "status": "Active"},
			["name", "employee_name"],
			as_dict=True,
		)
		if not emp:
			frappe.throw("Tài khoản của bạn chưa được gắn với hồ sơ nhân viên. Vui lòng liên hệ HCNS.")
		doc.employee = emp.name
		doc.employee_name = emp.employee_name
	if doc.adjustment_type == "Khách":
		doc.employee = None
		doc.employee_name = None
	# Chan bao trung
	if doc.employee and frappe.db.exists(
		"Lunch Adjustment",
		{
			"date": doc.date,
			"employee": doc.employee,
			"adjustment_type": doc.adjustment_type,
			"name": ["!=", doc.name or ""],
		},
	):
		frappe.throw("Bạn đã báo '" + doc.adjustment_type + "' cho ngày này rồi.")
	if str(doc.date) == frappe.utils.today():
		s = frappe.get_doc("Lunch Settings")
		cut = str(frappe.utils.get_time(s.cutoff_time or "09:30:00"))[:8]
		if len(cut) < 8:
			cut = "0" + cut
		if frappe.utils.nowtime()[:8] >= cut and doc.is_new():
			frappe.msgprint(
				"Đã quá giờ chốt "
				+ cut[:5]
				+ ": bếp đã nhận số suất hôm nay. "
				+ "Điều chỉnh này vẫn được ghi nhận để tính chi phí, nhưng hãy báo trực tiếp cho bếp.",
				indicator="orange",
				title="Quá giờ chốt",
			)
	if doc.adjustment_type == "Khách" and frappe.utils.cint(doc.qty) < 1:
		frappe.throw("Số suất khách phải từ 1 trở lên")


def chot_suat_an_hang_ngay():
	"""Server Script gốc: Scheduler Event - Cron 30 9 * * * (chot suat an 9:30 hang ngay)."""
	s = frappe.get_doc("Lunch Settings")
	if s.enabled:
		today = frappe.utils.today()
		holiday = False
		if s.skip_holidays:
			company = frappe.db.get_single_value("Global Defaults", "default_company")
			hl = frappe.db.get_value("Company", company, "default_holiday_list") if company else None
			if hl and frappe.db.exists("Holiday", {"parent": hl, "holiday_date": today}):
				holiday = True
		if not holiday:
			name = "SA-" + today
			if frappe.db.exists("Daily Lunch Count", name):
				d = frappe.get_doc("Daily Lunch Count", name)
				d.send_notification = 1
				d.save(ignore_permissions=True)
			else:
				frappe.get_doc(
					{
						"doctype": "Daily Lunch Count",
						"date": today,
						"auto_calculate": 1,
						"send_notification": 1,
					}
				).insert(ignore_permissions=True)
