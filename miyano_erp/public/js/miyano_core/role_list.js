// Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

// Danh sách Role: Role là translated_doctype của Frappe (ô Link, trình sửa vai trò trên User / Role
// Profile, Role Permission Manager đều qua __()), nhưng cột tên trên danh sách thì không, nên vai trò
// đặt tên tiếng Việt (Duyệt hợp đồng khung, Kế toán HĐĐT, Quản trị thông báo...) hiện nguyên cho người
// dùng en/ja. Formatter cột tên: __(tên) cho mọi ngôn ngữ (tiếng Anh ở en.csv, tiếng Nhật ở ja.po; vai
// trò chuẩn có bản Việt trong vi.po, ví dụ Leave Approver -> "Người duyệt nghỉ phép"; vai trò tên tiếng
// Việt không có bản vi nên giữ nguyên). Gộp vào listview_settings sẵn có của app khác, không ghi đè.
(() => {
	const cai_dat = (frappe.listview_settings["Role"] = frappe.listview_settings["Role"] || {});
	const formatters = (cai_dat.formatters = cai_dat.formatters || {});
	if (formatters.name && formatters.name.miyano_dich) return;
	const goc = formatters.name;
	formatters.name = (value, df, doc) => {
		const v = goc ? goc(value, df, doc) : value;
		return typeof v === "string" ? __(v) : v;
	};
	formatters.name.miyano_dich = true;
})();
