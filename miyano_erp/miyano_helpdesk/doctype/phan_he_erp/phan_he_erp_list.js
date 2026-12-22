// Tên bản ghi gieo sẵn là chữ tiếng Việt (dữ liệu): danh sách hiện qua __(), bản dịch ở
// translations/en.csv và locale/ja.po. Trường Link trỏ tới DocType này do Frappe tự dịch
// (DocType bật translated_doctype).
frappe.listview_settings["Phan He ERP"] = {
	formatters: {
		ten_phan_he: (value) => __(value),
		mo_ta: (value) => frappe.utils.escape_html(__(value)),
		name: (value) => frappe.utils.escape_html(__(value)),
	},
};
