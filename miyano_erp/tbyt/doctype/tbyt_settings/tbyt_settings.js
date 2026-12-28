// Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

// Phần trăm chỉ để tham khảo: tính hỏng thì vẫn cho lưu Ngày chạy.
async function doc_san_sang(ngay) {
	try {
		const { message } = await frappe.call({
			method: "miyano_erp.tbyt.cai_dat.san_sang",
			args: { ngay },
			freeze: true,
		});
		return message;
	} catch (loi) {
		console.error(loi);
		return null;
	}
}

// Nhóm (a), (b) phải xong 100% trước Ngày chạy; chưa đủ thì cảnh báo, không cấm.
function cau_san_sang(san_sang) {
	if (!san_sang) {
		return `<p class="text-danger">${__(
			"The readiness percentages could not be calculated."
		)}</p>`;
	}
	const { a, b } = san_sang;
	let html = `<ul>
		<li>${__("Items with open orders: {0}% done ({1} of {2})", [a.phan_tram, a.da_xong, a.tong])}</li>
		<li>${__("Items with transactions in the last 6 months: {0}% done ({1} of {2})", [
			b.phan_tram,
			b.da_xong,
			b.tong,
		])}</li>
	</ul>`;
	if (a.phan_tram < 100 || b.phan_tram < 100) {
		html += `<p class="text-danger"><b>${__(
			"These two groups should be 100% done before the Go-live Date. The go-live readiness report lists the items that are left."
		)}</b></p>`;
	}
	return html;
}

// Lưu form là đường kích hoạt duy nhất. Không đổi ô nào thì Frappe không gọi máy chủ, nên phải `dirty`.
async function kich_hoat_ngay(frm) {
	const hom_nay = frappe.datetime.get_today();
	const ngay_cu = frm.doc.ngay_chay;
	const dang_sua = frm.is_dirty();
	// Ô ngày có thể đang sửa dở (trống, ngày khác): nút này luôn là kích hoạt hôm nay.
	if (frm.doc.ngay_chay !== hom_nay) await frm.set_value("ngay_chay", hom_nay);
	frm.dirty();
	// Bấm Huỷ hoặc lưu hỏng: trả form về như trước khi bấm, không bỏ ô khác người dùng đang sửa.
	await frm.save("Save", null, null, () =>
		dang_sua ? frm.set_value("ngay_chay", ngay_cu) : frm.reload_doc()
	);
}

// Máy chủ thiếu thư viện thì tệp scan không đọc được chữ: nói rõ thiếu gì, mọi việc khác vẫn chạy.
async function bao_thieu_ocr(frm) {
	const thieu = await frappe.xcall("miyano_erp.tbyt.cai_dat.thieu_doc_scan");
	if (!thieu.length) return;
	frm.dashboard.add_comment(
		__(
			"Scanned VIMDA files cannot be read because the server is missing: {0}. Run the update script of miyano_erp on the server.",
			[thieu.join(", ")]
		),
		"orange",
		true
	);
}

frappe.ui.form.on("TBYT Settings", {
	refresh(frm) {
		bao_thieu_ocr(frm);
		const { ngay_chay, da_kich_hoat } = frm.doc;
		const tre = ngay_chay && !da_kich_hoat && ngay_chay <= frappe.datetime.get_today();
		frm.set_intro(
			tre
				? __(
						"The Go-live Date has come but the control is not active yet. The system tries every night. To activate it now, press the Activate Now button."
				  )
				: "",
			"red"
		);
		if (tre && frm.has_perm("write")) {
			frm.add_custom_button(__("Activate Now"), () => kich_hoat_ngay(frm)).addClass(
				"btn-danger"
			);
		}
	},

	// Đặt Ngày chạy là dừng mua bán các mặt hàng chưa duyệt: nói rõ ảnh hưởng rồi mới cho lưu.
	async before_save(frm) {
		const { ngay_chay, da_kich_hoat } = frm.doc;
		if (!ngay_chay || da_kich_hoat) return;
		const da_luu = await frappe.db.get_single_value("TBYT Settings", "ngay_chay");
		// Đã tới Ngày chạy mà chưa kích hoạt thì lần lưu nào cũng kích hoạt, dù không đổi ngày.
		if (da_luu === ngay_chay && ngay_chay > frappe.datetime.get_today()) return;

		const { message } = await frappe.call({
			method: "miyano_erp.tbyt.cai_dat.anh_huong",
			freeze: true,
		});
		const san_sang = await doc_san_sang(ngay_chay);
		const dong_y = await new Promise((resolve) => {
			frappe.confirm(
				__(
					"From {0}, {1} items can no longer be bought or sold until they are cleared. Open orders with these items: {2} purchase orders, {3} sales orders. Save this Go-live Date?",
					[
						frappe.datetime.str_to_user(ngay_chay),
						message.mat_hang,
						message.don_mua.length,
						message.don_ban.length,
					]
				) + cau_san_sang(san_sang),
				() => resolve(true),
				() => resolve(false)
			);
		});
		if (!dong_y) frappe.validated = false;
	},
});
