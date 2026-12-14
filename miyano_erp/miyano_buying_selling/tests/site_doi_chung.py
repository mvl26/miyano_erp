# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Dựng site đối chứng (ERPNext gốc + các Server Script nguyên bản trong `goc/`) và ghi kết
quả chuẩn của `kich_ban.py` vào `goc/ket_qua_goc.json`. Từ thư mục `sites` của bench:

	bench new-site mb-goc.local --install-app erpnext
	../env/bin/python -m miyano_erp.miyano_buying_selling.tests.site_doi_chung mb-goc.local
"""

import json
import os
import sys
from unittest.mock import patch

import frappe

GOC = os.path.join(os.path.dirname(__file__), "goc")
KET_QUA = os.path.join(GOC, "ket_qua_goc.json")


def chay(site: str):
	from miyano_erp import testing
	from miyano_erp.miyano_buying_selling.tests import kich_ban

	frappe.init(site=site)
	frappe.connect()
	if "miyano_erp" in frappe.get_installed_apps():
		frappe.throw("Site đối chứng không được cài miyano_erp.")
	from miyano_erp.miyano_buying_selling import setup

	testing.before_tests()
	# Trường tuỳ biến và Property Setter: cùng một nguồn với app (`du_lieu/`, lấy từ site
	# chính). Thứ được ĐỐI CHỨNG là logic của script.
	setup.dam_bao_cau_truc()
	with open(os.path.join(GOC, "server_scripts.json"), encoding="utf-8") as f:
		for s in json.load(f):
			if frappe.db.exists("Server Script", s["name"]):
				frappe.delete_doc("Server Script", s["name"], force=True)
			d = frappe.get_doc(
				dict({k: v for k, v in s.items() if k != "modified"}, doctype="Server Script")
			).insert(ignore_permissions=True)
			# Frappe chạy các script cùng sự kiện theo `modified` giảm dần: giữ mốc của site chính.
			frappe.db.set_value("Server Script", d.name, "modified", s["modified"], update_modified=False)
	frappe.db.commit()
	# Site đối chứng có thể đang mang script của nghiệp vụ khác (vd hợp đồng bắt buộc trên hóa
	# đơn mua): tắt tạm trong giao dịch này để chỉ đo các script của module.
	cua_module = [
		x["name"] for x in json.load(open(os.path.join(GOC, "server_scripts.json"), encoding="utf-8"))
	]
	frappe.db.sql("update `tabServer Script` set disabled = 1 where name not in %s", (cua_module,))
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
