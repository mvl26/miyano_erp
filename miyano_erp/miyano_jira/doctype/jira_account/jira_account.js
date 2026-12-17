// Copyright (c) 2026, Miyano Vietnam and contributors
// For license information, please see license.txt

frappe.ui.form.on("Jira Account", {
	refresh(frm) {
		if (frm.is_new()) return;
		frm.add_custom_button(__("Test Connection"), () => {
			if (frm.is_dirty()) {
				frappe.msgprint(__("Save before testing the connection."));
				return;
			}
			frappe.call({
				method: "miyano_erp.miyano_jira.doctype.jira_account.jira_account.test_connection",
				args: { name: frm.doc.name },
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
