// Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

frappe.query_reports["Ho So NCC TBYT"] = {
	filters: [
		{
			fieldname: "chua_cam_ket",
			label: __("No signed commitment"),
			fieldtype: "Check",
		},
		{
			fieldname: "cbmb_khong_dat",
			label: __("CBMB not met"),
			fieldtype: "Check",
		},
	],
	// Cột chữ là giá trị người dùng nhập: bảng của Frappe chèn thẳng vào HTML.
	formatter(value, row, column, data, default_formatter) {
		if (column.fieldtype === "Data") value = frappe.utils.escape_html(value);
		return default_formatter(value, row, column, data);
	},
};
