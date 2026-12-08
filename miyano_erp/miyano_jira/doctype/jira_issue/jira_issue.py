# Copyright (c) 2026, Miyano Vietnam and contributors
# For license information, please see license.txt

from frappe.model.document import Document


class JiraIssue(Document):
	"""Bản sao chỉ đọc của một issue Jira, do job đồng bộ ghi (miyano_jira/jira_sync.py)."""

	pass
