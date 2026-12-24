// Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

frappe.ui.form.on("TBYT Decision Import", {
	refresh(frm) {
		if (frm.is_new() || !frm.doc.__onload?.co_the_duyet) return;
		// Nhập chỉ mở từ bảng kết quả kiểm tra: người bấm thấy sẽ ghi gì, và máy chủ đòi mã băm của tệp đó.
		frm.add_custom_button(__("Check File"), () => {
			if (frm.is_dirty()) {
				frappe.msgprint(__("Please save the document first."));
				return;
			}
			kiem_thu(frm);
		}).addClass("btn-primary");
	},
});

async function kiem_thu(frm) {
	const { message: thu } = await frappe.call({
		method: "miyano_erp.tbyt.chuyen_du_lieu.kiem_thu",
		args: { name: frm.doc.name },
		type: "GET",
		freeze: true,
	});
	if (!thu) return;
	const dem = __("Valid: {0}. Skipped: {1}. Errors: {2}.", [
		thu.hop_le.length,
		thu.bo_qua.length,
		thu.loi.length,
	]);
	const hop = new frappe.ui.Dialog({
		title: __("Check result. Nothing was imported."),
		size: "extra-large",
		fields: [{ fieldtype: "HTML", fieldname: "ket_qua" }],
	});
	hop.fields_dict.ket_qua.$wrapper.html(
		`<p>${dem}</p>${bang_khong_nhap(thu)}${bang_hop_le(thu.hop_le)}`
	);
	if (thu.hop_le.length) {
		hop.set_primary_action(__("Import Decisions"), () => {
			hop.hide();
			nhap_tung_me(frm, thu.ma_bam);
		});
	}
	hop.show();
}

// Máy chủ mỗi lần chỉ xét một mẻ dòng: gọi tới khi không còn dòng nào chưa xét.
async function nhap_tung_me(frm, ma_bam) {
	const tong_hop = { xong: [], canh_bao: [], bo_qua: [], loi: [] };
	let tiep_tuc = 0;
	let ket_qua;
	let da_het = false;
	try {
		do {
			({ message: ket_qua } = await frappe.call({
				method: "miyano_erp.tbyt.chuyen_du_lieu.nhap",
				args: { name: frm.doc.name, ma_bam, tiep_tuc },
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
		da_het = true;
	} finally {
		frappe.hide_progress();
		// Mẻ sau hỏng thì các mẻ trước vẫn đã ghi: phải cho thấy đã nhập tới đâu.
		if (da_het || tiep_tuc) hien_da_nhap(tong_hop, da_het);
		frm.reload_doc();
	}
}

function hien_da_nhap(tong_hop, da_het) {
	const dem = __("Imported: {0}. Skipped: {1}. Errors: {2}.", [
		tong_hop.xong.length,
		tong_hop.bo_qua.length,
		tong_hop.loi.length,
	]);
	const dung = da_het
		? ""
		: `<p>${__(
				"The import stopped before the last row. Check the file again to continue."
		  )}</p>`;
	frappe.msgprint({
		title: da_het ? __("Import finished.") : __("Import not finished"),
		message: `<p>${dem}</p>${dung}${bang_khong_nhap(tong_hop)}`,
		indicator: da_het ? "green" : "orange",
		wide: true,
	});
}

function bang_khong_nhap({ loi, bo_qua, canh_bao }) {
	const hang = (nhan) => (d) => [d.dong, d.mat_hang, nhan, d.ly_do];
	return bang(
		[
			__("Row", null, "TBYT Decision Import Item"),
			__("Item Code"),
			__("Result", null, "TBYT Decision Import Item"),
			__("Reason", null, "TBYT Decision Import Item"),
		],
		[
			...loi.map(hang(__("Error"))),
			...bo_qua.map(hang(__("Skipped"))),
			...canh_bao.map(hang(__("Warning"))),
		]
	);
}

function bang_hop_le(hop_le) {
	return bang(
		[
			__("Row", null, "TBYT Decision Import Item"),
			__("Item Code"),
			__("Item Name"),
			__("Conclusion"),
			__("Device Group"),
			__("Classification"),
			__("Host Device"),
			__("Receipt Check Group"),
			__("Reason", null, "TBYT Decision Import Item"),
			__("Approver", null, "TBYT Decision Import Item"),
			__("Approval Date", null, "TBYT Decision Import Item"),
		],
		hop_le.map((d) => [
			d.dong,
			d.mat_hang,
			d.ten_hang,
			__(d.ket_luan),
			d.nhom && __(d.nhom),
			d.loai,
			d.may_chu,
			d.nhom_nhap_hang && __(d.nhom_nhap_hang),
			d.ly_do,
			d.nguoi_duyet,
			frappe.datetime.str_to_user(d.ngay_duyet),
		])
	);
}

function bang(cot, cac_hang) {
	if (!cac_hang.length) return "";
	const o = (the, chu) => `<${the}>${frappe.utils.escape_html(String(chu ?? ""))}</${the}>`;
	const hang = (the, cac_o) => `<tr>${cac_o.map((chu) => o(the, chu)).join("")}</tr>`;
	const than = cac_hang.map((cac_o) => hang("td", cac_o)).join("");
	return `<div class="table-responsive"><table class="table table-bordered">
		<thead>${hang("th", cot)}</thead><tbody>${than}</tbody></table></div>`;
}
