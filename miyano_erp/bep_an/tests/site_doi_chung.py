# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Dựng SITE ĐỐI CHỨNG: ERPNext gốc + nguyên bản Bếp ăn của site gốc (production).

Site đối chứng KHÔNG cài miyano_erp. Nó có đúng 6 DocType tạo tay (module HR), 10 Server Script,
3 Query Report, 6 Number Card, 1 Dashboard Chart, Web Form, Web Page, workspace của site gốc, chép
trong `tests/goc/` (KIT_04, chỉ đọc, 05/12/2026). Bộ kịch bản `kich_ban.py` chạy trên site này cho
ra `tests/goc/ket_qua_goc.json`; cũng bộ kịch bản đó chạy trên site cài miyano_erp phải cho ra kết
quả y hệt (`test_doi_chieu_site_goc.py`).

Dùng khi cần dựng lại / ghi lại kết quả chuẩn (từ thư mục `sites` của bench, site có
`server_script_enabled`, công ty viết tắt "M"):

	../env/bin/python -m miyano_erp.bep_an.tests.site_doi_chung <site> dung
	../env/bin/python -m miyano_erp.bep_an.tests.site_doi_chung <site> ghi

`dung` nạp nguyên bản vào site; `ghi` chạy kịch bản (mọi thay đổi bị rollback) và ghi kết quả.
Site đã dựng xong có thể cài miyano_erp lên để thử đúng đường lên production (`install-app`).
"""

import json
import os
import sys

import frappe

GOC = os.path.join(os.path.dirname(__file__), "goc")
KET_QUA = os.path.join(GOC, "ket_qua_goc.json")
MODULE_GOC = "HR"
# Bảng con trước, bảng cha sau.
THU_TU_DOCTYPE = (
	"Daily Lunch Count Item",
	"Lunch Fund Excluded Employee",
	"Daily Lunch Count",
	"Lunch Adjustment",
	"Lunch Fund Entry",
	"Lunch Settings",
)
BO = {"creation", "modified", "docstatus", "idx", "migration_hash"}


def doc_goc(ten):
	with open(os.path.join(GOC, ten), encoding="utf-8") as f:
		return json.load(f)


def _ket_noi(site):
	frappe.init(site=site, sites_path=".")
	frappe.connect()
	frappe.set_user("Administrator")


def dung(site):
	_ket_noi(site)
	if "miyano_erp" in frappe.get_installed_apps():
		frappe.throw("Site đối chứng không được cài miyano_erp.")
	doctypes = doc_goc("doctypes.json")
	for ten in THU_TU_DOCTYPE:
		if frappe.db.exists("DocType", ten):
			continue
		d = {k: v for k, v in doctypes[ten].items() if k not in BO}
		d.update(doctype="DocType", custom=1, module=MODULE_GOC)
		doc = frappe.get_doc(d)
		# Như khi Frappe đồng bộ DocType từ file: bỏ kiểm liên kết, để `make_module_and_roles`
		# của Frappe tạo vai trò còn thiếu ("Bếp ăn" — vai trò có thật trên site gốc).
		doc.flags.ignore_links = True
		doc.insert(ignore_permissions=True)
	ban_ghi = doc_goc("ban_ghi.json")
	for doctype in ("Report", "Number Card", "Dashboard Chart", "Web Form", "Web Page", "Workspace"):
		for ten, src in ban_ghi[doctype].items():
			if frappe.db.exists(doctype, ten):
				continue
			d = {k: v for k, v in src.items() if k not in BO}
			doc = frappe.get_doc(d)
			doc.flags.ignore_links = True
			doc.insert(ignore_permissions=True, set_name=ten)
	for ten, src in doc_goc("server_scripts.json").items():
		if frappe.db.exists("Server Script", ten):
			continue
		d = {k: v for k, v in src.items() if k not in BO}
		frappe.get_doc(d).insert(ignore_permissions=True, set_name=ten)
	frappe.db.commit()
	frappe.clear_cache()
	print("Đã dựng site đối chứng", site)


def ghi(site):
	_ket_noi(site)
	if "miyano_erp" in frappe.get_installed_apps():
		frappe.throw("Kết quả chuẩn chỉ ghi trên site đối chứng (không cài miyano_erp).")
	from miyano_erp.bep_an.tests import kich_ban

	ket_qua = kich_ban.chay()
	with open(KET_QUA, "w", encoding="utf-8") as f:
		json.dump(ket_qua, f, ensure_ascii=False, indent=1, sort_keys=True, default=str)
		f.write("\n")
	print("Đã ghi", len(ket_qua), "bước vào", KET_QUA)


if __name__ == "__main__":
	{"dung": dung, "ghi": ghi}[sys.argv[2]](sys.argv[1])
