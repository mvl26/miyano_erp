// Copyright (c) 2026, Công ty TNHH Miyano Việt Nam
// For license information, please see license.txt

// ---- Client Script gốc: Mạng nội bộ - mở bài trên giao diện web (Intranet Post, Form) ----
// Thân script là Client Script gốc (KIT_04 V1.2, 07/12/2026; sửa lần cuối 2026-10-25 13:05), chỉ định dạng
// lại bằng prettier: cây cú pháp giống hệt bản trong tests/goc/client_scripts.json.
frappe.ui.form.on("Intranet Post", {
	refresh(frm) {
		if (frm.is_new()) return;
		const url = "/mang-noi-bo?p=" + encodeURIComponent(frm.doc.name);
		frm.add_custom_button(__("Xem trên Mạng nội bộ"), () => window.open(url, "_self"));
		// Nhân viên thường (bấm từ thông báo) được chuyển thẳng sang giao diện Mạng nội bộ
		if (!frappe.user.has_role("System Manager") && !frappe.user.has_role("HR Manager")) {
			window.location.href = url;
		}
	},
});
