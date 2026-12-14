// Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

// Nút Jira trên Task: tạo issue (một chiều ERP → Jira), làm mới trạng thái, mở issue.
// Field Jira trên Task là Custom Field do `miyano_erp.miyano_jira.setup` dựng.
frappe.provide("miyano_erp.jira");

frappe.ui.form.on("Task", {
	refresh(frm) {
		miyano_erp.jira.setup_buttons(frm);
	},
});

miyano_erp.jira.setup_buttons = function (frm) {
	if (frm.is_new()) return;
	const JIRA = "miyano_erp.miyano_jira.jira_issue";
	const group = __("Jira");

	frappe.call({ method: `${JIRA}.get_jira_defaults` }).then((r) => {
		const defaults = r.message || {};
		if (!defaults.enabled) return;

		if (frm.doc.jira_issue_key) {
			frm.add_custom_button(
				__("Mở {0}", [frm.doc.jira_issue_key]),
				() => {
					window.open(frm.doc.jira_issue_url, "_blank");
				},
				group
			);
			if (!defaults.can_use) return;
			frm.add_custom_button(
				__("Làm mới trạng thái"),
				() => {
					frappe
						.call({
							method: `${JIRA}.refresh_jira_status`,
							args: { doctype: frm.doc.doctype, name: frm.doc.name },
							freeze: true,
						})
						.then((res) => {
							frappe.show_alert({
								message: __("Trạng thái Jira: {0}", [res.message.status]),
								indicator: "green",
							});
							frm.reload_doc();
						});
				},
				group
			);
			return;
		}

		if (!defaults.can_use || !frm.perm[0] || !frm.perm[0].write) return;
		frm.add_custom_button(
			__("Tạo issue Jira"),
			() => {
				const dialog = new frappe.ui.Dialog({
					title: __("Tạo issue Jira"),
					fields: [
						{
							fieldname: "project_key",
							fieldtype: "Data",
							label: __("Jira Project Key"),
							reqd: 1,
							default: frm.doc.jira_project_key || defaults.default_project_key,
						},
						{
							fieldtype: "HTML",
							options: `<p class="text-muted small">${__(
								"Chỉ gửi sang Jira: tiêu đề, mô tả, hạn kết thúc dự kiến và mức ưu tiên."
							)}</p><p class="text-muted small">${
								defaults.personal_account
									? __("Issue được tạo bằng tài khoản Jira của bạn.")
									: defaults.require_personal_account
									? __(
											'Bạn chưa khai tài khoản Jira cá nhân. <a href="/app/jira-account/new">Khai tại đây</a> rồi tạo lại.'
									  )
									: __(
											'Bạn chưa khai tài khoản Jira cá nhân nên issue sẽ ghi dưới tài khoản chung. <a href="/app/jira-account/new">Khai tài khoản của bạn</a>.'
									  )
							}</p>`,
						},
					],
					primary_action_label: __("Tạo"),
					primary_action(values) {
						dialog.hide();
						frappe
							.call({
								method: `${JIRA}.create_jira_issue`,
								args: {
									doctype: frm.doc.doctype,
									name: frm.doc.name,
									project_key: values.project_key,
								},
								freeze: true,
								freeze_message: __("Đang tạo issue trên Jira..."),
							})
							.then((res) => {
								const msg = res.message;
								frappe.show_alert({
									message: msg.reused
										? __("Đã gắn lại issue có sẵn {0}", [msg.key])
										: __("Đã tạo issue {0}", [msg.key]),
									indicator: "green",
								});
								frm.reload_doc();
							});
					},
				});
				dialog.show();
			},
			group
		);
	});
};
