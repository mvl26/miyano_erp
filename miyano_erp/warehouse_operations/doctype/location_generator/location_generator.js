frappe.ui.form.on("Location Generator", {
	setup() {
		hien_thi_mau_ma();
	},
	refresh(frm) {
		if (hien_thi_mau_ma()) frm.refresh_field("ghi_chu_mau");
		if (frm.is_new()) return;
		frm.add_custom_button(__("Preview and Generate Bins"), () => xem_truoc(frm));
	},
});

// "Sample Generated Codes" (ghi_chu_mau) là giá trị mặc định nên được LƯU trong bản ghi, mà Frappe không dịch giá trị
// trường: hiện qua formatter để dịch theo ngôn ngữ người dùng (bản Việt ở translations/vi.csv). Giá trị khác (bản ghi
// cũ chưa chạy patch mau_ma_sinh_o_tieng_anh) hiện nguyên như trước. Formatter gắn vào docfield của meta (frappe.format
// tra ở đó); meta nạp lại thì mất nên refresh gắn lại.
const MAU_MA = "[Warehouse][Zone][Aisle][Bay][Level][Bin] — e.g. K11B01040302";

function hien_thi_mau_ma() {
	const df = frappe.meta.get_docfield("Location Generator", "ghi_chu_mau");
	if (!df || df.formatter) return false;
	// Control chỉ đọc đã escape_html giá trị trước khi gọi formatter (MAU_MA không có ký tự bị escape).
	df.formatter = (value) =>
		value === MAU_MA
			? frappe.utils.escape_html(
					__("[Warehouse][Zone][Aisle][Bay][Level][Bin] — e.g. K11B01040302")
			  )
			: value ?? "";
	return true;
}

function tham_so(frm) {
	return {
		kho: frm.doc.kho,
		khu: frm.doc.khu,
		so_day: frm.doc.so_day,
		so_khoang_moi_day: frm.doc.so_khoang_moi_day,
		so_tang_moi_khoang: frm.doc.so_tang_moi_khoang,
		so_o_moi_tang: frm.doc.so_o_moi_tang,
	};
}

function xem_truoc(frm) {
	const args = tham_so(frm);
	frappe.call({
		method: "miyano_erp.warehouse_operations.vitri.sinh_ma.xem_truoc_sinh",
		args,
		freeze: true,
		callback: (r) => {
			const k = r.message;
			if (k.trung.length) {
				frappe.msgprint({
					title: __("Some Bin Codes Already Exist"),
					indicator: "red",
					message: __(
						"{0} codes already exist: {1}. Change the zone or dimensions and try again — the system will not create any bins.",
						[k.trung.length, k.trung.slice(0, 5).join(", ")]
					),
				});
				return;
			}
			const mau = k.ma_mau.map((m) => frappe.utils.escape_html(m)).join(", ");
			frappe.confirm(
				__(
					"<p>This will create <b>{0}</b> bins.</p><p>Examples: {1}{2}</p><p><b>Bin codes cannot be changed after creation</b> — by then labels are printed and staff know the codes. Check carefully before creating.</p>",
					[k.so_o, mau, k.so_o > 20 ? " …" : ""]
				),
				() => {
					frappe.call({
						method: "miyano_erp.warehouse_operations.vitri.sinh_ma.sinh",
						args,
						freeze: true,
						callback: (r2) => {
							frm.set_value("so_o_da_tao", r2.message.so_o_da_tao);
							frm.save();
							frappe.show_alert({
								message: __("Created {0} bins.", [r2.message.so_o_da_tao]),
								indicator: "green",
							});
						},
					});
				}
			);
		},
	});
}
