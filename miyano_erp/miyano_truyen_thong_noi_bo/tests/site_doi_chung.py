# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Dựng SITE ĐỐI CHỨNG: ERPNext + hrms + nguyên bản Truyền thông nội bộ của site gốc (production).

Site đối chứng KHÔNG cài miyano_erp. Nó có đúng Module Def tạo tay "Truyền thông nội bộ", 8 DocType
tạo tay, 3 Server Script, 1 Client Script, 3 Number Card, 2 Dashboard Chart, Web Page /mang-noi-bo,
2 workspace và khối HTML của site gốc, chép trong `tests/goc/` (KIT_04 V1.2, chỉ đọc, 07/12/2026).
Bộ kịch bản `kich_ban.py` chạy trên site này cho ra `tests/goc/ket_qua_goc.json`; cũng bộ kịch bản
đó chạy trên site cài miyano_erp phải cho ra kết quả y hệt (`test_doi_chieu_site_goc.py`).

Dùng khi cần dựng lại / ghi lại kết quả chuẩn (từ thư mục `sites` của bench, site có
`server_script_enabled`, hrms, công ty "Miyano" viết tắt "M"):

	../env/bin/python -m miyano_erp.miyano_truyen_thong_noi_bo.tests.site_doi_chung <site> dung
	../env/bin/python -m miyano_erp.miyano_truyen_thong_noi_bo.tests.site_doi_chung <site> ghi

`dung` nạp nguyên bản vào site; `ghi` chạy kịch bản (mọi thay đổi bị rollback) và ghi kết quả. Máy
ERP chạy Python 3.12: ghi bằng env Python 3.12 cho giống. Site đã dựng xong có thể cài miyano_erp lên
để thử đúng đường lên production (`install-app`).
"""

import json
import os
import sys

import frappe

GOC = os.path.join(os.path.dirname(__file__), "goc")
KET_QUA = os.path.join(GOC, "ket_qua_goc.json")
MODULE_GOC = "Truyền thông nội bộ"
# Bảng con trước, bảng cha sau; Intranet Post trước các bảng trỏ tới nó.
THU_TU_DOCTYPE = (
	"Internal Announcement Department",
	"Internal Announcement Employee",
	"Internal Announcement Recipient",
	"Internal Announcement",
	"Intranet Post",
	"Intranet Bookmark",
	"Intranet Poll Vote",
	"Intranet Reaction",
)
BO = {"creation", "modified", "docstatus", "idx", "migration_hash"}


def doc_goc(ten):
	with open(os.path.join(GOC, ten), encoding="utf-8") as f:
		return json.load(f)


def _ket_noi(site):
	frappe.init(site=site, sites_path=".")
	frappe.connect()
	frappe.set_user("Administrator")


def _them(d, ten=None):
	doc = frappe.get_doc({k: v for k, v in d.items() if k not in BO})
	doc.flags.ignore_links = True
	doc.insert(ignore_permissions=True, set_name=ten)
	return doc


def dung(site):
	_ket_noi(site)
	if "miyano_erp" in frappe.get_installed_apps():
		frappe.throw("Site đối chứng không được cài miyano_erp.")
	for m in doc_goc("module_def.json"):
		if not frappe.db.exists("Module Def", m["name"]):
			_them(m, m["name"])
	doctypes = doc_goc("doctypes.json")
	for ten in THU_TU_DOCTYPE:
		if frappe.db.exists("DocType", ten):
			continue
		d = dict(doctypes[ten])
		d.update(doctype="DocType", custom=1, module=MODULE_GOC)
		_them(d)
	for b in doc_goc("custom_html_block.json"):
		if not frappe.db.exists("Custom HTML Block", b["name"]):
			_them(b, b["name"])
	ban_ghi = doc_goc("ban_ghi.json")
	for doctype in ("Number Card", "Dashboard Chart", "Web Page", "Workspace"):
		for ten, src in ban_ghi[doctype].items():
			if not frappe.db.exists(doctype, ten):
				_them(src, ten)
	for loai, tep in (("Server Script", "server_scripts.json"), ("Client Script", "client_scripts.json")):
		for ten, src in doc_goc(tep).items():
			if not frappe.db.exists(loai, ten):
				_them(src, ten)
	frappe.db.commit()
	frappe.clear_cache()
	print("Đã dựng site đối chứng", site)


def ghi(site):
	_ket_noi(site)
	if "miyano_erp" in frappe.get_installed_apps():
		frappe.throw("Kết quả chuẩn chỉ ghi trên site đối chứng (không cài miyano_erp).")
	from miyano_erp.miyano_truyen_thong_noi_bo.tests import kich_ban

	ket_qua = kich_ban.chay()
	with open(KET_QUA, "w", encoding="utf-8") as f:
		json.dump(ket_qua, f, ensure_ascii=False, indent=1, sort_keys=True, default=str)
		f.write("\n")
	print("Đã ghi", len(ket_qua), "bước vào", KET_QUA)


if __name__ == "__main__":
	{"dung": dung, "ghi": ghi}[sys.argv[2]](sys.argv[1])
