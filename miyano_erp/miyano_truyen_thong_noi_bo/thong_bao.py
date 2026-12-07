# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Thông báo nội bộ (Internal Announcement): logic chuyển NGUYÊN VĂN từ Server Script của site gốc.

Không cải tiến, không sửa lỗi: thân mỗi hàm là thân script gốc (`doc` là chứng từ đang lưu).

| Hàm | Server Script gốc | Gắn vào |
|---|---|---|
| `tinh_nguoi_nhan` | Thông báo nội bộ - Tính người nhận (Before Save) | InternalAnnouncement.validate |
| `phat_hanh` | Thông báo nội bộ - Phát hành & gửi email (After Submit) | InternalAnnouncement.on_submit |

"Before Save" của Server Script là `validate` của controller (Frappe gọi cả lúc lưu nháp lẫn lúc
gửi), "After Submit" là `on_submit`.
"""

import frappe
import frappe.utils


def tinh_nguoi_nhan(doc):
	"""Server Script gốc: Internal Announcement - Before Save."""
	# Tính danh sách người nhận mỗi khi lưu / phát hành
	fields = ["name", "employee_name", "department", "company_email", "user_id"]
	emps = []
	if doc.pham_vi == "Toàn công ty":
		emps = frappe.get_all(
			"Employee",
			filters={"status": "Active"},
			fields=fields,
			order_by="department asc, employee_name asc",
		)
	elif doc.pham_vi == "Theo phòng ban":
		chosen = [d.department for d in (doc.phong_ban or []) if d.department]
		if not chosen:
			frappe.throw("Vui lòng chọn ít nhất một phòng ban nhận.")
		depts = []
		for dn in chosen:
			lr = frappe.db.get_value("Department", dn, ["lft", "rgt"], as_dict=True)
			if lr and lr.lft and lr.rgt:
				for c in frappe.get_all(
					"Department", filters={"lft": [">=", lr.lft], "rgt": ["<=", lr.rgt]}, pluck="name"
				):
					if c not in depts:
						depts.append(c)
			elif dn not in depts:
				depts.append(dn)
		emps = frappe.get_all(
			"Employee",
			filters={"status": "Active", "department": ["in", depts]},
			fields=fields,
			order_by="department asc, employee_name asc",
		)
	else:
		ids = [d.employee for d in (doc.nhan_vien or []) if d.employee]
		if not ids:
			frappe.throw("Vui lòng chọn ít nhất một nhân viên nhận.")
		emps = frappe.get_all(
			"Employee", filters={"name": ["in", ids]}, fields=fields, order_by="employee_name asc"
		)

	doc.set("nguoi_nhan", [])
	for e in emps:
		email = (e.company_email or e.user_id or "").strip()
		doc.append(
			"nguoi_nhan",
			{
				"employee": e.name,
				"employee_name": e.employee_name,
				"department": e.department,
				"email": email,
				"user": e.user_id,
			},
		)
	doc.so_nguoi_nhan = len(doc.nguoi_nhan)
	if doc.so_nguoi_nhan == 0:
		frappe.throw("Không tìm thấy nhân viên đang làm việc nào thuộc phạm vi đã chọn.")
	if doc.docstatus == 0:
		doc.trang_thai_gui = "Nháp - chưa phát hành"


def phat_hanh(doc):
	"""Server Script gốc: Internal Announcement - After Submit."""
	# Phát hành: chia sẻ quyền xem, báo chuông trên ERP, gửi email
	link = frappe.utils.get_url() + "/app/internal-announcement/" + doc.name
	emails = []
	users = []
	for r in doc.nguoi_nhan:
		if r.email and r.email not in emails:
			emails.append(r.email)
		if r.user and r.user not in users:
			users.append(r.user)

	# 1) Quyền xem: toàn công ty -> chia sẻ cho mọi người; còn lại -> chia sẻ đích danh
	if doc.pham_vi == "Toàn công ty":
		if not frappe.db.exists(
			"DocShare", {"share_doctype": doc.doctype, "share_name": doc.name, "everyone": 1}
		):
			frappe.get_doc(
				{
					"doctype": "DocShare",
					"share_doctype": doc.doctype,
					"share_name": doc.name,
					"everyone": 1,
					"read": 1,
				}
			).insert(ignore_permissions=True)
	else:
		for u in users:
			if not frappe.db.exists(
				"DocShare", {"share_doctype": doc.doctype, "share_name": doc.name, "user": u}
			):
				frappe.get_doc(
					{
						"doctype": "DocShare",
						"share_doctype": doc.doctype,
						"share_name": doc.name,
						"user": u,
						"read": 1,
					}
				).insert(ignore_permissions=True)

	# 2) Chuông thông báo trên ERP
	for u in users:
		if u == frappe.session.user:
			continue
		frappe.get_doc(
			{
				"doctype": "Notification Log",
				"for_user": u,
				"from_user": frappe.session.user,
				"type": "Alert",
				"document_type": doc.doctype,
				"document_name": doc.name,
				"subject": "<b>Thông báo nội bộ:</b> " + frappe.utils.escape_html(doc.tieu_de),
			}
		).insert(ignore_permissions=True)

	# 3) Email
	status = "Đã phát hành trên ERP (không gửi email)"
	if doc.gui_email and emails:
		color = "#c0392b" if doc.loai_thong_bao == "Khẩn" else "#1f4e79"
		html = (
			'<div style="font-family:Arial,Helvetica,sans-serif;max-width:680px;margin:0 auto;border:1px solid #e3e6ea;border-radius:6px;overflow:hidden">'
			+ '<div style="background:'
			+ color
			+ ';color:#fff;padding:14px 20px;font-size:13px;letter-spacing:.5px">CÔNG TY TNHH MIYANO VIỆT NAM &nbsp;|&nbsp; THÔNG BÁO NỘI BỘ</div>'
			+ '<div style="padding:20px">'
			+ '<h2 style="margin:0 0 6px;font-size:20px;color:#1d2125">'
			+ frappe.utils.escape_html(doc.tieu_de)
			+ "</h2>"
			+ '<div style="color:#6b7280;font-size:12px;margin-bottom:16px">'
			+ (doc.loai_thong_bao or "")
			+ " &nbsp;•&nbsp; Ngày "
			+ frappe.utils.formatdate(doc.ngay_ban_hanh, "dd/MM/yyyy")
			+ " &nbsp;•&nbsp; Số: "
			+ doc.name
			+ "</div>"
			+ '<div style="font-size:14px;line-height:1.6;color:#1d2125">'
			+ (doc.noi_dung or "")
			+ "</div>"
			+ '<div style="margin-top:24px"><a href="'
			+ link
			+ '" style="background:'
			+ color
			+ ';color:#fff;text-decoration:none;padding:9px 16px;border-radius:4px;font-size:13px">Xem trên ERP</a></div>'
			+ "</div>"
			+ '<div style="background:#f6f7f9;color:#8a9099;font-size:11px;padding:10px 20px">Email được gửi tự động từ hệ thống ERP Miyano. Vui lòng không trả lời email này.</div>'
			+ "</div>"
		)
		attachments = []
		if doc.dinh_kem:
			fid = frappe.db.get_value(
				"File",
				{"file_url": doc.dinh_kem, "attached_to_doctype": doc.doctype, "attached_to_name": doc.name},
				"name",
			) or frappe.db.get_value("File", {"file_url": doc.dinh_kem}, "name")
			if fid:
				attachments.append({"fid": fid})
		frappe.sendmail(
			recipients=emails,
			sender="Miyano - Thông báo nội bộ <info@miyano.com.vn>",
			subject=("[KHẨN] " if doc.loai_thong_bao == "Khẩn" else "[Thông báo nội bộ] ") + doc.tieu_de,
			message=html,
			reference_doctype=doc.doctype,
			reference_name=doc.name,
			attachments=attachments,
			add_unsubscribe_link=0,
		)
		status = "Đã phát hành - đã xếp hàng gửi email tới " + str(len(emails)) + " địa chỉ"
	doc.db_set("trang_thai_gui", status)
