# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Dùng chung cho các bài test của module nhân sự: danh sách script gốc của site chính và dữ liệu nền.

Phần chạy script gốc trong sandbox để so với code đã chuyển sang `miyano_hrm` cùng test của nó (tách hrms, Task 16);
kết quả của script gốc được chụp vào test của `miyano_hrm`."""

import json
import os

import frappe

from miyano_erp.testing import nguoi_duyet_bat_buoc

GOC = os.path.join(os.path.dirname(__file__), "goc", "server_scripts.json")


def script_goc(ten=None):
	with open(GOC, encoding="utf-8") as f:
		ds = {s["name"]: s for s in json.load(f)}
	return ds[ten] if ten else ds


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
