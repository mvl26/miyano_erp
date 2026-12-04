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
				__("Đồ dùng văn phòng: nhập đơn giá theo hóa đơn nhà cung cấp cho dòng {0}", [
					noRate.map((r) => r.idx).join(", "),
				])
			);
		const mixed = (frm.doc.items || []).filter(
			(r) => r.warehouse === MIYANO_OFFICE_WH && !miyano_is_office_row(r)
		);
		if (mixed.length)
			frappe.throw(
				__(
					"Kho văn phòng chỉ dùng cho đồ dùng văn phòng (nhóm KVP-01..04). Kiểm tra dòng {0}",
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
