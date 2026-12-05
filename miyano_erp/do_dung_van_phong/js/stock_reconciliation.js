// ---- Client Script gốc: Stock Reconciliation - Che do do dung van phong ----
// Thân script là Client Script gốc (KIT_04, 05/12/2026; sửa lần cuối 2026-10-25 09:13), chỉ định dạng lại
// bằng prettier: cây cú pháp giống hệt bản trong tests/goc/client_scripts.json.
// Bọc trong hàm tự gọi: Frappe nối mọi file JS của cùng một DocType vào MỘT hàm, nên hằng / hàm
// khai ở cấp cao nhất trùng tên với file khác sẽ làm hỏng cả form. Client Script gốc chạy riêng.
(function () {
	// Đồ dùng văn phòng: kiểm kê Kho văn phòng chỉ với nhóm KVP-01..04
	const MIYANO_OFFICE_WH = "Kho văn phòng - M";
	const MIYANO_OFFICE_GROUPS = [
		"KVP-01 Văn phòng phẩm",
		"KVP-02 Mực in & vật tư máy in",
		"KVP-03 Đồ dùng nhà bếp & vệ sinh",
		"KVP-04 Đồ dùng văn phòng lâu bền",
	];
	const miyano_is_office_row = (r) =>
		MIYANO_OFFICE_GROUPS.includes(r.item_group) ||
		/^(VPP|MIN|BEP|LBN)-/.test(r.item_code || "");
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
		(frm.doc.items || []).some((r) => r.warehouse === MIYANO_OFFICE_WH);
	// Bảng mặt hàng của phiếu Kho văn phòng: ẩn cột Kho, Mã chỉ hiện mã, thêm cột Tên mặt hàng
	function miyano_office_grid(frm) {
		const run = () => {
			const grid = frm.fields_dict.items && frm.fields_dict.items.grid;
			if (!grid || !grid.docfields) return;
			const on = miyano_is_office(frm);
			const f = (n) => grid.docfields.find((x) => x.fieldname === n) || {};
			const is_office_layout =
				!!f("item_name").in_list_view &&
				!f("warehouse").in_list_view &&
				f("item_code").columns === 3;
			if (on !== is_office_layout) {
				const P = on
					? [
							["warehouse", "in_list_view", 0],
							["item_name", "in_list_view", 1],
							["item_code", "columns", 3],
							["item_name", "columns", 3],
							["item_code", "formatter", (v) => frappe.utils.escape_html(v || "")],
					  ]
					: [
							["warehouse", "in_list_view", 1],
							["item_name", "in_list_view", 0],
							["item_code", "columns", 3],
							["item_name", "columns", 0],
							["item_code", "formatter", null],
					  ];
				P.forEach(([fn, p, v]) => grid.update_docfield_property(fn, p, v));
			}
			if (!document.getElementById("miyano-office-grid-css")) {
				const st = document.createElement("style");
				st.id = "miyano-office-grid-css";
				st.textContent =
					'.miyano-office-grid .grid-row [data-fieldname="item_code"], .miyano-office-grid .grid-row [data-fieldname="item_name"]{text-align:left!important;justify-content:flex-start!important}.miyano-office-grid .grid-row [data-fieldname="item_code"] .static-area, .miyano-office-grid .grid-row [data-fieldname="item_name"] .static-area{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;text-align:left}';
				document.head.appendChild(st);
			}
			$(grid.wrapper).toggleClass("miyano-office-grid", !!on);
			const vis = (grid.visible_columns || []).map((c) => c[0].fieldname);
			const ok = on
				? !vis.includes("warehouse") && vis.includes("item_name")
				: !vis.includes("item_name");
			if (!ok) grid.reset_grid();
		};
		run();
		setTimeout(run, 300);
		setTimeout(run, 1000);
	}
	function miyano_apply(frm) {
		const on = miyano_is_office(frm);
		miyano_office_grid(frm);
		miyano_hide(frm, ["scan_barcode", "last_scanned_warehouse"], on);
		miyano_override_item_query(frm, miyano_is_office, { is_stock_item: 1 });
		if (on && frm.doc.docstatus === 0)
			(frm.doc.items || []).forEach((r) => {
				if (!r.warehouse)
					frappe.model.set_value(r.doctype, r.name, "warehouse", MIYANO_OFFICE_WH);
			});
	}
	frappe.ui.form.on("Stock Reconciliation", {
		onload(frm) {
			miyano_apply(frm);
		},
		onload_post_render(frm) {
			setTimeout(() => miyano_apply(frm), 500);
		},
		refresh(frm) {
			miyano_apply(frm);
			setTimeout(
				() => miyano_override_item_query(frm, miyano_is_office, { is_stock_item: 1 }),
				300
			);
		},
		set_warehouse(frm) {
			miyano_apply(frm);
		},
		validate(frm) {
			if (!miyano_is_office(frm)) return;
			const bad = (frm.doc.items || []).filter(
				(r) => r.warehouse === MIYANO_OFFICE_WH && !miyano_is_office_row(r)
			);
			if (bad.length)
				frappe.throw(
					__(
						"Kho văn phòng chỉ dùng cho đồ dùng văn phòng (nhóm KVP-01..04). Kiểm tra dòng {0}",
						[bad.map((r) => r.idx).join(", ")]
					)
				);
		},
	});
	frappe.ui.form.on("Stock Reconciliation Item", {
		items_add(frm, cdt, cdn) {
			if (frm.doc.set_warehouse === MIYANO_OFFICE_WH)
				frappe.model.set_value(cdt, cdn, "warehouse", MIYANO_OFFICE_WH);
		},
	});
})();
