// Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

frappe.query_reports["Báo giá chưa chốt"] = frappe.query_reports["Báo giá chưa chốt"] || {};
// Công ty mặc định của người dùng / site, không cố định trong bộ lọc
frappe.query_reports["Báo giá chưa chốt"].onload = function (report) {
	if (!report.get_filter_value("company")) {
		return report.set_filter_value("company", frappe.defaults.get_user_default("Company"));
	}
};
