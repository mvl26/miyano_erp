# Copyright (c) 2026, Miyano Vietnam and contributors
# For license information, please see license.txt

from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase

from miyano_erp.miyano_jira import jira_issue
from miyano_erp.miyano_jira.doctype.jira_account import jira_account
from miyano_erp.miyano_jira.doctype.jira_settings.jira_settings import JiraError
from miyano_erp.miyano_jira.doctype.jira_settings.test_jira_settings import REQUEST, fake_response

USER_A = "jira-a@example.com"
USER_B = "jira-b@example.com"


def make_user(email):
	if not frappe.db.exists("User", email):
		user = frappe.get_doc(
			{"doctype": "User", "email": email, "first_name": email.split("@")[0], "send_welcome_email": 0}
		).insert(ignore_permissions=True)
		user.add_roles("Jira User", "Projects User")


def make_account(user, email, token):
	frappe.set_user(user)
	try:
		return frappe.get_doc(
			{"doctype": "Jira Account", "user": user, "auth_email": email, "api_token": token}
		).insert()
	finally:
		frappe.set_user("Administrator")


class TestJiraAccount(FrappeTestCase):
	def setUp(self):
		settings = frappe.get_doc("Jira Settings")
		settings.update(
			{
				"enabled": 1,
				"site_url": "https://example.atlassian.net",
				"auth_email": "bot@example.com",
				"api_token": "shared-token",
				"default_project_key": "TEST",
				"require_personal_account": 0,
			}
		)
		settings.save()
		make_user(USER_A)
		make_user(USER_B)

	def tearDown(self):
		frappe.set_user("Administrator")

	def test_request_uses_personal_credentials(self):
		make_account(USER_A, "a@jira.example.com", "token-a")
		frappe.set_user(USER_A)
		with patch(REQUEST, return_value=fake_response(payload={})) as req:
			jira_account.jira_request("GET", "/rest/api/3/myself", settings=jira_account.get_user_settings())
		self.assertEqual(req.call_args.kwargs["auth"], ("a@jira.example.com", "token-a"))
		self.assertEqual(req.call_args.args[1], "https://example.atlassian.net/rest/api/3/myself")

	def test_user_without_account_falls_back_to_shared(self):
		frappe.set_user(USER_B)
		with patch(REQUEST, return_value=fake_response(payload={})) as req:
			jira_account.jira_request("GET", "/rest/api/3/myself", settings=jira_account.get_user_settings())
		self.assertEqual(req.call_args.kwargs["auth"], ("bot@example.com", "shared-token"))

	def test_required_personal_account_refuses_fallback(self):
		frappe.db.set_single_value("Jira Settings", "require_personal_account", 1)
		frappe.clear_document_cache("Jira Settings", "Jira Settings")
		frappe.set_user(USER_B)
		self.assertRaises(JiraError, jira_account.get_user_settings)

	def test_disabled_account_is_ignored(self):
		account = make_account(USER_A, "a@jira.example.com", "token-a")
		account.db_set("enabled", 0)
		self.assertFalse(jira_account.has_account(USER_A))

	def test_cannot_create_account_for_someone_else(self):
		frappe.set_user(USER_A)
		doc = frappe.get_doc(
			{"doctype": "Jira Account", "user": USER_B, "auth_email": "b@jira.example.com", "api_token": "x"}
		)
		self.assertRaises(frappe.PermissionError, doc.insert)

	def test_user_sees_only_own_account(self):
		make_account(USER_A, "a@jira.example.com", "token-a")
		account_b = make_account(USER_B, "b@jira.example.com", "token-b")
		frappe.set_user(USER_A)
		self.assertEqual(frappe.get_list("Jira Account", pluck="name"), [USER_A])
		self.assertFalse(frappe.has_permission("Jira Account", "read", doc=account_b))

	def test_test_connection_records_account(self):
		account = make_account(USER_A, "a@jira.example.com", "token-a")
		frappe.set_user(USER_A)
		me = {"displayName": "Người A", "emailAddress": "a@jira.example.com", "accountId": "abc"}
		with patch(REQUEST, return_value=fake_response(payload=me)):
			jira_account.test_connection(account.name)
		account.reload()
		self.assertEqual(account.connection_status, "Đã kết nối")
		self.assertIn("Người A", account.connected_as)

	def test_issue_created_with_callers_account(self):
		make_account(USER_A, "a@jira.example.com", "token-a")
		frappe.set_user(USER_A)
		task = frappe.get_doc(
			{"doctype": "Task", "subject": "Việc của A", "description": "<p>x</p>"}
		).insert()
		seen = []

		def fake(method, path, settings=None, quiet=False, **kwargs):
			seen.append(settings.auth_email)
			if path == "/rest/api/3/search/jql":
				return {"issues": []}
			if method == "POST":
				return {"key": "TEST-1"}
			return {"fields": {"status": {"name": "To Do"}}}

		with patch("miyano_erp.miyano_jira.jira_issue.jira_request", side_effect=fake):
			jira_issue.create_jira_issue("Task", task.name)
		self.assertEqual(set(seen), {"a@jira.example.com"})
		self.assertTrue(jira_issue.get_jira_defaults()["personal_account"])
