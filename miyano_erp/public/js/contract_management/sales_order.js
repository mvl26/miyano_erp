// Client Script gốc: Hợp đồng - Lọc trên Sales Order
frappe.ui.form.on("Sales Order", {
	setup(frm) {
		frm.set_query("contract", () => ({
			filters: {
				party_type: "Customer",
				party_name: frm.doc.customer || "__none__",
				status: "Active",
				docstatus: ["!=", 2],
			},
		}));
	},
	customer(frm) {
		if (frm.doc.contract) frm.set_value("contract", null);
	},
});
