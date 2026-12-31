# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Giao phiếu hỗ trợ — trước đây là hai Server Script trên ToDo (After Insert) của site chính.
Frappe chạy script sửa sau trước, nên thứ tự là: gửi email cho người được giao, rồi tạo Task.

- "HD Ticket - Email khi duoc giao viec" → `email_khi_duoc_giao`
- "HD Ticket - Tự tạo Task khi được giao" → `tao_task_khi_duoc_giao`

Dự án nhận Task (`PROJ-0094`) viết cứng như script gốc; site không có dự án đó thì Task
không gắn dự án. Phiếu không có công ty thì Task lấy công ty
mặc định của site (script gốc viết cứng "Miyano").
"""

import frappe
from frappe.utils import formatdate, get_url, getdate, today

from miyano_erp.miyano_core.cong_ty import cong_ty_mac_dinh

PROJECT = "PROJ-0094"  # Helpdesk - Xử lý phiếu hỗ trợ (Các loại dự án khác)


def email_khi_duoc_giao(doc, method=None):
	if not (doc.reference_type == "HD Ticket" and doc.reference_name and doc.status != "Cancelled"):
		return
	ticket = frappe.get_doc("HD Ticket", doc.reference_name)
	recipient = doc.allocated_to
	if not (recipient and recipient not in ("Administrator", "Guest")):
		return
	recipient_name = frappe.db.get_value("User", recipient, "full_name") or recipient
	assigned_by = doc.assigned_by or frappe.session.user
	assigner_name = frappe.db.get_value("User", assigned_by, "full_name") or assigned_by
	due = ticket.get("custom_han_hoan_thanh")
	try:
		due_text = formatdate(due, "dd/MM/yyyy") if due else "Chưa đặt hạn"
	except Exception:
		due_text = str(due) if due else "Chưa đặt hạn"
	ticket_type = ticket.get("custom_tinh_chat_phieu") or ticket.get("ticket_type") or "-"
	priority = ticket.get("priority") or "-"
	erp_module = ticket.get("custom_phan_he_erp") or "-"
	source = ticket.get("custom_nguon_phat_sinh") or "-"
	project = ticket.get("project") or ticket.get("custom_project") or "-"
	description = ticket.get("description") or "<i>(Ticket không có phần mô tả chi tiết)</i>"
	tname = str(ticket.name)
	tsubject = ticket.subject
	try:
		base_url = get_url()
	except Exception:
		base_url = ""
	ticket_url = base_url + "/helpdesk/tickets/" + tname
	subject = f"[Giao việc #{tname}] {tsubject} - hạn {due_text}"
	message = f"""
<div style="font-family:Arial,Helvetica,sans-serif;font-size:14px;color:#1f2937;line-height:1.6">
  <p>Xin chào <b>{recipient_name}</b>,</p>
  <p>Bạn vừa được giao xử lý phiếu hỗ trợ <b>#{tname}</b> trên hệ thống Helpdesk Miyano.</p>

  <table cellpadding="6" cellspacing="0" border="0" style="border-collapse:collapse;margin:12px 0;width:100%;max-width:640px">
    <tr><td style="background:#f3f4f6;width:190px"><b>Mã phiếu</b></td><td style="background:#f9fafb">#{tname}</td></tr>
    <tr><td style="background:#f3f4f6"><b>Chủ đề</b></td><td style="background:#f9fafb">{tsubject}</td></tr>
    <tr><td style="background:#f3f4f6"><b>Người giao</b></td><td style="background:#f9fafb">{assigner_name}</td></tr>
    <tr><td style="background:#f3f4f6"><b>Hạn hoàn thành</b></td><td style="background:#f9fafb;color:#b91c1c"><b>{due_text}</b></td></tr>
    <tr><td style="background:#f3f4f6"><b>Tính chất phiếu</b></td><td style="background:#f9fafb">{ticket_type}</td></tr>
    <tr><td style="background:#f3f4f6"><b>Mức ưu tiên</b></td><td style="background:#f9fafb">{priority}</td></tr>
    <tr><td style="background:#f3f4f6"><b>Phân hệ ERP</b></td><td style="background:#f9fafb">{erp_module}</td></tr>
    <tr><td style="background:#f3f4f6"><b>Nguồn phát sinh</b></td><td style="background:#f9fafb">{source}</td></tr>
    <tr><td style="background:#f3f4f6"><b>Dự án</b></td><td style="background:#f9fafb">{project}</td></tr>
  </table>

  <p style="margin-bottom:4px"><b>Yêu cầu chi tiết:</b></p>
  <div style="border-left:3px solid #2563eb;padding:8px 14px;background:#f8fafc;max-width:640px">
    {description}
  </div>

  <p style="margin-top:18px">
    <a href="{ticket_url}" style="background:#2563eb;color:#ffffff;text-decoration:none;padding:10px 18px;border-radius:6px;display:inline-block">Mở ticket để xử lý</a>
  </p>

  <p style="color:#6b7280;font-size:12px;margin-top:20px">Email tự động từ Helpdesk Miyano. Vui lòng cập nhật tiến độ trực tiếp trên ticket.</p>
</div>
"""
	frappe.sendmail(
		recipients=[recipient],
		subject=subject,
		message=message,
		reference_doctype="HD Ticket",
		reference_name=tname,
		now=True,
	)


def tao_task_khi_duoc_giao(doc, method=None):
	"""Khi một người được giao HD Ticket → tự tạo Task cho người đó."""
	if not (
		doc.reference_type == "HD Ticket"
		and doc.status == "Open"
		and doc.allocated_to
		and doc.allocated_to != "Administrator"
	):
		return
	ticket = frappe.get_doc("HD Ticket", doc.reference_name)
	existing = frappe.get_all(
		"Task",
		filters={
			"custom_hd_ticket": ticket.name,
			"status": ["not in", ["Completed", "Cancelled"]],
			"_assign": ["like", "%" + doc.allocated_to + "%"],
		},
		pluck="name",
	)
	if existing:
		return
	hom_nay = getdate(today())
	end = getdate(ticket.resolution_by) if ticket.resolution_by else None
	start = hom_nay
	if end and end < hom_nay:
		start = end
	priority = ticket.priority if ticket.priority in ["Low", "Medium", "High", "Urgent"] else "Medium"
	desc = ticket.description or ("<p>" + (ticket.subject or "") + "</p>")
	task = frappe.get_doc(
		{
			"doctype": "Task",
			"subject": ("[#" + str(ticket.name) + "] " + (ticket.subject or ""))[:140],
			"project": PROJECT if frappe.db.exists("Project", PROJECT) else None,
			"custom_hd_ticket": ticket.name,
			"company": ticket.get("custom_company") or cong_ty_mac_dinh(),
			"priority": priority,
			"exp_start_date": start,
			"exp_end_date": end,
			"description": desc
			+ "<p><em>Tự động tạo khi được giao HD Ticket #"
			+ str(ticket.name)
			+ "</em></p>",
		}
	)
	task.insert(ignore_permissions=True)
	frappe.get_doc(
		{
			"doctype": "ToDo",
			"allocated_to": doc.allocated_to,
			"assigned_by": doc.assigned_by or frappe.session.user,
			"reference_type": "Task",
			"reference_name": task.name,
			"description": task.subject,
			"priority": "High" if priority in ["High", "Urgent"] else priority,
			"date": end,
		}
	).insert(ignore_permissions=True)
