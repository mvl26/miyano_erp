// Copyright (c) 2026, Công ty TNHH Miyano Việt Nam
//
// Cài đặt thông báo: nhắc rõ khi đang bật Chế độ thử, vì đó là trạng thái dễ
// quên nhất — thư nội bộ vẫn chạy nên nhìn bề ngoài mọi thứ vẫn "bình thường",
// trong khi NCC và khách không nhận được gì.

frappe.ui.form.on("Supply Notification Settings", {
	refresh(frm) {
		frm.dashboard.clear_headline();

		if (frm.doc.test_mode) {
			frm.dashboard.set_headline(
				__(
					"Test Mode is on: all emails are redirected to {0}. Partners receive nothing.",
					[frappe.utils.escape_html(frm.doc.test_email || "")]
				),
				"orange"
			);
		} else if (!frm.doc.enabled) {
			frm.dashboard.set_headline(
				__("The notification feature is turned off entirely."),
				"red"
			);
		}

		frm.add_custom_button(__("Open Dispatch Log"), () =>
			frappe.set_route("List", "Supply Notification Dispatch Log")
		);
		frm.add_custom_button(__("Notification Point List"), () =>
			frappe.set_route("List", "Supply Notification Point")
		);
	},
});
