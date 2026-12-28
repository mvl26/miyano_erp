// Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

// Giá trị lưu trong DB, khớp `tbyt/constants.py`. Máy chủ kiểm lại quyền và đường chuyển.
const TBYT_YC_NHAP = "Nháp";
const TBYT_YC_DA_GUI = "Đã gửi";
const TBYT_YC_DA_PHAN_HOI = "Đã phản hồi";

frappe.ui.form.on("TBYT Supplier Request", {
	refresh(frm) {
		tbyt_yc_dich_dong_thoi_gian(frm);
		if (frm.is_new() || !frm.perm[0]?.write) return;
		const trang_thai = frm.doc.trang_thai;
		if (trang_thai === TBYT_YC_NHAP) {
			frm.add_custom_button(__("Send to Supplier"), () => tbyt_yc_gui(frm)).addClass(
				"btn-primary"
			);
		}
		if ([TBYT_YC_DA_GUI, TBYT_YC_DA_PHAN_HOI].includes(trang_thai)) {
			frm.add_custom_button(__("Close Request"), () =>
				tbyt_yc_hoi_ly_do(frm, __("Close Request"), "dong")
			);
		}
		if ([TBYT_YC_NHAP, TBYT_YC_DA_GUI].includes(trang_thai)) {
			frm.add_custom_button(__("Cancel Request"), () =>
				tbyt_yc_hoi_ly_do(frm, __("Cancel Request"), "huy")
			);
		}
	},
});

// Dòng hệ thống ghi lưu bằng tiếng Việt; máy chủ gửi kèm bản dịch theo ngôn ngữ người xem.
function tbyt_yc_dich_dong_thoi_gian(frm) {
	const ban_dich = frm.doc.__onload?.ghi_chu_dich || {};
	const cac_dong = (frm.get_docinfo()?.info_logs || []).filter((d) => ban_dich[d.name]);
	if (!cac_dong.length) return;
	cac_dong.forEach((d) => (d.content = ban_dich[d.name]));
	frm.timeline?.refresh();
}

function tbyt_yc_gui(frm) {
	// Máy chủ gửi nội dung đã lưu, không phải nội dung đang sửa dở trên form.
	if (frm.is_dirty()) {
		frappe.msgprint(__("Please save the document first."));
		return;
	}
	const nguoi_nhan = frappe.utils.escape_html(frm.doc.email_nhan || frm.doc.supplier || "");
	frappe.confirm(__("Send this request to {0}?", [nguoi_nhan]), () =>
		tbyt_yc_goi(frm, "gui", {})
	);
}

function tbyt_yc_hoi_ly_do(frm, tieu_de, ham) {
	frappe.prompt(
		{ fieldname: "ly_do", fieldtype: "Small Text", label: __("Reason"), reqd: 1 },
		({ ly_do }) => tbyt_yc_goi(frm, ham, { ly_do }),
		tieu_de
	);
}

function tbyt_yc_goi(frm, ham, args) {
	return frappe
		.call({
			method: `miyano_erp.tbyt.yeu_cau_ncc.${ham}`,
			args: { name: frm.doc.name, ...args },
			freeze: true,
		})
		.then(() => frm.reload_doc());
}
