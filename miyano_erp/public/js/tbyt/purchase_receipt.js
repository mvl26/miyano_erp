// Copyright (c) 2026, Công ty TNHH Miyano Việt Nam
//
// Phiếu nhập hàng: chứng từ TBYT cần có đã đính chưa, mục thiếu hoặc lệch theo từng dòng (FR-16).
// Vẽ theo bản đã lưu. Máy chủ trả rỗng khi chưa kích hoạt kiểm soát, phiếu trả hàng, phiếu không có
// mặt hàng TBYT: form không có gì thêm.

// Frappe chạy lại file này mỗi lần nạp lại meta: chỉ đăng ký một lần.
if (!frappe.ui.form.tbyt_da_dang_ky_phieu_nhap) {
	frappe.ui.form.tbyt_da_dang_ky_phieu_nhap = true;
	frappe.ui.form.on("Purchase Receipt", {
		refresh(frm) {
			$(frm.wrapper).find(".tbyt-kiem-phieu").remove();
			if (frm.is_new() || frm.doc.docstatus !== 0 || frm.doc.is_return) return;
			// Cờ do loc_mat_hang.js hỏi ở lần refresh trước; chưa có cờ thì cứ hỏi máy chủ.
			if (frm.tbyt_dang_kiem_soat === false) return;
			const phieu = frm.doc.name;
			frappe
				.xcall("miyano_erp.tbyt.nhap_hang.thong_tin_kiem", { phieu_nhap: phieu })
				.then((thong_tin) => {
					// Người dùng có thể đã sang phiếu khác trong lúc chờ.
					if (frm.doc.name !== phieu || !thong_tin || !thong_tin.muc) return;
					tbyt_ve_kiem_phieu(frm, thong_tin);
				});
		},
	});
}

function tbyt_ve_kiem_phieu(frm, thong_tin) {
	const bang = frm.fields_dict.tbyt_chung_tu_can;
	if (!bang || !bang.$wrapper) return;
	const esc = frappe.utils.escape_html;
	const nhan = (mau, chu) => `<span class="indicator-pill ${mau}">${esc(chu)}</span>`;
	const o = (chu) => `<td>${esc(chu || "")}</td>`;
	const cac_muc = {
		chan: nhan("red", __("Required", null, "TBYT Receipt Check")),
		thieu: nhan("orange", __("Missing", null, "TBYT Receipt Check")),
		lech: nhan("yellow", __("Mismatch", null, "TBYT Receipt Check")),
	};

	const chung_tu = thong_tin.chung_tu
		.map(
			(d) =>
				`<tr>${o(d.ma)}${o(d.ten)}${o(d.mat_hang)}<td>${
					d.da_dinh
						? nhan("green", __("Attached", null, "TBYT Receipt Check"))
						: nhan("orange", __("Not Attached", null, "TBYT Receipt Check"))
				}</td></tr>`
		)
		.join("");
	const muc = thong_tin.muc
		.map(
			(m) =>
				`<tr>${o(m.dong ? String(m.dong) : "")}${o(m.mat_hang)}<td>${
					cac_muc[m.muc] || ""
				}</td>${o(m.noi_dung)}</tr>`
		)
		.join("");
	const tieu_de = (cac_cot) =>
		`<thead><tr>${cac_cot.map((cot) => `<th>${esc(cot)}</th>`).join("")}</tr></thead>`;

	const $khoi = $('<div class="tbyt-kiem-phieu" style="margin-bottom: var(--margin-md)"></div>');
	if (chung_tu) {
		$khoi.append(
			`<table class="table table-bordered small">${tieu_de([
				__("Code", null, "TBYT Receipt Check"),
				__("Document", null, "TBYT Receipt Check"),
				__("Item"),
				__("File", null, "TBYT Receipt Check"),
			])}<tbody>${chung_tu}</tbody></table>`
		);
	}
	$khoi.append(
		muc
			? `<table class="table table-bordered small">${tieu_de([
					__("Row", null, "TBYT Receipt Check"),
					__("Item"),
					__("Check", null, "TBYT Receipt Check"),
					__("Details", null, "TBYT Receipt Check"),
			  ])}<tbody>${muc}</tbody></table>`
			: `<p>${nhan("green", __("Nothing is missing or mismatched."))}</p>`
	);
	$(frm.wrapper).find(".tbyt-kiem-phieu").remove(); // hai lượt refresh sát nhau
	$khoi.insertAfter(bang.$wrapper);

	// Section thu gọn khi không có chứng từ: có mục cần xem thì mở ra.
	const section = frm.fields_dict.tbyt_chung_tu_section;
	if (muc && section && section.collapse) section.collapse(false);
}
