// Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

frappe.query_reports["Yeu Cau NCC Bo Sung"] = {
	filters: [
		{
			fieldname: "trang_thai",
			label: __("Status", null, "TBYT Supplier Request"),
			fieldtype: "Select",
			options: [
				"",
				{ value: "Nháp", label: __("Nháp", null, "TBYT Supplier Request") },
				{ value: "Đã gửi", label: __("Đã gửi", null, "TBYT Supplier Request") },
				{ value: "Đã phản hồi", label: __("Đã phản hồi", null, "TBYT Supplier Request") },
				{ value: "Đóng", label: __("Đóng", null, "TBYT Supplier Request") },
				{ value: "Hủy", label: __("Hủy", null, "TBYT Supplier Request") },
			],
		},
		{
			fieldname: "supplier",
			label: __("Supplier"),
			fieldtype: "Data",
		},
		{
			fieldname: "qua_han",
			label: __("Overdue Only"),
			fieldtype: "Check",
		},
	],
	// Cột chữ là giá trị người dùng nhập: bảng của Frappe chèn thẳng vào HTML.
	formatter(value, row, column, data, default_formatter) {
		if (column.fieldtype === "Data") value = frappe.utils.escape_html(value);
		return default_formatter(value, row, column, data);
	},
};
