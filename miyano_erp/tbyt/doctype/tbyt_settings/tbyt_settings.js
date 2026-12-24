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

frappe.ui.form.on("TBYT Settings", {
	refresh(frm) {
		const { ngay_chay, da_kich_hoat } = frm.doc;
		const tre = ngay_chay && !da_kich_hoat && ngay_chay <= frappe.datetime.get_today();
		frm.set_intro(
			tre
				? __(
						"The Go-live Date has come but the control is not active yet. The system tries every night. To activate it now, set the Go-live Date to today and save."
				  )
				: "",
			"red"
		);
	},

	// Đặt Ngày chạy là dừng mua bán các mặt hàng chưa duyệt: nói rõ ảnh hưởng rồi mới cho lưu.
	async before_save(frm) {
		const { ngay_chay, da_kich_hoat } = frm.doc;
		if (!ngay_chay || da_kich_hoat) return;
		const da_luu = await frappe.db.get_single_value("TBYT Settings", "ngay_chay");
		if (da_luu === ngay_chay) return;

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
