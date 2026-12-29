// Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

frappe.query_reports["Mat Hang Theo Trang Thai TBYT"] = {
	filters: [
		{
			fieldname: "trang_thai",
			label: __("Control Status"),
			fieldtype: "Select",
			options: [
				"",
				"Chưa phân loại",
				"Không phải TBYT",
				"TBYT, chờ tra VIMDA",
				"TBYT, chờ NCC bổ sung",
				"Đủ điều kiện",
				"Tạm ngưng",
			],
		},
		{
			fieldname: "item_group",
			label: __("Item Group", null, "miyano_erp"),
			fieldtype: "Link",
			options: "Item Group",
		},
		{
			fieldname: "qua_30_ngay",
			label: __("Not checked for over 30 days"),
			fieldtype: "Check",
		},
		{
			fieldname: "can_duyet_lai",
			label: __("Needs Re-approval"),
			fieldtype: "Check",
		},
		{
			fieldname: "co_tay_sap_het",
			label: __("Manual flag expiring within 30 days"),
			fieldtype: "Check",
		},
	],
	// Cột chữ là giá trị người dùng nhập: bảng của Frappe chèn thẳng vào HTML.
	formatter(value, row, column, data, default_formatter) {
		if (column.fieldtype === "Data") value = frappe.utils.escape_html(value);
		return default_formatter(value, row, column, data);
	},
};
