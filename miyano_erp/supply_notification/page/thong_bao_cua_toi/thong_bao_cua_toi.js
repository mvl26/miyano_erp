// Copyright (c) 2026, Công ty TNHH Miyano Việt Nam
//
// "Thông báo của tôi": mỗi người tự xem mình đang nhận những thông báo nào và
// tắt bớt những điểm được phép tắt (D18). Thông báo bắt buộc xử lý hiện rõ là
// không tắt được, kèm lý do, thay vì chỉ khoá công tắc mà không nói gì.

frappe.pages["thong_bao_cua_toi"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("My Notifications"),
		single_column: true,
	});

	page.main.html(
		`<div class="my-notifications"><p class="text-muted">${__("Loading...")}</p></div>`
	);
	page.set_primary_action(__("Reload"), () => load(page));

	load(page);
};

function load(page) {
	frappe.call("miyano_erp.supply_notification.my_notifications.my_points").then((r) => {
		render(page, r.message || []);
	});
}

function render(page, rows) {
	const container = page.main.find(".my-notifications");

	if (!rows.length) {
		container.html(
			`<p>${__("You are not on the recipient list of any notification point.")}</p>`
		);
		return;
	}

	const body = rows
		.map((row) => {
			const control = row.allow_opt_out
				? `<input type="checkbox" data-point="${frappe.utils.escape_html(row.point)}" ${
						row.opted_out ? "" : "checked"
				  }>`
				: `<span class="text-muted" title="${__(
						"Notification that requires action"
				  )}">${__("required")}</span>`;

			const note = row.only_as_owner
				? `<div class="text-muted small">${__(
						"only when you are the document creator"
				  )}</div>`
				: "";

			return `<tr>
				<td>${frappe.utils.escape_html(row.point)}</td>
				<td>${frappe.utils.escape_html(__(row.title))}${note}</td>
				<td>${frappe.utils.escape_html(row.doctype_label)}</td>
				<td>${frappe.utils.escape_html(row.trigger)}</td>
				<td class="text-center">${control}</td>
			</tr>`;
		})
		.join("");

	container.html(`
		<table class="table table-bordered">
			<thead>
				<tr>
					<th>${__("Code")}</th>
					<th>${__("Notification")}</th>
					<th>${__("Document", null, "miyano_erp")}</th>
					<th>${__("When", null, "miyano_erp")}</th>
					<th class="text-center">${__("Receive", null, "miyano_erp")}</th>
				</tr>
			</thead>
			<tbody>${body}</tbody>
		</table>`);

	container.find("input[type=checkbox]").on("change", function () {
		const point = $(this).data("point");
		const receive = $(this).is(":checked") ? 1 : 0;

		frappe.call({
			method: "miyano_erp.supply_notification.my_notifications.set_subscription",
			args: { point: point, receive: receive },
			callback() {
				frappe.show_alert({
					message: receive
						? __("You will receive {0} again", [point])
						: __("Turned off {0}", [point]),
					indicator: "blue",
				});
			},
		});
	});
}
