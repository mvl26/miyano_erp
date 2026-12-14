# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Nhận diện Miyano ERP trên ERPNext gốc: logo, tên app, chân email, trợ giúp.

Bản erpnext đã sửa đổi thẳng `erpnext/hooks.py` (app_title, app_logo_url, favicon,
email_brand_image, chân email), `setup/install.py` (tên app, menu trợ giúp),
`utilities/branding.py`, `public/js/help_links.js` và vài chuỗi "ERPNext" (commit 9900027,
28f1883). Ở đây là hook của miyano_erp và dữ liệu site.

Logo: lấy *App Logo* trong **Website Settings** nếu có, không thì logo Miyano của app
(quyết định 18/11/2026). Không dùng `get_app_logo()` của Frappe (navbar_settings.py): hàm đó
chỉ lấy logo của app thứ hai khi đúng HAI app khai `app_logo_url`; site có miyano_erp (và
Raven) khai thêm thì hàm trả về logo Frappe — navbar và trang đăng nhập mất logo Miyano.
"""

import frappe

TEN_APP = "Miyano ERP"
LOGO = "/assets/miyano_erp/images/miyano-logo.png"

# Mục menu "Trợ giúp" ERPNext tự thêm lúc cài (`erpnext.setup.install.add_standard_navbar_items`).
# Hệ thống nội bộ không trỏ ra tài liệu, diễn đàn công khai bên ngoài.
MUC_TRO_GIUP_ERPNEXT = (
	"https://docs.erpnext.com/",
	"https://discuss.frappe.io",
	"https://frappe.io/school?utm_source=in_app",
	"https://github.com/frappe/erpnext/issues",
)


def get_erp_logo() -> str:
	return frappe.get_website_settings("app_logo") or LOGO


def set_desk_logo(bootinfo):
	"""Hook `extend_bootinfo`: chạy SAU `get_bootinfo()`, nơi Frappe gán `app_logo_url`.

	`boot_session` chạy trước dòng gán đó nên đặt ở đó sẽ bị ghi đè.
	"""
	bootinfo.app_logo_url = get_erp_logo()


def set_login_logo(context):
	"""Hook `update_website_context`: chạy sau `get_context` của trang.

	Chỉ trang đăng nhập (frappe/www/login.py) đặt khoá `logo`; trang khác để nguyên.
	"""
	if context.get("logo"):
		context["logo"] = get_erp_logo()


def dam_bao_nhan_dien():
	"""Gọi khi cài app và mỗi lần migrate. Chỉ đổi giá trị mặc định của ERPNext, không đè
	giá trị người dùng đã tự đặt.

	- `System Settings.app_name` (tiêu đề tab, tên trên giao diện): "ERPNext" → "Miyano ERP",
	  như patch `rebrand_app_name_to_miyano` của bản erpnext đã sửa. ERPNext gốc ghi lại
	  "ERPNext" mỗi lần cài trên site mới (`erpnext.setup.install.add_app_name`).
	- Menu Trợ giúp: ẩn 4 mục trỏ ra docs.erpnext.com, diễn đàn, Frappe School, GitHub (bản đã
	  sửa không thêm chúng lúc cài; Frappe không cho xoá mục chuẩn).
	"""
	if frappe.db.get_single_value("System Settings", "app_name") in (None, "", "ERPNext"):
		frappe.db.set_single_value("System Settings", "app_name", TEN_APP)

	navbar = frappe.get_single("Navbar Settings")
	can_an = [
		r for r in navbar.help_dropdown if r.is_standard and r.route in MUC_TRO_GIUP_ERPNEXT and not r.hidden
	]
	if can_an:
		# Frappe cấm xoá mục chuẩn ("hide ... instead of deleting"), chỉ cho ẩn.
		for r in can_an:
			r.hidden = 1
		navbar.flags.ignore_permissions = True
		navbar.save()
