// Client Script gốc: Hợp đồng - Lọc trên Delivery Note
frappe.ui.form.on("Delivery Note", {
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
		if (
			frm.doc.contract &&
			frm.doc.docstatus === 0 &&
			!(frm.doc.items || []).some((i) => i.against_sales_order)
		)
			frm.set_value("contract", null);
	},
});
