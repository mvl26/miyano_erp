# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Dựng SITE ĐỐI CHỨNG: ERPNext gốc + nguyên bản tuỳ biến hợp đồng của site gốc.

Site đối chứng KHÔNG cài miyano_erp. Nó chạy đúng 31 Server Script và 2 Script Report chép
từ site gốc (`tests/goc/`), trên đúng các trường tuỳ biến của site gốc. Bộ kịch bản trong
`kich_ban.py` chạy trên site này cho ra `tests/goc/ket_qua_goc.json`; cũng bộ kịch bản đó
chạy trên site cài miyano_erp phải cho ra kết quả y hệt (`test_doi_chieu_site_goc.py`).

Dùng khi cần ghi lại kết quả chuẩn (từ thư mục `sites` của bench):

	bench new-site hd-goc.local --install-app erpnext
	../env/bin/python -m miyano_erp.contract_management.tests.site_doi_chung hd-goc.local

Chỗ duy nhất phải "giả" bản erpnext đã sửa: bản đó bỏ hàm `Contract.autoname` để Frappe đặt
số hợp đồng theo tiền tố; `bo_autoname_cua_erpnext()` làm đúng việc đó trong tiến trình.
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


def bo_autoname_cua_erpnext():
	from erpnext.crm.doctype.contract.contract import Contract

	if "autoname" in Contract.__dict__:
		del Contract.autoname


def dung(site: str):
	frappe.init(site=site)
	frappe.connect()
	if "miyano_erp" in frappe.get_installed_apps():
		frappe.throw("Site đối chứng không được cài miyano_erp.")

	from miyano_erp import testing
	from miyano_erp.contract_management import setup

	testing.before_tests()
	_dung_doctype_tuy_bien()
	# Trường, Property Setter, vai trò, Loại hợp đồng, phân quyền: cùng một nguồn với app
	# (`tuy_bien.json`, sinh từ metadata site gốc). Thứ được ĐỐI CHỨNG là logic nghiệp vụ.
	setup.dam_bao_cau_truc()
	setup.gieo_loai_hop_dong()
	setup.gieo_phan_quyen()
	_nap_server_script()
	_nap_bao_cao()
	frappe.db.commit()
	frappe.clear_cache()
	print("Đã dựng site đối chứng", site)


def _dung_doctype_tuy_bien():
	for src in _doc("doctypes.json").values():
		if frappe.db.exists("DocType", src["name"]):
			continue
		bo = {"owner", "creation", "modified", "modified_by", "docstatus", "idx", "parent", "parentfield"}
		bo |= {"parenttype"}
		d = {k: v for k, v in src.items() if k not in bo and not isinstance(v, list)}
		d["fields"] = [{k: v for k, v in f.items() if k not in bo | {"name"}} for f in src["fields"]]
		d["permissions"] = [
			{k: v for k, v in p.items() if k not in bo | {"name"}} for p in src["permissions"]
		]
		d.update(doctype="DocType", custom=1, module="CRM")
		frappe.get_doc(d).insert(ignore_permissions=True)


def _nap_server_script():
	for s in _doc("server_scripts.json"):
		if frappe.db.exists("Server Script", s["name"]):
			frappe.delete_doc("Server Script", s["name"], force=True)
		d = frappe.get_doc(dict({k: v for k, v in s.items() if k != "modified"}, doctype="Server Script"))
		d.insert(ignore_permissions=True)
		# Frappe chạy các script cùng sự kiện theo `modified` giảm dần: giữ đúng mốc của site gốc.
		frappe.db.set_value("Server Script", d.name, "modified", s["modified"], update_modified=False)
	frappe.cache.delete_value("server_script_map")


def _nap_bao_cao():
	for r in _doc("reports.json"):
		if frappe.db.exists("Report", r["name"]):
			frappe.delete_doc("Report", r["name"], force=True)
		frappe.get_doc(
			{
				"doctype": "Report",
				"report_name": r["name"],
				"ref_doctype": r["ref_doctype"],
				"report_type": "Script Report",
				"is_standard": "No",
				"module": "CRM",
				"report_script": r["report_script"],
				"filters": r["filters"],
				"roles": [{"role": x} for x in r["roles"] if frappe.db.exists("Role", x)],
			}
		).insert(ignore_permissions=True)


def ghi_ket_qua(site: str):
	from miyano_erp.contract_management.tests import kich_ban

	frappe.init(site=site)
	frappe.connect()
	bo_autoname_cua_erpnext()
	try:
		# Server Script chỉ chạy khi bench bật `server_script_enabled`; bật riêng cho tiến
		# trình này để không phải sửa cấu hình chung của bench.
		with patch("frappe.utils.safe_exec.is_safe_exec_enabled", return_value=True):
			ket_qua = kich_ban.chay()
	finally:
		frappe.db.rollback()
	with open(KET_QUA, "w", encoding="utf-8") as f:
		json.dump(ket_qua, f, ensure_ascii=False, indent=1, sort_keys=True)
		f.write("\n")
	print("Đã ghi", KET_QUA, "-", len(ket_qua), "kịch bản")


if __name__ == "__main__":
	site = sys.argv[1]
	if len(sys.argv) > 2 and sys.argv[2] == "ghi":
		ghi_ket_qua(site)
	else:
		dung(site)
		frappe.destroy()
		ghi_ket_qua(site)
