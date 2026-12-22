// Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

// Khớp thứ tự với `TRANG_THAI` / `CHUA_KHOP` trong phan_bo.py; dòng đầu rỗng = mọi dòng.
const DCMB_TRANG_THAI = [
	"",
	"Khớp",
	"Chưa khớp (mọi loại)",
	"Thiếu đầu vào",
	"Lệch giá",
	"Lệch thuế suất",
	"Lệch ĐVT",
	"Trả hàng",
];

frappe.query_reports["Doi Chieu Mua Vao Ban Ra"] = {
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
			fieldname: "customer",
			label: __("Customer"),
			fieldtype: "Link",
			options: "Customer",
			reqd: 1,
		},
		{
			fieldname: "from_date",
			label: __("From Date (Output Invoice)"),
			fieldtype: "Date",
			default: frappe.datetime.month_start(),
			reqd: 1,
		},
		{
			fieldname: "to_date",
			label: __("To Date (Output Invoice)"),
			fieldtype: "Date",
			default: frappe.datetime.month_end(),
			reqd: 1,
		},
		{
			fieldname: "supplier",
			label: __("Supplier", null, "short"),
			fieldtype: "Link",
			options: "Supplier",
		},
		{
			fieldname: "trang_thai",
			label: __("Status"),
			fieldtype: "Select",
			options: DCMB_TRANG_THAI.join("\n"),
		},
		{
			fieldname: "ty_le_hd",
			label: __("Contract Price Ratio"),
			fieldtype: "Float",
			precision: 4,
			default: 1.01,
		},
	],

	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (!data) return value;
		if (data.la_tong) return `<b>${value}</b>`;
		const lech = column.fieldname === "trang_thai" && data.trang_thai !== "Khớp";
		const am = typeof data[column.fieldname] === "number" && data[column.fieldname] < 0;
		return lech || am ? `<span style="color: var(--red-600)">${value}</span>` : value;
	},

	onload(report) {
		report.page.add_inner_button(__("Export to Excel (Template)"), () => {
			const filters = report.get_values();
			if (!filters) return;
			const url =
				"/api/method/miyano_erp.miyano_debt_reconciliation.report.doi_chieu_mua_vao_ban_ra.xuat_excel.xuat?filters=" +
				encodeURIComponent(JSON.stringify(filters));
			window.open(frappe.urllib.get_full_url(url));
		});
	},
};
