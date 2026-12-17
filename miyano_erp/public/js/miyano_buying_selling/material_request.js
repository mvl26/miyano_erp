// ---- Client Script gốc: Material Request - Che do do dung van phong ----
// Yêu cầu mua đồ dùng văn phòng: khi Kho đích = Kho văn phòng - M
// - Chỉ cho chọn mặt hàng thuộc nhóm KVP-01..KVP-04 (đồ dùng văn phòng)
// - Ẩn quét mã vạch, bảng giá, "Cần trước ngày" (tự đặt = hôm nay + 3 ngày), chỉ nhập số lượng
const MIYANO_OFFICE_WH = "Kho văn phòng - M";
const MIYANO_OFFICE_GROUPS = [
	"KVP-01 Văn phòng phẩm",
	"KVP-02 Mực in & vật tư máy in",
	"KVP-03 Đồ dùng nhà bếp & vệ sinh",
	"KVP-04 Đồ dùng văn phòng lâu bền",
];

function miyano_is_office(frm) {
	const rows = (frm.doc.items || []).filter((r) => r.item_code);
	return (
		frm.doc.set_warehouse === MIYANO_OFFICE_WH ||
		(rows.length > 0 && rows.every((r) => r.warehouse === MIYANO_OFFICE_WH))
	);
}
function miyano_default_date(frm) {
	return frappe.datetime.add_days(frm.doc.transaction_date || frappe.datetime.nowdate(), 3);
}

function miyano_set_item_query(frm) {
	const grid = frm.fields_dict.items && frm.fields_dict.items.grid;
	if (!grid) return;
	if (!frm.__miyano_std_query) {
		const f = grid.get_field("item_code");
		frm.__miyano_std_query = (f && f.get_query) || null;
	}
	const q = function (doc, cdt, cdn) {
		if (miyano_is_office(frm))
			return {
				query: "erpnext.controllers.queries.item_query",
				filters: { item_group: ["in", MIYANO_OFFICE_GROUPS], is_purchase_item: 1 },
			};
		const std = frm.__miyano_std_query ? frm.__miyano_std_query(doc, cdt, cdn) || {} : {};
		return Object.assign({ query: "erpnext.controllers.queries.item_query" }, std, {
			filters: Object.assign({ is_purchase_item: 1 }, std.filters || {}),
		});
	};
	grid.get_field("item_code").get_query = q;
	frm.set_query("item_code", "items", q);
}

function miyano_apply_office_mode(frm) {
	const on = miyano_is_office(frm);
	// Ẩn các trường ở phần đầu phiếu
	["scan_barcode", "buying_price_list", "schedule_date", "last_scanned_warehouse"].forEach(
		(f) => {
			if (frm.fields_dict[f]) frm.toggle_display(f, !on);
		}
	);
	// Bảng mặt hàng: ẩn cột "Cần trước ngày", chỉ nhập mã hàng + số lượng
	const grid = frm.fields_dict.items && frm.fields_dict.items.grid;
	if (grid) {
		grid.update_docfield_property("schedule_date", "in_list_view", on ? 0 : 1);
		grid.update_docfield_property("schedule_date", "hidden", on ? 1 : 0);
		grid.update_docfield_property("schedule_date", "reqd", on ? 0 : 1);
		grid.update_docfield_property("rate", "hidden", on ? 1 : 0);
		grid.update_docfield_property("amount", "hidden", on ? 1 : 0);
		grid.reset_grid && grid.reset_grid();
	}
	// Lọc mặt hàng (ghi đè query chuẩn của ERPNext khi là Kho văn phòng)
	miyano_set_item_query(frm);
	if (on) {
		if (!frm.doc.schedule_date) frm.set_value("schedule_date", miyano_default_date(frm));
		(frm.doc.items || []).forEach((r) => {
			if (!r.schedule_date)
				frappe.model.set_value(
					r.doctype,
					r.name,
					"schedule_date",
					frm.doc.schedule_date || miyano_default_date(frm)
				);
			if (r.warehouse !== MIYANO_OFFICE_WH)
				frappe.model.set_value(r.doctype, r.name, "warehouse", MIYANO_OFFICE_WH);
		});
	}
	frm.refresh_fields();
}

frappe.ui.form.on("Material Request", {
	onload(frm) {
		miyano_apply_office_mode(frm);
	},
	onload_post_render(frm) {
		miyano_apply_office_mode(frm);
		setTimeout(() => miyano_set_item_query(frm), 500);
	},
	material_request_type(frm) {
		setTimeout(() => miyano_set_item_query(frm), 300);
	},
	refresh(frm) {
		miyano_apply_office_mode(frm);
		setTimeout(() => miyano_set_item_query(frm), 300);
		if (
			miyano_is_office(frm) &&
			frm.doc.docstatus === 1 &&
			frm.doc.material_request_type === "Purchase" &&
			!["Stopped", "Received"].includes(frm.doc.status)
		) {
			frm.add_custom_button(
				__("Create Purchase Invoice (Office Supplies)"),
				() => {
					frappe
						.new_doc("Purchase Invoice", {
							update_stock: 1,
							set_warehouse: MIYANO_OFFICE_WH,
							ignore_pricing_rule: 1,
						})
						.then(() => {
							let n = 0;
							const t = setInterval(() => {
								n++;
								const f = cur_frm;
								if (!f || f.doctype !== "Purchase Invoice" || !f.doc.__islocal) {
									if (n > 20) clearInterval(t);
									return;
								}
								clearInterval(t);
								setTimeout(() => {
									f.doc.items = [];
									(frm.doc.items || []).forEach((r) => {
										const pending = flt(r.stock_qty) - flt(r.received_qty);
										if (pending <= 0) return;
										f.add_child("items", {
											item_code: r.item_code,
											item_name: r.item_name,
											description: r.description,
											uom: r.uom,
											stock_uom: r.stock_uom,
											conversion_factor: r.conversion_factor || 1,
											qty: pending / (r.conversion_factor || 1),
											warehouse: MIYANO_OFFICE_WH,
											material_request: frm.doc.name,
											material_request_item: r.name,
											rate: 0,
											price_list_rate: 0,
										});
									});
									f.refresh_field("items");
									frappe.show_alert({
										message: __(
											"Fetched items from {0}. Select a supplier and enter the rates from the invoice.",
											[frm.doc.name]
										),
										indicator: "blue",
									});
								}, 800);
							}, 250);
						});
				},
				__("Create")
			);
		}
	},
	set_warehouse(frm) {
		miyano_apply_office_mode(frm);
	},
	transaction_date(frm) {
		if (miyano_is_office(frm)) frm.set_value("schedule_date", miyano_default_date(frm));
	},
	validate(frm) {
		if (!miyano_is_office(frm)) return;
		const d = frm.doc.schedule_date || miyano_default_date(frm);
		(frm.doc.items || []).forEach((r) => {
			if (!r.schedule_date) r.schedule_date = d;
			if (!r.warehouse) r.warehouse = MIYANO_OFFICE_WH;
		});
	},
});

frappe.ui.form.on("Material Request Item", {
	items_add(frm, cdt, cdn) {
		if (!miyano_is_office(frm)) return;
		frappe.model.set_value(
			cdt,
			cdn,
			"schedule_date",
			frm.doc.schedule_date || miyano_default_date(frm)
		);
		frappe.model.set_value(cdt, cdn, "warehouse", MIYANO_OFFICE_WH);
	},
});

// ---- Client Script gốc: Material Request - Trạng thái PO theo NCC ----
// Hiển thị NCC đã có Đơn mua hàng và thay hộp thoại Tạo > Purchase Order bằng bảng trạng thái theo NCC
// Dữ liệu: Server Script API miyano_mr_po_status. Chặn trùng thực sự: Server Script "Mua hàng - PO chặn trùng từ Yêu cầu vật tư"
frappe.ui.form.on("Material Request", {
	refresh(frm) {
		if (frm.doc.docstatus !== 1 || frm.doc.material_request_type !== "Purchase") return;
		const lbl = __("Purchase Order");
		if (frm.custom_buttons && frm.custom_buttons[lbl]) {
			frm.remove_custom_button(lbl, __("Create"));
			frm.add_custom_button(
				lbl,
				function () {
					miyano_po_dialog(frm);
				},
				__("Create")
			);
		}
		frappe
			.call({ method: "miyano_mr_po_status", args: { mr: frm.doc.name } })
			.then(function (r) {
				const seen = {},
					list = [];
				(r.message || []).forEach(function (g) {
					g.pos.forEach(function (p) {
						if (!seen[p.name]) {
							seen[p.name] = 1;
							list.push(p);
						}
					});
				});
				if (!list.length) return;
				frm.dashboard.set_headline_alert(
					__("Purchase Orders created for suppliers:") +
						" " +
						list
							.map(function (p) {
								return (
									"<b>" +
									frappe.utils.escape_html(p.supplier_name || "") +
									"</b> (<a href='/app/purchase-order/" +
									p.name +
									"'>" +
									p.name +
									"</a>" +
									(p.docstatus === 0
										? " – " + __("Draft", null, "Purchase Order status")
										: "") +
									")"
								);
							})
							.join("; "),
					"blue"
				);
			});
	},
});

function miyano_po_dialog(frm) {
	frappe
		.call({ method: "miyano_mr_po_status", args: { mr: frm.doc.name }, freeze: true })
		.then(function (r) {
			const rows = r.message || [];
			const d = new frappe.ui.Dialog({
				title: __("Create Purchase Orders by Supplier"),
				size: "large",
				fields: [{ fieldtype: "HTML", fieldname: "t" }],
			});
			const body = rows
				.map(function (x, i) {
					const pos =
						x.pos
							.map(function (p) {
								return (
									"<a href='/app/purchase-order/" +
									p.name +
									"'>" +
									p.name +
									"</a> <span class='text-muted'>(" +
									(p.docstatus === 0
										? __("Draft")
										: __("Approved", null, "miyano_erp")) +
									")</span>"
								);
							})
							.join("<br>") || "—";
					const action =
						x.done < x.total
							? "<button class='btn btn-xs btn-primary' data-i='" +
							  i +
							  "'>" +
							  (x.pos.length
									? __("Create PO for Remaining Items")
									: __("Create PO")) +
							  "</button>"
							: __("<span class='indicator-pill green'>Fully Ordered</span>");
					const name = x.supplier
						? "<b>" +
						  frappe.utils.escape_html(x.supplier) +
						  "</b><br><small class='text-muted'>" +
						  frappe.utils.escape_html(x.supplier_name || "") +
						  "</small>"
						: __("<i>No supplier assigned to the items</i>");
					return (
						"<tr><td>" +
						name +
						"</td><td>" +
						__("{0}/{1} items", [x.done, x.total]) +
						"</td><td>" +
						pos +
						"</td><td>" +
						action +
						"</td></tr>"
					);
				})
				.join("");
			d.fields_dict.t.$wrapper.html(
				__(
					"<table class='table table-bordered'><thead><tr><th>Supplier</th><th>Ordered</th><th>Purchase Order</th><th></th></tr></thead><tbody>"
				) +
					body +
					"</tbody></table>" +
					__(
						"<div class='text-muted small'>Items already ordered in full are not added to a new Purchase Order. The system blocks saving a duplicate (including against Draft orders).</div>"
					)
			);
			d.$wrapper.on("click", "button[data-i]", function (e) {
				const x = rows[e.currentTarget.dataset.i];
				d.hide();
				frappe.model.open_mapped_doc({
					method: "erpnext.stock.doctype.material_request.material_request.make_purchase_order",
					frm: frm,
					args: { default_supplier: x.supplier || null },
					run_link_triggers: true,
				});
			});
			d.show();
		});
}
