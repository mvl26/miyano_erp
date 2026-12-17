frappe.ui.form.on("Warehouse Location Setup", {
	refresh(frm) {
		if (frm.is_new()) return;

		if (frm.doc.trang_thai === "Chưa bật") {
			frm.add_custom_button(__("Preview Conversion"), () => xem_truoc(frm));
		}
		if (frm.doc.trang_thai === "Đang bật") {
			frm.add_custom_button(__("Disable Location Management"), () =>
				goi(frm, "tat", __("Location management disabled."))
			);
			frm.add_custom_button(__("Resync"), () => goi(frm, "dong_bo_lai", __("Resynced.")));
		}
		if (["Đã tắt", "Cần đồng bộ lại"].includes(frm.doc.trang_thai)) {
			frm.add_custom_button(__("Resync"), () => goi(frm, "dong_bo_lai", __("Resynced.")));
		}
	},
});

function xem_truoc(frm) {
	frappe.call({
		method: "miyano_erp.warehouse_operations.vitri.bat_kho.xem_truoc",
		args: { kho: frm.doc.kho },
		freeze: true,
		callback: (r) => {
			const k = r.message;
			const canh_bao = (k.canh_bao || [])
				.map((c) => `<li>${frappe.utils.escape_html(c)}</li>`)
				.join("");
			frappe.confirm(
				__(
					'<p>This will post <b>{0}</b> ledger entries for <b>{1}</b> items, <b>{2}</b> batches — all into the "Unassigned" bin.</p>',
					[k.so_dong, k.so_mat_hang, k.so_lo]
				) +
					(canh_bao ? `<ul>${canh_bao}</ul>` : "") +
					"<p>" +
					__("Enable location management for this warehouse?") +
					"</p>",
				() => goi(frm, "bat", __("Location management enabled."))
			);
		},
	});
}

function goi(frm, phuong_thuc, thong_bao) {
	frappe.call({
		method: `miyano_erp.warehouse_operations.vitri.bat_kho.${phuong_thuc}`,
		args: { kho: frm.doc.kho },
		freeze: true,
		callback: () => {
			frappe.show_alert({ message: thong_bao, indicator: "green" });
			frm.reload_doc();
		},
	});
}
