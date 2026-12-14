// Client Script gốc: Hợp đồng - Lọc trên Purchase Receipt
frappe.ui.form.on("Purchase Receipt", {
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
		if (
			frm.doc.contract &&
			frm.doc.docstatus === 0 &&
			!(frm.doc.items || []).some((i) => i.purchase_order)
		)
			frm.set_value("contract", null);
	},
});
