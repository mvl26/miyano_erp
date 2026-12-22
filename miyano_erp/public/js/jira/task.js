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
				__("Open {0}", [frm.doc.jira_issue_key]),
				() => {
					window.open(frm.doc.jira_issue_url, "_blank");
				},
				group
			);
			if (!defaults.can_use) return;
			frm.add_custom_button(
				__("Refresh Status"),
				() => {
					frappe
						.call({
							method: `${JIRA}.refresh_jira_status`,
							args: { doctype: frm.doc.doctype, name: frm.doc.name },
							freeze: true,
						})
						.then((res) => {
							frappe.show_alert({
								message: __("Jira status: {0}", [res.message.status]),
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
			__("Create Jira Issue"),
			() => {
				const dialog = new frappe.ui.Dialog({
					title: __("Create Jira Issue"),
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
								"Only the subject, description, expected end date and priority are sent to Jira."
							)}</p><p class="text-muted small">${
								defaults.personal_account
									? __("The issue will be created with your Jira account.")
									: defaults.require_personal_account
									? __(
											'You have not set up a personal Jira account. <a href="/app/jira-account/new">Set it up here</a> and then try again.'
									  )
									: __(
											'You have not set up a personal Jira account, so the issue will be created under the shared account. <a href="/app/jira-account/new">Set up your account</a>.'
									  )
							}</p>`,
						},
					],
					primary_action_label: __("Create"),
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
								freeze_message: __("Creating issue in Jira..."),
							})
							.then((res) => {
								const msg = res.message;
								frappe.show_alert({
									message: msg.reused
										? __("Re-linked existing issue {0}", [msg.key])
										: __("Created issue {0}", [msg.key]),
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
