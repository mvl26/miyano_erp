// Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

frappe.query_reports["Yeu Cau NCC Bo Sung"] = {
	filters: [
		{
			fieldname: "trang_thai",
			label: __("Status", null, "TBYT Supplier Request"),
			fieldtype: "Select",
			options: ["", "Nháp", "Đã gửi", "Đã phản hồi", "Đóng", "Hủy"],
		},
		{
			fieldname: "supplier",
			label: __("Supplier"),
			fieldtype: "Link",
			options: "Supplier",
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
