// Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

frappe.query_reports["San Sang Ngay Chay TBYT"] = {
	filters: [
		{
			fieldname: "phan",
			label: __("Readiness Group"),
			fieldtype: "Select",
			options: [
				{ value: "", label: "" },
				{ value: "a", label: __("(a) Open orders") },
				{ value: "b", label: __("(b) Transactions in the last 6 months") },
				{ value: "c", label: __("(c) Other items") },
				{ value: "serial_lo", label: __("Serial or batch not enabled") },
			],
		},
	],
	// Cột chữ là giá trị người dùng nhập: bảng của Frappe chèn thẳng vào HTML.
	formatter(value, row, column, data, default_formatter) {
		if (column.fieldtype === "Data") value = frappe.utils.escape_html(value);
		return default_formatter(value, row, column, data);
	},
};
