// ---- Client Script gốc: Sales Order - Thue suat trong Items ----
// Bảng Items của Sales Order: cột Item Tax Template chỉ hiển thị thuế suất (VD "5%")
(function () {
	const prev = frappe.form.link_formatters["Item Tax Template"];
	if (prev && prev.__miyano) return;
	const f = function (value, doc, df) {
		if (
			doc &&
			doc.doctype === "Sales Order Item" &&
			(!df || df.fieldname === "item_tax_template")
		) {
			const m = String(value || "").match(/(\d+(?:[.,]\d+)?)\s*%/);
			if (m) return m[1] + "%";
		}
		return prev ? prev(value, doc, df) : value;
	};
	f.__miyano = true;
	frappe.form.link_formatters["Item Tax Template"] = f;
})();
frappe.ui.form.on("Sales Order", {
	refresh: function (frm) {
		// Dựng lại các dòng bảng Items để áp đúng thứ tự cột đã cấu hình
		const grid = frm.fields_dict.items && frm.fields_dict.items.grid;
		if (!grid) return;
		grid.visible_columns = null;
		(grid.grid_rows || []).forEach(function (r) {
			r.wrapper && r.wrapper.remove();
		});
		grid.grid_rows = [];
		grid.grid_rows_by_docname = {};
		grid.refresh();
	},
});
