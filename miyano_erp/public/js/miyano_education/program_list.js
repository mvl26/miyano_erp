// ---- Client Script gốc: Program - Mac dinh chuong trinh dang bat ----
frappe.listview_settings["Program"] = frappe.listview_settings["Program"] || {};
// Mặc định chỉ hiển thị các chương trình đang bật (disabled = 0).
// Chỉ áp dụng khi người dùng chưa có bộ lọc nào và không mở trang từ liên kết có sẵn bộ lọc.
frappe.listview_settings["Program"].onload = function (listview) {
	const has_route_filters = frappe.route_options && Object.keys(frappe.route_options).length;
	if (has_route_filters) return;
	if (listview.filter_area.get().length) return;
	listview.filter_area.add([["Program", "disabled", "=", 0]]);
};
