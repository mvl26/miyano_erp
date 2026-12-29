// Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

frappe.listview_settings["Incoming EInvoice"] = {
	add_fields: ["status", "processed", "currency"],

	get_indicator(doc) {
		if (doc.processed) return [__("Processed"), "grey", "processed,=,1"];
		const mau = { "Hợp lệ": "green", "Cần xem": "orange", Sai: "red" };
		return [__(doc.status), mau[doc.status] || "grey", `status,=,${doc.status}`];
	},
};
