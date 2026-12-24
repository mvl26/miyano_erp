// Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

frappe.ui.form.on("TBYT Decision Import", {
	refresh(frm) {
		if (frm.is_new() || !frm.perm[0]?.write) return;
		frm.add_custom_button(__("Check File"), () => da_luu(frm, () => kiem_thu(frm)));
		frm.add_custom_button(__("Import Decisions"), () =>
			da_luu(frm, () =>
				frappe.confirm(
					__(
						"Import the decisions in this file? The control status of the items changes immediately."
					),
					() => nhap_tung_me(frm)
				)
			)
		).addClass("btn-primary");
	},
});

function da_luu(frm, lam) {
	if (frm.is_dirty()) {
		frappe.msgprint(__("Please save the document first."));
		return;
	}
	lam();
}

async function kiem_thu(frm) {
	const { message } = await frappe.call({
		method: "miyano_erp.tbyt.chuyen_du_lieu.kiem_thu",
		args: { name: frm.doc.name },
		type: "GET",
		freeze: true,
	});
	if (message) hien_ket_qua(__("Check result. Nothing was imported."), message);
}

// Máy chủ mỗi lần chỉ xét một mẻ dòng: gọi tới khi không còn dòng nào chưa xét.
async function nhap_tung_me(frm) {
	const tong_hop = { xong: [], bo_qua: [], loi: [] };
	let tiep_tuc = 0;
	let ket_qua;
	try {
		do {
			({ message: ket_qua } = await frappe.call({
				method: "miyano_erp.tbyt.chuyen_du_lieu.nhap",
				args: { name: frm.doc.name, tiep_tuc },
				freeze: true,
			}));
			if (!ket_qua) return;
			tiep_tuc = 1;
			for (const loai in tong_hop) tong_hop[loai].push(...ket_qua[loai]);
			frappe.show_progress(
				__("Import Decisions"),
				ket_qua.tong - ket_qua.con_lai,
				ket_qua.tong
			);
		} while (ket_qua.con_lai);
		hien_ket_qua(__("Import finished."), tong_hop);
	} finally {
		frappe.hide_progress();
		frm.reload_doc();
	}
}

function hien_ket_qua(tieu_de, { xong, bo_qua, loi }) {
	const o = (chu) => `<td>${frappe.utils.escape_html(String(chu ?? ""))}</td>`;
	const hang = (nhan) => (d) => `<tr>${o(d.dong)}${o(d.mat_hang)}${o(nhan)}${o(d.ly_do)}</tr>`;
	const cac_hang = [...loi.map(hang(__("Error"))), ...bo_qua.map(hang(__("Skipped")))];
	const bang = cac_hang.length
		? `<table class="table table-bordered"><thead><tr>
			<th>${__("Row", null, "TBYT Decision Import Item")}</th>
			<th>${__("Item Code")}</th>
			<th>${__("Result", null, "TBYT Decision Import Item")}</th>
			<th>${__("Reason")}</th>
		</tr></thead><tbody>${cac_hang.join("")}</tbody></table>`
		: "";
	const dem = __("Valid: {0}. Skipped: {1}. Errors: {2}.", [
		xong.length,
		bo_qua.length,
		loi.length,
	]);
	frappe.msgprint({ title: tieu_de, message: `<p>${dem}</p>${bang}`, wide: true });
}
