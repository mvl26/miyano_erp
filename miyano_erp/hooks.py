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
app_include_js = [
	# Thông báo chuỗi cung ứng: toast realtime và nút gửi thủ công trên mọi form —
	# trước đây nhập trong `erpnext.bundle.js` của bản erpnext đã sửa.
	"/assets/miyano_erp/js/supply_notification/toast.js",
	"/assets/miyano_erp/js/supply_notification/manual.js",
]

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
# Mỗi DocType chỉ được có MỘT khoá; nhiều module cùng gắn JS vào một DocType thì
# dùng list (frappe nạp lần lượt từng file).
doctype_js = {
	# Hóa đơn điện tử (đặc tả Fast bản 3.0): nút tạo nằm trên hóa đơn bán — chứng
	# từ nguồn duy nhất. Phiếu giao chỉ còn phần xem, không có nút tạo.
	"Sales Invoice": "public/js/einvoice/sales_invoice.js",
	"Delivery Note": [
		# Warehouse Operations: nút và hộp thoại quản lý vị trí.
		"public/js/warehouse_operations/delivery_note.js",
		# Hóa đơn điện tử: phần xem HĐĐT trên phiếu giao.
		"public/js/einvoice/delivery_note.js",
	],
	# Warehouse Operations: nút và hộp thoại quản lý vị trí trên form của ERPNext —
	# trước đây khai trong erpnext/hooks.py của bản erpnext đã sửa.
	"Warehouse": "public/js/warehouse_operations/warehouse.js",
	"Batch": "public/js/warehouse_operations/batch.js",
	"Purchase Receipt": "public/js/warehouse_operations/purchase_receipt.js",
	"Item": [
		# TBYT: tab Hồ sơ TBYT trên Item (gợi ý cờ y tế theo nhóm hàng, bảng chứng từ,
		# hộp thoại nộp chứng từ) — trước đây nằm trong erpnext/stock/doctype/item/item.js.
		"public/js/tbyt/item.js",
		# Warehouse Operations: gán vị trí cố định cho mặt hàng.
		"public/js/warehouse_operations/item.js",
	],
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
# Mẫu in Biên bản đối chiếu công nợ gọi `so_thanh_chu` để đọc số dư bằng chữ.
jinja = {
	"methods": ["miyano_erp.miyano_einvoice.amount_words.so_thanh_chu"],
}

# Installation
# ------------

# before_install = "miyano_erp.install.before_install"
# after_install = "miyano_erp.install.after_install"
# Dùng list: nhánh module khác cũng khai hook cài đặt, khi gộp chỉ việc thêm phần tử.
before_install = [
	# Warehouse Operations: site đã có module trong erpnext thì nhường Module Def
	# cho miyano_erp; dừng nếu erpnext trên bench chưa gỡ module.
	"miyano_erp.warehouse_operations.setup.before_install",
	# Thông báo chuỗi cung ứng: như trên, và ghi nhớ module có mới với site hay không.
	"miyano_erp.supply_notification.setup.before_install",
]
after_install = [
	# Warehouse Operations: dựng custom field và unique index ngay khi cài
	# (install-app không chạy patch và không gọi after_migrate).
	"miyano_erp.warehouse_operations.setup.after_install",
	# HĐĐT: dựng đủ một lần lúc cài (custom field, vai trò, hai mẫu email). Gọi lại
	# không nhân đôi; mẫu email đã có thì giữ nguyên.
	"miyano_erp.miyano_einvoice.setup.setup_einvoice",
	# Đối chiếu công nợ: custom field trên Khách hàng / NCC, mẫu email, cài đặt mặc định.
	"miyano_erp.miyano_debt_reconciliation.setup.run",
	# Thông báo chuỗi cung ứng: vai trò quản trị; gieo điểm mặc định MỘT lần nếu site
	# chưa từng có module. Site đã có module thì không gieo lại.
	"miyano_erp.supply_notification.setup.after_install",
]

# after_migrate chỉ giữ CẤU TRÚC mà code cần, không chạy lại patch chuyển dữ liệu
# và KHÔNG tạo bù dữ liệu nghiệp vụ như mẫu email HĐĐT (quyết định 10/11/2026).
after_migrate = [
	# Warehouse Operations: custom field và unique index của module (chỉ tạo cái
	# còn thiếu), rồi dựng lại lft/rgt của Storage Location nếu còn thiếu toạ độ.
	"miyano_erp.warehouse_operations.setup.after_migrate",
	"miyano_erp.warehouse_operations.vitri.cay.dam_bao_cay_da_dung",
	# HĐĐT: custom field và vai trò.
	"miyano_erp.miyano_einvoice.setup.after_migrate",
	# Thông báo chuỗi cung ứng: chỉ vai trò mà code cần và xoá cache, không gieo dữ liệu.
	"miyano_erp.supply_notification.setup.after_migrate",
	# PHẢI Ở CUỐI: đồng bộ phân quyền RBAC (module Access; cờ `mvl_rbac_enabled`, tắt thì
	# không làm gì). Ma trận là nguồn quyền duy nhất, nên sync chạy sau mọi hook tự cấp vai
	# trò / quyền ở trên (R-19). Trên bản erpnext đã sửa, sync đứng cuối after_migrate của
	# erpnext, tức TRƯỚC hrms; nay đứng sau hrms — xem docs/access/README.md.
	"miyano_erp.access.permissions.sync.after_migrate",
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
# Phạm vi hồ sơ nhân sự [e]/[d] của RBAC (H8 — `miyano_erp/access/scope.py`; cờ `mvl_rbac_enabled`,
# tắt thì không làm gì). Ghi cứng từng DocType có ô [e]/[d] trong ma trận vì hooks.py không được
# import `miyano_erp.access`; `miyano_erp.access.tests.test_matrix_data.test_every_scoped_doctype_is_hooked`
# giữ hai danh sách khớp nhau. Hook `has_permission` chỉ trả False hoặc None, không bao giờ True (R-2)
# để không che hook của app khác.
permission_query_conditions = {
	"Appraisal": "miyano_erp.access.scope.query_conditions",
	"Attendance": "miyano_erp.access.scope.query_conditions",
	"Attendance Request": "miyano_erp.access.scope.query_conditions",
	"Business Trip": "miyano_erp.access.scope.query_conditions",
	"Compensatory Leave Request": "miyano_erp.access.scope.query_conditions",
	"Employee": "miyano_erp.access.scope.query_conditions",
	"Employee Advance": "miyano_erp.access.scope.query_conditions",
	"Employee Benefit Application": "miyano_erp.access.scope.query_conditions",
	"Employee Benefit Claim": "miyano_erp.access.scope.query_conditions",
	"Employee Checkin": "miyano_erp.access.scope.query_conditions",
	"Employee Onboarding": "miyano_erp.access.scope.query_conditions",
	"Employee Other Income": "miyano_erp.access.scope.query_conditions",
	"Employee Performance Feedback": "miyano_erp.access.scope.query_conditions",
	"Employee Promotion": "miyano_erp.access.scope.query_conditions",
	"Employee Separation": "miyano_erp.access.scope.query_conditions",
	"Employee Skill Map": "miyano_erp.access.scope.query_conditions",
	"Employee Tax Exemption Declaration": "miyano_erp.access.scope.query_conditions",
	"Employee Tax Exemption Proof Submission": "miyano_erp.access.scope.query_conditions",
	"Employee Transfer": "miyano_erp.access.scope.query_conditions",
	"Exit Interview": "miyano_erp.access.scope.query_conditions",
	"Expense Claim": "miyano_erp.access.scope.query_conditions",
	"Goal": "miyano_erp.access.scope.query_conditions",
	"Job Requisition": "miyano_erp.access.scope.query_conditions",
	"Leave Allocation": "miyano_erp.access.scope.query_conditions",
	"Leave Application": "miyano_erp.access.scope.query_conditions",
	"Leave Encashment": "miyano_erp.access.scope.query_conditions",
	"Leave Ledger Entry": "miyano_erp.access.scope.query_conditions",
	"Leave Policy Assignment": "miyano_erp.access.scope.query_conditions",
	"Monthly Attendance Sheet": "miyano_erp.access.scope.query_conditions",
	"Salary Slip": "miyano_erp.access.scope.query_conditions",
	"Shift Assignment": "miyano_erp.access.scope.query_conditions",
	"Shift Request": "miyano_erp.access.scope.query_conditions",
	"Shift Schedule Assignment": "miyano_erp.access.scope.query_conditions",
	"Staffing Plan": "miyano_erp.access.scope.query_conditions",
	"Timesheet": "miyano_erp.access.scope.query_conditions",
	# H1 — Contract theo `party_type` (`miyano_erp/access/contract_scope.py`), không phải [e]/[d]
	"Contract": "miyano_erp.access.contract_scope.query_conditions",
}

has_permission = {
	"Appraisal": "miyano_erp.access.scope.has_permission",
	"Attendance": "miyano_erp.access.scope.has_permission",
	"Attendance Request": "miyano_erp.access.scope.has_permission",
	"Business Trip": "miyano_erp.access.scope.has_permission",
	"Compensatory Leave Request": "miyano_erp.access.scope.has_permission",
	"Employee": "miyano_erp.access.scope.has_permission",
	"Employee Advance": "miyano_erp.access.scope.has_permission",
	"Employee Benefit Application": "miyano_erp.access.scope.has_permission",
	"Employee Benefit Claim": "miyano_erp.access.scope.has_permission",
	"Employee Checkin": "miyano_erp.access.scope.has_permission",
	"Employee Onboarding": "miyano_erp.access.scope.has_permission",
	"Employee Other Income": "miyano_erp.access.scope.has_permission",
	"Employee Performance Feedback": "miyano_erp.access.scope.has_permission",
	"Employee Promotion": "miyano_erp.access.scope.has_permission",
	"Employee Separation": "miyano_erp.access.scope.has_permission",
	"Employee Skill Map": "miyano_erp.access.scope.has_permission",
	"Employee Tax Exemption Declaration": "miyano_erp.access.scope.has_permission",
	"Employee Tax Exemption Proof Submission": "miyano_erp.access.scope.has_permission",
	"Employee Transfer": "miyano_erp.access.scope.has_permission",
	"Exit Interview": "miyano_erp.access.scope.has_permission",
	"Expense Claim": "miyano_erp.access.scope.has_permission",
	"Goal": "miyano_erp.access.scope.has_permission",
	"Job Requisition": "miyano_erp.access.scope.has_permission",
	"Leave Allocation": "miyano_erp.access.scope.has_permission",
	"Leave Application": "miyano_erp.access.scope.has_permission",
	"Leave Encashment": "miyano_erp.access.scope.has_permission",
	"Leave Ledger Entry": "miyano_erp.access.scope.has_permission",
	"Leave Policy Assignment": "miyano_erp.access.scope.has_permission",
	"Monthly Attendance Sheet": "miyano_erp.access.scope.has_permission",
	"Salary Slip": "miyano_erp.access.scope.has_permission",
	"Shift Assignment": "miyano_erp.access.scope.has_permission",
	"Shift Request": "miyano_erp.access.scope.has_permission",
	"Shift Schedule Assignment": "miyano_erp.access.scope.has_permission",
	"Staffing Plan": "miyano_erp.access.scope.has_permission",
	"Timesheet": "miyano_erp.access.scope.has_permission",
	"Contract": "miyano_erp.access.contract_scope.has_permission",
}

# DocType Class
# ---------------
# Override standard doctype classes

# override_doctype_class = {
# 	"ToDo": "custom_app.overrides.CustomToDo"
# }

# Document Events
# ---------------
# Hook on document methods and events

# doc_events = {
# 	"*": {
# 		"on_update": "method",
# 		"on_cancel": "method",
# 		"on_trash": "method"
# 	}
# }
doc_events = {
	# Mỗi DocType chỉ được có MỘT khoá trong dict này: khoá sau nuốt khoá trước
	# trong im lặng. Khi gộp nhánh module khác, gộp các sự kiện vào cùng một khoá.
	#
	# Thông báo chuỗi cung ứng: BỐN móc duy nhất cho mọi chứng từ. Điểm thông báo là dữ
	# liệu cấu hình nên danh sách DocType không nằm trong code — `registry.has_points`
	# (một lần đọc cache) cho bộ máy thoát ngay với DocType không có điểm. `on_change` chứ
	# không phải `on_update`: ERPNext ghi các trường trạng thái bằng `db_set`, mà `db_set`
	# chỉ chạy `on_change`.
	#
	# Chốt chặn workflow RBAC (H5, H10, H11 — `miyano_erp/access/workflow_guard.py`; cờ
	# `mvl_rbac_enabled`, tắt thì không làm gì): `before_validate` chạy TRƯỚC controller (R-15),
	# `validate` phải ở CUỐI list để thấy tổng tiền đã tính lại (R-16; miyano_erp cài sau erpnext
	# và hrms nên hook này đứng sau mọi hook validate "*" của hai app đó), `on_change` ghi dấu
	# duyệt cho H10 (R-18), `before_cancel` đặt state Đã hủy (frappe bỏ qua bước này khi hủy).
	"*": {
		"before_validate": ["miyano_erp.access.workflow_guard.before_validate"],
		"validate": ["miyano_erp.access.workflow_guard.validate"],
		"before_submit": ["miyano_erp.access.workflow_guard.before_submit"],
		"before_cancel": ["miyano_erp.access.workflow_guard.before_cancel"],
		"after_insert": "miyano_erp.supply_notification.events.after_insert",
		"on_submit": "miyano_erp.supply_notification.events.on_submit",
		"on_cancel": "miyano_erp.supply_notification.events.on_cancel",
		"on_change": [
			"miyano_erp.supply_notification.events.on_change",
			"miyano_erp.access.workflow_guard.on_change",
		],
	},
	# H9 — share Task / Job Applicant / Interview / Training Program / Training Event cho người được
	# giao (`miyano_erp/access/assign_share.py`; Assign To huỷ là ToDo sang Cancelled nên cần cả
	# `on_update`).
	"ToDo": {
		"after_insert": ["miyano_erp.access.assign_share.on_todo_change"],
		"on_update": ["miyano_erp.access.assign_share.on_todo_change"],
		"on_trash": ["miyano_erp.access.assign_share.on_todo_change"],
	},
	# H4 — mail kiểm toán khi đổi phân quyền (`miyano_erp/access/audit_mail.py`; cờ `mvl_rbac_enabled`,
	# tắt thì không làm gì; im lặng khi đang sync). Has Role là bảng con nên móc này chỉ bắt lần chèn
	# trực tiếp; đổi vai trò của User được phát hiện ở móc `on_update` của User.
	"User": {
		"on_update": "miyano_erp.access.audit_mail.on_change",
	},
	**{
		doctype: {
			"on_update": "miyano_erp.access.audit_mail.on_change",
			"on_trash": "miyano_erp.access.audit_mail.on_change",
		}
		for doctype in (
			"Has Role",
			"Role Profile",
			"Custom DocPerm",
			"Custom Role",
			"User Permission",
			"Workflow",
			"MVL Approval Limits",
		)
	},
	# H2 — giá dòng phải khớp giá chuẩn (dòng nguồn → Blanket Order → Item Price), trừ SM (bán) / PM
	# (mua); trên Sales Order còn tính cờ `mvl_dung_gia_hd` cho WF-SO (`miyano_erp/access/pricing_guard.py`;
	# cờ `mvl_rbac_enabled`, tắt thì không làm gì). "Update Items" trên SO/PO đã duyệt không chạy
	# `validate`: H2 được gọi thẳng trong `update_child_qty_rate` của ERPNext qua bản vá lõi
	# `miyano_erp/access/core_patches.py` (`pricing_guard.check_update_item`).
	"Quotation": {
		"validate": ["miyano_erp.access.pricing_guard.validate"],
	},
	"Sales Order": {
		"validate": ["miyano_erp.access.pricing_guard.validate"],
	},
	"Purchase Order": {
		"validate": ["miyano_erp.access.pricing_guard.validate"],
	},
	"Purchase Invoice": {
		"validate": ["miyano_erp.access.pricing_guard.validate"],
	},
	# H3 — chỉ dùng Bank Account đã duyệt (`miyano_erp/access/bank_account_guard.py`; cờ `mvl_rbac_enabled`).
	"Payment Entry": {
		"validate": ["miyano_erp.access.bank_account_guard.validate"],
	},
	# Thông báo chuỗi cung ứng: gieo điểm mặc định đúng một lần, lúc tạo công ty đầu tiên
	# của site — thay cho đoạn chèn thẳng vào `Company.on_update` của bản erpnext đã sửa.
	"Company": {
		"on_update": "miyano_erp.supply_notification.setup.gieo_khi_tao_cong_ty_dau_tien",
	},
	"Item": {
		# TBYT: hàng y tế bắt buộc có số lưu hành; cảnh báo thiếu chứng từ.
		"validate": [
			"miyano_erp.tbyt.item_hooks.require_authorization_for_medical_item",
			"miyano_erp.tbyt.item_hooks.warn_about_missing_documents",
		],
		# Warehouse Operations — đổi mã Item phải kéo theo `name` của bản ghi gán vị
		# trí (autoname field:vat_tu).
		"after_rename": "miyano_erp.warehouse_operations.vitri.gan.doi_ten_theo_mat_hang",
	},
	# MỘT móc duy nhất cho cả tầng vị trí: mọi Stock Ledger Entry (kể cả dòng đảo
	# dấu khi huỷ) đi qua `sle.submit()`. Mất dòng này thì chứng từ vẫn duyệt được
	# nhưng không ô nào được ghi sổ — hỏng trong im lặng.
	"Stock Ledger Entry": {
		"on_submit": "miyano_erp.warehouse_operations.vitri.hook_sle.ghi_so_vi_tri",
	},
	"Batch": {
		"before_insert": "miyano_erp.warehouse_operations.vitri.lo_ncc.dien_ncc_tu_chung_tu",
		"validate": [
			"miyano_erp.warehouse_operations.vitri.ma_vach.kiem_ky_tu_lo",
			"miyano_erp.warehouse_operations.vitri.lo_ncc.dien_so_lo_neu_trong",
		],
	},
	"Purchase Receipt": {
		"before_submit": "miyano_erp.warehouse_operations.vitri.phieu_nhap.chan_lo_go_tay_khi_duyet",
		# Thay cho dòng "Batch Entry" từng chèn vào `ignore_linked_doctypes` trong
		# `PurchaseReceipt.on_cancel` của bản erpnext đã sửa.
		"on_cancel": "miyano_erp.warehouse_operations.overrides.purchase_receipt.bo_qua_batch_entry_khi_huy",
	},
	# Hóa đơn điện tử (mục E1.1): chặn hủy hóa đơn bán khi hóa đơn đã (hoặc có
	# thể đã) tiêu số thật; bản nháp chưa phát hành thì không được khóa việc hủy.
	"Sales Invoice": {
		# RBAC H2 (xem khối "Quotation" ở trên).
		"validate": ["miyano_erp.access.pricing_guard.validate"],
		"before_cancel": "miyano_erp.miyano_einvoice.builder.before_sales_invoice_cancel",
		"on_cancel": "miyano_erp.miyano_einvoice.builder.on_sales_invoice_cancel",
	},
	"Delivery Note": {
		# Warehouse Operations: lấy hàng theo vị trí.
		"validate": "miyano_erp.warehouse_operations.vitri.lay_hang.kiem_phan_bo_khi_luu",
		"before_submit": "miyano_erp.warehouse_operations.vitri.lay_hang.chan_duyet_chua_lay",
		"on_submit": "miyano_erp.warehouse_operations.vitri.lay_hang.ghi_cot_vi_tri_khi_duyet",
		# Hóa đơn điện tử: 3.0 chỉ còn bảo vệ phiếu giao của các hóa đơn lập theo bản 2.0.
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
		# Đối chiếu công nợ: nhắc hạn phản hồi lúc 08:00.
		"0 8 * * *": [
			"miyano_erp.miyano_debt_reconciliation.tasks.send_due_reminders",
		],
		# Thông báo chuỗi cung ứng: nhắc theo ngày. Cron chạy MỖI GIỜ, hàm tự so với "Giờ
		# chạy hằng ngày" trong Cài đặt thông báo — đổi giờ nhắc là việc của nghiệp vụ trên
		# giao diện, không phải sửa file này rồi deploy.
		"0 * * * *": [
			"miyano_erp.supply_notification.reminders.run_hourly",
		],
	},
	# Đối chiếu công nợ: sinh biên bản đầu tháng, trong khung giờ Cài đặt chọn.
	"hourly": [
		"miyano_erp.miyano_debt_reconciliation.tasks.hourly",
	],
	"daily": [
		# TBYT: đồng bộ hiệu lực chứng từ hồ sơ pháp lý theo ngày hết hạn.
		"miyano_erp.tbyt.expiry.update_document_status",
		# HĐĐT: xoá nhật ký cũ.
		"miyano_erp.miyano_einvoice.doctype.fast_einvoice_log.fast_einvoice_log.delete_old_logs",
		# Thông báo chuỗi cung ứng: xoá nhật ký gửi quá hạn lưu.
		"miyano_erp.supply_notification.reminders.clear_old_dispatch_logs",
		# RBAC H7: trả user từ Role Profile tạm hết hạn về profile gốc.
		"miyano_erp.access.temp_profiles.expire",
	],
}

# Thông báo chuỗi cung ứng: âm báo, thời gian toast và danh sách chứng từ có nút gửi thủ
# công, bơm vào `frappe.boot` lúc nạp Desk.
extend_bootinfo = [
	"miyano_erp.supply_notification.boot.bootinfo",
]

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

before_tests = [
	# Site trống: dựng công ty Miyano (VN, TT99) như site `miyano` mà test HĐĐT giả định.
	"miyano_erp.testing.before_tests",
	# RBAC: áp bản vá lõi trước khi nạp module test (test import thẳng tên hàm đã vá).
	"miyano_erp.access.core_patches.apply",
]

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
override_doctype_dashboards = {
	# Warehouse Operations: nhóm "Vị trí kho" trên Connections — trước đây sửa thẳng
	# `*_dashboard.py` của erpnext.
	"Batch": "miyano_erp.warehouse_operations.dashboards.batch",
	"Purchase Receipt": "miyano_erp.warehouse_operations.dashboards.purchase_receipt",
	"Delivery Note": "miyano_erp.warehouse_operations.dashboards.delivery_note",
}

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]
# Warehouse Operations: `Batch Entry` chỉ huỷ được SAU khi phiếu nhập đã huỷ. "Cancel
# All" trên phiếu nhập huỷ chứng từ liên kết TRƯỚC phiếu gốc, nên để nó huỷ Batch
# Entry là khoá chết cả hai (PNL-2026-00006, 19/10/2026).
auto_cancel_exempted_doctypes = ["Batch Entry"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# Nhật ký HĐĐT là vết kiểm toán, không phải quan hệ nghiệp vụ: nó không được
# khóa việc xóa chính chứng từ mà nó ghi lại.
ignore_links_on_delete = ["Fast EInvoice Log"]

# Request Events
# ----------------
# before_request = ["miyano_erp.utils.before_request"]
# after_request = ["miyano_erp.utils.after_request"]
# RBAC: áp các bản vá lõi (`miyano_erp/access/core_patches.py`) trước khi request / job chạy code
# ERPNext — cờ bút toán hệ thống và kiểm giá H2 trong "Update Items". Chạy lại không sao.
before_request = ["miyano_erp.access.core_patches.apply"]

# Job Events
# ----------
# before_job = ["miyano_erp.utils.before_job"]
# after_job = ["miyano_erp.utils.after_job"]
before_job = ["miyano_erp.access.core_patches.apply"]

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
