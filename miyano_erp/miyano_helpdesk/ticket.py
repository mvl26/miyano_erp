# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Phiếu hỗ trợ (HD Ticket của app helpdesk) — trước đây là Server Script của site chính:

- "Helpdesk - Mac dinh khach hang Miyano" (Before Insert) → `mac_dinh_khach_hang`
- "HD Ticket - Đếm thời gian xử lý (khi lưu)" (Before Save) → `dem_thoi_gian_khi_luu`
- "HD Ticket - Tự hoàn thành Task khi xử lý xong" (After Save) → `tu_hoan_thanh_task`
- "HD Ticket - Đếm thời gian xử lý (mỗi giờ)" (lịch hằng giờ) → `dem_thoi_gian_moi_gio`
- "Helpdesk - Dong bo Customer / Supplier sang HD Customer" (After Save) → `dong_bo_khach_hang`,
  `dong_bo_nha_cung_cap`

Logic chép nguyên từ script gốc. Site không cài app helpdesk thì không hàm nào làm gì.
"""

import frappe
from frappe.utils import now_datetime, time_diff_in_seconds, today

KHACH_HANG_MAC_DINH = "Miyano"


def co_helpdesk() -> bool:
	return "helpdesk" in frappe.get_installed_apps()


def fmt_vn(secs):
	d = secs // 86400
	h = (secs % 86400) // 3600
	m = (secs % 3600) // 60
	if d > 0:
		return str(d) + " ngày " + str(h) + " giờ"
	if h > 0:
		return str(h) + " giờ " + str(m) + " phút"
	return str(m) + " phút"


def mac_dinh_khach_hang(doc, method=None):
	if not doc.customer:
		if not frappe.db.exists("HD Customer", KHACH_HANG_MAC_DINH):
			frappe.get_doc({"doctype": "HD Customer", "customer_name": KHACH_HANG_MAC_DINH}).insert(
				ignore_permissions=True
			)
		doc.customer = KHACH_HANG_MAC_DINH


def dem_thoi_gian_khi_luu(doc, method=None):
	now = now_datetime()
	start = doc.creation or now
	category = frappe.db.get_value("HD Ticket Status", doc.status, "category") if doc.status else None
	if category == "Resolved":
		if doc.resolution_date:
			end = doc.resolution_date
		elif doc.custom_thoi_gian_xu_ly and not doc.has_value_changed("status"):
			end = None
		else:
			end = now
	else:
		end = now
	if end:
		secs = int(time_diff_in_seconds(end, start))
		doc.custom_thoi_gian_xu_ly = secs if secs > 0 else 0
	doc.custom_tg_xu_ly = fmt_vn(int(doc.custom_thoi_gian_xu_ly or 0))


def tu_hoan_thanh_task(doc, method=None):
	"""HD Ticket chuyển sang Resolved/Closed → tự hoàn thành các Task liên quan."""
	if not (
		doc.has_value_changed("status")
		and frappe.db.get_value("HD Ticket Status", doc.status, "category") == "Resolved"
	):
		return
	tasks = frappe.get_all(
		"Task",
		filters={"custom_hd_ticket": doc.name, "status": ["not in", ["Completed", "Cancelled"]]},
		pluck="name",
	)
	for name in tasks:
		try:
			task = frappe.get_doc("Task", name)
			assignees = frappe.parse_json(task.get("_assign") or "[]")
			task.status = "Completed"
			task.completed_on = today()
			if not task.get("completed_by"):
				task.completed_by = assignees[0] if assignees else frappe.session.user
			task.save(ignore_permissions=True)
			task.add_comment(
				"Info", "Tự động hoàn thành vì HD Ticket #" + str(doc.name) + " chuyển sang " + doc.status
			)
		except Exception:
			frappe.log_error(
				title="Tự hoàn thành Task từ HD Ticket " + str(doc.name),
				message="Không hoàn thành được Task " + str(name),
			)


def dem_thoi_gian_moi_gio():
	if not co_helpdesk():
		return
	resolved_statuses = [
		s.name for s in frappe.get_all("HD Ticket Status", filters={"category": "Resolved"}, fields=["name"])
	]
	now = now_datetime()
	tickets = frappe.get_all(
		"HD Ticket",
		fields=["name", "status", "creation", "resolution_date", "custom_thoi_gian_xu_ly", "custom_tg_xu_ly"],
		limit_page_length=0,
	)
	for t in tickets:
		if t.status in resolved_statuses:
			if t.resolution_date:
				end = t.resolution_date
			elif t.custom_thoi_gian_xu_ly:
				end = None
			else:
				end = now
		else:
			end = now
		if end:
			secs = int(time_diff_in_seconds(end, t.creation))
			if secs < 0:
				secs = 0
		else:
			secs = int(t.custom_thoi_gian_xu_ly)
		txt = fmt_vn(secs)
		if secs != int(t.custom_thoi_gian_xu_ly or 0) or txt != t.custom_tg_xu_ly:
			frappe.db.set_value(
				"HD Ticket",
				t.name,
				{"custom_thoi_gian_xu_ly": secs, "custom_tg_xu_ly": txt},
				update_modified=False,
			)


def _dong_bo(title, tien_to):
	if not co_helpdesk():
		return
	if title:
		n = tien_to + title
		if not frappe.db.exists("HD Customer", n):
			frappe.get_doc({"doctype": "HD Customer", "customer_name": n}).insert(ignore_permissions=True)


def dong_bo_khach_hang(doc, method=None):
	_dong_bo(doc.customer_name, "[KH] ")


def dong_bo_nha_cung_cap(doc, method=None):
	_dong_bo(doc.supplier_name, "[NCC] ")
