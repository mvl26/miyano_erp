// ---- Client Script gốc: Item - Mac dinh do dung van phong ----
// Thân script là Client Script gốc (KIT_04, 05/12/2026; sửa lần cuối 2026-10-25 07:26), chỉ định dạng lại
// bằng prettier: cây cú pháp giống hệt bản trong tests/goc/client_scripts.json.
// Bọc trong hàm tự gọi: Frappe nối mọi file JS của cùng một DocType vào MỘT hàm, nên hằng / hàm
// khai ở cấp cao nhất trùng tên với file khác sẽ làm hỏng cả form. Client Script gốc chạy riêng.
(function () {
	// Mã hàng đồ dùng văn phòng (nhóm KVP-01..04): tự điền nhà cung cấp, kho mặc định, tài khoản chi phí
	const MIYANO_OFFICE_WH = "Kho văn phòng - M";
	const MIYANO_OFFICE_GROUPS = [
		"KVP-01 Văn phòng phẩm",
		"KVP-02 Mực in & vật tư máy in",
		"KVP-03 Đồ dùng nhà bếp & vệ sinh",
		"KVP-04 Đồ dùng văn phòng lâu bền",
	];
	const MIYANO_OFFICE_SUPPLIER = "SUP-2026-00001";
	function miyano_office_item_defaults(frm) {
		if (!frm.doc.__islocal || !MIYANO_OFFICE_GROUPS.includes(frm.doc.item_group)) return;
		if (!frm.doc.brand) frm.set_value("brand", "Văn phòng phẩm (chung)");
		frm.set_value("is_sales_item", 0);
		frm.set_value("is_purchase_item", 1);
		if (!(frm.doc.supplier_items || []).length) {
			frm.add_child("supplier_items", { supplier: MIYANO_OFFICE_SUPPLIER });
			frm.refresh_field("supplier_items");
		}
		let d = (frm.doc.item_defaults || []).find((x) => x.company === "Miyano");
		if (!d) {
			d = frm.add_child("item_defaults", { company: "Miyano" });
		}
		d.default_warehouse = frm.doc.is_stock_item ? MIYANO_OFFICE_WH : null;
		d.expense_account =
			frm.doc.item_group === "KVP-02 Mực in & vật tư máy in" && !frm.doc.is_stock_item
				? "6427 - Chi phí dịch vụ mua ngoài - M"
				: "6423 - Chi phí đồ dùng văn phòng - M";
		frm.refresh_field("item_defaults");
		frappe.show_alert(
			{
				message: __(
					'Đồ dùng văn phòng: nhập "Mã NCC" (Supplier Part No) ở bảng Nhà cung cấp để hệ thống sinh mã hàng.'
				),
				indicator: "blue",
			},
			7
		);
	}
	frappe.ui.form.on("Item", {
		onload_post_render(frm) {
			setTimeout(() => miyano_office_item_defaults(frm), 500);
		},
		item_group(frm) {
			miyano_office_item_defaults(frm);
		},
		is_stock_item(frm) {
			miyano_office_item_defaults(frm);
		},
	});
})();
