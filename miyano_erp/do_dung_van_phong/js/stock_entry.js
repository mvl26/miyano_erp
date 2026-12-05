// ---- Client Script gốc: Stock Entry - Che do do dung van phong ----
// Thân script là Client Script gốc (KIT_04, 05/12/2026; sửa lần cuối 2026-10-25 08:08), chỉ định dạng lại
// bằng prettier: cây cú pháp giống hệt bản trong tests/goc/client_scripts.json.
// Bọc trong hàm tự gọi: Frappe nối mọi file JS của cùng một DocType vào MỘT hàm, nên hằng / hàm
// khai ở cấp cao nhất trùng tên với file khác sẽ làm hỏng cả form. Client Script gốc chạy riêng.
(function () {
	// Đồ dùng văn phòng: phiếu kho liên quan Kho văn phòng chỉ thao tác với nhóm KVP-01..04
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
		frm.__miyano_office ||
		frm.doc.from_warehouse === MIYANO_OFFICE_WH ||
		frm.doc.to_warehouse === MIYANO_OFFICE_WH ||
		(frm.doc.items || []).some(
			(r) => r.s_warehouse === MIYANO_OFFICE_WH || r.t_warehouse === MIYANO_OFFICE_WH
		);

	// Bảng mặt hàng khi thao tác Kho văn phòng: cột mã hiển thị tên mặt hàng; phiếu xuất (Material Issue) ẩn Kho đích
	function miyano_office_grid(frm, on) {
		const grid = frm.fields_dict.items && frm.fields_dict.items.grid;
		if (!grid) return;
		window.__miyano_office_se = window.__miyano_office_se || new Set();
		if (on) window.__miyano_office_se.add(frm.doc.name);
		else window.__miyano_office_se.delete(frm.doc.name);
		if (!frappe.form.__miyano_item_lf) {
			const orig = frappe.form.link_formatters["Item"];
			frappe.form.__miyano_item_lf = orig || true;
			frappe.form.link_formatters["Item"] = function (value, doc, df) {
				if (
					doc &&
					doc.doctype === "Stock Entry Detail" &&
					doc.item_name &&
					window.__miyano_office_se.has(doc.parent)
				)
					return doc.item_name;
				return orig ? orig(value, doc, df) : value;
			};
		}
		const issue = on && frm.doc.purpose === "Material Issue";
		const key = (on ? "1" : "0") + (issue ? "1" : "0");
		if (grid.__miyano_key === key) return;
		grid.__miyano_key = key;
		const ic = grid.get_docfield("item_code"),
			tw = grid.get_docfield("t_warehouse");
		if (!grid.__miyano_orig)
			grid.__miyano_orig = { label: ic.label, columns: ic.columns, tw_hidden: tw.hidden };
		const o = grid.__miyano_orig;
		ic.label = on ? __("Tên mặt hàng") : o.label;
		ic.columns = on ? 4 : o.columns;
		tw.hidden = issue ? 1 : o.tw_hidden;
		if (issue)
			(frm.doc.items || []).forEach((r) => {
				if (r.t_warehouse) frappe.model.set_value(r.doctype, r.name, "t_warehouse", "");
			});
		if (grid.header_row) {
			grid.header_row.wrapper.remove();
			grid.header_row = null;
		}
		if (grid.header_search) {
			grid.header_search.wrapper && grid.header_search.wrapper.remove();
			grid.header_search = null;
		}
		grid.grid_rows_by_docname = {};
		grid.reset_grid();
	}
	function miyano_apply(frm) {
		if (
			frm.doc.__islocal &&
			window.__miyano_office_next === "issue" &&
			frm.doc.docstatus === 0
		) {
			window.__miyano_office_next = null;
			frm.__miyano_office = true;
			setTimeout(() => {
				if (!frm.doc.from_warehouse) frm.set_value("from_warehouse", MIYANO_OFFICE_WH);
			}, 600);
		}
		if (
			frm.doc.docstatus === 0 &&
			frm.doc.__islocal &&
			(frm.doc.from_warehouse === MIYANO_OFFICE_WH ||
				frm.doc.to_warehouse === MIYANO_OFFICE_WH)
		)
			frm.__miyano_office = true;
		// ERPNext xóa kho khi đổi loại phiếu -> đặt lại Kho văn phòng làm kho xuất
		if (
			frm.__miyano_office &&
			frm.doc.docstatus === 0 &&
			!frm.doc.from_warehouse &&
			!frm.doc.to_warehouse &&
			["Material Issue", "Material Transfer"].includes(frm.doc.purpose)
		)
			frm.set_value("from_warehouse", MIYANO_OFFICE_WH);
		const on = miyano_is_office(frm);
		miyano_hide(frm, ["scan_barcode", "last_scanned_warehouse"], on);
		miyano_office_grid(frm, on);
		miyano_override_item_query(frm, miyano_is_office, { is_stock_item: 1 });
		if (on && frm.doc.docstatus === 0) {
			(frm.doc.items || []).forEach((r) => {
				if (frm.doc.from_warehouse === MIYANO_OFFICE_WH && !r.s_warehouse)
					frappe.model.set_value(r.doctype, r.name, "s_warehouse", MIYANO_OFFICE_WH);
				if (frm.doc.to_warehouse === MIYANO_OFFICE_WH && !r.t_warehouse)
					frappe.model.set_value(r.doctype, r.name, "t_warehouse", MIYANO_OFFICE_WH);
			});
		}
	}
	frappe.ui.form.on("Stock Entry", {
		onload(frm) {
			miyano_apply(frm);
		},
		purpose(frm) {
			setTimeout(() => miyano_apply(frm), 300);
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
		from_warehouse(frm) {
			miyano_apply(frm);
		},
		to_warehouse(frm) {
			miyano_apply(frm);
		},
		stock_entry_type(frm) {
			setTimeout(() => miyano_apply(frm), 300);
		},
		validate(frm) {
			if (!miyano_is_office(frm)) return;
			const bad = (frm.doc.items || []).filter(
				(r) =>
					(r.s_warehouse === MIYANO_OFFICE_WH || r.t_warehouse === MIYANO_OFFICE_WH) &&
					!miyano_is_office_row(r)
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
	frappe.ui.form.on("Stock Entry Detail", {
		items_add(frm, cdt, cdn) {
			if (frm.doc.from_warehouse === MIYANO_OFFICE_WH)
				frappe.model.set_value(cdt, cdn, "s_warehouse", MIYANO_OFFICE_WH);
			if (frm.doc.to_warehouse === MIYANO_OFFICE_WH)
				frappe.model.set_value(cdt, cdn, "t_warehouse", MIYANO_OFFICE_WH);
		},
	});
})();
