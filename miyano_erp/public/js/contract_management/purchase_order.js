// ---- Client Script gốc: Hợp đồng - Lọc trên Purchase Order ----
frappe.ui.form.on("Purchase Order", {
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
	onload(frm) {
		if (frm.is_new()) mvl_fill_po_contract(frm, false);
	},
	supplier(frm) {
		mvl_fill_po_contract(frm, true);
	},
});

// Tự điền Hợp đồng mua theo NCC: nếu NCC có đúng 1 HĐ Active thì điền, nhiều HĐ thì để người dùng chọn
async function mvl_fill_po_contract(frm, force) {
	if (!frm.doc.supplier) {
		if (frm.doc.contract) frm.set_value("contract", null);
		return;
	}
	if (frm.doc.contract && !force) {
		const r = await frappe.db.get_value("Contract", frm.doc.contract, [
			"party_type",
			"party_name",
		]);
		const c = r && r.message;
		if (c && c.party_type === "Supplier" && c.party_name === frm.doc.supplier) return;
	}
	const l = await frappe.db.get_list("Contract", {
		filters: {
			party_type: "Supplier",
			party_name: frm.doc.supplier,
			status: "Active",
			docstatus: ["!=", 2],
		},
		fields: ["name"],
		order_by: "start_date desc",
		limit: 2,
	});
	const val = l.length === 1 ? l[0].name : null;
	if (frm.doc.contract !== val) frm.set_value("contract", val);
}
