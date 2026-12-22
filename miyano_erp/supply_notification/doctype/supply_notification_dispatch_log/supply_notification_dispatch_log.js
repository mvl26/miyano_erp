// Copyright (c) 2026, Công ty TNHH Miyano Việt Nam
//
// Nhật ký gửi: nút "Gửi lại" để nghiệp vụ tự xử lý sau khi sửa dữ liệu (thêm
// email NCC, gắn tài khoản cho nhân viên) mà không cần gọi Dev.
//
// Nút hiện ở MỌI trạng thái, nhưng câu xác nhận khác nhau: dòng `Sent` là thư đã
// đi thành công, gửi lại sẽ tạo thêm một thư nữa — phải nói rõ để không gửi trùng
// do bấm nhầm.

const CONFIRM_BY_STATUS = {
	Failed: __("This email failed to send. Resend it with the current configuration?"),
	Partial: __(
		"The internal email went out, but the party (supplier/customer) has not received it. If you have added the contact email, resend now?"
	),
	Skipped: __(
		"This send was skipped. If you have fixed the cause (see the Skip / Error Reason field), resend?"
	),
	Sent: __(
		"This email WAS sent successfully. Resending will send one more email to the same recipients. Continue?"
	),
};

frappe.ui.form.on("Supply Notification Dispatch Log", {
	refresh(frm) {
		if (frm.is_new()) return;

		const message = CONFIRM_BY_STATUS[frm.doc.status] || CONFIRM_BY_STATUS.Sent;

		const button = frm.add_custom_button(__("Resend"), () => {
			frappe.confirm(__(message), () => {
				frappe.call({
					method: "miyano_erp.supply_notification.dispatch.resend",
					args: { log: frm.doc.name },
					freeze: true,
					freeze_message: __("Resending..."),
					callback(r) {
						if (!r.message) return;
						frappe.show_alert({ message: __("Resent"), indicator: "green" });
						frappe.set_route("Form", "Supply Notification Dispatch Log", r.message);
					},
				});
			});
		});

		if (frm.doc.status !== "Sent") {
			button.addClass("btn-primary");
		}

		if (frm.doc.body || frm.doc.external_body) {
			frm.add_custom_button(__("View Email as Recipient Sees It"), () => show_mail(frm));
		}

		if (frm.doc.status === "Partial") {
			frm.dashboard.set_headline(
				__("The partner has not received this email. Reason: {0}", [
					frappe.utils.escape_html(frm.doc.reason || ""),
				]),
				"orange"
			);
		}
	},
});

function show_mail(frm) {
	// Dựng lại đúng thứ người nhận thấy, từ BẢN CHỤP trong nhật ký — không render
	// lại từ cấu hình hiện tại, vì mẫu có thể đã bị sửa sau lần gửi này.
	const parts = [];

	if (frm.doc.external_body) {
		parts.push(
			block(
				__("Email Sent to Party"),
				frm.doc.external_recipients,
				frm.doc.external_subject,
				frm.doc.external_body
			)
		);
	}
	if (frm.doc.body) {
		parts.push(
			block(
				__("Internal Email", null, "miyano_erp"),
				frm.doc.recipients,
				frm.doc.subject,
				frm.doc.body
			)
		);
	}

	frappe.msgprint({
		title: __("Content Sent on {0}", [frappe.datetime.str_to_user(frm.doc.sent_on)]),
		message: parts.join("<hr>"),
		wide: true,
	});
}

function block(title, to, subject, body) {
	return `
		<h5>${title}</h5>
		<p class="mb-1"><b>${__("To", null, "miyano_erp")}:</b> ${frappe.utils.escape_html(to || "")}</p>
		<p class="mb-2"><b>${__("Subject", null, "miyano_erp")}:</b> ${frappe.utils.escape_html(
		subject || ""
	)}</p>
		<div class="border p-3" style="background:#fff; max-height:420px; overflow:auto">${body}</div>`;
}
