// Client Script gốc: Hợp đồng - Lọc trên Purchase Invoice
frappe.ui.form.on("Purchase Invoice", {
	setup(frm) {
		frm.set_query("contract", () => ({
			filters: {
				party_type: "Supplier",
				party_name: frm.doc.supplier || "__none__",
				status: "Active",
				docstatus: ["!=", 2],
			},
		}));
	},
	supplier(frm) {
		if (frm.doc.contract) frm.set_value("contract", null);
	},
});
