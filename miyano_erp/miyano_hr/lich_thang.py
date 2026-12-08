# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Dữ liệu theo người cho lưới "Lịch tháng dạng lưới" — trước đây là Server Script API
`mg_lich_thang` ("Lịch tháng - dữ liệu theo người") của site chính.

Quyền xem: Ban lãnh đạo → mọi nhân viên; Trưởng bộ phận (`Department.custom_truong_bo_phan`) →
mình + nhân viên bộ phận; còn lại → chỉ mình. Thân hàm chuyển cơ học từ script gốc.
"""

import json

import frappe

LEADER_DEPT = "Ban lãnh đạo - M"


@frappe.whitelist()
def mg_lich_thang(start=None, end=None, scope=None):
	"""Vẫn gọi được bằng tên cũ `mg_lich_thang` nhờ `override_whitelisted_methods`."""
	scope = scope or "all"
	if not start or not end:
		frappe.throw("Thiếu khoảng ngày")

	user = frappe.session.user
	me = frappe.db.get_value(
		"Employee",
		{"user_id": user, "status": "Active"},
		["name", "employee_name", "department"],
		as_dict=True,
	)
	active = frappe.get_all(
		"Employee",
		filters={"status": "Active"},
		fields=["name", "employee_name", "user_id", "department"],
		order_by="employee_name asc",
	)

	is_leader = user == "Administrator" or (me and me.department == LEADER_DEPT)
	head_depts = []
	if me and not is_leader:
		head_depts = frappe.get_all("Department", filters={"custom_truong_bo_phan": me.name}, pluck="name")

	if is_leader:
		role = "leader"
		allowed = active
	elif head_depts:
		role = "head"
		allowed = [e for e in active if e.department in head_depts or e.name == me.name]
	else:
		role = "staff"
		allowed = [e for e in active if me and e.name == me.name]

	if scope == "me":
		selected = [e for e in allowed if me and e.name == me.name]
	elif scope != "all":
		selected = [e for e in allowed if e.name == scope]
	else:
		selected = allowed

	unrestricted = role == "leader" and scope == "all"
	emp_ids = [e.name for e in selected] or ["__none__"]
	users = [e.user_id for e in selected if e.user_id] or ["__none__"]

	todo_f = [["date", "between", [start, end]], ["status", "!=", "Cancelled"]]
	if not unrestricted:
		todo_f.append(["allocated_to", "in", users])
	todo = frappe.get_all(
		"ToDo",
		filters=todo_f,
		fields=[
			"name",
			"date",
			"status",
			"priority",
			"allocated_to",
			"assigned_by",
			"reference_type",
			"reference_name",
			"description",
		],
		order_by="date asc",
		limit_page_length=5000,
	)

	tasks_all = frappe.get_all(
		"Task",
		filters=[["status", "not in", ["Template", "Cancelled"]]],
		or_filters=[["exp_end_date", "between", [start, end]], ["exp_start_date", "between", [start, end]]],
		fields=[
			"name",
			"subject",
			"status",
			"priority",
			"exp_start_date",
			"exp_end_date",
			"project",
			"_assign",
			"progress",
		],
		limit_page_length=5000,
	)
	task = []
	for t in tasks_all:
		if unrestricted:
			task.append(t)
			continue
		asg = json.loads(t.get("_assign") or "[]") or []
		if [u for u in asg if u in users]:
			task.append(t)

	emp_f = [["employee", "in", emp_ids]]
	leave_f = [["from_date", "<=", end], ["to_date", ">=", start], ["docstatus", "!=", 2]]
	chk_f = [["time", "between", [start + " 00:00:00", end + " 23:59:59"]]]
	shift_f = [["docstatus", "=", 1]]
	if not unrestricted:
		leave_f = leave_f + emp_f
		chk_f = chk_f + emp_f
		shift_f = shift_f + emp_f
	leave = frappe.get_all(
		"Leave Application",
		filters=leave_f,
		fields=[
			"name",
			"employee",
			"employee_name",
			"leave_type",
			"from_date",
			"to_date",
			"status",
			"half_day",
			"total_leave_days",
		],
		limit_page_length=5000,
	)
	chk = frappe.get_all(
		"Employee Checkin",
		filters=chk_f,
		fields=["employee", "employee_name", "time", "log_type"],
		order_by="time asc",
		limit_page_length=20000,
	)
	shift = frappe.get_all(
		"Shift Assignment",
		filters=shift_f,
		or_filters=[["start_date", "between", [start, end]], ["end_date", "between", [start, end]]],
		fields=["name", "employee", "employee_name", "shift_type", "start_date", "end_date", "status"],
		limit_page_length=5000,
	)

	# Đánh dấu việc cần làm có chứng từ gốc đã xong / đã duyệt (để lưới chỉ hiện việc còn chờ)
	DONE_STATUS = {
		"Task": ["Completed", "Cancelled"],
		"HD Ticket": ["Resolved", "Closed"],
		"Project": ["Completed", "Cancelled"],
		"Issue": ["Resolved", "Closed"],
	}
	refs = {}
	for t in todo:
		if t.reference_type and t.reference_name:
			refs.setdefault(t.reference_type, []).append(t.reference_name)
	done = {}
	for dt in refs:
		rows = []
		if dt in DONE_STATUS:
			rows = frappe.get_all(
				dt, filters=[["name", "in", refs[dt]], ["status", "in", DONE_STATUS[dt]]], pluck="name"
			)
		elif frappe.db.exists("DocType", dt) and frappe.get_meta(dt).is_submittable:
			rows = frappe.get_all(
				dt, filters=[["name", "in", refs[dt]], ["docstatus", "!=", 0]], pluck="name"
			)
		for n in rows:
			done[dt + "::" + n] = 1
	for t in todo:
		t["ref_done"] = 1 if done.get((t.reference_type or "") + "::" + (t.reference_name or "")) else 0

	names = {}
	for e in active:
		if e.user_id:
			names[e.user_id] = e.employee_name
	need = []
	for t in todo:
		for u in [t.allocated_to, t.assigned_by]:
			if u and u not in names and u not in need:
				need.append(u)
	for t in task:
		for u in json.loads(t.get("_assign") or "[]") or []:
			if u and u not in names and u not in need:
				need.append(u)
	if need:
		for u in frappe.get_all("User", filters=[["name", "in", need]], fields=["name", "full_name"]):
			names[u.name] = u.full_name or u.name

	return {
		"role": role,
		"me": me.name if me else None,
		"head_depts": head_depts,
		"allowed": [
			{"name": e.name, "employee_name": e.employee_name, "department": e.department} for e in allowed
		],
		"names": names,
		"todo": todo,
		"task": task,
		"leave": leave,
		"chk": chk,
		"shift": shift,
	}
