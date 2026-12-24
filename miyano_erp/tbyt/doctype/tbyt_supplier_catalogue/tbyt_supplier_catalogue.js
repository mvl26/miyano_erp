// Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

frappe.ui.form.on("TBYT Supplier Catalogue", {
	refresh(frm) {
		// Dòng chỉ đọc từ tệp.
		frm.set_df_property("dong", "cannot_add_rows", true);
		if (frm.is_new() || !frm.perm[0]?.write) return;
		frm.add_custom_button(__("Match Items"), () => {
			if (frm.is_dirty()) {
				frappe.msgprint(__("Please save the document first."));
				return;
			}
			ghep_tung_me(frm);
		});
	},
});

// Máy chủ mỗi lần chỉ xét một mẻ dòng: gọi tới khi không còn dòng nào chưa xét.
async function ghep_tung_me(frm) {
	let ket_qua;
	let tiep_tuc = 0;
	try {
		do {
			({ message: ket_qua } = await frappe.call({
				method: "miyano_erp.tbyt.nhap_phu_luc.ghep",
				args: { catalogue: frm.doc.name, tiep_tuc },
				freeze: true,
			}));
			if (!ket_qua) return;
			tiep_tuc = 1;
			frappe.show_progress(__("Match Items"), ket_qua.tong - ket_qua.con_lai, ket_qua.tong);
		} while (ket_qua.con_lai);
		frappe.msgprint(
			__("Matched: {0}. Needs attention: {1}.", [ket_qua.da_ghep, ket_qua.can_xu_ly])
		);
	} finally {
		frappe.hide_progress();
		frm.reload_doc();
	}
}
