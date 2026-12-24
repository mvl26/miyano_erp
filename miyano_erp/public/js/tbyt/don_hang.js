// Copyright (c) 2026, Công ty TNHH Miyano Việt Nam
//
// Dòng PO, SO, Báo giá: chấm xanh, vàng theo trạng thái kiểm soát TBYT, bấm vào xem chi tiết (FR-14).
// PO, SO: gõ mã không ra gợi ý thì nói vì sao mặt hàng không chọn được (FR-15 điểm 1).
// Chưa kích hoạt kiểm soát thì máy chủ trả rỗng, form không có gì thêm.

const TBYT_CHO_GOI_Y = 600; // ms chờ sau phím cuối
const TBYT_SO_LAN_CHO = 10; // số lần chờ thêm khi ô tìm chưa trả lời

// Frappe chạy lại file này với từng DocType và mỗi lần nạp lại meta: chỉ đăng ký một lần.
if (!frappe.ui.form.tbyt_da_dang_ky_don_hang) {
	frappe.ui.form.tbyt_da_dang_ky_don_hang = true;
	["Purchase Order", "Sales Order", "Quotation"].forEach((doctype) => {
		frappe.ui.form.on(doctype, {
			refresh(frm) {
				tbyt_gan_su_kien(frm);
				// Hỏi lại mọi mặt hàng: trạng thái có thể vừa đổi.
				frm.tbyt_mat_hang = {};
				tbyt_nap_thong_tin(frm);
				if (doctype === "Sales Order") tbyt_nut_xuat_ho_so(frm);
			},
		});
		frappe.ui.form.on(`${doctype} Item`, {
			item_code(frm) {
				tbyt_ve_moi_dong(frm);
				tbyt_nap_thong_tin(frm);
			},
		});
	});

	// Cảnh báo về hồ sơ NCC phụ thuộc NCC trên đơn: đổi NCC thì hỏi lại mọi dòng.
	frappe.ui.form.on("Purchase Order", {
		supplier(frm) {
			frm.tbyt_mat_hang = {};
			tbyt_nap_thong_tin(frm);
		},
	});
}

function tbyt_gan_su_kien(frm) {
	$(frm.wrapper)
		.off(".tbyt-don-hang")
		.on("grid-row-render.tbyt-don-hang", (e, dong) => tbyt_ve_dong(frm, dong))
		.on("input.tbyt-don-hang", 'input[data-fieldname="item_code"]', (e) =>
			tbyt_cho_goi_y(frm, e.currentTarget)
		);
}

// --- Chấm trạng thái ---

// `frm.tbyt_mat_hang`: mã -> thông tin, null khi đã hỏi mà không có gì để hiện.
function tbyt_nap_thong_tin(frm) {
	const da_hoi = frm.tbyt_mat_hang || (frm.tbyt_mat_hang = {});
	const can_hoi = [
		...new Set((frm.doc.items || []).map((dong) => dong.item_code).filter(Boolean)),
	].filter((ma) => !(ma in da_hoi));
	if (!can_hoi.length) return;

	can_hoi.forEach((ma) => (da_hoi[ma] = null)); // nhiều dòng thêm cùng lúc: mỗi mã hỏi một lần
	frappe
		.xcall("miyano_erp.tbyt.don_hang.thong_tin_dong", {
			doctype: frm.doctype,
			mat_hang: can_hoi,
			supplier: frm.doctype === "Purchase Order" ? frm.doc.supplier : undefined,
			don: frm.is_new() ? undefined : frm.doc.name,
		})
		.then((thong_tin) => {
			if (frm.tbyt_mat_hang !== da_hoi) return; // form đã refresh, có lượt hỏi mới hơn
			Object.assign(da_hoi, thong_tin);
			tbyt_ve_moi_dong(frm);
		})
		.catch(() => can_hoi.forEach((ma) => delete da_hoi[ma])); // Frappe đã báo lỗi; lần sau hỏi lại
}

function tbyt_ve_moi_dong(frm) {
	const grid = frm.fields_dict.items && frm.fields_dict.items.grid;
	((grid && grid.grid_rows) || []).forEach((dong) => tbyt_ve_dong(frm, dong));
}

function tbyt_ve_dong(frm, dong) {
	const cot = dong.doc && dong.doc.parentfield === "items" && dong.columns.item_code;
	if (!cot) return;
	cot.children(".tbyt-cham").remove();
	const thong_tin = (frm.tbyt_mat_hang || {})[dong.doc.item_code];
	const hai_phan = cot.children(".static-area, .field-area");
	if (!thong_tin) {
		hai_phan.css("padding-right", "");
		return;
	}

	const nhan = __(thong_tin.trang_thai);
	const $cham = $('<button type="button" class="tbyt-cham"></button>')
		.addClass(`indicator-pill ${thong_tin.mau === "green" ? "green" : "yellow"}`)
		.attr({ title: [nhan, ...thong_tin.canh_bao].join("\n"), "aria-label": nhan })
		.css({
			position: "absolute",
			right: "4px",
			top: "50%",
			transform: "translateY(-50%)",
			"max-width": "50%",
			overflow: "hidden",
			border: 0,
			"z-index": 1,
		})
		.on("click", (e) => {
			e.stopPropagation(); // không mở dòng ra sửa
			tbyt_hien_chi_tiet(dong.doc.item_code, thong_tin);
		});
	if (frm.doctype === "Quotation") {
		$('<span class="ellipsis"></span>').text(nhan).appendTo($cham);
	}
	// Đặt cạnh, không đặt trong `static-area`: Frappe viết lại phần đó mỗi khi giá trị ô đổi.
	cot.css("position", "relative").append($cham);
	hai_phan.css("padding-right", `${$cham.outerWidth() + 6}px`);
}

function tbyt_hien_chi_tiet(item_code, thong_tin) {
	const esc = frappe.utils.escape_html;
	const link = (url, nhan) =>
		`<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(nhan)}</a>`;
	const cac_link = [];
	if (thong_tin.url) cac_link.push(link(thong_tin.url, __("View on VIMDA")));
	if (thong_tin.ket_qua) {
		cac_link.push(
			link(
				frappe.utils.get_form_link("TBYT VIMDA Check", thong_tin.ket_qua),
				__("Check Result")
			)
		);
	}
	const ngay_tra = thong_tin.ngay_tra
		? frappe.datetime.str_to_user(thong_tin.ngay_tra)
		: __("Not checked yet");
	const canh_bao = thong_tin.canh_bao.map((cau) => `<li>${esc(cau)}</li>`).join("");

	frappe.msgprint({
		title: esc(item_code),
		indicator: thong_tin.mau,
		message: `
			<p>${esc(__("Control Status"))}: <b>${esc(__(thong_tin.trang_thai))}</b></p>
			<p>${esc(__("Last Check Date"))}: ${esc(ngay_tra)}</p>
			${cac_link.length ? `<p>${cac_link.join(" · ")}</p>` : ""}
			${canh_bao ? `<ul>${canh_bao}</ul>` : ""}`,
	});
}

// --- Xuất hồ sơ truy vết (FR-21) ---

// Người duyệt và Bán hàng; máy chủ kiểm lại quyền. Cùng nút với `item.js`.
async function tbyt_nut_xuat_ho_so(frm) {
	const don = frm.doc.name;
	if (
		frm.is_new() ||
		!frappe.user.has_role(["Item Manager", "Sales User", "Sales Manager"]) ||
		!(await frappe.xcall("miyano_erp.tbyt.don_hang.kiem_soat_dang_bat")) ||
		frm.doc.name !== don
	) {
		return;
	}
	frm.add_custom_button(__("Export Traceability Dossier"), () =>
		frappe.call({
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
		})
	);
}

// --- Vì sao không chọn được mặt hàng ---

function tbyt_cho_goi_y(frm, input) {
	clearTimeout(frm.tbyt_hen_gio);
	if (frm.doctype === "Quotation") return; // báo giá chọn được mọi mặt hàng
	const tu_khoa = input.value;
	if (tu_khoa.trim().length < 3) return;

	const grid = frm.fields_dict.items.grid;
	const dong = (grid.grid_rows || []).find((d) => d && $.contains(d.wrapper.get(0), input));
	if (!dong) return;
	const o = [
		dong.on_grid_fields_dict.item_code,
		dong.grid_form && dong.grid_form.fields_dict.item_code,
	].find((field) => field && field.$input && field.$input.get(0) === input);
	if (!o) return;

	const xem = (con_lai) => {
		if (input.value !== tu_khoa) return;
		const goi_y = ((o.$input.cache || {}).Item || {})[tu_khoa];
		if (!goi_y) {
			if (con_lai) hen(con_lai - 1);
			return;
		}
		// Các dòng "Tạo mới", "Tìm nâng cao", mô tả bộ lọc không phải gợi ý.
		if (goi_y.some((d) => d.value && !String(d.value).endsWith("__link_option"))) return;
		frappe
			.xcall("miyano_erp.tbyt.don_hang.ly_do_khong_chon", {
				doctype: frm.doctype,
				txt: tu_khoa,
			})
			.then((ly_do) => {
				if (!ly_do.length || input.value !== tu_khoa) return;
				// Máy chủ đã escape từng câu.
				frappe.show_alert({ message: ly_do.join("<br>"), indicator: "orange" }, 10);
			});
	};
	const hen = (con_lai) => {
		frm.tbyt_hen_gio = setTimeout(() => xem(con_lai), TBYT_CHO_GOI_Y);
	};
	hen(TBYT_SO_LAN_CHO);
}
