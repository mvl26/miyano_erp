// Hợp đồng (Contract): chép nguyên ba Client Script của site gốc, theo thứ tự tạo.

// ---- Client Script gốc: Script lấy taxid và tính period cho doctype contract ----
frappe.ui.form.on("Contract", {
	refresh(frm) {
		set_party_tax_code(frm);
		set_period_display(frm);
	},

	party_type(frm) {
		frm.set_value("custom_party_tax_code", "");
		set_party_tax_code(frm);
	},

	party_name(frm) {
		set_party_tax_code(frm);
	},

	start_date(frm) {
		set_period_display(frm);
	},

	end_date(frm) {
		set_period_display(frm);
	},
});

function set_party_tax_code(frm) {
	if (!frm.doc.party_type || !frm.doc.party_name) {
		frm.set_value("custom_party_tax_code", "");
		return;
	}

	// Đổi field này đúng với fieldname MST thực tế trên Customer/Supplier
	let source_field = "tax_id";

	console.log("party_type =", frm.doc.party_type);
	console.log("party_name =", frm.doc.party_name);
	console.log("source_field =", source_field);

	frappe.db
		.get_value(frm.doc.party_type, frm.doc.party_name, source_field)
		.then((r) => {
			console.log("get_value result =", r);

			if (r.message && r.message[source_field]) {
				frm.set_value("custom_party_tax_code", r.message[source_field]);
			} else {
				frm.set_value("custom_party_tax_code", "");
				frappe.show_alert({
					message: __("Tax ID not found. Check the tax ID fieldname on {0}", [
						frm.doc.party_type,
					]),
					indicator: "orange",
				});
			}
		})
		.catch((err) => {
			console.error("get_value error =", err);
			frm.set_value("custom_party_tax_code", "");
		});
}

function set_period_display(frm) {
	if (!frm.doc.start_date || !frm.doc.end_date) {
		frm.set_value("period", "");
		return;
	}

	if (frm.doc.end_date < frm.doc.start_date) {
		frm.set_value("period", "");
		frappe.msgprint(__("The end date must be on or after the start date."));
		return;
	}

	let start = frappe.datetime.str_to_obj(frm.doc.start_date);
	let end = frappe.datetime.str_to_obj(frm.doc.end_date);

	// Tính số tháng theo kiểu bao trùm cả tháng đầu và tháng cuối
	// Ví dụ: 01/2025 -> 12/2027 = 36 tháng = 03 năm
	let total_months =
		(end.getFullYear() - start.getFullYear()) * 12 + (end.getMonth() - start.getMonth()) + 1;

	let duration_text = "";

	if (total_months % 12 === 0) {
		let years = total_months / 12;
		duration_text = `${String(years).padStart(2, "0")} năm`;
	} else if (total_months > 12) {
		let years = Math.floor(total_months / 12);
		let months = total_months % 12;
		duration_text = `${String(years).padStart(2, "0")} năm ${String(months).padStart(
			2,
			"0"
		)} tháng`;
	} else {
		duration_text = `${String(total_months).padStart(2, "0")} tháng`;
	}

	let formatted_period = `${duration_text}\n${format_date_vn(
		frm.doc.start_date
	)} - ${format_date_vn(frm.doc.end_date)}`;
	frm.set_value("period", formatted_period);
}

function format_date_vn(date_str) {
	let d = frappe.datetime.str_to_obj(date_str);
	let day = String(d.getDate()).padStart(2, "0");
	let month = String(d.getMonth() + 1).padStart(2, "0");
	let year = d.getFullYear();
	return `${day}/${month}/${year}`;
}
// ---- Client Script gốc: Hợp đồng - Nút tạo nhanh, gia hạn, tiến độ khung ----
frappe.ui.form.on("Contract", {
	setup(frm) {
		frm.set_query("parent_contract", () => ({
			filters: {
				name: ["!=", frm.doc.name || ""],
				party_name: frm.doc.party_name || "__none__",
				docstatus: ["!=", 2],
			},
		}));
		frm.set_query("contract_category", () => ({ filters: { disabled: 0 } }));
	},
	contract_category(frm) {
		if (!frm.doc.contract_category) return;
		frappe.db.get_doc("Contract Category", frm.doc.contract_category).then((cat) => {
			if (cat.default_party_type && frm.is_new() && !frm.doc.party_name)
				frm.set_value("party_type", cat.default_party_type);
			if (cat.reminder_days && !frm.doc.reminder_days)
				frm.set_value("reminder_days", cat.reminder_days);
			if (cat.default_manager && !frm.doc.contract_manager)
				frm.set_value("contract_manager", cat.default_manager);
			if (cat.is_recurring && !frm.doc.is_recurring) frm.set_value("is_recurring", 1);
		});
	},
	refresh(frm) {
		frm.trigger("render_framework_progress");
		if (frm.is_new()) return;
		const isFramework = frm.doc.contract_category && frm.doc.__cat_is_framework;
		frappe.db
			.get_value("Contract Category", frm.doc.contract_category, [
				"is_framework",
				"is_recurring",
			])
			.then((r) => {
				const cat = (r && r.message) || {};
				if (cat.is_framework && !frm.doc.blanket_order) {
					frm.add_custom_button(
						__("Create Blanket Order"),
						() => {
							const isBuy = frm.doc.party_type === "Supplier";
							frappe.new_doc("Blanket Order", {
								blanket_order_type: isBuy ? "Purchasing" : "Selling",
								[isBuy ? "supplier" : "customer"]: frm.doc.party_name,
								from_date: frm.doc.start_date,
								to_date: frm.doc.end_date,
								contract: frm.doc.name,
							});
						},
						__("Create")
					);
				}
				if (cat.is_recurring || frm.doc.is_recurring) {
					frm.add_custom_button(
						__("Create Draft Invoice for This Period"),
						() => frm.trigger("make_recurring_invoice"),
						__("Create")
					);
				}
			});
		if (frm.doc.status === "Active" && frm.doc.party_type === "Supplier") {
			frm.add_custom_button(
				__("Purchase Order"),
				() =>
					frappe.new_doc("Purchase Order", {
						supplier: frm.doc.party_name,
						contract: frm.doc.name,
					}),
				__("Create")
			);
		}
		if (frm.doc.status === "Active" && frm.doc.party_type === "Customer") {
			frm.add_custom_button(
				__("Sales Order"),
				() =>
					frappe.new_doc("Sales Order", {
						customer: frm.doc.party_name,
						contract: frm.doc.name,
					}),
				__("Create")
			);
		}
		frm.add_custom_button(
			__("Annex"),
			() =>
				frappe.new_doc("Contract", {
					party_type: frm.doc.party_type,
					party_name: frm.doc.party_name,
					contract_category: frm.doc.contract_category,
					document_kind: "Phụ lục",
					parent_contract: frm.doc.name,
					contract_manager: frm.doc.contract_manager,
					department: frm.doc.department,
				}),
			__("Create")
		);
		if (frm.doc.end_date && !frm.doc.termination_date) {
			frm.add_custom_button(__("Renew"), () => frm.trigger("renew_contract"));
		}
	},
	renew_contract(frm) {
		const termMap = {
			"Hàng tháng": 1,
			"Hàng quý": 3,
			"6 tháng": 6,
			"Hàng năm": 12,
			"1 năm": 12,
			"2 năm": 24,
			"3 năm": 36,
		};
		const d = new frappe.ui.Dialog({
			title: __("Renew Contract"),
			fields: [
				{
					fieldname: "term",
					label: __("Renewal Term"),
					fieldtype: "Select",
					options: ["1 năm", "2 năm", "3 năm", "6 tháng", "Hàng quý", "Hàng tháng"].join(
						"\n"
					),
					default: frm.doc.renewal_term || "1 năm",
					reqd: 1,
				},
				{ fieldname: "new_end", label: __("New Expiry Date"), fieldtype: "Date" },
				{ fieldname: "reason", label: __("Remarks"), fieldtype: "Small Text" },
			],
			primary_action_label: __("Renew"),
			primary_action(v) {
				const months = termMap[v.term] || 12;
				const newEnd = v.new_end || frappe.datetime.add_months(frm.doc.end_date, months);
				const old = frm.doc.end_date;
				frm.set_value("end_date", newEnd);
				frm.set_value(
					"note",
					(
						(frm.doc.note || "") +
						"\nGia hạn " +
						frappe.datetime.str_to_user(old) +
						" → " +
						frappe.datetime.str_to_user(newEnd) +
						" (" +
						frappe.datetime.now_date() +
						")" +
						(v.reason ? ": " + v.reason : "")
					).trim()
				);
				frm.save().then(() => {
					frappe.msgprint(
						__(
							"Extended to {0}. Remember to create an extension annex and attach the signed copy.",
							[frappe.datetime.str_to_user(newEnd)]
						)
					);
				});
				d.hide();
			},
		});
		d.show();
	},
	make_recurring_invoice(frm) {
		if (frm.doc.party_type !== "Supplier") {
			frappe.msgprint(__("This only applies to purchase / recurring service contracts."));
			return;
		}
		const amt = frm.doc.recurring_amount || 0;
		frappe
			.new_doc("Purchase Invoice", {
				supplier: frm.doc.party_name,
				contract: frm.doc.name,
				bill_date: frappe.datetime.now_date(),
			})
			.then(() => {
				if (!cur_frm || cur_frm.doctype !== "Purchase Invoice") return;
				const row = cur_frm.add_child("items");
				row.item_name =
					(frm.doc.contract_title ||
						frm.doc.contract_category ||
						"Chi phí theo hợp đồng") +
					" – kỳ " +
					frappe.datetime.now_date().slice(0, 7);
				row.description = row.item_name + " theo hợp đồng " + frm.doc.name;
				row.qty = 1;
				row.rate = amt;
				row.uom = "Nos";
				cur_frm.refresh_field("items");
				frappe.show_alert(
					{
						message: __(
							"Draft invoice created. Select the Item Code/Expense Account, review it, then Save. To repeat it automatically every period: after approval, go to Create → Auto Repeat."
						),
						indicator: "green",
					},
					10
				);
			});
	},
	render_framework_progress(frm) {
		const wrap =
			frm.fields_dict.framework_progress && frm.fields_dict.framework_progress.$wrapper;
		if (!wrap) return;
		if (!frm.doc.blanket_order) {
			wrap.html("");
			return;
		}
		frappe.call({
			method: "frappe.client.get_list",
			args: {
				doctype: "Blanket Order Item",
				parent: "Blanket Order",
				filters: { parent: frm.doc.blanket_order },
				fields: ["item_code", "item_name", "qty", "rate", "ordered_qty"],
				limit_page_length: 0,
			},
			callback(r) {
				const items = r.message || [];
				const fmt = (v) =>
					frappe.format(v, {
						fieldtype: "Currency",
						options: frm.doc.currency || "VND",
					});
				let tq = 0,
					to = 0,
					tv = 0,
					tu = 0;
				const rows = items
					.map((it) => {
						const used = it.qty ? ((it.ordered_qty || 0) / it.qty) * 100 : 0;
						tq += it.qty || 0;
						to += it.ordered_qty || 0;
						tv += (it.qty || 0) * (it.rate || 0);
						tu += (it.ordered_qty || 0) * (it.rate || 0);
						const cls = used >= 100 ? "red" : used >= 80 ? "orange" : "green";
						return `<tr><td>${frappe.utils.escape_html(
							it.item_name || it.item_code
						)}<br><small class="text-muted">${it.item_code}</small></td>
            <td class="text-right">${it.qty}</td><td class="text-right">${fmt(
							it.rate
						)}</td><td class="text-right">${it.ordered_qty || 0}</td>
            <td class="text-right">${(it.qty || 0) - (it.ordered_qty || 0)}</td>
            <td><span class="indicator-pill ${cls}">${used.toFixed(
							0
						)}%</span></td><td class="text-right">${fmt(
							(it.ordered_qty || 0) * (it.rate || 0)
						)}</td></tr>`;
					})
					.join("");
				const pct = tv ? (tu / tv) * 100 : 0;
				wrap.html(`<div class="form-group"><label class="control-label">${__(
					"Progress Against Blanket Order",
					null,
					"Blanket Order progress"
				)} <a href="/app/blanket-order/${frm.doc.blanket_order}">${
					frm.doc.blanket_order
				}</a></label>
				<table class="table table-bordered table-sm" style="font-size:12px"><thead><tr><th>${__(
					"Item",
					null,
					"Blanket Order progress"
				)}</th><th class="text-right">${__(
					"Blanket Qty",
					null,
					"Blanket Order progress"
				)}</th><th class="text-right">${__(
					"Rate",
					null,
					"Blanket Order progress"
				)}</th><th class="text-right">${__(
					"Ordered",
					null,
					"Blanket Order progress"
				)}</th><th class="text-right">${__(
					"Remaining",
					null,
					"Blanket Order progress"
				)}</th><th>${__(
					"% Qty",
					null,
					"Blanket Order progress"
				)}</th><th class="text-right">${__(
					"Ordered Value",
					null,
					"Blanket Order progress"
				)}</th></tr></thead>
				<tbody>${
					rows ||
					'<tr><td colspan="7" class="text-muted">' +
						__("The Blanket Order has no items", null, "Blanket Order progress") +
						"</td></tr>"
				}</tbody>
				<tfoot><tr><th>${__(
					"Total",
					null,
					"Blanket Order progress"
				)}</th><th class="text-right">${tq}</th><th></th><th class="text-right">${to}</th><th class="text-right">${
					tq - to
				}</th><th><span class="indicator-pill ${
					pct >= 100 ? "red" : pct >= 80 ? "orange" : "green"
				}">${__(
					"{0}% of value",
					[pct.toFixed(0)],
					"Blanket Order progress"
				)}</span></th><th class="text-right">${fmt(tu)} / ${fmt(
					tv
				)}</th></tr></tfoot></table></div>`);
			},
		});
	},
});

// ---- Client Script gốc: Hợp đồng - Tự điền thông tin liên hệ đối tác ----
// Tự điền và liệt kê thông tin liên hệ của Đối tác (Khách hàng / Nhà cung cấp) trên Hợp đồng
frappe.ui.form.on("Contract", {
	refresh(frm) {
		mvl_party_render(frm);
	},
	party_type(frm) {
		mvl_party_clear(frm);
		mvl_party_render(frm);
	},
	party_name(frm) {
		if (!frm.doc.party_name) {
			mvl_party_clear(frm);
			mvl_party_render(frm);
			return;
		}
		mvl_party_load(frm).then((info) => {
			if (!info) return;
			const c = info.default_contact;
			frm.set_value("contact_person", c ? c.full_name || c.name : "");
			frm.set_value(
				"phone_number",
				c ? c.mobile_no || c.phone || "" : info.party.mobile_no || ""
			);
			frm.set_value("email", c ? c.email_id || "" : info.party.email_id || "");
			const a = info.default_address;
			frm.set_value("party_address", a ? mvl_addr_text(a) : "");
			mvl_party_draw(frm, info);
		});
	},
});

function mvl_party_clear(frm) {
	["contact_person", "phone_number", "email", "party_address"].forEach((f) => {
		if (frm.doc[f]) frm.set_value(f, "");
	});
}

function mvl_addr_text(a) {
	return [a.address_line1, a.address_line2, a.city, a.county, a.state]
		.filter((x) => x && String(x).trim())
		.join(", ");
}

async function mvl_party_load(frm) {
	const pt = frm.doc.party_type,
		pn = frm.doc.party_name;
	if (!pt || !pn || !["Customer", "Supplier"].includes(pt)) return null;
	const primary_field =
		pt === "Customer" ? "customer_primary_contact" : "supplier_primary_contact";
	const link = [
		["Dynamic Link", "link_doctype", "=", pt],
		["Dynamic Link", "link_name", "=", pn],
	];
	const [party, contacts, addresses] = await Promise.all([
		frappe.db
			.get_value(pt, pn, [primary_field, "mobile_no", "email_id", "website"])
			.then((r) => r.message || {}),
		frappe.db
			.get_list("Contact", {
				filters: link,
				fields: [
					"name",
					"full_name",
					"designation",
					"department",
					"email_id",
					"phone",
					"mobile_no",
					"is_primary_contact",
				],
				order_by: "`tabContact`.is_primary_contact desc, `tabContact`.modified desc",
				limit: 50,
			})
			.catch(() => []),
		frappe.db
			.get_list("Address", {
				filters: link,
				fields: [
					"name",
					"address_title",
					"address_type",
					"address_line1",
					"address_line2",
					"city",
					"county",
					"state",
					"phone",
					"email_id",
					"is_primary_address",
				],
				order_by: "`tabAddress`.is_primary_address desc, `tabAddress`.modified desc",
				limit: 50,
			})
			.catch(() => []),
	]);
	if (frm.doc.party_type !== pt || frm.doc.party_name !== pn) return null; // người dùng đã đổi đối tác
	const default_contact =
		contacts.find((c) => c.name === party[primary_field]) ||
		contacts.find((c) => c.is_primary_contact) ||
		contacts[0] ||
		null;
	const default_address = addresses.find((a) => a.is_primary_address) || addresses[0] || null;
	return { pt, pn, party, contacts, addresses, default_contact, default_address };
}

function mvl_party_render(frm) {
	const fld = frm.fields_dict.party_contacts_html;
	if (!fld) return;
	if (!frm.doc.party_type || !frm.doc.party_name) {
		fld.$wrapper.html("");
		return;
	}
	fld.$wrapper.html(
		'<div class="text-muted small">' + __("Loading contact information…") + "</div>"
	);
	mvl_party_load(frm).then((info) => {
		if (info) mvl_party_draw(frm, info);
	});
}

function mvl_party_draw(frm, info) {
	const fld = frm.fields_dict.party_contacts_html;
	if (!fld) return;
	const e = (v) => frappe.utils.escape_html(v == null ? "" : String(v));
	const editable = !frm.doc.docstatus || frm.doc.docstatus === 0;
	let h = '<div class="mvl-party-info" style="font-size:12px">';

	h +=
		'<div style="font-weight:600;margin:4px 0">' +
		__("Contact Person") +
		" (" +
		info.contacts.length +
		")</div>";
	if (!info.contacts.length) {
		h +=
			'<div class="text-muted">' +
			__("The party has no contacts yet.") +
			' <a href="#" data-act="new-contact">' +
			__("Add Contact", null, "miyano_erp") +
			"</a></div>";
	} else {
		h +=
			'<table class="table table-bordered table-sm" style="margin-bottom:6px"><thead><tr>' +
			"<th>" +
			__("Full Name", null, "miyano_erp") +
			"</th><th>" +
			__("Job Title", null, "miyano_erp") +
			"</th><th>" +
			__("Phone") +
			"</th><th>Email</th><th></th></tr></thead><tbody>";
		info.contacts.forEach((c, i) => {
			const phones = [c.mobile_no, c.phone]
				.filter((x, j, arr) => x && arr.indexOf(x) === j)
				.join(" / ");
			const is_cur =
				frm.doc.contact_person && frm.doc.contact_person === (c.full_name || c.name);
			h +=
				"<tr" +
				(is_cur ? ' style="background:var(--bg-light-gray, #f3f3f3)"' : "") +
				">" +
				'<td><a href="/app/contact/' +
				encodeURIComponent(c.name) +
				'" target="_blank">' +
				e(c.full_name || c.name) +
				"</a>" +
				(c.is_primary_contact
					? ' <span class="indicator-pill green" style="font-size:10px">' +
					  __("Primary") +
					  "</span>"
					: "") +
				"</td>" +
				"<td>" +
				e([c.designation, c.department].filter(Boolean).join(" – ")) +
				"</td>" +
				"<td>" +
				e(phones) +
				"</td>" +
				"<td>" +
				e(c.email_id) +
				"</td>" +
				"<td>" +
				(editable && !is_cur
					? '<a href="#" data-act="pick-contact" data-i="' +
					  i +
					  '">' +
					  __("Select") +
					  "</a>"
					: is_cur
					? "✓"
					: "") +
				"</td></tr>";
		});
		h += "</tbody></table>";
	}

	h +=
		'<div style="font-weight:600;margin:4px 0">' +
		__("Address") +
		" (" +
		info.addresses.length +
		")</div>";
	if (!info.addresses.length) {
		h += '<div class="text-muted">' + __("The party has no addresses yet.") + "</div>";
	} else {
		h += '<table class="table table-bordered table-sm" style="margin-bottom:6px"><tbody>';
		info.addresses.forEach((a, i) => {
			const txt = mvl_addr_text(a);
			const is_cur = frm.doc.party_address && frm.doc.party_address === txt;
			h +=
				'<tr><td><a href="/app/address/' +
				encodeURIComponent(a.name) +
				'" target="_blank">' +
				e(a.address_type || a.address_title || a.name) +
				"</a>" +
				(a.is_primary_address
					? ' <span class="indicator-pill green" style="font-size:10px">' +
					  __("Primary") +
					  "</span>"
					: "") +
				"</td>" +
				"<td>" +
				e(txt) +
				(a.phone || a.email_id
					? '<br><span class="text-muted">' +
					  e([a.phone, a.email_id].filter(Boolean).join(" · ")) +
					  "</span>"
					: "") +
				"</td>" +
				"<td>" +
				(editable && !is_cur
					? '<a href="#" data-act="pick-address" data-i="' +
					  i +
					  '">' +
					  __("Select") +
					  "</a>"
					: is_cur
					? "✓"
					: "") +
				"</td></tr>";
		});
		h += "</tbody></table>";
	}
	if (info.party.website) h += "<div>Website: " + e(info.party.website) + "</div>";
	h += "</div>";

	fld.$wrapper.html(h);
	fld.$wrapper.find("[data-act]").on("click", function (ev) {
		ev.preventDefault();
		const act = $(this).attr("data-act"),
			i = +$(this).attr("data-i");
		if (act === "pick-contact") {
			const c = info.contacts[i];
			frm.set_value("contact_person", c.full_name || c.name);
			frm.set_value("phone_number", c.mobile_no || c.phone || "");
			frm.set_value("email", c.email_id || "");
			mvl_party_draw(frm, info);
		} else if (act === "pick-address") {
			frm.set_value("party_address", mvl_addr_text(info.addresses[i]));
			mvl_party_draw(frm, info);
		} else if (act === "new-contact") {
			frappe.dynamic_link = { doctype: info.pt, doc: { name: info.pn }, fieldname: "name" };
			frappe.new_doc("Contact");
		}
	});
}
