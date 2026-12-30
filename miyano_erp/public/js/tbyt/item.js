// Copyright (c) 2026, Công ty TNHH Miyano Việt Nam
//
// Tab Hồ sơ TBYT trên form Item: bảng chứng từ và hộp thoại nộp chứng từ, chuyển nguyên văn từ
// erpnext/stock/doctype/item/item.js (dòng 1018–1368, mvl26/erpnext develop 95890ea); trạng thái
// kiểm soát, lịch sử, việc của người duyệt ở cuối file. Nạp qua doctype_js.

frappe.ui.form.on("Item", {
	setup(frm) {
		// Tác vụ nền tra xong (`tac_vu_vimda.tra_ngay`): nạp lại, trừ khi người dùng đang sửa dở.
		frappe.realtime.off("tbyt_da_tra");
		frappe.realtime.on("tbyt_da_tra", ({ mat_hang }) => {
			const mo = window.cur_frm;
			if (!mo || mo.doctype !== "Item" || mo.doc.name !== mat_hang) return;
			if (mo.is_dirty()) {
				frappe.show_alert(__("VIMDA lookup finished. Reload the form to see the result."));
			} else {
				mo.reload_doc();
			}
		});
	},
	refresh(frm) {
		erpnext_render_tbyt_dossier(frm);
		// `xuat_ho_so.js` chờ việc này để nút của nó luôn ở cuối menu.
		frm.tbyt_dang_ve = tbyt_ve_kiem_soat(frm);
	},
	async before_save(frm) {
		if (!frappe.validated) return;
		if (frm.tbyt_dang_hoi) {
			// Ctrl+S lần nữa khi hộp hỏi còn mở: bỏ lần lưu sau, lần đầu vẫn chờ trả lời.
			frappe.validated = false;
			return;
		}
		frm.tbyt_dang_hoi = true;
		try {
			// Gán cả khi đồng ý: `frappe.validated` dùng chung, lần lưu bị bỏ ở trên đã đặt nó về false.
			frappe.validated = !(await tbyt_sap_tat_mua_ban(frm)) || (await tbyt_hoi_luu());
		} finally {
			frm.tbyt_dang_hoi = false;
		}
	},
	la_thiet_bi_y_te(frm) {
		erpnext_render_tbyt_dossier(frm);
	},
	so_luu_hanh(frm) {
		erpnext_render_tbyt_dossier(frm);
	},
});

function erpnext_render_tbyt_dossier(frm) {
	const wrapper = frm.get_field("ho_so_tbyt_html");
	if (!wrapper) return;
	if (frm.is_new() || !frm.doc.la_thiet_bi_y_te) {
		wrapper.$wrapper.empty();
		return;
	}

	frappe.call({
		method: "miyano_erp.tbyt.status.get_item_dashboard",
		args: { item_code: frm.doc.name },
		callback(r) {
			if (!r.message) return;
			wrapper.$wrapper.html(erpnext_tbyt_dossier_html(r.message));
			erpnext_bind_tbyt_dossier_actions(frm, wrapper);
		},
	});
}

function erpnext_tbyt_dossier_html(data) {
	if (!data.rows.length) {
		return `<div class="text-muted">${__(
			"The document set has not been determined yet."
		)}</div>`;
	}

	const level_label = {
		BB: __("Mandatory"),
		"BB*": __("Conditionally Mandatory"),
		NC: __("Recommended"),
		TH: __("Supplementary"),
	};
	const body = data.rows
		.map((row) => {
			const expiry = row.khong_thoi_han
				? __("No Expiry")
				: row.ngay_het_han
				? frappe.datetime.str_to_user(row.ngay_het_han)
				: "—";
			// Ba trạng thái "chưa có" khác nhau: TH chưa phát sinh không phải thiếu,
			// nên nhãn và màu của nó không được trộn với BB/BB*/NC thật sự thiếu.
			const state = row.document
				? `<span class="indicator-pill ${
						row.trang_thai === "Còn hiệu lực" ? "green" : "red"
				  }">${row.trang_thai}</span>`
				: row.is_supplementary
				? `<span class="indicator-pill gray">${__("Add When Needed")}</span>`
				: `<span class="indicator-pill ${row.is_required ? "red" : "gray"}">${__(
						"Not Provided"
				  )}</span>`;
			const link = row.document
				? `<a href="/app/tbyt-regulatory-document/${encodeURIComponent(
						row.document
				  )}">${frappe.utils.escape_html(row.so_hieu || row.document)}</a>`
				: "";
			// Nút "Nộp giấy" hiện ở MỌI dòng chưa có chứng từ — BB, BB*, NC lẫn TH đều
			// cần chỗ nộp khi tình huống phát sinh, không riêng dòng đang bị đòi (server
			// đã tính sẵn `can_intake` theo đúng luật này). Gắn qua data-attribute,
			// không onclick nội tuyến: chuỗi này bị vẽ lại toàn bộ mỗi lần refresh nên
			// handler phải là uỷ quyền sự kiện trên phần tử bao.
			const action = row.can_intake
				? `<button type="button" class="btn btn-xs btn-primary" data-tbyt-intake
						data-document-key="${frappe.utils.escape_html(row.document_key)}">
						${__("Submit Papers")}</button>`
				: "";
			return `<tr>
				<td>${frappe.utils.escape_html(__(row.document_name))}</td>
				<td>${level_label[row.level] || row.level}</td>
				<td>${row.scope_level}</td>
				<td>${link}</td>
				<td>${expiry}</td>
				<td>${state}</td>
				<td>${action}</td>
			</tr>`;
		})
		.join("");

	return `
		<div class="mb-2"><b>${__("Documentation Status")}:</b> ${data.status ? __(data.status) : "—"}
			${data.missing ? `· <span class="text-danger">${__("Missing")} ${data.missing}</span>` : ""}
			${
				data.expired
					? `· <span class="text-danger">${__("Expired mandatory documents")}: ${
							data.expired
					  }</span>`
					: ""
			}</div>
		${
			data.tep_cho
				? `<div class="mb-2 text-warning">${__(
						"{0} files on VIMDA are waiting for someone to confirm what they are. Open the marketing authorization number to check them.",
						[data.tep_cho]
				  )}</div>`
				: ""
		}
		<table class="table table-bordered table-sm">
			<thead><tr>
				<th>${__("Document", null, "miyano_erp")}</th><th>${__("Level", null, "miyano_erp")}</th><th>${__(
		"Scope Level",
		null,
		"miyano_erp"
	)}</th>
				<th>${__("Document Number")}</th><th>${__("Expiry Date", null, "miyano_erp")}</th><th>${__(
		"Status"
	)}</th>
				<th>${__("Actions", null, "miyano_erp")}</th>
			</tr></thead>
			<tbody>${body}</tbody>
		</table>`;
}

function erpnext_bind_tbyt_dossier_actions(frm, wrapper) {
	// `.off` trước `.on` mỗi lần vẽ lại để không chồng handler qua các lần refresh —
	// bản thân `wrapper.$wrapper` không bị thay, chỉ nội dung bên trong bị thay.
	wrapper.$wrapper
		.off("click.tbyt-intake")
		.on("click.tbyt-intake", "[data-tbyt-intake]", function () {
			erpnext_open_tbyt_intake_dialog(frm, $(this).attr("data-document-key"));
		});
}

// Sau khi tạo mới hoặc gắn thành công một chứng từ, TUYỆT ĐỐI không gọi
// frm.reload_doc() — Item có thể đang có sửa đổi chưa lưu và nạp lại sẽ xoá
// mất (§9.1 đặc tả). Chỉ cập nhật tại chỗ đúng hai thứ đã đổi, lấy thẳng từ
// phản hồi của server: việc làm mới trạng thái chạy nền qua
// enqueue_after_commit, nên đọc lại frm.doc lúc này vẫn ra giá trị cũ.
function erpnext_apply_tbyt_intake_result(frm, result) {
	// Gán thẳng, không dùng frm.set_value — set_value sẽ đánh dấu form dirty
	// trong khi người dùng không sửa gì.
	frm.doc.tbyt_chi_bao_chung_tu = result.tbyt_chi_bao_chung_tu;
	frm.refresh_field("tbyt_chi_bao_chung_tu");
	erpnext_render_tbyt_dossier(frm);
}

function erpnext_open_tbyt_intake_dialog(frm, document_key) {
	frappe.call({
		method: "miyano_erp.tbyt.intake.get_intake_context",
		args: { item_code: frm.doc.name, document_key: document_key },
		callback(r) {
			const ctx = r.message;
			if (!ctx) {
				frappe.msgprint({
					title: __("Cannot Upload Document"),
					indicator: "red",
					message: __(
						"Could not determine which entity this document should be uploaded for from this item."
					),
				});
				return;
			}
			erpnext_show_tbyt_intake_dialog(frm, document_key, ctx);
		},
	});
}

// Câu `explain` là chỗ người dùng hiểu ra rằng nộp TỪ mặt hàng không phải gắn
// VÀO mặt hàng — dùng nguyên văn, không rút gọn, chỉ in đậm tên chủ thể.
function erpnext_tbyt_intake_explain_html(ctx) {
	const escaped_explain = frappe.utils.escape_html(ctx.explain || "");
	const escaped_label = frappe.utils.escape_html(ctx.scope_label || "");
	const bolded =
		escaped_label && escaped_explain.includes(escaped_label)
			? escaped_explain.replace(escaped_label, `<b>${escaped_label}</b>`)
			: escaped_explain;
	return `<div class="alert alert-info">${bolded}</div>`;
}

function erpnext_show_tbyt_intake_dialog(frm, document_key, ctx) {
	const dialog = new frappe.ui.Dialog({
		title:
			__("Upload Document", null, "miyano_erp") +
			": " +
			(__(ctx.document_name) || document_key),
		fields: [
			{
				fieldname: "explain_html",
				fieldtype: "HTML",
				options: erpnext_tbyt_intake_explain_html(ctx),
			},
			{ fieldname: "so_hieu", fieldtype: "Data", label: __("Document Number") },
			{ fieldname: "lookup_html", fieldtype: "HTML" },
			{
				fieldname: "ngay_cap",
				fieldtype: "Date",
				label: __("Issue Date", null, "miyano_erp"),
				reqd: 1,
				default: frappe.datetime.get_today(),
			},
			{
				fieldname: "khong_thoi_han",
				fieldtype: "Check",
				label: __("No Expiry"),
				default: ctx.mac_dinh_co_thoi_han ? 0 : 1,
			},
			{
				fieldname: "ngay_het_han",
				fieldtype: "Date",
				label: __("Expiry Date"),
				depends_on: "eval:!doc.khong_thoi_han",
				mandatory_depends_on: "eval:!doc.khong_thoi_han",
			},
			{
				fieldname: "file_url",
				fieldtype: "Attach",
				label: __("Attachments", null, "miyano_erp"),
				reqd: 1,
			},
		],
		primary_action_label: __("Create New"),
		primary_action(values) {
			frappe.call({
				method: "miyano_erp.tbyt.intake.create_document_for_item",
				args: {
					item_code: frm.doc.name,
					document_key: document_key,
					so_hieu: values.so_hieu,
					ngay_cap: values.ngay_cap,
					khong_thoi_han: values.khong_thoi_han,
					ngay_het_han: values.ngay_het_han,
					file_url: values.file_url,
				},
				freeze: true,
				callback(r) {
					if (!r.message) return;
					erpnext_apply_tbyt_intake_result(frm, r.message);
					dialog.hide();
					frappe.show_alert({ message: __("Document uploaded."), indicator: "green" });
				},
			});
		},
		secondary_action_label: __("Open Full Form"),
		secondary_action() {
			// Ca hiếm cần trường mà hộp thoại không có (ví dụ Thay thế cho khi gia
			// hạn). get_values(true) lấy những gì đã gõ mà KHÔNG bắt buộc phải hợp lệ
			// — người dùng đang chuyển sang form đầy đủ chính vì hộp thoại không đủ.
			const values = dialog.get_values(true) || {};
			dialog.hide();
			// init_callback (tham số thứ ba của frappe.new_doc) là cách ĐÚNG để điền
			// dòng phạm vi — xem tbyt_marketing_authorization.js: route_options chỉ
			// sao chép được các trường khớp tên field thật trên bản ghi (document_type,
			// so_hieu, ...), không có cơ chế nào sao chép bảng con, nên phạm vi phải
			// được thêm bằng frappe.model.add_child bên trong callback này.
			frappe.new_doc(
				"TBYT Regulatory Document",
				{
					document_type: document_key,
					so_hieu: values.so_hieu,
					ngay_cap: values.ngay_cap,
					khong_thoi_han: values.khong_thoi_han,
					ngay_het_han: values.ngay_het_han,
					file: values.file_url,
				},
				(doc) => {
					const row = frappe.model.add_child(doc, "pham_vi");
					row.scope_name = ctx.scope_name;
				}
			);
		},
	});

	erpnext_bind_tbyt_so_hieu_lookup(dialog, frm, document_key);
	dialog.show();
}

// Tra cứu số hiệu lúc gõ (§9.3 đặc tả): chống dội 300ms, bỏ qua chuỗi ngắn hơn
// 3 ký tự — cả hai đều thực hiện lại ở đây dù server cũng đã chặn chuỗi ngắn,
// vì bỏ qua sớm ở client tránh gọi mạng cho mọi phím gõ đầu tiên.
function erpnext_bind_tbyt_so_hieu_lookup(dialog, frm, document_key) {
	const $lookup_wrapper = dialog.get_field("lookup_html").$wrapper;

	// Chuỗi ngắn khớp nhiều bản ghi hơn nên server trả CHẬM hơn — nếu người dùng gõ
	// tiếp trong lúc câu trước còn treo, phản hồi cũ hoàn toàn có thể về SAU phản
	// hồi mới và ghi đè kết quả đúng bằng kết quả rộng hơn, sai lúc người dùng đang
	// hỏi "tờ này đã có chưa". `frappe.utils.debounce` chỉ chặn được các timer chồng
	// nhau, không chặn được thứ tự trả về của hai request đã bắn đi — cần một số thứ
	// tự riêng để nhận diện và bỏ qua phản hồi không còn là truy vấn mới nhất.
	let lookup_seq = 0;

	// Task A đã siết quyền đọc `TBYT Regulatory Document` (chỉ System Manager và
	// Item Manager). Người dùng thiếu quyền sẽ bị chặn ngay từ ký tự thứ ba, và vì
	// tra cứu chạy theo từng phím gõ, không chốt lại thì modal "Not permitted" của
	// framework sẽ bật lại trên MỌI phím gõ tiếp theo. Chỉ để lỗi hiện một lần, sau
	// đó ngưng tra cứu cho hết vòng đời hộp thoại này — KHÔNG dựng cơ chế thử lại.
	let lookup_blocked = false;

	const run_lookup = frappe.utils.debounce(() => {
		if (lookup_blocked) return;

		const so_hieu = (dialog.get_value("so_hieu") || "").trim();
		if (so_hieu.length < 3) {
			// Tăng seq để mọi phản hồi đang bay trở thành cũ: người dùng xoá bớt ký
			// tự là đã bỏ câu hỏi trước, kết quả của nó không được phép quay lại.
			lookup_seq++;
			$lookup_wrapper.empty();
			return;
		}
		const seq = ++lookup_seq;
		frappe.call({
			method: "miyano_erp.tbyt.intake.find_documents_by_so_hieu",
			args: { so_hieu: so_hieu, item_code: frm.doc.name, document_key: document_key },
			callback(r) {
				if (seq !== lookup_seq) return;
				$lookup_wrapper.html(erpnext_tbyt_lookup_html(r.message || []));
			},
			error() {
				// Lỗi quyền là lỗi hệ thống, không phải của riêng truy vấn này — chốt
				// ngay lần đầu, kể cả khi phản hồi đã cũ. Chỉ việc dọn khung mới cần
				// xét thứ tự, để không xoá kết quả của một truy vấn mới hơn.
				lookup_blocked = true;
				if (seq !== lookup_seq) return;
				$lookup_wrapper.empty();
			},
		});
	}, 300);

	dialog.get_field("so_hieu").$input.on("input", run_lookup);

	$lookup_wrapper
		.off("click.tbyt-attach")
		.on("click.tbyt-attach", "[data-tbyt-attach]", function () {
			const document_name = $(this).attr("data-document-name");
			frappe.call({
				method: "miyano_erp.tbyt.intake.attach_existing_to_item",
				args: { item_code: frm.doc.name, document_name: document_name },
				freeze: true,
				callback(r) {
					if (!r.message) return;
					erpnext_apply_tbyt_intake_result(frm, r.message);
					dialog.hide();
					frappe.show_alert({
						message: __("Document linked to the item."),
						indicator: "green",
					});
				},
			});
		});
}

function erpnext_tbyt_lookup_html(results) {
	if (!results.length) {
		// Không có kết quả — xoá trống, không hiện gì (§3 brief / §5.3 đặc tả).
		return "";
	}

	const rows = results
		.map((row) => {
			const name = frappe.utils.escape_html(row.name);
			const document_name = frappe.utils.escape_html(
				__(row.document_name || row.document_type || "")
			);
			const scope_summary = frappe.utils.escape_html(row.scope_summary || "");
			const trang_thai = frappe.utils.escape_html(row.trang_thai || "");

			let action;
			if (row.already_covers_item) {
				action = `<div class="text-muted">${__(
					"This item already has this document"
				)}</div>`;
			} else if (row.allows_multi) {
				action = `<button type="button" class="btn btn-xs btn-primary" data-tbyt-attach
						data-document-name="${name}">${__("Link This Document to the Item")}</button>`;
			} else {
				action = `<div class="text-muted">${__(
					"This type accepts only one scope. If this really is one document covering several entities, ask an administrator whether the document type should allow multiple scopes."
				)}</div>`;
			}

			return `<div class="tbyt-intake-lookup-row mb-2">
					<div>${name} · ${document_name} · ${scope_summary} · ${trang_thai}</div>
					${action}
				</div>`;
		})
		.join("");

	return `<div class="mb-2"><b>${__(
		"This document number already exists in the system"
	)}</b></div>${rows}`;
}

// --- Kiểm soát số lưu hành (FR-01, FR-10, FR-13; SRS 6.2) ---
// Chưa kích hoạt kiểm soát thì chỉ có nút Mở lại phân loại, Tra lại số cũ: hàng cũ được phân loại
// trước Ngày chạy. Quyền và điều kiện do máy chủ kiểm (`tbyt/duyet.py`, `tbyt/co_mua_ban.py`);
// ở đây chỉ quyết định hiện nút nào.

// Giá trị lưu trong DB, khớp `tbyt/constants.py`.
const TBYT_CHUA_PHAN_LOAI = "Chưa phân loại";
const TBYT_KHONG_PHAI = "Không phải TBYT";
const TBYT_DU_DIEU_KIEN = "Đủ điều kiện";
const TBYT_TAM_NGUNG = "Tạm ngưng";
const TBYT_BI_THU_HOI = "Bị thu hồi";
const TBYT_MAU = {
	[TBYT_KHONG_PHAI]: "green",
	[TBYT_DU_DIEU_KIEN]: "green",
	[TBYT_TAM_NGUNG]: "red",
};

// Trường then chốt, khớp `THEN_CHOT_PHAN_LOAI` và `THEN_CHOT` ở `tbyt/trang_thai.py`. NCC mặc định
// xét riêng vì nằm ở bảng con.
const TBYT_THEN_CHOT_PHAN_LOAI = [
	"item_name",
	"default_manufacturer_part_no",
	"tbyt_model",
	"item_group",
];

const TBYT_CO_TAY = "TBYT Manual Flag";
// Giá trị `TBYT Manual Flag.co` -> tham số `co` của `dat_co_tay`.
const TBYT_CO = { mua: "mua", bán: "ban" };

function tbyt_dang_kiem_soat() {
	return frappe.xcall("miyano_erp.tbyt.don_hang.kiem_soat_dang_bat");
}

// --- Hỏi trước khi lưu ---

function tbyt_hoi_luu() {
	return new Promise((resolve) => {
		frappe.confirm(
			__(
				"Changing this field stops buying and selling of the item until it is approved again. Continue?"
			),
			() => resolve(true),
			() => resolve(false)
		);
	});
}

// Lần lưu này có đưa mặt hàng đang được mua bán về trạng thái phải duyệt lại không.
async function tbyt_sap_tat_mua_ban(frm) {
	if (
		frm.is_new() ||
		![TBYT_KHONG_PHAI, TBYT_DU_DIEU_KIEN].includes(frm.doc.tbyt_trang_thai) ||
		!(await tbyt_dang_kiem_soat())
	) {
		return false;
	}
	const goc = await frappe.db.get_doc("Item", frm.doc.name);
	const da_doi = (truong) => cstr(goc[truong]) !== cstr(frm.doc[truong]);
	if (TBYT_THEN_CHOT_PHAN_LOAI.some(da_doi)) return true;
	if (frm.doc.tbyt_trang_thai === TBYT_KHONG_PHAI) return false;
	return (
		da_doi("so_luu_hanh") ||
		(await tbyt_ncc_mac_dinh(goc)) !== (await tbyt_ncc_mac_dinh(frm.doc, true))
	);
}

// Cùng thứ tự ưu tiên với `trang_thai._ncc_mac_dinh`. `sap_luu`: quy tắc mã vật tư sẽ tích dòng NCC
// duy nhất trong lúc lưu (`item_code_rule.validate_supplier_rows`), trước khi máy chủ so.
async function tbyt_ncc_mac_dinh(item, sap_luu = false) {
	const cac_ncc = item.supplier_items || [];
	const quy_tac = window.miyano_erp && miyano_erp.material_code;
	const tu_tich =
		sap_luu && cac_ncc.length === 1 && quy_tac && quy_tac.active() && quy_tac.in_scope(item);
	const dong_ncc = cac_ncc.find((dong) => tu_tich || cint(dong.is_default));
	if (dong_ncc) return cstr(dong_ncc.supplier);
	let mac_dinh = item.item_defaults || [];
	if (!mac_dinh.length && item.item_group) {
		mac_dinh =
			(await frappe.db.get_doc("Item Group", item.item_group)).item_group_defaults || [];
	}
	return cstr((mac_dinh.find((dong) => dong.default_supplier) || {}).default_supplier);
}

// --- Trạng thái, lịch sử, nút ---

async function tbyt_ve_kiem_soat(frm) {
	// Mọi mặt hàng dùng chung một form: chỉ vẽ kết quả của lần refresh sau cùng.
	const luot = (frm.tbyt_luot = cint(frm.tbyt_luot) + 1);
	$(frm.wrapper).find(".tbyt-nhan-trang-thai, .tbyt-lich-su").remove();

	const dang_bat = await tbyt_dang_kiem_soat();
	if (luot !== frm.tbyt_luot) return;
	tbyt_khoa_co_mua_ban(frm, dang_bat);
	if (frm.is_new()) return;
	if (dang_bat) tbyt_ve_nhan(frm);
	tbyt_ve_tinh_trang_tra(frm, dang_bat, luot);

	// Lịch sử chỉ người có vai trò này đọc được, như Hàng chờ duyệt TBYT; người duyệt cũng phải có nó.
	if (!frappe.user_roles.includes("Item Manager")) return;
	const item_code = frm.doc.name;
	const [chi_tiet, ...co_tay] = await Promise.all([
		frappe.xcall("miyano_erp.tbyt.page.hang_cho_duyet_tbyt.hang_cho_duyet_tbyt.lay_chi_tiet", {
			item_code,
		}),
		...(dang_bat ? Object.keys(TBYT_CO) : []).map((co) =>
			tbyt_co_tay_hien_hanh(item_code, co)
		),
	]);
	if (luot !== frm.tbyt_luot) return;
	const bi_thu_hoi = chi_tiet.so.trang_thai === TBYT_BI_THU_HOI;
	if (dang_bat) tbyt_ve_lich_su(frm, chi_tiet, co_tay.filter(Boolean), bi_thu_hoi);
	if (chi_tiet.co_the_duyet) tbyt_them_nut(frm, dang_bat, bi_thu_hoi);
}

// Cờ mua bán do hệ thống tính; người dùng khai ở "Dùng để mua", "Dùng để bán".
function tbyt_khoa_co_mua_ban(frm, dang_bat) {
	// Không đụng tới thuộc tính của trường khi chính phần này chưa từng khoá nó.
	if (!dang_bat && !frm.tbyt_da_khoa_co) return;
	frm.tbyt_da_khoa_co = dang_bat;
	["is_purchase_item", "is_sales_item"].forEach((truong) =>
		frm.set_df_property(truong, "read_only", dang_bat ? 1 : 0)
	);
}

// Dòng báo ở đầu form: mặt hàng Chờ tra đang ở bước nào, và kiểm soát mua bán có đang tắt không.
async function tbyt_ve_tinh_trang_tra(frm, dang_bat, luot) {
	const cau = [];
	let mau = "blue";
	const tra = await frappe.xcall("miyano_erp.tbyt.tac_vu_vimda.tinh_trang_tra", {
		item_code: frm.doc.name,
	});
	if (luot !== frm.tbyt_luot) return;
	if (tra) {
		if (tra.buoc === "sai_so") {
			cau.push(tbyt_cau_sai_so(tra.ket_luan), ...tbyt_cau_lech(tra.lech));
			mau = "red";
		} else if (tra.buoc === "cho_duyet") {
			cau.push(
				tra.ly_do
					? __("VIMDA lookup is done. An approver must decide because {0}.", [tra.ly_do])
					: __("VIMDA lookup is done and is waiting for a decision."),
				...tbyt_cau_lech(tra.lech)
			);
			mau = "orange";
		} else if (tra.buoc === "tat") {
			cau.push(
				__("VIMDA lookup is turned off in TBYT Settings, so this item is not checked.")
			);
			mau = "orange";
		} else if (tra.buoc === "loi") {
			cau.push(__("The last VIMDA lookup failed. The system will try again."));
			mau = "orange";
		} else {
			cau.push(__("Waiting for the VIMDA lookup. This page updates when it is done."));
		}
	}
	const duoc_phep = [TBYT_KHONG_PHAI, TBYT_DU_DIEU_KIEN].includes(frm.doc.tbyt_trang_thai);
	if (!dang_bat && cint(frm.doc.la_thiet_bi_y_te) && !duoc_phep) {
		cau.push(
			__(
				"The Go-live Date is not set: this item can still be bought and sold although it is not cleared."
			)
		);
		if (mau !== "red") mau = "orange";
	}
	if (cau.length) {
		frm.set_intro(cau.map((c) => frappe.utils.escape_html(c)).join("<br>"), mau);
	}
}

function tbyt_cau_sai_so(ket_luan) {
	if (ket_luan === "Không tìm thấy") {
		return __(
			"VIMDA does not have the marketing authorization number of this item. Check the number again."
		);
	}
	if (ket_luan === "Không khớp") {
		return __(
			"The marketing authorization number does not belong to this item. Assign the right number or correct the item."
		);
	}
	return __("The marketing authorization number of this item is no longer valid on VIMDA.");
}

function tbyt_cau_lech(lech) {
	const nhan = {
		ma: __("Product Code"),
		ten: __("Item Name"),
		model: __("Model", null, "Item"),
		chu_so_huu: __("Product Owner"),
		co_so_san_xuat: __("Manufacturing Site"),
		loai: __("Classification"),
	};
	return (lech || []).map((d) =>
		__("{0}: ERP has {1}, VIMDA has {2}.", [
			d.erp_la_hang ? __("Manufacturer") : nhan[d.truong] || d.truong,
			d.erp || __("nothing"),
			d.vimda || __("nothing"),
		])
	);
}

function tbyt_ve_nhan(frm) {
	const trang_thai = frm.doc.tbyt_trang_thai || TBYT_CHUA_PHAN_LOAI;
	const nhan = __(trang_thai);
	$('<span class="indicator-pill whitespace-nowrap tbyt-nhan-trang-thai"></span>')
		.addClass(TBYT_MAU[trang_thai] || "orange")
		.css("margin-left", "8px")
		.attr("title", `${__("Control Status")}: ${nhan}`)
		.text(nhan)
		.insertAfter(frm.page.indicator);
}

async function tbyt_co_tay_hien_hanh(item_code, co) {
	const [dong] = await frappe.db.get_list(TBYT_CO_TAY, {
		filters: { mat_hang: item_code, co },
		fields: ["co", "hanh_dong", "ngay_het_han", "ly_do"],
		order_by: "creation desc",
		limit: 1,
	});
	// Dòng mới nhất đã Bỏ hoặc hết hạn thì không còn cờ tay, như `co_tay_hien_hanh` ở máy chủ.
	const con_han = dong && dong.ngay_het_han && dong.ngay_het_han >= frappe.datetime.get_today();
	return con_han && ["Bật", "Tắt"].includes(dong.hanh_dong) ? dong : null;
}

// URL đến từ cổng VIMDA hoặc từ tệp: chỉ nhận http, https.
function tbyt_link(url, nhan) {
	let dich;
	try {
		dich = url && new URL(url, window.location.origin);
	} catch (e) {
		return "";
	}
	return dich && ["http:", "https:"].includes(dich.protocol)
		? `<a target="_blank" rel="noopener noreferrer" href="${frappe.utils.escape_html(
				dich.href
		  )}">${frappe.utils.escape_html(nhan)}</a>`
		: "";
}

// Các lần tra VIMDA, và các số gần giống khi lần gần nhất không tìm thấy số.
function tbyt_html_lich_su_tra({ lich_su_tra, ket_qua }) {
	// Máy chủ chưa trả phần này khi web chưa khởi động lại sau lúc cập nhật app.
	if (!(lich_su_tra || []).length) return "";
	const chu = (gia_tri) => frappe.utils.escape_html(cstr(gia_tri));
	const dich = (gia_tri, ngu_canh) => (gia_tri ? chu(__(gia_tri, null, ngu_canh)) : "—");
	const bang = (cot, cac_dong) => `<div style="overflow: auto; max-height: 420px">
		<table class="table table-bordered small">
			<thead><tr>${cot.map((nhan) => `<th>${chu(nhan)}</th>`).join("")}</tr></thead>
			<tbody>${cac_dong
				.map((o) => `<tr>${o.map((html) => `<td>${html}</td>`).join("")}</tr>`)
				.join("")}</tbody>
		</table></div>`;
	const nhan_canh_bao = {
		"Hạn trên giấy": __("Expiry date on the document has passed"),
		"Nghi thu hồi": __("Possibly revoked"),
	};
	const cac_lan = lich_su_tra.map((d) => {
		const canh_bao = (d.canh_bao || []).map((cb) => nhan_canh_bao[cb] || cb);
		if (cint(d.can_doc_file_goc)) canh_bao.push(__("The original file must be read."));
		return [
			chu(frappe.datetime.str_to_user(d.thoi_diem)),
			`${dich(d.ket_luan)}${canh_bao
				.map((cb) => `<div class="text-danger">${chu(cb)}</div>`)
				.join("")}`,
			dich(d.trang_thai_vimda),
			`${dich(d.quyet_dinh, "TBYT VIMDA Check")}${
				d.nguoi_duyet ? `<div>${chu(d.nguoi_duyet)}</div>` : ""
			}`,
			`${tbyt_link(d.url, __("Open VIMDA"))} ${tbyt_link(d.tep, __("Saved VIMDA Page"))}`,
		];
	});
	const goi_y = ((ket_qua && ket_qua.goi_y) || []).map((d) => [
		chu(d.so),
		chu(d.ten),
		chu(d.doanh_nghiep),
		dich(d.trang_thai),
		tbyt_link(d.url, __("Open VIMDA")),
	]);
	return `<h5>${chu(__("VIMDA Check History"))}</h5>
		${bang(
			[__("Time"), __("Conclusion"), __("Status on VIMDA"), __("Approval Decision"), ""],
			cac_lan
		)}
		${
			goi_y.length
				? `<h5>${chu(__("Similar Numbers on VIMDA"))}</h5>${bang(
						[
							__("Marketing Authorization Number"),
							__("Item Name"),
							__("Marketing Authorization Holder"),
							__("Status"),
							"",
						],
						goi_y
				  )}`
				: ""
		}`;
}

function tbyt_ve_lich_su(frm, chi_tiet, co_tay, bi_thu_hoi) {
	const tab = (frm.layout.tabs || []).find((t) => t.df.fieldname === "tbyt_tab");
	if (!tab) return;
	const chu = (gia_tri) => frappe.utils.escape_html(cstr(gia_tri));
	const dich = (gia_tri) => (gia_tri ? chu(__(gia_tri)) : "—");
	const dich_co = (gia_tri) => chu(__(gia_tri, null, TBYT_CO_TAY));

	const dong_co = co_tay.map((d) => {
		const vo_hieu = bi_thu_hoi && d.hanh_dong === "Bật";
		return `<li>${dich_co(d.co)}: <b>${dich_co(d.hanh_dong)}</b>
			(${chu(__("Expiry Date"))}: ${chu(frappe.datetime.str_to_user(d.ngay_het_han))}) ${chu(d.ly_do)}
			${vo_hieu ? `<div class="text-danger">${chu(tbyt_cau_vo_hieu())}</div>` : ""}</li>`;
	});
	const dong_lich_su = chi_tiet.lich_su.map(
		(d) => `<tr>
			<td>${chu(frappe.datetime.str_to_user(d.thoi_diem))}</td>
			<td>${dich(d.tu)} → ${dich(d.den)}</td>
			<td>${chu(d.ma_chuyen)}</td>
			<td>${chu(d.ly_do)}</td>
			<td>${chu(d.nguoi)}</td>
		</tr>`
	);
	const cot = [__("Time"), __("Control Status"), __("Code"), __("Reason"), __("User")];
	const danh_sach = {
		"TBYT Status Log": __("All Status Changes"),
		"TBYT Classification": __("Classification History"),
		"TBYT VIMDA Check": __("VIMDA Check History"),
		[TBYT_CO_TAY]: __("Manual Flag History"),
		"TBYT Supplier Request": __("Supplier Requests"),
	};

	$(`<div class="tbyt-lich-su" style="padding: var(--padding-md)">
		${
			dong_co.length
				? `<h5>${chu(__("Manual Flags in Effect"))}</h5><ul>${dong_co.join("")}</ul>`
				: ""
		}
		<h5>${chu(__("History"))}</h5>
		<div style="overflow-x: auto"><table class="table table-bordered small">
			<thead><tr>${cot.map((nhan) => `<th>${chu(nhan)}</th>`).join("")}</tr></thead>
			<tbody>${dong_lich_su.join("")}</tbody>
		</table></div>
		${tbyt_html_lich_su_tra(chi_tiet)}
		${Object.entries(danh_sach)
			.map(
				([doctype, nhan]) =>
					`<button type="button" class="btn btn-default btn-xs" data-tbyt-xem="${chu(
						doctype
					)}">${chu(nhan)}</button>`
			)
			.join(" ")}
	</div>`)
		.on("click", "[data-tbyt-xem]", (e) => {
			frappe.route_options = { mat_hang: frm.doc.name };
			frappe.set_route("List", $(e.currentTarget).attr("data-tbyt-xem"));
		})
		.appendTo(tab.wrapper);
}

// --- Việc của người duyệt ---

// Mọi nút TBYT trên Item nằm chung một menu, để không chiếm hết thanh đầu form.
function tbyt_nhom_nut() {
	return __("Medical Device", null, "Item");
}

function tbyt_them_nut(frm, dang_bat, bi_thu_hoi) {
	const nhom = tbyt_nhom_nut();
	const trang_thai = frm.doc.tbyt_trang_thai || TBYT_CHUA_PHAN_LOAI;
	const them = (nhan, lam) =>
		frm.add_custom_button(
			nhan,
			() => {
				// Làm xong là nạp lại form: không để mất phần đang sửa dở.
				if (frm.is_dirty()) frappe.msgprint(__("Please save the document first."));
				else lam(nhan);
			},
			nhom
		);

	if (trang_thai !== TBYT_CHUA_PHAN_LOAI) {
		them(__("Reopen Classification"), (nhan) =>
			tbyt_hop_ly_do(frm, nhan, "miyano_erp.tbyt.duyet.mo_lai_phan_loai")
		);
	}
	if (trang_thai === TBYT_TAM_NGUNG) {
		them(__("Check Old Number Again"), (nhan) =>
			tbyt_hop_ly_do(frm, nhan, "miyano_erp.tbyt.duyet.yeu_cau_tra_lai")
		);
	}
	if (trang_thai !== TBYT_KHONG_PHAI) {
		them(__("Change Receipt Check Group"), (nhan) => tbyt_hop_nhom_nhap_hang(frm, nhan));
	}
	if (dang_bat) {
		them(__("Set Manual Flag"), (nhan) => tbyt_hop_co_tay(frm, nhan, bi_thu_hoi));
	}
}

function tbyt_hop_ly_do(frm, nhan, method) {
	const hop = new frappe.ui.Dialog({
		title: nhan,
		fields: [{ fieldname: "ly_do", label: __("Reason"), fieldtype: "Small Text", reqd: 1 }],
		primary_action_label: nhan,
		primary_action: ({ ly_do }) =>
			tbyt_goi(
				frm,
				hop,
				method,
				{ ly_do },
				{ message: __("Saved", null, "miyano_erp"), indicator: "green" }
			),
	});
	hop.show();
}

function tbyt_hop_nhom_nhap_hang(frm, nhan) {
	const hop = new frappe.ui.Dialog({
		title: nhan,
		fields: [
			{
				fieldname: "nhom",
				label: __("Receipt Check Group"),
				fieldtype: "Select",
				reqd: 1,
				options: frappe.meta
					.get_docfield("Item", "tbyt_nhom_nhap_hang")
					.options.split("\n")
					.map((value) => ({ value, label: value && __(value, null, "Item") })),
				default: frm.doc.tbyt_nhom_nhap_hang,
			},
		],
		primary_action_label: __("Save"),
		primary_action: ({ nhom }) =>
			tbyt_goi(
				frm,
				hop,
				"miyano_erp.tbyt.duyet.dat_nhom_nhap_hang",
				{ nhom },
				{ message: __("Saved", null, "miyano_erp"), indicator: "green" }
			),
	});
	hop.show();
}

function tbyt_cau_vo_hieu() {
	return __(
		"The marketing authorization number of this item has been revoked: a manual flag that is turned on has no effect."
	);
}

async function tbyt_hop_co_tay(frm, nhan, bi_thu_hoi) {
	await frappe.model.with_doctype(TBYT_CO_TAY);
	const o = (fieldname, them) => {
		const df = frappe.meta.get_docfield(TBYT_CO_TAY, fieldname);
		return {
			fieldname,
			fieldtype: df.fieldtype,
			label: __(df.label, null, TBYT_CO_TAY),
			options:
				df.fieldtype === "Select"
					? df.options.split("\n").map((value) => ({
							value,
							label: value && __(value, null, TBYT_CO_TAY),
					  }))
					: df.options,
			...them,
		};
	};
	const khi_dat = 'eval:["Bật", "Tắt"].includes(doc.hanh_dong)';
	const khi_dat_thi_can = { depends_on: khi_dat, mandatory_depends_on: khi_dat };
	const hop = new frappe.ui.Dialog({
		title: nhan,
		fields: [
			o("co", { reqd: 1 }),
			o("hanh_dong", { reqd: 1 }),
			{
				fieldname: "vo_hieu",
				fieldtype: "HTML",
				depends_on: `eval:${bi_thu_hoi} && doc.hanh_dong === "Bật"`,
				options: `<div class="alert alert-danger">${frappe.utils.escape_html(
					tbyt_cau_vo_hieu()
				)}</div>`,
			},
			o("truong_hop", khi_dat_thi_can),
			o("chung_tu", khi_dat_thi_can),
			o("ngay_het_han", khi_dat_thi_can),
			o("ly_do", { reqd: 1 }),
		],
		primary_action_label: __("Save"),
		primary_action({ co, hanh_dong, truong_hop, chung_tu, ngay_het_han, ly_do }) {
			const vo_hieu = bi_thu_hoi && hanh_dong === "Bật";
			tbyt_goi(
				frm,
				hop,
				"miyano_erp.tbyt.co_mua_ban.dat_co_tay",
				{ co: TBYT_CO[co], hanh_dong, truong_hop, chung_tu, ngay_het_han, ly_do },
				vo_hieu
					? { message: tbyt_cau_vo_hieu(), indicator: "red" }
					: { message: __("Saved", null, "miyano_erp"), indicator: "green" }
			);
		},
	});
	hop.show();
}

function tbyt_goi(frm, hop, method, args, thong_bao) {
	frappe.call({
		method,
		args: { item_code: frm.doc.name, ...args },
		type: "POST",
		freeze: true,
		// Lỗi thì Frappe hiện thông báo, hộp nhập còn mở để sửa và gửi lại.
		callback() {
			hop.hide();
			frappe.show_alert(thong_bao, 10);
			frm.reload_doc();
		},
	});
}
