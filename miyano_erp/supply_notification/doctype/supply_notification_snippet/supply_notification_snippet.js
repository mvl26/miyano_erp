// Copyright (c) 2026, Công ty TNHH Miyano Việt Nam
//
// Mẫu dùng chung: hiện ngay danh sách điểm đang dùng, để người sửa biết mình
// đang đổi câu chữ của những thư nào.

frappe.ui.form.on("Supply Notification Snippet", {
	refresh(frm) {
		if (frm.is_new()) return;

		frappe
			.call(
				"miyano_erp.supply_notification.doctype.supply_notification_snippet.supply_notification_snippet.usage",
				{
					snippet: frm.doc.name,
				}
			)
			.then((r) => {
				const points = r.message || [];
				const html = points.length
					? `<p>${__("Used in")}: ${points
							.map(
								(p) =>
									`<a href="/app/supply-notification-point/${encodeURIComponent(
										p
									)}">${p}</a>`
							)
							.join(", ")}</p>`
					: `<p class="text-muted">${__("No point uses this snippet yet.")}</p>`;
				frm.get_field("used_by").$wrapper.html(html);
			});

		frm.add_custom_button(__("Insert into Notification Point"), () =>
			frappe.msgprint({
				title: __("How to Insert"),
				message: __("Paste this into the content field of the point: {0}", [
					`<code>{{ mau("${frappe.utils.escape_html(frm.doc.name)}") }}</code>`,
				]),
			})
		);
	},
});
