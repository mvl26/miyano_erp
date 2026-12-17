// Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

frappe.query_reports["Tinh Trang Ho So TBYT"] = {
	filters: [
		{
			fieldname: "phan_loai",
			label: __("Classification"),
			fieldtype: "Select",
			options: "\nA\nB\nC\nD",
		},
		{
			fieldname: "chu_so_huu",
			label: __("Owner"),
			fieldtype: "Link",
			options: "Manufacturer",
		},
		{
			fieldname: "item_group",
			label: __("Item Group", null, "miyano_erp"),
			fieldtype: "Link",
			options: "Item Group",
		},
		{
			fieldname: "chi_hien_thieu",
			label: __("Show Incomplete Only"),
			fieldtype: "Check",
			default: 1,
		},
	],
};
