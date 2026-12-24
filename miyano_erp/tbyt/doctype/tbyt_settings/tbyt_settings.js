// Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

frappe.ui.form.on("TBYT Settings", {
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
				),
				() => resolve(true),
				() => resolve(false)
			);
		});
		if (!dong_y) frappe.validated = false;
	},
});
