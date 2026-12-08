// ---- Client Script gốc: Event - Xác nhận hoàn thành ----
frappe.ui.form.on("Event", {
	refresh(frm) {
		if (frm.is_new()) return;
		if (frm.doc.status === "Completed") {
			frm.dashboard.set_headline_alert(__("Sự kiện này đã hoàn thành"), "green");
			frm.add_custom_button(
				__("Mở lại sự kiện"),
				() => {
					frm.set_value("status", "Open");
					frm.save();
				},
				__("Hành động")
			);
		} else if (frm.doc.status === "Open") {
			frm.add_custom_button(__("Xác nhận hoàn thành"), () => {
				frappe.confirm(__("Xác nhận sự kiện này đã hoàn thành?"), () => {
					frm.set_value("status", "Completed");
					frm.save();
				});
			}).addClass("btn-primary");
		}
	},
});
