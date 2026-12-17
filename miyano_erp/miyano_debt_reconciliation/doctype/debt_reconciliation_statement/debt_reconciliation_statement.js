// Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

frappe.ui.form.on("Debt Reconciliation Statement", {
	onload(frm) {
		if (frm.is_new() && !frm.doc.from_date) {
			const first = moment(frappe.datetime.add_months(frappe.datetime.get_today(), -1))
				.startOf("month")
				.format("YYYY-MM-DD");
			frm.set_value("from_date", first);
			frm.set_value("to_date", moment(first).endOf("month").format("YYYY-MM-DD"));
		}
	},

	refresh(frm) {
		const doc = frm.doc;
		const is_manager = frappe.user.has_role("Accounts Manager");

		if (doc.missing_party_warning && doc.docstatus === 0) {
			frm.dashboard.set_headline_alert(
				doc.missing_party_warning.split("\n").map(frappe.utils.escape_html).join("<br>"),
				"orange"
			);
		}

		if (doc.docstatus === 0 && !frm.is_new()) {
			frm.add_custom_button(__("Fetch Figures from Ledger"), () => fetch_figures(frm));
			if (is_manager && doc.figures_fetched_on) {
				frm.page.set_primary_action(__("Approve"), () => frm.savesubmit());
			}
		}
		if (frm.is_new()) {
			frm.add_custom_button(__("Fetch Figures from Ledger"), () => fetch_figures(frm));
		}

		if (doc.docstatus === 1 && is_manager) {
			if (doc.status === "Lỗi gửi") {
				frm.add_custom_button(__("Resend"), () => resend(frm), __("Statement Actions"));
			}
			if (doc.status === "Đã gửi") {
				frm.add_custom_button(
					__("Response: Matched"),
					() => run_action(frm, "respond_match"),
					__("Statement Actions")
				);
			}
			if (["Đã gửi", "Đã đối soát khớp"].includes(doc.status)) {
				frm.add_custom_button(
					__("Response: Not Matched"),
					() => respond_mismatch(frm),
					__("Statement Actions")
				);
			}
			if (["Đã gửi", "Đã đối soát khớp", "Chênh lệch"].includes(doc.status)) {
				frm.add_custom_button(
					__("Confirm"),
					() => confirm_statement(frm),
					__("Statement Actions")
				);
			}
		}

		if (doc.party && doc.from_date && doc.to_date) {
			frm.add_custom_button(__("View Party Ledger"), () => {
				frappe.set_route("query-report", "So Chi Tiet Cong No", {
					company: doc.company,
					from_date: doc.from_date,
					to_date: doc.to_date,
					party_type: doc.party_type,
					party: doc.party,
				});
			});
		}
	},

	party_type(frm) {
		frm.set_value("party", null);
	},

	party(frm) {
		if (!frm.doc.party) return;
		frm.call({ doc: frm.doc, method: "set_party_details" }).then(() => frm.refresh_fields());
	},

	from_date(frm) {
		if (frm.doc.from_date) {
			const first = moment(frm.doc.from_date).startOf("month").format("YYYY-MM-DD");
			if (first !== frm.doc.from_date) frm.set_value("from_date", first);
			frm.set_value("to_date", moment(first).endOf("month").format("YYYY-MM-DD"));
		}
	},
});

function fetch_figures(frm) {
	const missing = ["company", "party_type", "party", "from_date", "to_date"].filter(
		(f) => !frm.doc[f]
	);
	if (missing.length) {
		frappe.msgprint(
			__("Enter the Company, Party Type, Party and Reconciliation Period first.")
		);
		return;
	}
	frappe.call({
		method: "miyano_erp.miyano_debt_reconciliation.generation.find_existing_statement",
		args: {
			party_type: frm.doc.party_type,
			party: frm.doc.party,
			from_date: frm.doc.from_date,
			to_date: frm.doc.to_date,
			exclude: frm.is_new() ? null : frm.doc.name,
		},
		callback(r) {
			if (r.message) {
				// R-b: đã có biên bản kỳ này → mở bản đang có, không tạo bản thứ hai
				frappe.msgprint({
					title: __("Statement Already Exists"),
					message: __(
						"The party already has statement {0} for this period — opening the existing statement.",
						[r.message]
					),
					indicator: "orange",
				});
				frappe.set_route("Form", "Debt Reconciliation Statement", r.message);
				return;
			}
			frm.call({ doc: frm.doc, method: "fetch_figures", freeze: true }).then(() => {
				frm.dirty();
				frm.save();
			});
		},
	});
}

function run_action(frm, action, data) {
	return frm
		.call({
			doc: frm.doc,
			method: "apply_action",
			args: { action, ...(data || {}) },
			freeze: true,
		})
		.then(() => frm.reload_doc());
}

function resend(frm) {
	const d = new frappe.ui.Dialog({
		title: __("Resend Statement"),
		fields: [
			{
				fieldname: "email",
				fieldtype: "Data",
				options: "Email",
				label: __("Reconciliation Recipient Email"),
				default: frm.doc.reconciliation_email,
				reqd: 1,
			},
		],
		primary_action_label: __("Resend"),
		primary_action(values) {
			d.hide();
			run_action(frm, "resend", values);
		},
	});
	d.show();
}

function respond_mismatch(frm) {
	const d = new frappe.ui.Dialog({
		title: __("Party Response: Not Matched"),
		fields: [
			{
				fieldname: "dispute_amount",
				fieldtype: "Currency",
				label: __("Party's Amount"),
				reqd: 1,
			},
			{
				fieldname: "dispute_note",
				fieldtype: "Small Text",
				label: __("Difference Explanation"),
				reqd: 1,
			},
			{
				fieldname: "responded_on",
				fieldtype: "Date",
				label: __("Response Date"),
				default: frappe.datetime.get_today(),
			},
		],
		primary_action_label: __("Record Difference"),
		primary_action(values) {
			d.hide();
			run_action(frm, "respond_mismatch", values);
		},
	});
	d.show();
}

function confirm_statement(frm) {
	const d = new frappe.ui.Dialog({
		title: __("Confirm Balance"),
		fields: [
			{
				fieldname: "confirmation_method",
				fieldtype: "Select",
				label: __("Confirmation Method"),
				options: ["", "C1 - Bản cứng", "C2 - Ký điện tử"],
				reqd: 1,
			},
			{
				fieldname: "signed_copy",
				fieldtype: "Attach",
				label: __("Signed Confirmation Copy"),
				reqd: 1,
			},
			{
				fieldname: "confirmed_on",
				fieldtype: "Date",
				label: __("Confirmation Date"),
				default: frappe.datetime.get_today(),
			},
			{
				fieldname: "dispute_resolution",
				fieldtype: "Small Text",
				label: __("Difference Resolution"),
				depends_on: `eval:${frm.doc.status === "Chênh lệch"}`,
			},
		],
		primary_action_label: __("Confirm"),
		primary_action(values) {
			d.hide();
			run_action(frm, "confirm", values);
		},
	});
	d.show();
}
