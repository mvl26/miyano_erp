// ---- Client Script gốc: Student Group - Mac dinh nhom da bat ----
frappe.listview_settings["Student Group"] = frappe.listview_settings["Student Group"] || {};
// Mặc định chỉ hiển thị các nhóm học viên đã bật (disabled = 0).
// Chỉ áp dụng khi người dùng chưa có bộ lọc nào và không mở trang từ liên kết có sẵn bộ lọc.
frappe.listview_settings["Student Group"].onload = function (listview) {
	const has_route_filters = frappe.route_options && Object.keys(frappe.route_options).length;
	if (has_route_filters) return;
	if (listview.filter_area.get().length) return;
	listview.filter_area.add([["Student Group", "disabled", "=", 0]]);
};
