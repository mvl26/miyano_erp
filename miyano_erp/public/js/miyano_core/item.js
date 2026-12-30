// Copyright (c) 2026, Công ty TNHH Miyano Việt Nam
//
// ERPNext đặt thêm nút Duplicate trên thanh đầu form Item, trùng với mục Duplicate trong nút 3 chấm.
// Bỏ nút đó, giữ mục trong nút 3 chấm.

frappe.ui.form.on("Item", {
	setup(frm) {
		// Mục trong nút 3 chấm và phím Shift+D gọi `copy_doc` trần: thêm phần mà nút của ERPNext làm.
		const goc = frm.copy_doc;
		frm.copy_doc = function (onload, ...con_lai) {
			return goc.call(
				this,
				(moi) => {
					if (onload) onload(moi);
					// Tên, mô tả trùng mã cũ mà giữ lại thì mặt hàng mới mang tên của mã khác.
					if (moi.item_name === moi.item_code) moi.item_name = null;
					if (moi.description === moi.item_code) moi.description = null;
				},
				...con_lai
			);
		};
	},
	refresh(frm) {
		miyano_bo_nut_nhan_ban(frm);
	},
});

// Không dùng `frm.remove_custom_button`: trên v16 nó xoá theo cả mục cùng tên trong nút 3 chấm.
function miyano_bo_nut_nhan_ban(frm) {
	const nhan = __("Duplicate");
	const nut = frm.custom_buttons[nhan];
	if (!nut) return;
	nut.remove();
	delete frm.custom_buttons[nhan];

	frm.page.menu
		.find(".menu-item-label")
		.filter((_, el) => $(el).text() === nhan)
		.each((_, el) => {
			const dong = $(el).closest("li");
			// v15 thêm một mục nữa cho màn hình nhỏ; v16 dùng lại mục có sẵn nhưng ẩn nó ở màn hình lớn.
			if (dong.hasClass("user-action")) dong.remove();
			else dong.find("a").removeClass("hidden-xl");
		});
}
