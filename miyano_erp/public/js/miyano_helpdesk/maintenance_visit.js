// ---- Client Script gốc: Maintenance Visit - Miyano HD Ticket ----
// Miyano: ghi Phiếu bảo trì ngược về HD Ticket
frappe.ui.form.on("Maintenance Visit", {
	after_save(frm) {
		(frm.doc.purposes || []).forEach((p) => {
			if (p.prevdoc_doctype === "HD Ticket" && p.prevdoc_docname) {
				frappe.db.set_value(
					"HD Ticket",
					p.prevdoc_docname,
					"custom_maintenance_visit",
					frm.doc.name
				);
			}
		});
	},
});
