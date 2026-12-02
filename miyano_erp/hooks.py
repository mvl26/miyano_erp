app_name = "miyano_erp"
app_title = "Miyano ERP"
app_publisher = "miyano"
app_description = "Custom app tách riêng các tùy biến ERPNext của Miyano"
app_email = "info@miyano.com.vn"
app_license = "mit"

# Apps
# ------------------

required_apps = ["erpnext"]

# Each item in the list will be shown as an app in the apps page
# add_to_apps_screen = [
# 	{
# 		"name": "miyano_erp",
# 		"logo": "/assets/miyano_erp/logo.png",
# 		"title": "Miyano ERP",
# 		"route": "/miyano_erp",
# 		"has_permission": "miyano_erp.api.permission.has_app_permission"
# 	}
# ]

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# app_include_css = "/assets/miyano_erp/css/miyano_erp.css"
# app_include_js = "/assets/miyano_erp/js/miyano_erp.js"

# include js, css files in header of web template
# web_include_css = "/assets/miyano_erp/css/miyano_erp.css"
# web_include_js = "/assets/miyano_erp/js/miyano_erp.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "miyano_erp/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
# Hóa đơn điện tử (đặc tả Fast bản 3.0): nút tạo nằm trên hóa đơn bán — chứng
# từ nguồn duy nhất. Phiếu giao chỉ còn phần xem, không có nút tạo.
doctype_js = {
	"Sales Invoice": "public/js/einvoice/sales_invoice.js",
	"Delivery Note": "public/js/einvoice/delivery_note.js",
}
# doctype_list_js = {"doctype" : "public/js/doctype_list.js"}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Svg Icons
# ------------------
# include app icons in desk
# app_include_icons = "miyano_erp/public/icons.svg"

# Home Pages
# ----------

# application home page (will override Website Settings)
# home_page = "login"

# website user home page (by Role)
# role_home_page = {
# 	"Role": "home_page"
# }

# Generators
# ----------

# automatically create page for each record of this doctype
# website_generators = ["Web Page"]

# Jinja
# ----------

# add methods and filters to jinja environment
# jinja = {
# 	"methods": "miyano_erp.utils.jinja_methods",
# 	"filters": "miyano_erp.utils.jinja_filters"
# }
jinja = {
	"methods": [
		# Kế toán VN: số tiền bằng chữ trên phiếu thu/chi, phiếu nhập/xuất kho và các mẫu in
		# khác gọi `so_thanh_chu(...)` — trước đây khai trong hooks.py của bản erpnext đã sửa.
		"miyano_erp.vietnam_accounting.utils.so_thanh_chu",
	],
}

# Installation
# ------------

# before_install = "miyano_erp.install.before_install"

# HĐĐT: dựng đủ một lần lúc cài (custom field, vai trò, hai mẫu email). Gọi lại
# không nhân đôi; mẫu email đã có thì giữ nguyên.
after_install = "miyano_erp.miyano_einvoice.setup.setup_einvoice"

# after_migrate chỉ giữ CẤU TRÚC mà code cần (custom field, vai trò), KHÔNG tạo bù
# dữ liệu nghiệp vụ như mẫu email (quyết định 10/11/2026).
after_migrate = [
	"miyano_erp.miyano_einvoice.setup.after_migrate",
]

# Uninstallation
# ------------

# before_uninstall = "miyano_erp.uninstall.before_uninstall"
# after_uninstall = "miyano_erp.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "miyano_erp.utils.before_app_install"
# after_app_install = "miyano_erp.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "miyano_erp.utils.before_app_uninstall"
# after_app_uninstall = "miyano_erp.utils.after_app_uninstall"

# Build
# ------------------
# To hook into the build process

# after_build = "miyano_erp.build.after_build"

# To hook into the build process of other apps
# The list of apps being built is passed as an argument

# after_app_build = "miyano_erp.build.after_app_build"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "miyano_erp.notifications.get_notification_config"

# Awesome Bar
# -----------
# Extra search results: list of dicts with label, description, route, index.
# route: ["List", "ToDo"], "/desk/docs/some/page", or "https://example.com"
# awesomebar_search = ["miyano_erp.search.awesomebar_results"]

# Permissions
# -----------
# Permissions evaluated in scripted ways

# permission_query_conditions = {
# 	"Event": "frappe.desk.doctype.event.event.get_permission_query_conditions",
# }
#
# has_permission = {
# 	"Event": "frappe.desk.doctype.event.event.has_permission",
# }

# DocType Class
# ---------------
# Override standard doctype classes

# override_doctype_class = {
# 	"ToDo": "custom_app.overrides.CustomToDo"
# }
override_doctype_class = {
	# Kế toán VN (TT99): tiền tệ theo nước, TK mặc định 413/141/334, chọn TK theo số hiệu,
	# dọn Asset Category Account khi xoá công ty — trước đây sửa thẳng company.py.
	"Company": "miyano_erp.vietnam_accounting.overrides.company.MiyanoCompany",
}

# Document Events
# ---------------
# Hook on document methods and events

doc_events = {
	# Hóa đơn điện tử (mục E1.1): chặn hủy hóa đơn bán khi hóa đơn đã (hoặc có
	# thể đã) tiêu số thật; bản nháp chưa phát hành thì không được khóa việc hủy.
	"Sales Invoice": {
		"before_cancel": "miyano_erp.miyano_einvoice.builder.before_sales_invoice_cancel",
		"on_cancel": "miyano_erp.miyano_einvoice.builder.on_sales_invoice_cancel",
	},
	# 3.0 chỉ còn bảo vệ phiếu giao của các hóa đơn lập theo bản 2.0.
	"Delivery Note": {
		"before_cancel": "miyano_erp.miyano_einvoice.builder.before_delivery_note_cancel",
		"on_cancel": "miyano_erp.miyano_einvoice.builder.on_delivery_note_cancel",
	},
}

# Scheduled Tasks
# ---------------

scheduler_events = {
	"cron": {
		# HĐĐT: tự tải PDF chính thức khi Fast ký số xong (~1 phút sau phát hành, mục E5
		# nhánh 7a), rồi tự gửi hóa đơn cho khách nếu Cài đặt bật.
		"* * * * *": [
			"miyano_erp.miyano_einvoice.actions.download_pending_official_pdfs",
		],
		# HĐĐT: quét các hóa đơn còn chờ Cơ quan Thuế (mục E8).
		"0/20 * * * *": [
			"miyano_erp.miyano_einvoice.tax_status.poll_pending_tax_status",
		],
	},
	"daily": [
		"miyano_erp.miyano_einvoice.doctype.fast_einvoice_log.fast_einvoice_log.delete_old_logs",
	],
}

# Testing
# -------

# Site trống: dựng công ty Miyano (VN, TT99) như site `miyano` mà test HĐĐT giả định.
before_tests = "miyano_erp.testing.before_tests"

# Overriding Methods
# ------------------------------
#
# override_whitelisted_methods = {
# 	"frappe.desk.doctype.event.event.get_events": "miyano_erp.event.get_events"
# }
override_whitelisted_methods = {
	# Kế toán VN: setup wizard và form Company liệt kê thêm hệ thống tài khoản TT99 của app.
	"erpnext.accounts.doctype.account.chart_of_accounts.chart_of_accounts.get_charts_for_country": (
		"miyano_erp.vietnam_accounting.chart.get_charts_for_country"
	),
}
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "miyano_erp.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# Nhật ký HĐĐT là vết kiểm toán, không phải quan hệ nghiệp vụ: nó không được
# khóa việc xóa chính chứng từ mà nó ghi lại.
ignore_links_on_delete = ["Fast EInvoice Log"]

# Request Events
# ----------------
# before_request = ["miyano_erp.utils.before_request"]
# after_request = ["miyano_erp.utils.after_request"]

# Job Events
# ----------
# before_job = ["miyano_erp.utils.before_job"]
# after_job = ["miyano_erp.utils.after_job"]

# User Data Protection
# --------------------

# user_data_fields = [
# 	{
# 		"doctype": "{doctype_1}",
# 		"filter_by": "{filter_by}",
# 		"redact_fields": ["{field_1}", "{field_2}"],
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_2}",
# 		"filter_by": "{filter_by}",
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_3}",
# 		"strict": False,
# 	},
# 	{
# 		"doctype": "{doctype_4}"
# 	}
# ]

# Authentication and authorization
# --------------------------------

# auth_hooks = [
# 	"miyano_erp.auth.validate"
# ]

# Automatically update python controller files with type annotations for this app.
# export_python_type_annotations = True

# default_log_clearing_doctypes = {
# 	"Logging DocType Name": 30  # days to retain logs
# }

# Translation
# ------------
# List of apps whose translatable strings should be excluded from this app's translations.
# ignore_translatable_strings_from = []
