// Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

frappe.query_reports["Doi Chieu Tong Cong No"] = {
	filters: [
		{
			fieldname: "company",
			label: __("Company"),
			fieldtype: "Link",
			options: "Company",
			default: frappe.defaults.get_user_default("Company"),
			reqd: 1,
		},
		{
			fieldname: "to_date",
			label: __("Period To"),
			fieldtype: "Date",
			default: moment(frappe.datetime.add_months(frappe.datetime.get_today(), -1))
				.endOf("month")
				.format("YYYY-MM-DD"),
			reqd: 1,
		},
		{
			fieldname: "party_type",
			label: __("Party Type"),
			fieldtype: "Select",
			options: [
				{ value: "Supplier", label: __("Supplier (331)") },
				{ value: "Customer", label: __("Customer (131)") },
			],
			default: "Supplier",
			reqd: 1,
		},
	],
	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (data && data.bold) value = `<b>${value}</b>`;
		if (column.fieldname === "difference" && data && data.difference) {
			value = `<span style="color: var(--red-600)">${value}</span>`;
		}
		return value;
	},
};
