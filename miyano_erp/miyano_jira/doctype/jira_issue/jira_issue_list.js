// Copyright (c) 2026, Miyano Vietnam and contributors
// For license information, please see license.txt

frappe.listview_settings["Jira Issue"] = {
	onload(listview) {
		if (!frappe.user.has_role("Jira Manager")) return;
		listview.page.add_inner_button(__("Sync from Jira"), () => {
			frappe
				.call({
					method: "miyano_erp.miyano_jira.jira_sync.sync_now",
					freeze: true,
					freeze_message: __("Pulling issues from Jira..."),
				})
				.then((r) => {
					const c = r.message || {};
					frappe.show_alert({
						message: __("Jira {0}: {1} added, {2} updated, {3} unchanged", [
							c.projects,
							c.created,
							c.updated,
							c.unchanged,
						]),
						indicator: "green",
					});
					listview.refresh();
				});
		});
	},
};
