// Copyright (c) 2026, Công ty TNHH Miyano Việt Nam
//
// Nút Xuất hồ sơ truy vết trên form Item và Sales Order (FR-21). Máy chủ quyết định ai thấy nút
// (người duyệt có tên trong cài đặt, Bán hàng; khi kiểm soát đang bật) và kiểm lại quyền lúc bấm.

// Frappe chạy lại file này với từng DocType và mỗi lần nạp lại meta: chỉ đăng ký một lần.
if (!frappe.ui.form.tbyt_da_dang_ky_xuat_ho_so) {
	frappe.ui.form.tbyt_da_dang_ky_xuat_ho_so = true;
	["Item", "Sales Order"].forEach((doctype) =>
		frappe.ui.form.on(doctype, { refresh: tbyt_nut_xuat_ho_so })
	);
}

async function tbyt_nut_xuat_ho_so(frm) {
	if (frm.is_new()) return;
	const ten = frm.doc.name;
	const duoc_xuat = await frappe.xcall("miyano_erp.tbyt.xuat_ho_so.duoc_xuat");
	const tren_item = frm.doctype === "Item";
	// Phần vẽ kia hỏng thì nút này vẫn phải có.
	if (tren_item) await Promise.resolve(frm.tbyt_dang_ve).catch(() => {});
	// Mọi chứng từ dùng chung một form: người dùng có thể đã sang chứng từ khác.
	if (!duoc_xuat || frm.doc.name !== ten) return;
	frm.add_custom_button(
		__("Export Traceability Dossier"),
		() => tbyt_xuat_ho_so(frm),
		tren_item ? __("Medical Device", null, "Item") : null
	);
}

function tbyt_xuat_ho_so(frm) {
	return frappe.call({
		method: "miyano_erp.tbyt.xuat_ho_so.xuat",
		type: "POST",
		args: { doctype: frm.doctype, name: frm.doc.name },
		freeze: true,
		callback: () =>
			frappe.show_alert(
				__(
					"The traceability dossier is being prepared. You will get a notification with the download link."
				),
				10
			),
	});
}
