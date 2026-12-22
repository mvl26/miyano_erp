// Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

// Nút chuyển chế độ xem (view switcher) trên trang Report Builder đã lưu, ví dụ
// /app/sales-invoice/view/report/Chi tiết bán hàng theo mặt hàng: Frappe v16
// `frappe.views.ListViewSelect.get_page_name()` trả `to_title_case(tên báo cáo)` KHÔNG qua __(),
// nên nút hiện "Chi Tiết Bán Hàng Theo Mặt Hàng" ở mọi ngôn ngữ (tiêu đề trang thì đã dịch).
// Ghi đè (không sửa lõi): mọi người dùng thấy bản dịch tên báo cáo nếu có (en.csv / ja.po / vi.po,
// ví dụ Serial No Status -> "Trạng thái số sê-ri" cho người dùng tiếng Việt, khớp tiêu đề trang),
// không có bản dịch thì như cũ (to_title_case).
// Sửa ở prototype nên áp cho mọi đường Frappe gọi (make_switcher, refresh_trigger ->
// set_trigger_content) và lớp con TreeViewSelect. Nạp qua app_include_js, sau list.bundle.js.
(() => {
	const lop = frappe.views && frappe.views.ListViewSelect;
	if (!lop) return;
	const goc = lop.prototype.get_page_name;
	lop.prototype.get_page_name = function () {
		const ten = frappe.get_route().slice(-1)[0] || "";
		const dich = ten ? __(ten) : ten;
		if (dich !== ten) return dich;
		return goc.call(this);
	};
})();
