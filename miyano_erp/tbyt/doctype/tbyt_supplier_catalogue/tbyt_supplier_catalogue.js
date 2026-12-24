// Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

frappe.ui.form.on("TBYT Supplier Catalogue", {
	refresh(frm) {
		if (frm.is_new() || !frm.perm[0]?.write) return;
		frm.add_custom_button(__("Match Items"), () => {
			if (frm.is_dirty()) {
				frappe.msgprint(__("Please save the document first."));
				return;
			}
			frappe.call({
				method: "miyano_erp.tbyt.nhap_phu_luc.ghep",
				args: { catalogue: frm.doc.name },
				freeze: true,
				callback({ message }) {
					if (!message) return;
					frappe.msgprint(
						__("Matched: {0}. Needs attention: {1}.", [
							message.da_ghep,
							message.can_xu_ly,
						])
					);
					frm.reload_doc();
				},
			});
		});
	},
});
