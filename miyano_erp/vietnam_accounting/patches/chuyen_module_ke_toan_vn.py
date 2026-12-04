# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Chuyển báo cáo và mẫu in kế toán VN từ module "Regional" (erpnext) sang "Vietnam Accounting".

Trong bản erpnext đã sửa, 15 báo cáo TT99 và 4 mẫu in nằm trong module "Regional" của
ERPNext gốc. Nay chúng nằm trong app miyano_erp, module "Vietnam Accounting". Frappe tìm
mã báo cáo theo module của bản ghi Report, nên phải đổi module trong DB TRƯỚC khi đồng bộ
model (bản ghi Report không được nạp lại nếu ngày sửa trong tệp không mới hơn DB).

Tên báo cáo, tên mẫu in và dữ liệu không đổi. `bench migrate` của Frappe v15 không tự tạo
Module Def cho module mới thêm vào modules.txt, nên patch tạo nếu thiếu.
"""

import frappe

MODULE = "Vietnam Accounting"
APP = "miyano_erp"
OLD_MODULE = "Regional"

REPORTS = (
	"Bang Can Doi So Phat Sinh",
	"Bao Cao KQHDKD B02",
	"Bao Cao Luu Chuyen Tien Te B03",
	"Bao Cao Tinh Hinh Tai Chinh B01",
	"Quyet Toan TNCN",
	"Quyet Toan TNDN",
	"So Cai",
	"So Chi Tiet Cong No",
	"So Chi Tiet Nguyen Te",
	"So Chi Tiet Tai Khoan",
	"So Nhat Ky Chung",
	"So Quy Tien Mat",
	"So Tien Gui Ngan Hang",
	"Thuyet Minh BCTC B09",
	"To Khai Thue GTGT 01",
)

PRINT_FORMATS = (
	"Phiếu chi (02-TT)",
	"Phiếu nhập kho (01-VT)",
	"Phiếu thu (01-TT)",
	"Phiếu xuất kho (02-VT)",
)


def execute():
	ensure_module_def()
	for doctype, names in (("Report", REPORTS), ("Print Format", PRINT_FORMATS)):
		for name in names:
			if frappe.db.get_value(doctype, name, "module") == OLD_MODULE:
				frappe.db.set_value(doctype, name, "module", MODULE, update_modified=False)
	frappe.clear_cache()


def ensure_module_def():
	if frappe.db.exists("Module Def", MODULE):
		if frappe.db.get_value("Module Def", MODULE, "app_name") != APP:
			frappe.db.set_value("Module Def", MODULE, "app_name", APP, update_modified=False)
		return

	doc = frappe.new_doc("Module Def")
	doc.module_name = MODULE
	doc.app_name = APP
	doc.insert(ignore_permissions=True)
