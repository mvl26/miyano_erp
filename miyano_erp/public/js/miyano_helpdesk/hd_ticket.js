// ---- Client Script gốc: HD Ticket - Miyano Tạo Task ----
// Miyano: tạo Task / Maintenance Visit từ HD Ticket
function miyano_task_doc(t) {
	const pr = ["Low", "Medium", "High", "Urgent"];
	return {
		doctype: "Task",
		subject: ("[#" + t.name + "] " + (t.subject || "")).slice(0, 140),
		custom_hd_ticket: t.name,
		project: t.custom_project || null,
		company: t.custom_company || frappe.defaults.get_default("company"),
		priority: pr.includes(t.priority) ? t.priority : "Medium",
		exp_start_date: frappe.datetime.get_today(),
		exp_end_date: t.resolution_by ? String(t.resolution_by).slice(0, 10) : null,
		description:
			(t.description || "<p>" + (t.subject || "") + "</p>") +
			"<p><em>Tạo từ HD Ticket #" +
			t.name +
			"</em></p>",
	};
}

async function miyano_create_task(frm) {
	const t = frm.doc;
	const r = await frappe.call("frappe.client.insert", { doc: miyano_task_doc(t) });
	const task = r.message;
	const assign = JSON.parse(t._assign || "[]");
	if (assign.length) {
		await frappe.call("frappe.desk.form.assign_to.add", {
			doctype: "Task",
			name: task.name,
			assign_to: assign,
		});
	}
	frappe.show_alert({ message: __("Created {0}", [task.name]), indicator: "green" });
	frm.reload_doc();
	frappe.set_route("Form", "Task", task.name);
}

function miyano_make_mv(frm) {
	const t = frm.doc;
	if (!t.custom_serial_no) {
		frappe.msgprint(__("Enter the Serial No in the Warranty section first."));
		return;
	}
	if (!t.custom_erp_customer) {
		frappe.msgprint(__("Select the Customer (ERPNext) first."));
		return;
	}
	frappe.model.with_doctype("Maintenance Visit", () => {
		const mv = frappe.model.get_new_doc("Maintenance Visit");
		mv.customer = t.custom_erp_customer;
		mv.company = t.custom_company || frappe.defaults.get_default("company");
		mv.mntc_date = frappe.datetime.get_today();
		mv.maintenance_type = "Breakdown";
		const p = frappe.model.add_child(mv, "purposes");
		p.item_code = t.custom_item_code;
		p.serial_no = t.custom_serial_no;
		p.description = (t.subject || "") + " (HD Ticket #" + t.name + ")";
		p.prevdoc_doctype = "HD Ticket";
		p.prevdoc_docname = t.name;
		frappe.set_route("Form", "Maintenance Visit", mv.name);
	});
}

frappe.ui.form.on("HD Ticket", {
	refresh(frm) {
		if (frm.is_new()) return;
		frm.add_custom_button(
			__("Create Task", null, "miyano_erp"),
			() => miyano_create_task(frm),
			__("Create")
		);
		frm.add_custom_button(
			__("Create Maintenance Visit", null, "miyano_erp"),
			() => miyano_make_mv(frm),
			__("Create")
		);
		frm.add_custom_button(__("Open in Helpdesk"), () =>
			window.open("/helpdesk/tickets/" + frm.doc.name, "_blank")
		);
		const q = new URLSearchParams(window.location.search);
		if (q.get("make_mv") && !frm.__miyano_mv_done) {
			frm.__miyano_mv_done = true;
			miyano_make_mv(frm);
		}
	},
});
