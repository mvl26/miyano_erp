# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Dùng chung cho các bài test của module nhân sự: script gốc của site chính và dữ liệu nền."""

import json
import os
from unittest.mock import patch

import frappe
from frappe.utils.safe_exec import safe_exec

from miyano_erp.testing import nguoi_duyet_bat_buoc

GOC = os.path.join(os.path.dirname(__file__), "goc", "server_scripts.json")


def script_goc(ten=None):
	with open(GOC, encoding="utf-8") as f:
		ds = {s["name"]: s for s in json.load(f)}
	return ds[ten] if ten else ds


def chay_goc(ten, bien=None):
	"""Chạy nguyên văn script gốc trong sandbox Server Script của Frappe. Trả về biến cục bộ."""
	with patch("frappe.utils.safe_exec.is_safe_exec_enabled", return_value=True):
		_, bien = safe_exec(script_goc(ten)["script"], None, bien, script_filename=ten)
	return bien


def nguoi_dung(email, ten=None, *vai_tro):
	if not frappe.db.exists("User", email):
		d = frappe.get_doc(
			{
				"doctype": "User",
				"email": email,
				"first_name": ten or email.split("@")[0],
				"send_welcome_email": 0,
			}
		)
		d.flags.no_welcome_mail = True
		d.insert(ignore_permissions=True)
		if vai_tro:
			d.add_roles(*vai_tro)
	return email


def nhan_vien(ten, user=None, bo_phan=None, trang_thai="Active"):
	d = frappe.get_doc(
		{
			**nguoi_duyet_bat_buoc(),
			"doctype": "Employee",
			"first_name": ten,
			"company": frappe.db.get_value("Company", {"abbr": "M"}, "name"),
			"date_of_birth": "1990-01-01",
			"date_of_joining": "2020-01-01",
			"gender": frappe.db.get_value("Gender", {}, "name"),
			"user_id": user,
			"department": bo_phan,
			"status": "Active",
		}
	).insert(ignore_permissions=True)
	if trang_thai != "Active":
		frappe.db.set_value("Employee", d.name, "status", trang_thai)
	return d.name
