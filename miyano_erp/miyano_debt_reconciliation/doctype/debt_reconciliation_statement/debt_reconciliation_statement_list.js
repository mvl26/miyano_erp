// Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

const DR_STATUS_COLORS = {
	Nháp: "gray",
	"Đã duyệt": "blue",
	"Đã gửi": "cyan",
	"Lỗi gửi": "red",
	"Đã đối soát khớp": "purple",
	"Chênh lệch": "orange",
	"Đã xác nhận": "green",
	"Đã hủy": "red",
};

frappe.listview_settings["Debt Reconciliation Statement"] = {
	add_fields: ["status", "response_deadline", "partner_response", "docstatus"],
	has_indicator_for_draft: 1,

	get_indicator(doc) {
		// "Quá hạn" là cờ, không phải trạng thái (FR-06)
		if (
			doc.docstatus === 1 &&
			doc.partner_response === "Chưa phản hồi" &&
			doc.response_deadline &&
			doc.response_deadline < frappe.datetime.get_today() &&
			["Đã gửi", "Lỗi gửi"].includes(doc.status)
		) {
			return [__("Overdue"), "red", "response_deadline,<," + frappe.datetime.get_today()];
		}
		return [__(doc.status), DR_STATUS_COLORS[doc.status] || "gray", "status,=," + doc.status];
	},

	onload(listview) {
		listview.page.add_inner_button(__("Generate Period Statements"), () =>
			show_generate_dialog(listview)
		);

		if (frappe.user.has_role("Accounts Manager")) {
			listview.page.add_action_item(__("Approve & Send"), () => {
				const names = listview.get_checked_items(true);
				if (!names.length) return;
				frappe.confirm(
					__("Approve and email the {0} selected statements?", [names.length]),
					() => {
						frappe.call({
							method: "miyano_erp.miyano_debt_reconciliation.publishing.bulk_approve",
							args: { names },
							freeze: true,
							callback(r) {
								const res = r.message || { ok: [], failed: [] };
								let msg = __("Approved: {0}", [res.ok.length]);
								if (res.failed.length) {
									msg +=
										"<br>" +
										__("Failed: {0}", [res.failed.length]) +
										"<ul>" +
										res.failed
											.map(
												(f) =>
													`<li>${f.name}: ${frappe.utils.escape_html(
														f.error
													)}</li>`
											)
											.join("") +
										"</ul>";
								}
								frappe.msgprint({ title: __("Approve & Send"), message: msg });
								listview.refresh();
							},
						});
					}
				);
			});
		}
	},
};

function show_generate_dialog(listview) {
	const first = moment(frappe.datetime.add_months(frappe.datetime.get_today(), -1))
		.startOf("month")
		.format("YYYY-MM-DD");
	const d = new frappe.ui.Dialog({
		title: __("Generate Period Statements"),
		fields: [
			{
				fieldname: "company",
				fieldtype: "Link",
				options: "Company",
				label: __("Company"),
				reqd: 1,
				default: frappe.defaults.get_user_default("Company"),
			},
			{
				fieldname: "from_date",
				fieldtype: "Date",
				label: __("From Date", null, "miyano_erp"),
				reqd: 1,
				default: first,
			},
			{
				fieldname: "to_date",
				fieldtype: "Date",
				label: __("To Date", null, "miyano_erp"),
				reqd: 1,
				default: moment(first).endOf("month").format("YYYY-MM-DD"),
			},
			{ fieldname: "col", fieldtype: "Column Break" },
			{
				fieldname: "party_type",
				fieldtype: "Select",
				label: __("Party Type"),
				options: [
					{ value: "Supplier", label: __("Supplier (331)") },
					{ value: "Customer", label: __("Customer (131)") },
				],
				default: "Supplier",
				reqd: 1,
				onchange: () => d.set_value("parties", []),
			},
			{
				fieldname: "parties",
				fieldtype: "MultiSelectList",
				label: __("Party"),
				description: __("Blank = all parties with a balance or movements in the period"),
				get_data(txt) {
					const party_type = d.get_value("party_type");
					return frappe.db.get_link_options(party_type, txt);
				},
			},
		],
		primary_action_label: __("Generate Statements"),
		primary_action(values) {
			frappe.call({
				method: "miyano_erp.miyano_debt_reconciliation.generation.generate_statements",
				args: values,
				freeze: true,
				freeze_message: __("Generating statements..."),
				callback(r) {
					d.hide();
					show_generate_result(r.message || {});
					listview.refresh();
				},
			});
		},
	});
	d.fields_dict.from_date.df.onchange = () => {
		const from = d.get_value("from_date");
		if (from) {
			const start = moment(from).startOf("month").format("YYYY-MM-DD");
			if (start !== from) d.set_value("from_date", start);
			d.set_value("to_date", moment(start).endOf("month").format("YYYY-MM-DD"));
		}
	};
	d.show();
}

function show_generate_result(res) {
	if (res.queued) {
		frappe.msgprint(
			__(
				"Many parties — statements are being generated in the background; the system will notify you when done."
			)
		);
		return;
	}
	const link = (r) => frappe.utils.get_form_link("Debt Reconciliation Statement", r.name, true);
	const rows = []
		.concat((res.created || []).map((r) => [r.party, __("Created"), link(r)]))
		.concat((res.existing || []).map((r) => [r.party, __("Already Exists"), link(r)]))
		.concat(
			(res.failed || []).map((r) => [
				r.party,
				__("Error"),
				frappe.utils.escape_html(r.error),
			])
		);
	if (!rows.length) {
		frappe.msgprint(__("No party meets the criteria for the period."));
		return;
	}
	const body = rows
		.map(
			(r) =>
				`<tr><td>${frappe.utils.escape_html(r[0])}</td><td>${r[1]}</td><td>${
					r[2]
				}</td></tr>`
		)
		.join("");
	frappe.msgprint({
		title: __("Statement Generation Result"),
		message: `<table class="table table-bordered table-sm"><thead><tr><th>${__(
			"Party"
		)}</th><th>${__("Result")}</th><th></th></tr></thead><tbody>${body}</tbody></table>`,
		wide: true,
	});
}
