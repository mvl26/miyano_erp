// Copyright (c) 2026, Công ty TNHH Miyano Việt Nam
//
// Kiểm soát TBYT chỉ chặn chọn hàng trên PO, SO (FR-15 điểm 5, 6). Ở báo giá, phiếu nhập, phiếu giao
// và hóa đơn, ô mã hàng phải tìm được cả mặt hàng bị kiểm soát tắt cờ mua, bán: lọc theo giá trị
// người dùng đã khai thay cho cờ của ERPNext. Các điều kiện lọc khác giữ nguyên.

const TBYT_CO_DA_KHAI = {
	is_purchase_item: "tbyt_dung_de_mua",
	is_sales_item: "tbyt_dung_de_ban",
};

[
	"Quotation",
	"Supplier Quotation",
	"Purchase Receipt",
	"Purchase Invoice",
	"Delivery Note",
	"Sales Invoice",
].forEach((doctype) => {
	frappe.ui.form.on(doctype, {
		refresh(frm) {
			tbyt_boc_bo_loc_mat_hang(frm);
			if (frm.doc.docstatus !== 0) return;
			frappe
				.xcall("miyano_erp.tbyt.don_hang.kiem_soat_dang_bat")
				.then((dang_bat) => (frm.tbyt_dang_kiem_soat = dang_bat));
		},
	});
});

// ERPNext và phần đồ dùng văn phòng đặt lại `get_query` nhiều lần, có lần sau hơn một giây. Bọc ngay
// tại thuộc tính nên bộ lọc nào đang đặt cũng được đổi, không phụ thuộc thứ tự chạy.
function tbyt_boc_bo_loc_mat_hang(frm) {
	const grid = frm.fields_dict.items && frm.fields_dict.items.grid;
	if (!grid) return;
	const o = grid.get_field("item_code");
	if (o.tbyt_da_boc) return;
	o.tbyt_da_boc = true;

	let goc = o.get_query;
	const doi = (truy_van) =>
		frm.tbyt_dang_kiem_soat ? tbyt_loc_theo_da_khai(truy_van) : truy_van;
	Object.defineProperty(o, "get_query", {
		configurable: true,
		enumerable: true, // form của dòng chép thuộc tính bằng $.extend
		get() {
			// Giữ hàm đang đặt ở lúc đọc: script khác cất hàm này rồi gọi lại từ hàm mới của nó.
			const ham = goc;
			if (typeof ham !== "function") return doi(ham);
			return function (...doi_so) {
				return doi(ham.apply(this, doi_so));
			};
		},
		set(moi) {
			goc = moi;
		},
	});
}

function tbyt_loc_theo_da_khai(truy_van) {
	if (!truy_van || !$.isPlainObject(truy_van.filters)) return truy_van;
	const filters = {};
	Object.entries(truy_van.filters).forEach(([truong, gia_tri]) => {
		filters[TBYT_CO_DA_KHAI[truong] || truong] = gia_tri;
	});
	return { ...truy_van, filters };
}
