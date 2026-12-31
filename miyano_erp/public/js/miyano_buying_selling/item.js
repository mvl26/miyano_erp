// ---- Client Script gốc: Item - Mac dinh do dung van phong ----
// Mã hàng đồ dùng văn phòng (nhóm KVP-01..04): tự điền nhà cung cấp, kho mặc định, tài khoản chi phí
const MIYANO_OFFICE_GROUPS = [
	"KVP-01 Văn phòng phẩm",
	"KVP-02 Mực in & vật tư máy in",
	"KVP-03 Đồ dùng nhà bếp & vệ sinh",
	"KVP-04 Đồ dùng văn phòng lâu bền",
];
const MIYANO_OFFICE_SUPPLIER = "SUP-2026-00001";
function miyano_office_item_defaults(frm) {
	if (!frm.doc.__islocal || !MIYANO_OFFICE_GROUPS.includes(frm.doc.item_group)) return;
	// Công ty mặc định của site (boot); tên kho, tài khoản mang viết tắt của công ty đó.
	const cong_ty = frappe.boot.miyano_cong_ty;
	if (!frm.doc.brand) frm.set_value("brand", "Văn phòng phẩm (chung)");
	frm.set_value("is_sales_item", 0);
	frm.set_value("is_purchase_item", 1);
	if (!(frm.doc.supplier_items || []).length) {
		frm.add_child("supplier_items", { supplier: MIYANO_OFFICE_SUPPLIER });
		frm.refresh_field("supplier_items");
	}
	if (cong_ty) {
		let d = (frm.doc.item_defaults || []).find((x) => x.company === cong_ty.name);
		if (!d) {
			d = frm.add_child("item_defaults", { company: cong_ty.name });
		}
		d.default_warehouse = frm.doc.is_stock_item ? `Kho văn phòng - ${cong_ty.abbr}` : null;
		d.expense_account =
			frm.doc.item_group === "KVP-02 Mực in & vật tư máy in" && !frm.doc.is_stock_item
				? `6427 - Chi phí dịch vụ mua ngoài - ${cong_ty.abbr}`
				: `6423 - Chi phí đồ dùng văn phòng - ${cong_ty.abbr}`;
		frm.refresh_field("item_defaults");
	}
	frappe.show_alert(
		{
			message: __(
				'Office supplies: enter the "Supplier Part Number" in the Supplier Items table so the system can generate the item code.'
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
