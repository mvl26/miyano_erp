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
	# Miyano Core: bong bóng chat Raven ở góc Desk và bỏ liên kết trợ giúp docs.erpnext.com
	# trên form — trước đây trong `erpnext.bundle.js` / `help_links.js` của bản đã sửa.
	"/assets/miyano_erp/js/miyano_core/raven_widget.js",
	"/assets/miyano_erp/js/miyano_core/help_links.js",
	# Nút chuyển chế độ xem: tên Report Builder đã lưu qua __() (Frappe v16 để nguyên chữ hoa đầu từ).
	"/assets/miyano_erp/js/miyano_core/list_view_select.js",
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
	"Sales Invoice": [
		"public/js/einvoice/sales_invoice.js",
		# Hợp đồng: lọc ô Hợp đồng theo đối tác.
		"public/js/contract_management/sales_invoice.js",
		# TBYT: ô mã hàng tìm được cả hàng bị kiểm soát tắt cờ (FR-15 điểm 6).
		"public/js/tbyt/loc_mat_hang.js",
	],
	# Hợp đồng: form Hợp đồng (MST, thời hạn, nút tạo nhanh, gia hạn, tiến độ khung, liên hệ
	# đối tác) và ô Hợp đồng trên chứng từ mua/bán — trước đây là Client Script trong database.
	"Contract": "public/js/contract_management/contract.js",
	"Purchase Order": [
		"public/js/contract_management/purchase_order.js",
		# Mua bán: địa chỉ giao hàng Kho Himedic / Kho Long Biên; đồ dùng văn phòng nhập giá
		# theo hóa đơn; điền đơn giá theo bảng giá mua; bảng tình trạng nhận hàng.
		"public/js/miyano_buying_selling/purchase_order.js",
		# TBYT: trạng thái, cảnh báo trên dòng; lý do không chọn được mặt hàng.
		"public/js/tbyt/don_hang.js",
	],
	"Sales Order": [
		"public/js/contract_management/sales_order.js",
		# Mua bán: cột Item Tax Template trong bảng hàng chỉ hiện thuế suất.
		"public/js/miyano_buying_selling/sales_order.js",
		# TBYT: như trên Purchase Order.
		"public/js/tbyt/don_hang.js",
		# TBYT: nút Xuất hồ sơ truy vết (FR-21), chung với Item.
		"public/js/tbyt/xuat_ho_so.js",
	],
	"Quotation": [
		# TBYT: nhãn trạng thái trên dòng; chọn được mặt hàng chưa duyệt (FR-15 điểm 5).
		"public/js/tbyt/don_hang.js",
		"public/js/tbyt/loc_mat_hang.js",
	],
	"Supplier Quotation": ["public/js/tbyt/loc_mat_hang.js"],
	"Purchase Invoice": [
		"public/js/contract_management/purchase_invoice.js",
		"public/js/miyano_buying_selling/purchase_invoice.js",
		"public/js/tbyt/loc_mat_hang.js",
	],
	# Mua bán: chế độ đồ dùng văn phòng; trạng thái đơn mua theo NCC trên yêu cầu mua.
	"Material Request": "public/js/miyano_buying_selling/material_request.js",
	"Delivery Note": [
		# Warehouse Operations: nút và hộp thoại quản lý vị trí.
		"public/js/warehouse_operations/delivery_note.js",
		# Hóa đơn điện tử: phần xem HĐĐT trên phiếu giao.
		"public/js/einvoice/delivery_note.js",
		"public/js/contract_management/delivery_note.js",
		"public/js/tbyt/loc_mat_hang.js",
	],
	# Warehouse Operations: nút và hộp thoại quản lý vị trí trên form của ERPNext —
	# trước đây khai trong erpnext/hooks.py của bản erpnext đã sửa.
	"Warehouse": "public/js/warehouse_operations/warehouse.js",
	"Batch": "public/js/warehouse_operations/batch.js",
	# Jira: nút tạo issue / làm mới trạng thái / mở issue trên Task — trước đây nằm
	# trong erpnext/projects/doctype/task/task.js của bản erpnext đã sửa.
	"Task": "public/js/jira/task.js",
	"Purchase Receipt": [
		"public/js/warehouse_operations/purchase_receipt.js",
		"public/js/contract_management/purchase_receipt.js",
		"public/js/miyano_buying_selling/purchase_receipt.js",
		"public/js/tbyt/loc_mat_hang.js",
		# TBYT: chứng từ cần có, mục thiếu hoặc lệch theo từng dòng.
		"public/js/tbyt/purchase_receipt.js",
	],
	"Item": [
		# TBYT: tab Hồ sơ TBYT trên Item (trạng thái, việc của người duyệt, bảng chứng từ,
		# hộp thoại nộp chứng từ) — trước đây nằm trong erpnext/stock/doctype/item/item.js.
		"public/js/tbyt/item.js",
		"public/js/tbyt/xuat_ho_so.js",
		# Warehouse Operations: gán vị trí cố định cho mặt hàng.
		"public/js/warehouse_operations/item.js",
		# Sinh mã vật tư: mã dự kiến, phần còn thiếu, vật tư cùng mã hàng NCC; NCC mặc định
		# ở bảng Supplier Items — trước đây nằm trong erpnext/stock/doctype/item/item.js.
		"public/js/material_code/item.js",
		# Đồ dùng văn phòng: mã hàng nhóm KVP-01..04 tự điền NCC, kho và tài khoản chi phí.
		"public/js/miyano_buying_selling/item.js",
		# Bỏ nút Duplicate của ERPNext trên thanh đầu form, giữ mục trong nút 3 chấm.
		"public/js/miyano_core/item.js",
	],
	# Đồ dùng văn phòng: phiếu kho và kiểm kê của Kho văn phòng chỉ thao tác với nhóm KVP-01..04.
	"Stock Entry": "public/js/miyano_buying_selling/stock_entry.js",
	"Stock Reconciliation": "public/js/miyano_buying_selling/stock_reconciliation.js",
	# Helpdesk: nút Tạo Task / Tạo Maintenance Visit trên HD Ticket (màn hình desk) và ghi phiếu
	# bảo trì ngược về HD Ticket.
	"HD Ticket": "public/js/miyano_helpdesk/hd_ticket.js",
	"Maintenance Visit": "public/js/miyano_helpdesk/maintenance_visit.js",
	# Đào tạo (DocType của app education; site không cài thì các file này không được nạp): tổng thời
	# lượng và tiến độ khoá học, lọc khoá học theo học viên, tài liệu buổi học.
	"Course Enrollment": "public/js/miyano_education/course_enrollment.js",
	"Course Schedule": "public/js/miyano_education/course_schedule.js",
	"Monthly Training Plan": "public/js/miyano_education/monthly_training_plan.js",
	# Hành chính: nút "Xác nhận hoàn thành" / "Mở lại sự kiện" trên Event.
	"Event": "public/js/miyano_office/event.js",
	# Sinh mã vật tư: khóa Mã thương hiệu / Mã nhóm đã lưu.
	"Brand": "public/js/material_code/brand.js",
	"Item Group": "public/js/material_code/item_group.js",
}
# doctype_list_js = {"doctype" : "public/js/doctype_list.js"}
# Mua bán: tô màu theo trạng thái, hiện đủ tên đối tác, dải tổng giá trị và bố cục cột trên
# danh sách — trước đây là Client Script (List) của site chính.
doctype_list_js = {
	"Blanket Order": "public/js/miyano_buying_selling/blanket_order_list.js",
	# Đào tạo: % hoàn thành trên danh sách ghi danh; mặc định chỉ hiện chương trình / nhóm đang bật.
	"Course Enrollment": "public/js/miyano_education/course_enrollment_list.js",
	"Program": "public/js/miyano_education/program_list.js",
	"Student Group": "public/js/miyano_education/student_group_list.js",
	"Delivery Note": "public/js/miyano_buying_selling/delivery_note_list.js",
	"Journal Entry": "public/js/miyano_buying_selling/journal_entry_list.js",
	"Landed Cost Voucher": "public/js/miyano_buying_selling/landed_cost_voucher_list.js",
	"Material Request": "public/js/miyano_buying_selling/material_request_list.js",
	"Payment Entry": "public/js/miyano_buying_selling/payment_entry_list.js",
	"Payment Request": "public/js/miyano_buying_selling/payment_request_list.js",
	"Pick List": "public/js/miyano_buying_selling/pick_list_list.js",
	"Purchase Invoice": "public/js/miyano_buying_selling/purchase_invoice_list.js",
	"Purchase Order": "public/js/miyano_buying_selling/purchase_order_list.js",
	"Purchase Receipt": "public/js/miyano_buying_selling/purchase_receipt_list.js",
	"Quotation": "public/js/miyano_buying_selling/quotation_list.js",
	"Request for Quotation": "public/js/miyano_buying_selling/request_for_quotation_list.js",
	"Sales Invoice": "public/js/miyano_buying_selling/sales_invoice_list.js",
	"Sales Order": "public/js/miyano_buying_selling/sales_order_list.js",
	"Stock Entry": "public/js/miyano_buying_selling/stock_entry_list.js",
	"Stock Reconciliation": "public/js/miyano_buying_selling/stock_reconciliation_list.js",
	"Supplier Quotation": "public/js/miyano_buying_selling/supplier_quotation_list.js",
	# Danh sách Role: tên vai trò qua __() (Frappe không dịch cột tên).
	"Role": "public/js/miyano_core/role_list.js",
}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
doctype_tree_js = {
	# Sinh mã vật tư: ô Mã nhóm trong hộp thoại "Add Child" của cây Nhóm hàng.
	"Item Group": "public/js/material_code/item_group_tree.js",
}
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

# Nhận diện Miyano ERP (module Miyano Core, `miyano_erp/miyano_core/branding.py`)
# ------------------
# Bản erpnext đã sửa thay logo, favicon, chân email ngay trong `erpnext/hooks.py`.

website_context = {
	"favicon": "/assets/miyano_erp/images/miyano-favicon.png",
	"splash_image": "/assets/miyano_erp/images/miyano-logo.png",
}
# Logo trang đăng nhập: chạy sau `get_context` của trang.
update_website_context = ["miyano_erp.miyano_core.branding.set_login_logo"]
# Frappe lấy ảnh của app cài sau cùng.
email_brand_image = "assets/miyano_erp/images/miyano-logo.png"
# Frappe ghép chân thư của mọi app; dòng "Sent via ERPNext" của erpnext bị bỏ trong
# `templates/emails/email_footer.html` của app này.
default_mail_footer = """
	<span class="text-muted">Công ty TNHH Miyano Việt Nam</span>
"""

# Jinja
# ----------

# add methods and filters to jinja environment
jinja = {
	"methods": [
		# `so_thanh_chu(...)`: số tiền bằng chữ. Dùng trong mẫu in Biên bản đối chiếu công nợ
		# và mẫu in kế toán VN (phiếu thu/chi, phiếu nhập/xuất kho).
		# Chỉ khai MỘT hàm tên này: Frappe đăng ký jinja method theo tên hàm, hàm khai sau
		# đè hàm khai trước trong im lặng. `vietnam_accounting.utils.so_thanh_chu` là bản
		# giống hệt (cùng chữ ký, cùng kết quả), nên không khai thêm.
		"miyano_erp.miyano_einvoice.amount_words.so_thanh_chu",
	],
}

# Installation
# ------------

# before_install = "miyano_erp.install.before_install"
# after_install = "miyano_erp.install.after_install"
# Dùng list: nhánh module khác cũng khai hook cài đặt, khi gộp chỉ việc thêm phần tử.
before_install = [
	# PHẢI ĐỨNG ĐẦU. Site đã có Module Def trùng tên module của app (DB từng chạy bản erpnext
	# đã sửa: TBYT, Warehouse Operations, Supply Notification, Contract Management) thì nhường
	# cho miyano_erp, nếu không `install-app` dừng ở DuplicateEntryError. Dừng nếu app khác đã
	# cài vẫn khai cùng module. Module thêm sau này tự được lo, không cần hook riêng.
	"miyano_erp.module_defs.before_install",
	# Thông báo chuỗi cung ứng: ghi nhớ module có mới với site hay không (đọc từ hook trên).
	"miyano_erp.supply_notification.setup.before_install",
	# Hợp đồng: ghi nhớ site đã có nghiệp vụ hợp đồng hay chưa (để gieo dữ liệu một lần).
	"miyano_erp.contract_management.setup.before_install",
	# Jira: vai trò Jira Manager / Jira User phải có trước khi đồng bộ DocType và
	# Workspace của module (các dòng quyền trỏ tới hai vai trò này).
	"miyano_erp.miyano_jira.setup.ensure_roles",
	# Mua bán: ghi nhớ site đã mang các tuỳ biến mua/bán hay chưa.
	"miyano_erp.miyano_buying_selling.setup.before_install",
	# Cảnh báo hạn dùng: Script Report của site chính nhường chỗ cho báo cáo của module.
	"miyano_erp.expiry_alert.setup.before_install",
	# Báo cáo: Query Report "Báo giá chưa chốt" của site chính nhường chỗ cho Script Report của module.
	"miyano_erp.miyano_reports.setup.before_install",
	# Helpdesk: DocType "Phan He ERP" của site chính nhường chỗ cho DocType của module.
	"miyano_erp.miyano_helpdesk.setup.before_install",
	# Hành chính: DocType "Daily Uniform 5S Check" của site chính nhường chỗ cho DocType của module.
	"miyano_erp.miyano_office.setup.before_install",
]
after_install = [
	# Warehouse Operations: dựng custom field và unique index ngay khi cài
	# (install-app không chạy patch và không gọi after_migrate).
	"miyano_erp.warehouse_operations.setup.after_install",
	# TBYT: danh mục 23 loại chứng từ và quy tắc theo phân loại. Bản erpnext đã sửa gieo bằng patch
	# `seed_tbyt_document_types`; thiếu thì site cài mới không lập được hồ sơ pháp lý nào.
	"miyano_erp.tbyt.setup.setup_tbyt_masters",
	# HĐĐT: dựng đủ một lần lúc cài (custom field, vai trò, hai mẫu email). Gọi lại
	# không nhân đôi; mẫu email đã có thì giữ nguyên.
	"miyano_erp.miyano_einvoice.setup.setup_einvoice",
	# Đối chiếu công nợ: custom field trên Khách hàng / NCC, mẫu email, cài đặt mặc định.
	"miyano_erp.miyano_debt_reconciliation.setup.run",
	# Sinh mã vật tư: custom field trên Item Group, Brand, Item, Item Supplier, Stock Settings.
	"miyano_erp.miyano_material_code.setup.after_migrate",
	# Thông báo chuỗi cung ứng: vai trò quản trị; gieo điểm mặc định MỘT lần nếu site
	# chưa từng có module. Site đã có module thì không gieo lại.
	"miyano_erp.supply_notification.setup.after_install",
	# Bot Telegram: Telegram ID trên Liên hệ, Tên hay gọi trên Mặt hàng.
	"miyano_erp.miyano_telegram.setup.after_migrate",
	# Hợp đồng: trường tuỳ biến, vai trò; site chưa có nghiệp vụ thì gieo Loại hợp đồng,
	# phân quyền và khối HTML của workspace MỘT lần.
	"miyano_erp.contract_management.setup.after_install",
	# Jira: field Jira trên Task (và HD Ticket nếu site có helpdesk).
	"miyano_erp.miyano_jira.setup.after_migrate",
	# Mua bán: làm tròn VND, tên hàng 500 ký tự, chỉnh form; site mới thì gieo mẫu in MỘT lần.
	"miyano_erp.miyano_buying_selling.setup.after_install",
	# TBYT: danh mục 23 loại chứng từ và quy tắc theo phân loại (bản đã sửa nạp bằng patch); site
	# đã có danh mục thì không đụng.
	"miyano_erp.tbyt.setup.gieo_danh_muc_lan_dau",
	# TBYT: dãy số của Yêu cầu NCC bổ sung; `after_migrate` tạo cho site đã cài từ trước.
	"miyano_erp.tbyt.setup.tao_day_so_yeu_cau",
	# Miyano Core: trường / Property Setter bản đã sửa ghi thẳng vào lõi, nhận diện Miyano ERP;
	# tắt hai Server Script email cũ.
	"miyano_erp.miyano_core.setup.after_install",
	# Cảnh báo hạn dùng: trường "HSD tối thiểu khi xuất" trên Item / Item Group, thẻ số, tắt script cũ.
	"miyano_erp.expiry_alert.setup.after_install",
	# Helpdesk: trường trên HD Ticket / Task (site có app helpdesk), danh mục Phân hệ ERP, tắt script cũ.
	"miyano_erp.miyano_helpdesk.setup.after_install",
	# CRM: trường marketing trên Lead / Campaign, tắt script chấm điểm Lead cũ.
	"miyano_erp.miyano_crm.setup.after_install",
	# Hành chính: tắt script nhắc báo cáo lao động, lọc 5S và nút Event cũ.
	"miyano_erp.miyano_office.setup.after_install",
	# HĐĐT: tắt script hàng khuyến mại cũ.
	"miyano_erp.patches.v1_0.tat_script_hddt_khuyen_mai.execute",
	# Đào tạo: tắt 8 Client Script cũ.
	"miyano_erp.miyano_education.patches.v1_0.tat_script_cu.execute",
	# Báo cáo: gieo các báo cáo tạo tay của site chính mà site chưa có.
	"miyano_erp.miyano_reports.setup.after_install",
	# Workspace: workspace của site chính cùng thẻ số, biểu đồ, khối HTML (sau báo cáo: thẻ số đọc báo cáo).
	"miyano_erp.miyano_workspace.setup.after_install",
]

before_migrate = [
	# Module Def của mọi module trong modules.txt: tạo cái còn thiếu (module không có DocType thì
	# migrate không tự tạo) và chuyển cái còn ghi app khác về miyano_erp. Chạy trước patch.
	"miyano_erp.module_defs.ensure",
	# Jira: như `before_install` — vai trò phải có trước khi migrate đồng bộ JSON của
	# Jira Settings / Jira Issue / Workspace Jira.
	"miyano_erp.miyano_jira.setup.ensure_roles",
	# Miyano Core: Property Setter (Share Balance tiền tệ...) phải có trước khi đồng bộ
	# DocType JSON của ERPNext gốc, nếu không cột decimal bị đổi về int.
	"miyano_erp.miyano_core.setup.before_migrate",
]

# after_migrate chỉ giữ CẤU TRÚC mà code cần, không chạy lại patch chuyển dữ liệu
# và KHÔNG tạo bù dữ liệu nghiệp vụ như mẫu email HĐĐT (quyết định 10/11/2026).
after_migrate = [
	# Warehouse Operations: custom field và unique index của module (chỉ tạo cái
	# còn thiếu), rồi dựng lại lft/rgt của Storage Location nếu còn thiếu toạ độ.
	"miyano_erp.warehouse_operations.setup.after_migrate",
	"miyano_erp.warehouse_operations.vitri.cay.dam_bao_cay_da_dung",
	# TBYT: đưa trường đã có trên Item về đúng custom/item.json (Frappe v16 bỏ qua trường cũ).
	"miyano_erp.tbyt.setup.after_migrate",
	# HĐĐT: custom field và vai trò.
	"miyano_erp.miyano_einvoice.setup.after_migrate",
	# Sinh mã vật tư: custom field và property setter (bỏ qua nếu erpnext của fork đã có).
	"miyano_erp.miyano_material_code.setup.after_migrate",
	# Thông báo chuỗi cung ứng: chỉ vai trò mà code cần và xoá cache, không gieo dữ liệu.
	"miyano_erp.supply_notification.setup.after_migrate",
	# Bot Telegram: Telegram ID trên Liên hệ, Tên hay gọi trên Mặt hàng (site cũ đã có
	# thì chỉ cập nhật, giữ dữ liệu).
	"miyano_erp.miyano_telegram.setup.after_migrate",
	# Hợp đồng: chỉ tạo trường tuỳ biến / Property Setter / vai trò còn thiếu.
	"miyano_erp.contract_management.setup.after_migrate",
	# Jira: vai trò, field Jira trên Task; field + HD Form Script trên HD Ticket nếu
	# site có helpdesk.
	"miyano_erp.miyano_jira.setup.after_migrate",
	# Mua bán: chỉ tạo Property Setter / trường tuỳ biến còn thiếu.
	"miyano_erp.miyano_buying_selling.setup.after_migrate",
	# Miyano Core: trường / Property Setter còn thiếu, tên app, menu trợ giúp.
	"miyano_erp.miyano_core.setup.after_migrate",
	# Cảnh báo hạn dùng: chỉ tạo trường tuỳ biến còn thiếu.
	"miyano_erp.expiry_alert.setup.after_migrate",
	# Helpdesk: chỉ tạo trường tuỳ biến còn thiếu trên HD Ticket / Task (site có app helpdesk).
	"miyano_erp.miyano_helpdesk.setup.after_migrate",
	# CRM: chỉ tạo trường marketing còn thiếu trên Lead / Campaign.
	"miyano_erp.miyano_crm.setup.after_migrate",
	# Báo cáo: gieo báo cáo còn thiếu (kể cả báo cáo của app vừa được cài thêm).
	"miyano_erp.miyano_reports.setup.after_migrate",
	# Workspace: tạo cái còn thiếu; workspace còn là bản gốc của app thì thay bằng bản site chính;
	# xoá "ERPNext Settings", "ERPNext Integrations" migrate vừa tạo lại (site chính không có).
	"miyano_erp.miyano_workspace.setup.after_migrate",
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
# giữ hai danh sách khớp nhau. Hook `has_permission` chỉ trả False hoặc `scope.KHONG_Y_KIEN` (R-2): None trên
# frappe v15 để không che hook của app khác, True trên v16 vì v16 coi None là từ chối.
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
	# Contract có hai bộ lọc, Frappe nối bằng AND (trên site gốc cũng vậy: hook RBAC của erpnext
	# AND Server Script "Permission Query"):
	"Contract": [
		# H1 — Contract theo `party_type` (`miyano_erp/access/contract_scope.py`), không phải [e]/[d]
		"miyano_erp.access.contract_scope.query_conditions",
		# Hợp đồng: lọc theo nhóm hợp đồng và vai trò (mục 3.10 đặc tả).
		"miyano_erp.contract_management.hop_dong.loc_theo_nhom_va_vai_tro",
	],
	# Jira: tài khoản Jira cá nhân — mỗi người chỉ thấy bản ghi của chính mình.
	"Jira Account": "miyano_erp.miyano_jira.doctype.jira_account.jira_account.query_conditions",
	# Hành chính: nhân viên thường chỉ xem phiếu kiểm tra đồng phục & 5S của chính mình.
	"Daily Uniform 5S Check": (
		"miyano_erp.miyano_office.doctype.daily_uniform_5s_check.daily_uniform_5s_check.chi_xem_cua_minh"
	),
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
	"Jira Account": "miyano_erp.miyano_jira.doctype.jira_account.jira_account.has_permission",
}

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
		"after_insert": [
			"miyano_erp.access.assign_share.on_todo_change",
			# Helpdesk: giao HD Ticket thì gửi email cho người được giao, rồi tạo Task cho họ
			# (thứ tự chạy của hai Server Script gốc).
			"miyano_erp.miyano_helpdesk.giao_viec.email_khi_duoc_giao",
			"miyano_erp.miyano_helpdesk.giao_viec.tao_task_khi_duoc_giao",
		],
		"on_update": ["miyano_erp.access.assign_share.on_todo_change"],
		"on_trash": ["miyano_erp.access.assign_share.on_todo_change"],
	},
	# H4 — mail kiểm toán khi đổi phân quyền (`miyano_erp/access/audit_mail.py`; cờ `mvl_rbac_enabled`,
	# tắt thì không làm gì; im lặng khi đang sync). Has Role là bảng con nên móc này chỉ bắt lần chèn
	# trực tiếp; đổi vai trò của User được phát hiện ở móc `on_update` của User.
	"User": {
		"on_update": "miyano_erp.access.audit_mail.on_change",
	},
	# Helpdesk (HD Ticket là DocType của app helpdesk; site không cài thì các móc này không chạy):
	# khách hàng và công ty mặc định (theo công ty mặc định của site), đếm thời gian xử lý.
	# `ticket.tu_hoan_thanh_task` (phiếu xử lý xong thì Task liên quan tự hoàn thành) CHƯA được
	# nối vào `on_update`: trên site chính Server Script này lỗi ở `frappe.parse_json` nên Task
	# chưa từng tự hoàn thành; nối vào là bật một việc mới. Chờ quyết định — xem
	# docs/miyano_helpdesk/LUU_Y_QUAN_TRONG.md.
	"HD Ticket": {
		"before_insert": [
			"miyano_erp.miyano_helpdesk.ticket.mac_dinh_khach_hang",
			"miyano_erp.miyano_helpdesk.ticket.dien_cong_ty",
		],
		"validate": "miyano_erp.miyano_helpdesk.ticket.dem_thoi_gian_khi_luu",
	},
	# Nhân sự: người duyệt mặc định của Attendance Request, ba hàm hợp đồng lao động (cùng cron 07:05), API
	# `mg_lich_thang` và hai script Travel Request / Expense Claim đã chuyển sang app `miyano_hrm` (tách hrms, Task 16).
	# Phần cấu hình (vai trò, trường tuỳ biến, mẫu in, DocType Employment Contract) và module `Miyano HR` đã chuyển hết
	# sang `miyano_hrm`; `miyano_erp` không còn phần nhân sự.
	# CRM: lead mới được gắn chiến dịch theo UTM, chuẩn hoá số điện thoại, đánh dấu trùng, chấm điểm.
	"Lead": {
		"before_insert": "miyano_erp.miyano_crm.lead.truoc_khi_tao",
	},
	# HĐĐT: dòng hàng tặng / khuyến mại gửi đi với đơn giá 0 và Tính chất = 2.
	"Fast EInvoice Document": {
		"before_validate": "miyano_erp.miyano_einvoice.khuyen_mai.danh_dau_hang_khuyen_mai",
	},
	# Helpdesk: Khách hàng / NCC của ERP có sẵn trong danh sách khách hàng của helpdesk.
	"Customer": {
		"on_update": "miyano_erp.miyano_helpdesk.ticket.dong_bo_khach_hang",
	},
	"Supplier": {
		# TBYT: đổi số CBMB thì bỏ kết quả tra VIMDA của số cũ
		"validate": "miyano_erp.tbyt.ho_so_ncc.giu_ket_qua_cbmb",
		"on_update": "miyano_erp.miyano_helpdesk.ticket.dong_bo_nha_cung_cap",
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
	# H2 còn nằm ở `validate` của Sales Order, Purchase Order, Sales Invoice, Purchase Invoice
	# (các khối bên dưới, chung với hook hợp đồng: mỗi DocType chỉ một khoá trong dict này).
	"Quotation": {
		"validate": ["miyano_erp.access.pricing_guard.validate"],
	},
	# Thông báo chuỗi cung ứng: gieo điểm mặc định đúng một lần, lúc tạo công ty đầu tiên
	# của site — thay cho đoạn chèn thẳng vào `Company.on_update` của bản erpnext đã sửa.
	"Company": {
		"on_update": "miyano_erp.supply_notification.setup.gieo_khi_tao_cong_ty_dau_tien",
	},
	"Item": {
		# Sinh mã vật tư: điền `item_code` theo quy tắc ngay trước `Item.autoname`.
		"before_naming": "miyano_erp.miyano_material_code.events.item_before_naming",
		"validate": [
			# TBYT: cảnh báo thiếu chứng từ.
			"miyano_erp.tbyt.item_hooks.warn_about_missing_documents",
			# Sinh mã vật tư: NCC mặc định, khóa so khớp mã hàng NCC, tính mã mới.
			"miyano_erp.miyano_material_code.events.item_validate",
			# TBYT: xét chuyển trạng thái kiểm soát — để cuối, sau khi NCC mặc định đã về Supplier Items.
			"miyano_erp.tbyt.trang_thai.khi_luu",
		],
		"on_update": [
			# TBYT: ghi trạng thái, lịch sử, cờ mua bán — phải trước khi đổi mã.
			"miyano_erp.tbyt.trang_thai.sau_khi_luu",
			# Sinh mã vật tư: đổi mã theo thông tin mới — để sau cùng, từ đây bản ghi mang mã mới.
			"miyano_erp.miyano_material_code.events.item_on_update",
		],
		# Sinh mã vật tư: chặn đổi tên / gộp mã thuộc quy tắc với người không có quyền.
		"before_rename": [
			"miyano_erp.miyano_material_code.events.item_before_rename",
			# TBYT: gộp mã không được mang cờ tay, kết luận đang chờ sang mã đích.
			"miyano_erp.tbyt.trang_thai.truoc_khi_gop",
		],
		"after_rename": [
			# Warehouse Operations — đổi mã Item phải kéo theo `name` của bản ghi gán vị
			# trí (autoname field:vat_tu).
			"miyano_erp.warehouse_operations.vitri.gan.doi_ten_theo_mat_hang",
			# Sinh mã vật tư: mã đổi tay thì thôi không chạy theo thông tin nữa.
			"miyano_erp.miyano_material_code.events.item_after_rename",
			# TBYT: gộp xong, cờ mua bán theo trạng thái của mã đích.
			"miyano_erp.tbyt.trang_thai.sau_khi_gop",
		],
	},
	# Sinh mã vật tư: Mã nhóm / Mã thương hiệu — kiểm, khóa, và đổi mã vật tư theo khi sửa
	# hoặc gộp danh mục.
	"Item Group": {
		"validate": "miyano_erp.miyano_material_code.events.item_group_validate",
		"on_update": "miyano_erp.miyano_material_code.events.master_on_update",
		# Người phụ trách TBYT đặt tên theo nhóm hàng: đi theo nhóm khi gộp, đổi tên, xoá.
		"before_rename": [
			"miyano_erp.miyano_material_code.events.item_group_before_rename",
			"miyano_erp.tbyt.doctype.tbyt_item_group_owner.tbyt_item_group_owner.truoc_khi_doi_ten_nhom",
		],
		"after_rename": [
			"miyano_erp.miyano_material_code.events.master_after_rename",
			"miyano_erp.tbyt.doctype.tbyt_item_group_owner.tbyt_item_group_owner.sau_khi_doi_ten_nhom",
		],
		"on_trash": "miyano_erp.tbyt.doctype.tbyt_item_group_owner.tbyt_item_group_owner.khi_xoa_nhom",
	},
	"Brand": {
		"validate": "miyano_erp.miyano_material_code.events.brand_validate",
		"on_update": "miyano_erp.miyano_material_code.events.master_on_update",
		"before_rename": "miyano_erp.miyano_material_code.events.brand_before_rename",
		"after_rename": "miyano_erp.miyano_material_code.events.master_after_rename",
	},
	# Sinh mã vật tư: cảnh báo trùng mã hàng của nhà sản xuất.
	"Item Manufacturer": {
		# TBYT: ERPNext ghi mã hãng mặc định thẳng lên Item ngay trong `validate`, `on_trash`; nhớ mã
		# cũ trước đó để xét chuyển trạng thái kiểm soát.
		"before_validate": "miyano_erp.tbyt.trang_thai.nho_ma_hang",
		"validate": "miyano_erp.miyano_material_code.events.item_manufacturer_validate",
		"on_update": "miyano_erp.tbyt.trang_thai.xet_ma_hang",
		"on_trash": "miyano_erp.tbyt.trang_thai.xet_ma_hang_khi_xoa",
	},
	# Sinh mã vật tư: ở chế độ quy tắc, `Item.item_code` không bắt nhập.
	"Stock Settings": {
		"validate": "miyano_erp.miyano_material_code.events.stock_settings_validate",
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
		"before_validate": [
			# Hợp đồng: phiếu nhập lấy hợp đồng của đơn mua; nhập trực tiếp thì bắt buộc chọn.
			"miyano_erp.contract_management.chung_tu.ke_thua_tu_don",
			# TBYT: phiếu mới lấy danh sách chứng từ cần có của các đơn mua (FR-16).
			"miyano_erp.tbyt.nhap_hang.dien_chung_tu_can",
			# TBYT: bản sửa đổi phải kiểm lại, không mang kết quả của phiếu đã huỷ.
			"miyano_erp.tbyt.nhap_hang.bo_ket_qua_phieu_cu",
		],
		"validate": [
			# TBYT: tệp chứng từ phải riêng tư, không đính được tệp riêng của người khác.
			"miyano_erp.tbyt.nhap_hang.kiem_tep_chung_tu",
			# TBYT: báo serial, lô, mã, chứng từ còn thiếu hoặc lệch (FR-16).
			"miyano_erp.tbyt.nhap_hang.canh_bao_phieu",
		],
		"before_submit": [
			# TBYT: phải đứng đầu, thiếu serial, lô, hạn dùng thì không duyệt được.
			"miyano_erp.tbyt.nhap_hang.chan_khi_duyet",
			"miyano_erp.warehouse_operations.vitri.phieu_nhap.chan_lo_go_tay_khi_duyet",
		],
		"on_submit": "miyano_erp.tbyt.nhap_hang.ghi_ket_qua",
		# Thay cho dòng "Batch Entry" từng chèn vào `ignore_linked_doctypes` trong
		# `PurchaseReceipt.on_cancel` của bản erpnext đã sửa.
		"on_cancel": "miyano_erp.warehouse_operations.overrides.purchase_receipt.bo_qua_batch_entry_khi_huy",
	},
	# Hóa đơn điện tử (mục E1.1): chặn hủy hóa đơn bán khi hóa đơn đã (hoặc có
	# thể đã) tiêu số thật; bản nháp chưa phát hành thì không được khóa việc hủy.
	"Sales Invoice": {
		# Hợp đồng: kế thừa hợp đồng từ đơn bán, kiểm tra, cập nhật số liệu tài chính.
		"before_validate": [
			"miyano_erp.contract_management.chung_tu.ke_thua_tu_don",
			# TBYT: dòng RUO chỉ có trên bản in (FR-20), gỡ trước khi ghi.
			"miyano_erp.tbyt.in_an.bo_dong_ruo",
		],
		"before_print": "miyano_erp.tbyt.in_an.them_dong_ruo",
		"validate": [
			# RBAC H2 (xem khối "Quotation" ở trên).
			"miyano_erp.access.pricing_guard.validate",
			"miyano_erp.contract_management.chung_tu.kiem_tra_tren_hoa_don",
		],
		"on_submit": "miyano_erp.contract_management.tai_chinh.tu_hoa_don",
		"before_update_after_submit": "miyano_erp.tbyt.in_an.bo_dong_ruo",
		"before_cancel": [
			"miyano_erp.miyano_einvoice.builder.before_sales_invoice_cancel",
			"miyano_erp.tbyt.in_an.bo_dong_ruo",
		],
		"on_cancel": [
			"miyano_erp.miyano_einvoice.builder.on_sales_invoice_cancel",
			"miyano_erp.contract_management.tai_chinh.tu_hoa_don",
		],
	},
	"Purchase Invoice": {
		"before_validate": "miyano_erp.contract_management.chung_tu.ke_thua_tu_don",
		"validate": [
			# RBAC H2 (xem khối "Quotation" ở trên).
			"miyano_erp.access.pricing_guard.validate",
			"miyano_erp.contract_management.chung_tu.kiem_tra_tren_hoa_don",
		],
		# Email "gửi ngay khi duyệt hóa đơn mua đến hạn" đang TẮT trên site chính (từ
		# 03/12/2026) nên `hoa_don_mua_den_han.gui_ngay_khi_duyet` không được nối; báo cáo đầu
		# ngày vẫn chạy.
		# Mua bán: chặn duyệt khi thiếu số/ngày hóa đơn NCC, file hóa đơn, điều khoản thanh toán.
		"before_submit": "miyano_erp.miyano_buying_selling.chung_tu.chan_duyet_hoa_don_mua_thieu_chung_tu",
		"on_submit": "miyano_erp.contract_management.tai_chinh.tu_hoa_don",
		"on_cancel": "miyano_erp.contract_management.tai_chinh.tu_hoa_don",
	},
	"Payment Entry": {
		# RBAC H3 — chỉ dùng Bank Account đã duyệt (`miyano_erp/access/bank_account_guard.py`;
		# cờ `mvl_rbac_enabled`).
		"validate": ["miyano_erp.access.bank_account_guard.validate"],
		"on_submit": "miyano_erp.contract_management.tai_chinh.tu_thanh_toan",
		"on_cancel": "miyano_erp.contract_management.tai_chinh.tu_thanh_toan",
	},
	# Hợp đồng — trước đây là Server Script trong database của site gốc. Thứ tự các hàm
	# `validate` là thứ tự Frappe chạy các script gốc; đổi thứ tự là đổi thông báo lỗi người
	# dùng thấy đầu tiên. `miyano_erp/contract_management/tests` khoá việc này.
	"Contract": {
		"autoname": "miyano_erp.contract_management.hop_dong.dat_ten",
		"before_insert": "miyano_erp.contract_management.hop_dong.truoc_khi_tao",
		# Trên site chính, hai script "Gắn thỏa thuận khung" và "Kiểm tra khi lưu" đang TẮT
		# (từ 18/11/2026) nên `hop_dong.gan_thoa_thuan_khung` / `kiem_tra_khi_luu` không được nối.
		"validate": "miyano_erp.contract_management.hop_dong.quyen_sua_theo_nhom",
	},
	"Blanket Order": {
		"validate": "miyano_erp.contract_management.thoa_thuan_khung.kiem_tra_hop_dong",
		"on_submit": "miyano_erp.contract_management.thoa_thuan_khung.duyet_gan_vao_hop_dong",
		"on_cancel": "miyano_erp.contract_management.thoa_thuan_khung.huy_go_khoi_hop_dong",
		"before_update_after_submit": "miyano_erp.contract_management.thoa_thuan_khung.kiem_soat_dieu_chinh_sau_duyet",
	},
	"Purchase Order": {
		# TBYT: chạy cả khi đơn được chèn với `ignore_validate` (tạo hàng loạt, Kế hoạch sản xuất).
		"before_insert": "miyano_erp.tbyt.don_hang.kiem_don_moi",
		# "Bắt buộc trên Purchase Order" đang TẮT trên site chính (từ 04/11/2026): đơn mua
		# không bắt buộc hợp đồng, không tự áp giá khung. Đơn bán vẫn bật.
		# Mua bán: dòng sinh từ Yêu cầu mua lấy đơn giá theo bảng giá mua.
		"before_validate": "miyano_erp.miyano_buying_selling.gia_mua.po_tra_gia_theo_bang_gia",
		# Thứ tự `validate` là thứ tự Frappe chạy các Server Script gốc (sửa sau chạy trước):
		# chặn trùng (05/11 17:55) → giá gồm VAT (05/11 15:54) → hai script hợp đồng (25/10).
		"validate": [
			# RBAC H2 (xem khối "Quotation" ở trên).
			"miyano_erp.access.pricing_guard.validate",
			"miyano_erp.miyano_buying_selling.don_mua.chan_trung_tu_yeu_cau_vat_tu",
			"miyano_erp.miyano_buying_selling.don_mua.tinh_gia_gom_vat",
			"miyano_erp.contract_management.chung_tu.khoa_gia_khung_tren_don",
			"miyano_erp.contract_management.chung_tu.kiem_tra_tren_don",
			# TBYT: chặn mặt hàng chưa đủ điều kiện mua (FR-15) — sau các luật có sẵn.
			"miyano_erp.tbyt.don_hang.kiem_tra_don",
			# TBYT: tệp chứng từ cần có, như trên Purchase Receipt.
			"miyano_erp.tbyt.nhap_hang.kiem_tep_chung_tu",
		],
		# TBYT: nhật ký cảnh báo khi lưu, khi duyệt (FR-14).
		"on_update": "miyano_erp.tbyt.don_hang.ghi_nhat_ky",
		"before_submit": "miyano_erp.miyano_buying_selling.don_mua.tinh_gia_gom_vat",
		"before_update_after_submit": [
			"miyano_erp.miyano_buying_selling.don_mua.ghi_nhan_ncc_phan_hoi",
			"miyano_erp.miyano_buying_selling.don_mua.tinh_gia_gom_vat",
		],
	},
	# TBYT: "Update Items" trên PO, SO đã duyệt chèn thẳng dòng con, không qua `validate` của đơn.
	"Purchase Order Item": {
		"before_insert": "miyano_erp.tbyt.don_hang.kiem_dong_them_sau_duyet",
	},
	"Sales Order Item": {
		"before_insert": "miyano_erp.tbyt.don_hang.kiem_dong_them_sau_duyet",
	},
	# Mua bán: yêu cầu mua sinh từ đơn bán không mang giá bán sang.
	"Material Request": {
		"before_validate": "miyano_erp.miyano_buying_selling.gia_mua.mr_bo_gia_ban_tu_don_ban",
	},
	"Sales Order": {
		# TBYT: chạy cả khi đơn được chèn với `ignore_validate` (tạo hàng loạt từ báo giá).
		"before_insert": "miyano_erp.tbyt.don_hang.kiem_don_moi",
		"before_validate": "miyano_erp.contract_management.chung_tu.bat_buoc_tren_don",
		"validate": [
			# RBAC H2 (xem khối "Quotation" ở trên).
			"miyano_erp.access.pricing_guard.validate",
			"miyano_erp.contract_management.chung_tu.khoa_gia_khung_tren_don",
			"miyano_erp.contract_management.chung_tu.kiem_tra_tren_don",
			# TBYT: chặn mặt hàng chưa đủ điều kiện bán (FR-15) — sau các luật có sẵn.
			"miyano_erp.tbyt.don_hang.kiem_tra_don",
		],
		# TBYT: nhật ký cảnh báo khi lưu, khi duyệt (FR-14).
		"on_update": "miyano_erp.tbyt.don_hang.ghi_nhat_ky",
		# Mua bán: hủy bằng nút Cancel chuẩn thì trạng thái workflow cũng về "Đã hủy".
		"on_cancel": "miyano_erp.miyano_buying_selling.chung_tu.dong_bo_workflow_don_ban_khi_huy",
	},
	"Delivery Note": {
		# Hợp đồng: phiếu xuất lấy hợp đồng của đơn bán; xuất trực tiếp thì bắt buộc chọn.
		"before_validate": [
			"miyano_erp.contract_management.chung_tu.ke_thua_tu_don",
			# TBYT: như trên Sales Invoice.
			"miyano_erp.tbyt.in_an.bo_dong_ruo",
		],
		"before_print": "miyano_erp.tbyt.in_an.them_dong_ruo",
		"before_update_after_submit": "miyano_erp.tbyt.in_an.bo_dong_ruo",
		# Warehouse Operations: lấy hàng theo vị trí.
		"validate": "miyano_erp.warehouse_operations.vitri.lay_hang.kiem_phan_bo_khi_luu",
		"before_submit": "miyano_erp.warehouse_operations.vitri.lay_hang.chan_duyet_chua_lay",
		"on_submit": "miyano_erp.warehouse_operations.vitri.lay_hang.ghi_cot_vi_tri_khi_duyet",
		# Hóa đơn điện tử: 3.0 chỉ còn bảo vệ phiếu giao của các hóa đơn lập theo bản 2.0.
		"before_cancel": [
			"miyano_erp.miyano_einvoice.builder.before_delivery_note_cancel",
			"miyano_erp.tbyt.in_an.bo_dong_ruo",
		],
		"on_cancel": "miyano_erp.miyano_einvoice.builder.on_delivery_note_cancel",
	},
	# Miyano Core: không gửi thư tới địa chỉ đã ngừng nhận, và thư trả về (bounce) đánh dấu
	# địa chỉ đó ngừng nhận — chặn vòng lặp thư trả về. Trước đây là hai Server Script trên
	# site, rồi `erpnext/utilities/email_guard.py` của bản đã sửa.
	"Email Queue": {
		"before_insert": "miyano_erp.miyano_core.email_guard.block_unsubscribed_recipients",
	},
	"Communication": {
		"before_insert": "miyano_erp.miyano_core.email_guard.handle_bounce",
	},
	# HĐĐT đầu vào: file XML đính kèm thư của hộp hóa đơn → xếp việc nền đọc và kiểm tra. Chạy với mọi
	# file của hệ thống nên hàm thoát ngay khi không phải XML của một thư; tắt trong Cài đặt thì không làm gì.
	"File": {
		"after_insert": "miyano_erp.miyano_einvoice.dau_vao.nhan.khi_them_tep",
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
		"0/15 * * * *": [
			# Jira: kéo trạng thái issue về các chứng từ đã tạo issue.
			"miyano_erp.miyano_jira.jira_issue.sync_jira_statuses",
			# Jira: kéo issue (tạo/sửa trên Jira) về mục Jira Issue.
			"miyano_erp.miyano_jira.jira_sync.sync_jira_issues",
		],
		# HĐĐT: quét các hóa đơn còn chờ Cơ quan Thuế (mục E8).
		"0/20 * * * *": [
			"miyano_erp.miyano_einvoice.tax_status.poll_pending_tax_status",
		],
		# HĐĐT đầu vào: lấy XML bằng mã tra cứu MISA trong thư. Lệch 5 phút so với lượt kéo thư.
		"5-59/10 * * * *": [
			"miyano_erp.miyano_einvoice.dau_vao.tra_cuu.tai_xml_con_thieu",
		],
		# Đối chiếu công nợ: nhắc hạn phản hồi lúc 08:00.
		"0 8 * * *": [
			"miyano_erp.miyano_debt_reconciliation.tasks.send_due_reminders",
			# TBYT: việc chờ người duyệt, yêu cầu NCC quá hạn phản hồi (chỉ ngày làm việc).
			"miyano_erp.tbyt.thu_hang_ngay.gui_hang_ngay",
		],
		# Hành chính: `bao_cao_dinh_ky.nhac_bao_cao_dinh_ky` (nhắc nộp báo cáo định kỳ về lao động và
		# ATVSLĐ, lịch gốc "0 8 * * 1-5") CHƯA được nối. Trên site chính Server Script này lỗi ngay
		# ở dòng tách bộ giá trị `ngay, thang, cong_nam = bc["han"]` (sandbox của Frappe không hỗ
		# trợ) nên chưa từng tạo việc hay gửi email nào; nối vào là bật một việc mới. Chờ quyết
		# định — xem docs/miyano_office/LUU_Y_QUAN_TRONG.md.
		# Thông báo chuỗi cung ứng: nhắc theo ngày. Cron chạy MỖI GIỜ, hàm tự so với "Giờ
		# chạy hằng ngày" trong Cài đặt thông báo — đổi giờ nhắc là việc của nghiệp vụ trên
		# giao diện, không phải sửa file này rồi deploy.
		"0 * * * *": [
			"miyano_erp.supply_notification.reminders.run_hourly",
		],
		# TBYT: tra VIMDA cho mặt hàng mới, khi TBYT Settings bật; lượt tự dừng lúc 17:30.
		"0 8-17 * * 1-5": ["miyano_erp.tbyt.tac_vu_vimda.tra_hang_moi"],
		# TBYT: mỗi đêm tra lại các số đến hạn 30 ngày; lượt tự dừng lúc 06:00.
		"0 22 * * *": ["miyano_erp.tbyt.tac_vu_vimda.tra_lai_dinh_ky"],
		# Hợp đồng: đúng lịch của các Server Script gốc (giờ máy chủ).
		"30 1 * * *": ["miyano_erp.contract_management.tai_chinh.tinh_lai_hang_dem"],
		"0 7 * * *": ["miyano_erp.contract_management.nhac_viec.nhac_het_han"],
		"10 7 * * *": ["miyano_erp.contract_management.nhac_viec.canh_bao_khung"],
		"15 7 * * *": ["miyano_erp.contract_management.nhac_viec.nhac_ky_thanh_toan"],
		# HĐĐT đầu vào: kiểm tra lại hóa đơn chưa xử lý, báo thư hôm qua không có XML đọc được.
		"30 7 * * *": ["miyano_erp.miyano_einvoice.dau_vao.nhan.viec_buoi_sang"],
		# Mua bán: báo cáo đầu ngày các hóa đơn mua đến hạn, từ thứ Hai đến thứ Bảy.
		"0 7 * * 1-6": ["miyano_erp.miyano_buying_selling.hoa_don_mua_den_han.bao_cao_dau_ngay"],
		# Cảnh báo hạn dùng: email + chuông về lô sắp hết hạn, 7h00 thứ Hai và thứ Năm.
		"0 7 * * 1,4": ["miyano_erp.expiry_alert.lo_sap_het_han.gui_canh_bao"],
		# Mua bán: `don_mua.nhac_ncc_chua_phan_hoi` (nhắc khi NCC chưa phản hồi email PO sau 2 giờ
		# làm việc, lịch gốc "*/15 8-17 * * 1-5") CHƯA được nối. Trên site chính Server Script này
		# lỗi ở câu `str.format` nên chưa từng nhắc được ai; nối vào là bật một việc mới: lần
		# chạy đầu sẽ nhắc mọi đơn mua đã gửi email từ 09/11/2026 mà NCC chưa trả lời. Chờ quyết
		# định — xem docs/miyano_buying_selling/LUU_Y_QUAN_TRONG.md.
	},
	# Đối chiếu công nợ: sinh biên bản đầu tháng, trong khung giờ Cài đặt chọn.
	"hourly": [
		"miyano_erp.miyano_debt_reconciliation.tasks.hourly",
		# Đối chiếu công nợ: tự duyệt và gửi biên bản, khi Cài đặt bật (mặc định tắt).
		"miyano_erp.miyano_debt_reconciliation.tasks.auto_submit",
		# Helpdesk: cập nhật thời gian xử lý của các phiếu hỗ trợ đang mở.
		"miyano_erp.miyano_helpdesk.ticket.dem_thoi_gian_moi_gio",
	],
	"daily": [
		# TBYT: đồng bộ hiệu lực chứng từ hồ sơ pháp lý theo ngày hết hạn.
		"miyano_erp.tbyt.expiry.update_document_status",
		# TBYT: kích hoạt kiểm soát khi đến Ngày chạy, tính lại cờ mua bán (cờ tay hết hạn).
		"miyano_erp.tbyt.co_mua_ban.tac_vu_hang_dem",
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
	# Sinh mã vật tư: bật JS của module khi chính miyano_erp chạy quy tắc.
	"miyano_erp.miyano_material_code.events.bootinfo",
	# Miyano Core: logo navbar Desk. Phải ở đây: `boot_session` chạy trước chỗ Frappe gán logo.
	"miyano_erp.miyano_core.branding.set_desk_logo",
	# Tên, viết tắt công ty mặc định của site cho JS form Item (đồ dùng văn phòng).
	"miyano_erp.miyano_core.cong_ty.bootinfo",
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
	# Miyano Core: bản vá địa chỉ chứng từ bán (test Lấy hàng PDA của Warehouse Operations cần).
	"miyano_erp.miyano_core.core_patches.apply",
	# Mã vật tư V1.7: luồng mua hàng lõi đọc NCC mặc định ở Supplier Items.
	"miyano_erp.miyano_material_code.core_patches.apply",
	# TBYT: báo giá, phiếu nhập, phiếu giao, hoá đơn không bị chặn vì cờ mua bán do kiểm soát tắt.
	"miyano_erp.tbyt.core_patches.apply",
]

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
	# Mua bán: hai API trước đây là Server Script, gọi bằng tên trần (`/api/method/<tên>`).
	# Giữ nguyên tên để form và mọi nơi đang gọi không phải đổi.
	"get_item_buying_rate": "miyano_erp.miyano_buying_selling.gia_mua.get_item_buying_rate",
	"miyano_mr_po_status": "miyano_erp.miyano_buying_selling.don_mua.miyano_mr_po_status",
	# Cảnh báo hạn dùng: thẻ số "Lô hàng sắp hết hạn" gọi API này bằng tên trần.
	"miyano_hsd_count_lo_sap_het_han": "miyano_erp.expiry_alert.lo_sap_het_han.miyano_hsd_count_lo_sap_het_han",
}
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
	# Miyano Core: nhóm "Hóa đơn điện tử" trên Connections của hóa đơn bán — trước đây sửa
	# thẳng `sales_invoice_dashboard.py` của erpnext.
	"Sales Invoice": "miyano_erp.miyano_core.dashboards.sales_invoice",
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
# Các bản ghi chỉ thêm của TBYT cũng vậy: không ai xoá được chúng, nên thiếu dòng này thì mặt
# hàng, đơn hàng, người dùng từng có lịch sử sẽ không bao giờ xoá được.
ignore_links_on_delete = [
	"Fast EInvoice Log",
	"TBYT Classification",
	"TBYT VIMDA Check",
	"TBYT VIMDA File",
	"TBYT Manual Flag",
	"TBYT Status Log",
	"TBYT Alert Log",
	"TBYT Receipt Check",
	# Yêu cầu NCC bổ sung cũng là vết: hệ thống tự tạo khi mặt hàng thiếu số.
	"TBYT Supplier Request",
]

# Request Events
# ----------------
# before_request = ["miyano_erp.utils.before_request"]
# after_request = ["miyano_erp.utils.after_request"]
# RBAC: áp các bản vá lõi (`miyano_erp/access/core_patches.py`) trước khi request / job chạy code
# ERPNext — cờ bút toán hệ thống và kiểm giá H2 trong "Update Items". Chạy lại không sao.
before_request = [
	"miyano_erp.access.core_patches.apply",
	# Miyano Core: giữ chuỗi địa chỉ chứng từ đang có khi lấy lại thông tin đối tác
	# (`miyano_erp/miyano_core/core_patches.py`).
	"miyano_erp.miyano_core.core_patches.apply",
	# Mã vật tư V1.7 (`miyano_erp/miyano_material_code/core_patches.py`): PO, Yêu cầu vật tư, Kế
	# hoạch sản xuất, báo cáo so sánh báo giá đọc NCC mặc định ở dòng tích của Supplier Items.
	"miyano_erp.miyano_material_code.core_patches.apply",
	# TBYT: chỉ PO, SO bị chặn vì cờ mua bán do kiểm soát tắt (`miyano_erp/tbyt/core_patches.py`).
	"miyano_erp.tbyt.core_patches.apply",
]
# Miyano Core: chèn nút "Về ERP" vào trang Raven toàn trang (/raven/...). Trang Raven không
# nạp JS của Desk; chèn ở đây thì không phải sửa / build lại app Raven.
after_request = ["miyano_erp.miyano_core.raven.add_back_to_erp_button"]

# Job Events
# ----------
# before_job = ["miyano_erp.utils.before_job"]
# after_job = ["miyano_erp.utils.after_job"]
before_job = [
	"miyano_erp.access.core_patches.apply",
	"miyano_erp.miyano_core.core_patches.apply",
	"miyano_erp.miyano_material_code.core_patches.apply",
	"miyano_erp.tbyt.core_patches.apply",
]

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
