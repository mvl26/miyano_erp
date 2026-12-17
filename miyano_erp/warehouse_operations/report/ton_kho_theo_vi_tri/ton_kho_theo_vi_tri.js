frappe.query_reports["Ton Kho Theo Vi Tri"] = {
	filters: [
		{ fieldname: "kho", label: __("Warehouse"), fieldtype: "Link", options: "Warehouse" },
		{ fieldname: "vat_tu", label: __("Item"), fieldtype: "Link", options: "Item" },
	],
	tree: true,
	name_field: "o",
	parent_field: "parent_o",
	initial_depth: 1,
};
