// Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

frappe.ui.form.on("Fast EInvoice Settings", {
	setup(frm) {
		frm.set_query("incoming_email_account", () => ({ filters: { enable_incoming: 1 } }));
	},

	read_old_emails(frm) {
		if (frm.is_dirty()) {
			frappe.msgprint(__("Save the settings first."));
			return;
		}
		frappe.prompt(
			{
				fieldname: "so_ngay",
				fieldtype: "Int",
				label: __("Number of Days"),
				default: 90,
				reqd: 1,
				description: __(
					"Only reads emails that are already in ERP. Also checks unprocessed invoices again."
				),
			},
			({ so_ngay }) =>
				frappe
					.call("miyano_erp.miyano_einvoice.dau_vao.nhan.doc_thu_cu", { so_ngay })
					.then(() =>
						frappe.show_alert(
							__(
								"Reading in the background. Open the Incoming EInvoice list to see results."
							)
						)
					),
			__("Read Invoices from Old Emails")
		);
	},
});
