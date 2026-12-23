// Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

frappe.ui.form.on("TBYT VIMDA Settings", {
	refresh(frm) {
		const chay = (method, label) =>
			frm.add_custom_button(label, () => {
				frappe.confirm(__("Start {0}? It runs in the background and sends at most one request every 2 seconds to VIMDA.", [label]), () =>
					frappe.call({ method, freeze: true }).then((r) => {
						if (r.message) frappe.show_alert({ message: __("Queued: {0}", [r.message]), indicator: "blue" });
					}),
				);
			}, __("Run Now", null, "TBYT VIMDA Settings"));
		chay("miyano_erp.tbyt.vimda.luot.chay_tay_chuyen_doi", __("Conversion Run"));
		chay("miyano_erp.tbyt.vimda.luot.chay_tay_hang_dem", __("Nightly Run"));
		chay("miyano_erp.tbyt.vimda.luot.chay_tay_thu_hoi", __("Recall Scan"));
		frm.add_custom_button(__("Runs"), () => frappe.set_route("List", "TBYT VIMDA Run"));
		frm.add_custom_button(__("Checks", null, "TBYT VIMDA Settings"), () => frappe.set_route("List", "TBYT VIMDA Check"));
	},
});
