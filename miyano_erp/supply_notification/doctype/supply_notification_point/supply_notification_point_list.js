// Tên bản ghi gieo sẵn là chữ tiếng Việt (dữ liệu): danh sách hiện qua __(), bản dịch ở
// translations/en.csv và locale/ja.po. Trường Link trỏ tới DocType này do Frappe tự dịch
// (DocType bật translated_doctype).
frappe.listview_settings["Supply Notification Point"] = {
	formatters: {
		title: (value) => __(value),
	},
};
