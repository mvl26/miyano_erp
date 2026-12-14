# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Dựng site đối chứng (ERPNext gốc + Script Report và Server Script nguyên bản trong `goc/`)
và ghi kết quả chuẩn của `kich_ban.py` vào `goc/ket_qua_goc.json`. Từ thư mục `sites`:

	bench new-site hsd-goc.local --install-app erpnext
	../env/bin/python -m miyano_erp.expiry_alert.tests.site_doi_chung hsd-goc.local
"""

import json
import os
import sys
from unittest.mock import patch

import frappe

GOC = os.path.join(os.path.dirname(__file__), "goc")
KET_QUA = os.path.join(GOC, "ket_qua_goc.json")


def _doc(ten):
	with open(os.path.join(GOC, ten), encoding="utf-8") as f:
		return json.load(f)


def chay(site: str):
	from miyano_erp import testing
	from miyano_erp.expiry_alert import setup
	from miyano_erp.expiry_alert.tests import kich_ban

	frappe.init(site=site)
	frappe.connect()
	if "miyano_erp" in frappe.get_installed_apps():
		frappe.throw("Site đối chứng không được cài miyano_erp.")
	testing.before_tests()
	# Hai trường "HSD tối thiểu khi xuất": cùng một nguồn với app (bản xuất site chính).
	setup.dam_bao_cau_truc()
	scripts = _doc("server_scripts.json")
	for s in scripts:
		if frappe.db.exists("Server Script", s["name"]):
			frappe.delete_doc("Server Script", s["name"], force=True)
		frappe.get_doc(dict({k: v for k, v in s.items() if k != "modified"}, doctype="Server Script")).insert(
			ignore_permissions=True
		)
	r = _doc("report.json")
	if frappe.db.exists("Report", r["name"]):
		frappe.delete_doc("Report", r["name"], force=True)
	frappe.get_doc(
		{
			"doctype": "Report",
			"report_name": r["name"],
			"ref_doctype": r["ref_doctype"],
			"report_type": "Script Report",
			"is_standard": "No",
			"module": "Stock",
			"report_script": r["report_script"],
			"filters": [{k: v for k, v in f.items() if not k.startswith("parent")} for f in r["filters"]],
			"roles": [{"role": x["role"]} for x in r["roles"] if frappe.db.exists("Role", x["role"])],
		}
	).insert(ignore_permissions=True)
	frappe.db.commit()
	# Site đối chứng có thể đang mang script của nghiệp vụ khác: tắt tạm trong giao dịch này.
	frappe.db.sql(
		"update `tabServer Script` set disabled = 1 where name not in %s", ([s["name"] for s in scripts],)
	)
	frappe.cache.delete_value("server_script_map")
	try:
		with patch("frappe.utils.safe_exec.is_safe_exec_enabled", return_value=True):
			ket_qua = kich_ban.chay()
	finally:
		frappe.db.rollback()
		frappe.cache.delete_value("server_script_map")
	with open(KET_QUA, "w", encoding="utf-8") as f:
		json.dump(ket_qua, f, ensure_ascii=False, indent=1, sort_keys=True)
		f.write("\n")
	print("Đã ghi", KET_QUA, "-", len(ket_qua), "kịch bản")


if __name__ == "__main__":
	chay(sys.argv[1])
