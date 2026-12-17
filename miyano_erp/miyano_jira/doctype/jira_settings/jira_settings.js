// Copyright (c) 2026, Miyano Vietnam and contributors
// For license information, please see license.txt

frappe.ui.form.on("Jira Settings", {
	refresh(frm) {
		if (!frm.doc.enabled) return;
		frm.add_custom_button(__("Test Connection"), () => {
			if (frm.is_dirty()) {
				frappe.msgprint(__("Save the settings before testing the connection."));
				return;
			}
			frappe.call({
				method: "miyano_erp.miyano_jira.doctype.jira_settings.jira_settings.test_connection",
				freeze: true,
				freeze_message: __("Connecting to Jira..."),
				callback(r) {
					frappe.show_alert({
						message: __("Connected to Jira with account {0}", [
							r.message.display_name,
						]),
						indicator: "green",
					});
					frm.reload_doc();
				},
				error() {
					frm.reload_doc();
				},
			});
		});
	},
});
