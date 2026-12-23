// Copyright (c) 2026, Công ty TNHH Miyano Việt Nam
// TBYT VIMDA: nút tra tay và lối tới các Kết quả tra của số này. Chỉ đọc, không ghi gì lên bản ghi.

frappe.ui.form.on("TBYT Marketing Authorization", {
	refresh(frm) {
		if (frm.is_new() || !frm.doc.so_luu_hanh) return;
		frm.add_custom_button(__("VIMDA Checks"), () =>
			frappe.set_route("List", "TBYT VIMDA Check", { marketing_authorization: frm.doc.name }),
		__("VIMDA"));
		if (!frappe.user.has_role(["System Manager", "Item Manager"])) return;
		frm.add_custom_button(__("Check VIMDA Now"), () =>
			frappe.confirm(__("Look up {0} on VIMDA now? It runs in the background; the result appears under VIMDA Checks.", [frm.doc.so_luu_hanh.bold()]), () =>
				frappe.call({ method: "miyano_erp.tbyt.vimda.luot.tra_tay", args: { ma: frm.doc.name }, freeze: true }).then(() =>
					frappe.show_alert({ message: __("Queued VIMDA lookup"), indicator: "blue" }),
				),
			),
		__("VIMDA"));
	},
});
