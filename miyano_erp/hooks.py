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
# doctype_js = {"doctype" : "public/js/doctype.js"}
doctype_js = {
	# TBYT: tab Hồ sơ TBYT trên Item (gợi ý cờ y tế theo nhóm hàng, bảng chứng từ,
	# hộp thoại nộp chứng từ) — trước đây nằm trong erpnext/stock/doctype/item/item.js.
	"Item": "public/js/tbyt/item.js",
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

# Installation
# ------------

# before_install = "miyano_erp.install.before_install"
# after_install = "miyano_erp.install.after_install"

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

# Document Events
# ---------------
# Hook on document methods and events

doc_events = {
	"Item": {
		# TBYT: hàng y tế bắt buộc có số lưu hành; cảnh báo thiếu chứng từ.
		"validate": [
			"miyano_erp.tbyt.item_hooks.require_authorization_for_medical_item",
			"miyano_erp.tbyt.item_hooks.warn_about_missing_documents",
		],
	},
}

# doc_events = {
# 	"*": {
# 		"on_update": "method",
# 		"on_cancel": "method",
# 		"on_trash": "method"
# 	}
# }

# Scheduled Tasks
# ---------------

scheduler_events = {
	"daily": [
		# TBYT: đồng bộ hiệu lực chứng từ hồ sơ pháp lý theo ngày hết hạn.
		"miyano_erp.tbyt.expiry.update_document_status",
	],
}

# scheduler_events = {
# 	"all": [
# 		"miyano_erp.tasks.all"
# 	],
# 	"daily": [
# 		"miyano_erp.tasks.daily"
# 	],
# 	"hourly": [
# 		"miyano_erp.tasks.hourly"
# 	],
# 	"weekly": [
# 		"miyano_erp.tasks.weekly"
# 	],
# 	"monthly": [
# 		"miyano_erp.tasks.monthly"
# 	],
# }

# Testing
# -------

# before_tests = "miyano_erp.install.before_tests"

# Overriding Methods
# ------------------------------
#
# override_whitelisted_methods = {
# 	"frappe.desk.doctype.event.event.get_events": "miyano_erp.event.get_events"
# }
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

# ignore_links_on_delete = ["Communication", "ToDo"]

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
