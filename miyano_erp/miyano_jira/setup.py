# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Dựng những gì tích hợp Jira cần trên site: hai vai trò, field Jira trên Task, phần Helpdesk.

Chạy được nhiều lần: gọi lại không nhân đôi vai trò hay field.

- **Vai trò** Jira Manager / Jira User: các dòng quyền trong JSON của Jira Settings,
  Jira Issue và Workspace Jira trỏ tới hai vai trò này, nên vai trò phải có TRƯỚC khi
  đồng bộ DocType — gọi ở `before_install` và `before_migrate`.
- **Field Jira trên Task**: bên fork mvl26 các field này nằm thẳng trong `task.json` của
  erpnext; ở đây là Custom Field. Field nào Task đã có sẵn (site còn chạy erpnext của
  fork) thì bỏ qua — tạo Custom Field trùng tên field chuẩn thì Frappe chặn, migrate hỏng.
- **HD Ticket**: field + HD Form Script, xem `jira_helpdesk.py`; site không cài helpdesk
  thì bỏ qua.
"""

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

from miyano_erp.dich import N_

JIRA_ROLES = ("Jira Manager", "Jira User")

TASK_FIELDS = [
	{
		"fieldname": "sb_jira",
		"fieldtype": "Section Break",
		"label": "Jira",
		"insert_after": "template_task",
		"collapsible": 1,
		"collapsible_depends_on": "jira_issue_key",
	},
	{
		"fieldname": "jira_project_key",
		"fieldtype": "Data",
		"label": "Jira Project Key",
		"insert_after": "sb_jira",
		"description": N_("Jira project key, e.g. AIHW. Leave blank to use the default in Jira Settings"),
		"no_copy": 1,
	},
	{
		"fieldname": "jira_issue_key",
		"fieldtype": "Data",
		"label": "Jira Issue",
		"insert_after": "jira_project_key",
		"read_only": 1,
		"no_copy": 1,
		"search_index": 1,
	},
	{
		"fieldname": "jira_issue_url",
		"fieldtype": "Data",
		"label": "Jira Link",
		"options": "URL",
		"insert_after": "jira_issue_key",
		"read_only": 1,
		"no_copy": 1,
	},
	{
		"fieldname": "column_break_jira",
		"fieldtype": "Column Break",
		"insert_after": "jira_issue_url",
	},
	{
		"fieldname": "jira_status",
		"fieldtype": "Data",
		"label": "Jira Status",
		"insert_after": "column_break_jira",
		"read_only": 1,
		"no_copy": 1,
	},
	{
		"fieldname": "jira_last_synced",
		"fieldtype": "Datetime",
		"label": "Jira Last Synced",
		"insert_after": "jira_status",
		"read_only": 1,
		"no_copy": 1,
	},
]


def ensure_roles():
	if not frappe.db.table_exists("Role"):
		return
	for role in JIRA_ROLES:
		if not frappe.db.exists("Role", role):
			frappe.get_doc({"doctype": "Role", "role_name": role, "desk_access": 1, "is_custom": 1}).insert(
				ignore_permissions=True
			)


def after_migrate():
	"""Mỗi lần migrate (và lúc cài app): vai trò, field Jira trên Task, phần Helpdesk."""
	from miyano_erp.miyano_jira import jira_helpdesk

	ensure_roles()
	make_task_fields()
	jira_helpdesk.after_migrate()


def make_task_fields():
	fields = [df for df in TASK_FIELDS if not _is_standard_field("Task", df["fieldname"])]
	if fields:
		create_custom_fields({"Task": fields}, update=True)


def _is_standard_field(doctype: str, fieldname: str) -> bool:
	return bool(frappe.db.exists("DocField", {"parent": doctype, "fieldname": fieldname}))
