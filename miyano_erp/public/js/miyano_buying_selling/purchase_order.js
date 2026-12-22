// ---- Client Script gốc: Purchase Order - Auto Shipping Address for Kho Himedic ----
const HM_WH = "Kho Himedic - M";
const HM_ADDR = "CÔNG TY TNHH HI-MEDIC-Shipping";

frappe.ui.form.on("Purchase Order", {
	set_warehouse(frm) {
		// Đổi kho: luôn đặt lại địa chỉ giao hàng Hi-Medic
		if (frm.doc.docstatus === 0 && frm.doc.set_warehouse === HM_WH) {
			frm.set_value("shipping_address", HM_ADDR);
		}
	},
	onload(frm) {
		// Phiếu mới (kể cả Duplicate): kho đã có sẵn nên sự kiện set_warehouse không chạy.
		// Ghi đè địa chỉ giao hàng cũ được sao chép theo Hi-Medic. Chỉ chạy một lần khi mở phiếu.
		if (frm.is_new() && frm.doc.docstatus === 0 && frm.doc.set_warehouse === HM_WH) {
			setTimeout(() => {
				if (frm.doc.shipping_address !== HM_ADDR) {
					frm.set_value("shipping_address", HM_ADDR);
				}
			}, 800);
		}
	},
	refresh(frm) {
		// Phiếu nháp chưa có địa chỉ giao hàng thì tự điền
		if (
			frm.doc.docstatus === 0 &&
			frm.doc.set_warehouse === HM_WH &&
			!frm.doc.shipping_address
		) {
			frm.set_value("shipping_address", HM_ADDR);
		}
	},
});

// ---- Client Script gốc: Purchase Order - Gia do dung van phong theo hoa don ----
// Đồ dùng văn phòng (nhóm KVP-01..04): mặc định Kho văn phòng, chỉ chọn nhóm KVP, giá theo HÓA ĐƠN nhà cung cấp (không dùng bảng giá)
const MIYANO_OFFICE_WH = "Kho văn phòng - M";
const MIYANO_OFFICE_GROUPS = [
	"KVP-01 Văn phòng phẩm",
	"KVP-02 Mực in & vật tư máy in",
	"KVP-03 Đồ dùng nhà bếp & vệ sinh",
	"KVP-04 Đồ dùng văn phòng lâu bền",
];
const miyano_is_office_row = (r) =>
	MIYANO_OFFICE_GROUPS.includes(r.item_group) || /^(VPP|MIN|BEP|LBN)-/.test(r.item_code || "");
function miyano_override_item_query(frm, is_office, extra_filters) {
	const grid = frm.fields_dict.items && frm.fields_dict.items.grid;
	if (!grid) return;
	const fld = grid.get_field("item_code");
	if (!fld) return;
	if (!frm.__miyano_std_q) frm.__miyano_std_q = { fn: fld.get_query || null };
	const q = function (doc, cdt, cdn) {
		if (is_office(frm))
			return {
				query: "erpnext.controllers.queries.item_query",
				filters: Object.assign(
					{ item_group: ["in", MIYANO_OFFICE_GROUPS] },
					extra_filters || {}
				),
			};
		return frm.__miyano_std_q.fn ? frm.__miyano_std_q.fn(doc, cdt, cdn) : {};
	};
	fld.get_query = q;
	frm.set_query("item_code", "items", q);
}
function miyano_hide(frm, fields, on) {
	fields.forEach((f) => {
		if (frm.fields_dict[f]) frm.toggle_display(f, !on);
	});
}

const miyano_is_office = (frm) =>
	frm.doc.set_warehouse === MIYANO_OFFICE_WH ||
	(frm.doc.items || []).some((r) => r.warehouse === MIYANO_OFFICE_WH || miyano_is_office_row(r));
function miyano_apply(frm) {
	const on = miyano_is_office(frm);
	miyano_hide(
		frm,
		[
			"buying_price_list",
			"price_list_currency",
			"plc_conversion_rate",
			"scan_barcode",
			"last_scanned_warehouse",
		],
		on
	);
	miyano_override_item_query(frm, miyano_is_office, { is_purchase_item: 1 });
	if (on && frm.doc.docstatus === 0) {
		if (!frm.doc.ignore_pricing_rule) frm.set_value("ignore_pricing_rule", 1);
		if (!frm.doc.set_warehouse) frm.set_value("set_warehouse", MIYANO_OFFICE_WH);
		(frm.doc.items || []).forEach((r) => {
			if (miyano_is_office_row(r) && r.warehouse !== MIYANO_OFFICE_WH)
				frappe.model.set_value(r.doctype, r.name, "warehouse", MIYANO_OFFICE_WH);
		});
	}
}
function miyano_clear_price(frm, cdt, cdn) {
	const r = locals[cdt][cdn];
	if (!r || !miyano_is_office_row(r)) return;
	frappe.model.set_value(cdt, cdn, {
		price_list_rate: 0,
		discount_percentage: 0,
		discount_amount: 0,
		margin_rate_or_amount: 0,
		rate: 0,
		warehouse: MIYANO_OFFICE_WH,
	});
}
frappe.ui.form.on("Purchase Order", {
	onload(frm) {
		miyano_apply(frm);
	},
	onload_post_render(frm) {
		setTimeout(() => miyano_apply(frm), 500);
	},
	refresh(frm) {
		miyano_apply(frm);
		setTimeout(
			() => miyano_override_item_query(frm, miyano_is_office, { is_purchase_item: 1 }),
			300
		);
	},
	set_warehouse(frm) {
		miyano_apply(frm);
	},
	validate(frm) {
		if (!miyano_is_office(frm)) return;
		const noRate = (frm.doc.items || []).filter(
			(r) => miyano_is_office_row(r) && !(flt(r.rate) > 0)
		);
		if (noRate.length)
			frappe.throw(
				__("Office supplies: enter the rate from the supplier invoice for row(s) {0}", [
					noRate.map((r) => r.idx).join(", "),
				])
			);
		const mixed = (frm.doc.items || []).filter(
			(r) => r.warehouse === MIYANO_OFFICE_WH && !miyano_is_office_row(r)
		);
		if (mixed.length)
			frappe.throw(
				__(
					"The office warehouse is only for office supplies (groups KVP-01..04). Check row(s) {0}",
					[mixed.map((r) => r.idx).join(", ")]
				)
			);
	},
});
frappe.ui.form.on("Purchase Order Item", {
	item_code(frm, cdt, cdn) {
		setTimeout(() => {
			miyano_clear_price(frm, cdt, cdn);
			miyano_apply(frm);
		}, 1200);
	},
	items_add(frm, cdt, cdn) {
		if (frm.doc.set_warehouse === MIYANO_OFFICE_WH)
			frappe.model.set_value(cdt, cdn, "warehouse", MIYANO_OFFICE_WH);
	},
});

// ---- Client Script gốc: Giá mua - PO điền rate theo price list ----
// Chọn bảng giá mua -> điền lại đơn giá các dòng theo bảng giá đó (bỏ qua dòng gắn thỏa thuận khung)
frappe.ui.form.on("Purchase Order", {
	buying_price_list(frm) {
		if (!frm.doc.buying_price_list || frm.doc.docstatus !== 0) return;
		(frm.doc.items || []).forEach((row) => {
			if (!row.item_code || row.blanket_order) return;
			frappe.call({
				method: "get_item_buying_rate",
				args: {
					price_list: frm.doc.buying_price_list,
					item_code: row.item_code,
					uom: row.uom,
					stock_uom: row.stock_uom,
					conversion_factor: row.conversion_factor,
					date: frm.doc.transaction_date,
				},
				async callback(r) {
					const rate = (r.message && r.message.rate) || 0;
					// Đặt lại chiết khấu để đơn giá đúng bằng giá trong bảng giá
					await frappe.model.set_value(
						row.doctype,
						row.name,
						"margin_rate_or_amount",
						0
					);
					await frappe.model.set_value(row.doctype, row.name, "discount_percentage", 0);
					await frappe.model.set_value(row.doctype, row.name, "discount_amount", 0);
					await frappe.model.set_value(row.doctype, row.name, "price_list_rate", rate);
					await frappe.model.set_value(row.doctype, row.name, "rate", rate);
					if (!rate) {
						frappe.show_alert({
							message: __("No buying price for {0} in {1}", [
								row.item_code,
								frm.doc.buying_price_list,
							]),
							indicator: "orange",
						});
					}
				},
			});
		});
	},
});

// ---- Client Script gốc: Purchase Order - Auto Shipping Address for Kho Long Bien ----
// Tu chon Shipping Address khi Set Target Warehouse = Kho Long Bien - M
frappe.ui.form.on("Purchase Order", {
	set_warehouse: function (frm) {
		mvl_ship_addr_long_bien(frm, true);
	},
	onload: function (frm) {
		setTimeout(function () {
			mvl_ship_addr_long_bien(frm, false);
		}, 500);
	},
	refresh: function (frm) {
		mvl_ship_addr_long_bien(frm, false);
	},
});

function mvl_ship_addr_long_bien(frm, force) {
	var WH = "Kho Long Biên - M";
	var ADDR = "VPGD-Kho Miyano Việt Nam-Warehouse";
	if (frm.doc.docstatus !== 0) return;
	if (frm.doc.set_warehouse !== WH) return;
	if (!force && frm.doc.shipping_address) return;
	if (frm.doc.shipping_address === ADDR) return;
	frm.set_value("shipping_address", ADDR);
}

// ---- Client Script gốc: Purchase Order - Tinh trang nhan hang ----
// Hiển thị tình trạng nhận hàng & hóa đơn theo từng dòng PO (chỉ đọc, không ghi dữ liệu)
// Số liệu: received_qty/returned_qty/billed_amt trên PO Item (ERP tự cập nhật từ Purchase Receipt / Purchase Invoice),
// SL đã lập HĐ và danh sách chứng từ lấy từ Purchase Receipt Item / Purchase Invoice Item đã submit.
frappe.ui.form.on("Purchase Order", {
	refresh(frm) {
		mvl_render_po_receipt_status(frm);
	},
});

async function mvl_render_po_receipt_status(frm) {
	const fd = frm.fields_dict.custom_tinh_trang_nhan_hang;
	if (!fd) return;
	if (frm.doc.docstatus !== 1 || !(frm.doc.items || []).length) {
		fd.$wrapper.empty();
		return;
	}
	fd.$wrapper.html(__('<div class="text-muted small">Loading receipt status...</div>'));
	const ids = frm.doc.items.map((d) => d.name);
	let pr, pi;
	try {
		[pr, pi] = await Promise.all([
			frappe.call({
				method: "frappe.client.get_list",
				args: {
					doctype: "Purchase Receipt Item",
					parent: "Purchase Receipt",
					filters: { purchase_order_item: ["in", ids], docstatus: 1 },
					fields: ["parent", "purchase_order_item", "stock_qty"],
					limit_page_length: 0,
				},
			}),
			frappe.call({
				method: "frappe.client.get_list",
				args: {
					doctype: "Purchase Invoice Item",
					parent: "Purchase Invoice",
					filters: { po_detail: ["in", ids], docstatus: 1 },
					fields: ["parent", "po_detail", "stock_qty"],
					limit_page_length: 0,
				},
			}),
		]);
	} catch (e) {
		fd.$wrapper.html(
			__(
				'<div class="text-muted small">Could not load the receipt status (check your permission to view Purchase Receipts / Purchase Invoices).</div>'
			)
		);
		return;
	}
	const esc = frappe.utils.escape_html;
	const prMap = {},
		piMap = {},
		piQty = {};
	(pr.message || []).forEach((r) => {
		(prMap[r.purchase_order_item] = prMap[r.purchase_order_item] || new Set()).add(r.parent);
	});
	(pi.message || []).forEach((r) => {
		(piMap[r.po_detail] = piMap[r.po_detail] || new Set()).add(r.parent);
		piQty[r.po_detail] = (piQty[r.po_detail] || 0) + flt(r.stock_qty);
	});
	const link = (dt, set) =>
		[...(set || [])]
			.map(
				(n) =>
					'<a href="/app/' +
					frappe.router.slug(dt) +
					"/" +
					encodeURIComponent(n) +
					'">' +
					esc(n) +
					"</a>"
			)
			.join("<br>") || '<span class="text-muted">—</span>';
	const num = (v) => format_number(v, null, 0);
	let rows = "",
		tOrd = 0,
		tRec = 0;
	frm.doc.items.forEach((d, i) => {
		const ord = flt(d.stock_qty || d.qty),
			rec = flt(d.received_qty),
			ret = flt(d.returned_qty);
		const rem = Math.max(ord - rec, 0);
		tOrd += ord;
		tRec += Math.min(rec, ord);
		const color = rem > 0 ? (rec > 0 ? "orange" : "red") : "green";
		rows +=
			"<tr>" +
			"<td>" +
			(i + 1) +
			"</td>" +
			"<td><b>" +
			esc(d.item_code) +
			'</b><br><small class="text-muted">' +
			esc(d.item_name || "") +
			"</small></td>" +
			"<td>" +
			esc(d.stock_uom || d.uom || "") +
			"</td>" +
			'<td class="text-right">' +
			num(ord) +
			"</td>" +
			'<td class="text-right">' +
			num(rec) +
			"</td>" +
			'<td class="text-right">' +
			(ret ? num(ret) : "") +
			"</td>" +
			'<td class="text-right"><span class="indicator-pill ' +
			color +
			'">' +
			num(rem) +
			"</span></td>" +
			'<td class="text-right">' +
			num(piQty[d.name] || 0) +
			"</td>" +
			'<td class="text-right">' +
			format_currency(d.billed_amt || 0, frm.doc.currency, 0) +
			"</td>" +
			"<td>" +
			link("Purchase Receipt", prMap[d.name]) +
			"</td>" +
			"<td>" +
			link("Purchase Invoice", piMap[d.name]) +
			"</td>" +
			"</tr>";
	});
	fd.$wrapper.html(
		'<div style="margin-top:8px">' +
			__(
				'<div class="control-label" style="font-weight:600;margin-bottom:6px">Receipt & Billing Status</div>'
			) +
			'<div style="overflow-x:auto"><table class="table table-bordered table-sm" style="margin:0;font-size:12px">' +
			"<thead><tr>" +
			__(
				'<th>#</th><th>Item</th><th>Stock UOM</th><th class="text-right">Ordered</th><th class="text-right">Received</th>'
			) +
			__(
				'<th class="text-right">Returned</th><th class="text-right">To Receive</th><th class="text-right">Billed Qty</th>'
			) +
			__(
				'<th class="text-right">Billed Amount</th><th>Purchase Receipt</th><th>Purchase Invoice</th>'
			) +
			"</tr></thead><tbody>" +
			rows +
			"</tbody></table></div>" +
			'<div class="text-muted small" style="margin-top:6px">' +
			__("Received {0}/{1} ({2}%) · Billed {3}% · Only submitted documents are counted.", [
				num(tRec),
				num(tOrd),
				format_number(frm.doc.per_received, null, 1),
				format_number(frm.doc.per_billed, null, 1),
			]) +
			"</div></div>"
	);
}
