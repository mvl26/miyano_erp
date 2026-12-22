// ---- Client Script gốc: Purchase Invoice - Gia do dung van phong theo hoa don ----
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

// Form rút gọn cho hóa đơn mua đồ dùng văn phòng: chỉ hiện chuỗi đánh số, nhà cung cấp, đã thanh toán, số/ngày hóa đơn
// (+ bảng mặt hàng). Các trường khác ẩn; mặc định: Kho văn phòng, cập nhật tồn kho, VND, bỏ qua quy tắc giá, đã thanh toán bằng tiền mặt.
const MIYANO_PI_VISIBLE = [
	"naming_series",
	"supplier",
	"is_paid",
	"bill_no",
	"bill_date",
	"items",
]; // thanh toán mặc định: Tiền mặt (Cash → TK 111)
const MIYANO_LAYOUT_TYPES = ["Section Break", "Column Break", "Tab Break", "Fold", "Heading"];
function miyano_simple_layout(frm, on) {
	let changed = false;
	frappe.get_meta(frm.doctype).fields.forEach((mdf) => {
		if (MIYANO_LAYOUT_TYPES.includes(mdf.fieldtype)) return;
		const f = frm.fields_dict[mdf.fieldname];
		if (!f || !f.df) return;
		const hide = on ? !MIYANO_PI_VISIBLE.includes(mdf.fieldname) : !!mdf.hidden;
		if (!!f.df.hidden !== hide) {
			f.df.hidden = hide ? 1 : 0;
			changed = true;
		}
	});
	if (changed) frm.refresh_fields();
	// ẩn các tab phụ (Thanh toán, Địa chỉ & liên hệ, Điều khoản, Thông tin thêm...), chỉ giữ tab Chi tiết
	const tabs = (frm.layout && frm.layout.tabs) || [];
	if (!frm.__miyano_tab_orig) {
		frm.__miyano_tab_orig = {};
		tabs.forEach((t) => {
			if (t.df && t.df.fieldname)
				frm.__miyano_tab_orig[t.df.fieldname] = t.df.hidden ? 1 : 0;
		});
	}
	tabs.forEach((t) => {
		if (!t.df || !t.df.fieldname || t.df.fieldname === "__details") return;
		const hide = on ? 1 : frm.__miyano_tab_orig[t.df.fieldname] || 0;
		if ((t.df.hidden ? 1 : 0) !== hide) {
			t.df.hidden = hide;
			if (t.refresh) t.refresh();
		}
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
		if (!frm.doc.update_stock) frm.set_value("update_stock", 1);
		if (frm.doc.currency !== "VND") frm.set_value("currency", "VND");
		if (frm.is_new() && !frm.doc.__miyano_paid_default) {
			frm.doc.__miyano_paid_default = 1;
			if (!frm.doc.is_paid) frm.set_value("is_paid", 1);
		}
		if (frm.doc.is_paid && !frm.doc.mode_of_payment) frm.set_value("mode_of_payment", "Cash");
	}
	frm.toggle_reqd("bill_no", on);
	frm.toggle_reqd("bill_date", on);
	miyano_simple_layout(frm, on);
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
frappe.ui.form.on("Purchase Invoice", {
	onload(frm) {
		miyano_apply(frm);
	},
	onload_post_render(frm) {
		setTimeout(() => miyano_apply(frm), 500);
	},
	refresh(frm) {
		miyano_apply(frm);
		setTimeout(() => {
			miyano_override_item_query(frm, miyano_is_office, { is_purchase_item: 1 });
			miyano_simple_layout(frm, miyano_is_office(frm));
		}, 400);
	},
	set_warehouse(frm) {
		miyano_apply(frm);
	},
	supplier(frm) {
		setTimeout(() => miyano_apply(frm), 800);
	},
	is_paid(frm) {
		setTimeout(() => miyano_apply(frm), 300);
	},
	update_stock(frm) {
		setTimeout(() => miyano_apply(frm), 300);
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
frappe.ui.form.on("Purchase Invoice Item", {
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
