# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Dựng site đối chứng (ERPNext + helpdesk + Server Script nguyên bản trong `goc/`) và ghi kết
quả chuẩn của `kich_ban.py` vào `goc/ket_qua_goc.json`. Từ thư mục `sites` của bench:

	bench new-site hd2-goc.local --install-app erpnext
	bench --site hd2-goc.local install-app telephony
	bench --site hd2-goc.local install-app helpdesk
	../env/bin/python -m miyano_erp.miyano_helpdesk.tests.site_doi_chung hd2-goc.local
"""

import json
import os
import sys
from unittest.mock import patch

import frappe

GOC = os.path.join(os.path.dirname(__file__), "goc")
KET_QUA = os.path.join(GOC, "ket_qua_goc.json")


def _phan_he_erp():
	"""Trên site chính "Phan He ERP" là DocType tạo tay; trường `custom_phan_he_erp` trỏ tới nó."""
	if frappe.db.exists("DocType", "Phan He ERP"):
		return
	duong_dan = frappe.get_app_path(
		"miyano_erp", "miyano_helpdesk", "doctype", "phan_he_erp", "phan_he_erp.json"
	)
	with open(duong_dan, encoding="utf-8") as f:
		d = json.load(f)
	d.update(custom=1, module="Helpdesk")
	frappe.get_doc(d).insert(ignore_permissions=True)


def chay(site: str):
	from miyano_erp import testing
	from miyano_erp.miyano_helpdesk import setup
	from miyano_erp.miyano_helpdesk.tests import kich_ban

	frappe.init(site=site)
	frappe.connect()
	if "miyano_erp" in frappe.get_installed_apps():
		frappe.throw("Site đối chứng không được cài miyano_erp.")
	if "helpdesk" not in frappe.get_installed_apps():
		frappe.throw("Site đối chứng phải cài app helpdesk.")
	testing.before_tests()
	_phan_he_erp()
	# Trường tuỳ biến trên HD Ticket / Task: cùng một nguồn với app (bản xuất site chính).
	setup.dam_bao_cau_truc()
	with open(os.path.join(GOC, "server_scripts.json"), encoding="utf-8") as f:
		scripts = json.load(f)
	for s in scripts:
		if frappe.db.exists("Server Script", s["name"]):
			frappe.delete_doc("Server Script", s["name"], force=True)
		d = frappe.get_doc(dict({k: v for k, v in s.items() if k != "modified"}, doctype="Server Script"))
		d.insert(ignore_permissions=True)
		# Frappe chạy các script cùng sự kiện theo `modified` giảm dần: giữ mốc của site chính.
		frappe.db.set_value("Server Script", d.name, "modified", s["modified"], update_modified=False)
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
