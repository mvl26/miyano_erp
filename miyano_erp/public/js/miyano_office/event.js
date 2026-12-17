// ---- Client Script gốc: Event - Xác nhận hoàn thành ----
frappe.ui.form.on("Event", {
	refresh(frm) {
		if (frm.is_new()) return;
		if (frm.doc.status === "Completed") {
			frm.dashboard.set_headline_alert(__("This event has been completed"), "green");
			frm.add_custom_button(
				__("Reopen Event"),
				() => {
					frm.set_value("status", "Open");
					frm.save();
				},
				__("Actions", null, "miyano_erp")
			);
		} else if (frm.doc.status === "Open") {
			frm.add_custom_button(__("Confirm Completion"), () => {
				frappe.confirm(__("Confirm that this event has been completed?"), () => {
					frm.set_value("status", "Completed");
					frm.save();
				});
			}).addClass("btn-primary");
		}
	},
});
