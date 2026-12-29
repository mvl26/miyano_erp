// Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

frappe.ui.form.on("Incoming EInvoice", {
	refresh(frm) {
		if (frm.is_new() || frm.doc.processed || !frm.perm[0]?.write) return;
		frm.add_custom_button(__("Check Again"), () =>
			frappe
				.call({
					method: "miyano_erp.miyano_einvoice.dau_vao.nhan.kiem_tra_lai",
					args: { name: frm.doc.name },
					freeze: true,
				})
				.then(() => frm.reload_doc())
		);
	},
});
