"""Fixture users for the RBAC permission sweep — one real User per Role Profile."""

import re

import frappe

from miyano_erp.testing import nguoi_duyet_bat_buoc


def _slug(profile: str) -> str:
	return re.sub(r"[^a-z0-9]+", "-", profile.lower()).strip("-") or "profile"


def make_employee_for(user: str | None, department: str | None = None, **fields) -> str:
	"""Insert a minimal Employee linked to ``user`` (inside the test transaction); return its name.

	On a synced site the matrix makes ``leave_approver`` and ``expense_approver`` mandatory (Property Setters);
	they are filled with Administrator unless passed in ``fields``.
	"""
	fields = {**nguoi_duyet_bat_buoc(), **fields}
	gender = frappe.db.get_value("Gender", {}, "name")
	if not gender:
		frappe.throw("make_employee_for needs at least one Gender record on the site")
	company = frappe.defaults.get_global_default("company") or frappe.db.get_value("Company", {}, "name")
	doc = frappe.get_doc(
		{
			"doctype": "Employee",
			"first_name": "Rbac",
			"last_name": frappe.generate_hash(length=6),
			"gender": gender,
			"date_of_birth": "1990-01-01",
			"date_of_joining": "2020-01-01",
			"company": company,
			"status": "Active",
			"user_id": user,
			"department": department,
			**fields,
		}
	)
	doc.insert(ignore_permissions=True)
	return doc.name


def make_profile_user(profile: str) -> str:
	"""Insert a throwaway User on Role Profile ``profile`` (roles come from the profile); return its email.

	A linked Employee is created when the profile includes the Employee role.
	"""
	email = f"rbac-{_slug(profile)}-{frappe.generate_hash(length=6)}@example.com"
	user = frappe.get_doc(
		{
			"doctype": "User",
			"email": email,
			"first_name": "Rbac",
			"send_welcome_email": 0,
			"role_profile_name": profile,
		}
	)
	user.insert(ignore_permissions=True)
	# Hỏi vai trò của PROFILE, không phải của User vừa lưu: ERPNext (`validate_employee_role`) gỡ
	# vai trò Employee khỏi User chưa có hồ sơ Employee, nên User vừa tạo không bao giờ còn nó.
	# Tạo hồ sơ rồi lưu lại User để vai trò theo profile được gán lại, như người dùng thật.
	if "Employee" in {r.role for r in frappe.get_doc("Role Profile", profile).roles}:
		make_employee_for(email)
		user.reload()
		user.save(ignore_permissions=True)
	frappe.clear_cache(user=email)
	return email
