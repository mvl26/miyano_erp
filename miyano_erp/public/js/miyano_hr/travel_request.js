// ---- Client Script gốc: Action travel request ----
frappe.ui.form.on("Travel Request", {
	refresh: async function (frm) {
		if (frm.doc.docstatus !== 1) return;

		// ========== Employee Advance ==========
		frm.add_custom_button(
			"Employee Advance",
			async function () {
				if (!frm.doc.employee) {
					frappe.msgprint("Missing Employee on Travel Request.");
					return;
				}

				// Chống trùng (đổi filter field cho đúng hệ thống bạn nếu cần)
				const ex = await frappe.db.get_list("Employee Advance", {
					filters: { travel_request: frm.doc.name },
					fields: ["name"],
					limit: 1,
				});

				if (ex.length) {
					frappe.set_route("Form", "Employee Advance", ex[0].name);
					return;
				}

				frappe.new_doc("Employee Advance", {
					employee: frm.doc.employee,
					company: frm.doc.company,
					travel_request: frm.doc.name, // chỉ dùng nếu field có thật
					purpose: "Advance for Travel: " + frm.doc.name,
					posting_date: frappe.datetime.get_today(),
					advance_amount: frm.doc.total_estimated_cost || 0,
				});
			},
			"Create"
		);

		// ========== Expense Claim ==========
		frm.add_custom_button(
			"Expense Claim",
			async function () {
				if (!frm.doc.employee) {
					frappe.msgprint("Missing Employee on Travel Request.");
					return;
				}

				const ex = await frappe.db.get_list("Expense Claim", {
					filters: { travel_request: frm.doc.name },
					fields: ["name"],
					limit: 1,
				});

				if (ex.length) {
					frappe.set_route("Form", "Expense Claim", ex[0].name);
					return;
				}

				frappe.new_doc("Expense Claim", {
					employee: frm.doc.employee,
					company: frm.doc.company,
					travel_request: frm.doc.name, // chỉ dùng nếu field có thật
					posting_date: frappe.datetime.get_today(),
					remarks: "Expense from Travel Request: " + frm.doc.name,
				});
			},
			"Create"
		);
	},
});
