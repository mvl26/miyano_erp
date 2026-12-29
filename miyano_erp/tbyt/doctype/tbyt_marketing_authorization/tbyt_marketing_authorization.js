// Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

// Loại hình suy trực tiếp từ phân loại — khớp miyano_erp/tbyt/constants.py::LOAI_HINH_BY_CLASS.
// Server ghi đè lại trong validate() dù người dùng có sửa gì đi nữa; ở đây chỉ để
// người dùng thấy giá trị đúng ngay khi chọn, không cần lưu mới biết.
const LOAI_HINH_BY_CLASS = {
	A: "Số công bố tiêu chuẩn",
	B: "Số công bố tiêu chuẩn",
	C: "Số đăng ký lưu hành",
	D: "Số đăng ký lưu hành",
};

// Loại chứng từ chứng minh chính số lưu hành — khớp
// miyano_erp/tbyt/constants.py::AUTH_DOCUMENT_BY_CLASS. Dùng để điền sẵn nút tải lên.
const AUTH_DOCUMENT_BY_CLASS = {
	A: "so_cong_bo_tieu_chuan",
	B: "so_cong_bo_tieu_chuan",
	C: "gcn_dang_ky_luu_hanh",
	D: "gcn_dang_ky_luu_hanh",
};

// Các ô lấy từ VIMDA (miyano_erp/tbyt/dien_so.py): điền xong thì khoá, xoá số hoặc đổi số thì mở lại.
const TBYT_O_VIMDA = [
	"phan_loai",
	"chu_so_huu",
	"chu_so_huu_so",
	"miyano_la_chu_so_huu",
	"trang_thai",
	"ngay_cap",
];
const TBYT_SO_LAN_CHO = 30; // cổng chỉ nhận một lượt mỗi lúc; mỗi lần hỏi máy chủ đã tự chờ 5 giây

frappe.ui.form.on("TBYT Marketing Authorization", {
	so_luu_hanh(frm) {
		tbyt_bo_ket_qua_vimda(frm);
		if (/\d/.test(frm.doc.so_luu_hanh || "")) tbyt_dien_tu_vimda(frm);
	},

	async validate(frm) {
		const vimda = tbyt_ket_qua_vimda(frm);
		if (vimda?.dang_tra) {
			frappe.validated = false;
			frappe.msgprint(
				__("Still looking up this number on VIMDA. Please wait a moment, then save.")
			);
			return;
		}
		if (vimda?.ho_so?.ten_hang && !frm.doc.chu_so_huu) {
			try {
				const hang = await frappe.xcall("miyano_erp.tbyt.dien_so.hang_cua_ho_so", {
					so: frm.doc.so_luu_hanh,
					ma_ho_so: vimda.ho_so.ma_ho_so,
				});
				await frm.set_value("chu_so_huu", hang);
			} catch (e) {
				frappe.validated = false; // máy chủ đã hiện lý do
			}
		}
	},

	after_save(frm) {
		frm.tbyt_vimda = null;
	},

	phan_loai(frm) {
		if (LOAI_HINH_BY_CLASS[frm.doc.phan_loai]) {
			frm.set_value("loai_hinh", LOAI_HINH_BY_CLASS[frm.doc.phan_loai]);
		}
	},

	refresh(frm) {
		$(frm.fields_dict.chung_tu_html.wrapper).parent().find(".tbyt-tep-vimda").remove();
		tbyt_khoa_o_vimda(frm);
		if (frm.perm[0]?.write) {
			frm.add_custom_button(__("Look Up on VIMDA"), () => {
				if (!frm.doc.so_luu_hanh) {
					frappe.throw(__("Enter the Marketing Authorization Number first."));
				}
				tbyt_bo_ket_qua_vimda(frm);
				tbyt_dien_tu_vimda(frm);
			});
		}
		if (frm.is_new()) {
			return;
		}

		frm.add_custom_button(__("Upload Documents"), () => {
			// `frappe.route_options` không sống nổi tới `onload` của form đích: Frappe
			// tự đặt nó về null ngay trong `frappe.model.get_new_doc()` (create_new.js),
			// TRƯỚC khi trang New render và bắn onload — chỉ trường khớp tên field thật
			// (như document_type dưới đây) được sao chép ra ngoài kịp lúc, bảng con thì
			// không có cơ chế nào sao chép cả. Một biến toàn cục trung gian cũng không
			// ổn: `frappe.new_doc` chạy bất đồng bộ, nên nếu người dùng bỏ dở giữa lúc
			// điều hướng, biến đó sống sót và gieo nhầm phạm vi vào bản ghi TBYT
			// Regulatory Document TIẾP THEO được tạo qua bất kỳ đường nào khác — sai
			// một hồ sơ pháp lý. Dùng thẳng `init_callback` (tham số thứ ba của
			// `frappe.new_doc`, xem quick_entry.js) để gắn dòng phạm vi vào chính bản
			// ghi vừa tạo, không qua trung gian nào.
			frappe.new_doc(
				"TBYT Regulatory Document",
				{ document_type: AUTH_DOCUMENT_BY_CLASS[frm.doc.phan_loai] },
				(doc) => {
					const row = frappe.model.add_child(doc, "pham_vi");
					row.scope_name = frm.doc.name;
				}
			);
		}).addClass("btn-primary");

		frm.trigger("render_chung_tu_html");
		tbyt_ve_tep_vimda(frm);
	},

	render_chung_tu_html(frm) {
		frappe.call({
			method: "miyano_erp.tbyt.doctype.tbyt_marketing_authorization.tbyt_marketing_authorization.get_authorization_documents",
			args: { authorization: frm.doc.name },
			callback(r) {
				const rows = r.message || [];
				const wrapper = frm.fields_dict.chung_tu_html.wrapper;

				if (!rows.length) {
					$(wrapper).html(
						`<div class="text-muted">${__(
							"No documents are linked to this marketing authorization number yet."
						)}</div>`
					);
					return;
				}

				const body = rows
					.map((row) => {
						const documentType = frappe.utils.escape_html(row.document_type || "");
						const soHieu = frappe.utils.escape_html(row.so_hieu || "");
						const hetHan = row.khong_thoi_han
							? __("No Expiry")
							: frappe.utils.escape_html(
									frappe.datetime.str_to_user(row.ngay_het_han) || ""
							  );
						const trangThai = frappe.utils.escape_html(row.trang_thai || "");
						const route = frappe.utils.escape_html(
							frappe.utils.get_form_link("TBYT Regulatory Document", row.name)
						);

						return `<tr>
							<td><a href="${route}">${documentType}</a></td>
							<td>${soHieu}</td>
							<td>${hetHan}</td>
							<td>${trangThai}</td>
						</tr>`;
					})
					.join("");

				$(wrapper).html(`
					<table class="table table-bordered">
						<thead>
							<tr>
								<th>${__("Document Type", null, "miyano_erp")}</th>
								<th>${__("Document Number")}</th>
								<th>${__("Expiry Date", null, "miyano_erp")}</th>
								<th>${__("Status")}</th>
							</tr>
						</thead>
						<tbody>${body}</tbody>
					</table>
				`);
			},
		});
	},
});

// --- Tệp trong hồ sơ VIMDA (miyano_erp/tbyt/tep_ho_so.py) ---

async function tbyt_ve_tep_vimda(frm) {
	const ten = frm.doc.name;
	const cac_tep = await frappe.xcall("miyano_erp.tbyt.tep_ho_so.danh_sach", {
		authorization: ten,
	});
	if (frm.doc.name !== ten) return;
	const khung = $(frm.fields_dict.chung_tu_html.wrapper);
	khung.parent().find(".tbyt-tep-vimda").remove();
	if (!cac_tep.length) return;

	const can_xem = cac_tep.filter((t) => t.can_xem);
	const con_lai = cac_tep.filter((t) => !t.can_xem);
	const duoc_ghi = Boolean(frm.perm[0]?.write);
	const html = $(`<div class="tbyt-tep-vimda mt-4"></div>`);
	if (can_xem.length) {
		html.append(
			`<div class="alert alert-warning">${__(
				"{0} VIMDA files need your check. The type and the dates below were read by the machine and are not recorded until you confirm them.",
				[can_xem.length]
			)}</div>`,
			tbyt_bang_tep(can_xem, duoc_ghi)
		);
	}
	if (con_lai.length) {
		html.append(
			`<details><summary class="text-muted">${__("Other VIMDA files ({0})", [
				con_lai.length,
			])}</summary>${tbyt_bang_tep(con_lai, duoc_ghi)}</details>`
		);
	}
	html.on("click", "[data-tbyt-tep]", (e) => {
		const { tbytTep, viec } = e.currentTarget.dataset;
		const tep = cac_tep.find((t) => t.name === tbytTep);
		if (viec === "xac_nhan") tbyt_hoi_loai_tep(frm, tep);
		else tbyt_bo_qua_tep(frm, tep);
	});
	khung.after(html);
}

function tbyt_bang_tep(cac_tep, duoc_ghi) {
	const chu = (c) => frappe.utils.escape_html(c || "");
	const ngay = (n) => (n ? frappe.datetime.str_to_user(n) : "");
	const hom_nay = frappe.datetime.get_today();
	const dong = cac_tep.map((t) => {
		// Tệp đã lưu trên hệ thống; chưa tải được thì mở thẳng trên cổng
		const mo = t.tep || t.url;
		const ghi_chu = [];
		if (t.trai_nhom)
			ghi_chu.push(__("The content looks different from the group chosen on VIMDA."));
		if (!t.tep) ghi_chu.push(__("Not downloaded yet; the next lookup will try again."));
		else if (t.so_trang_chua_doc)
			ghi_chu.push(
				__("The machine has read only {0} of {1} pages.", [
					t.so_trang - t.so_trang_chua_doc,
					t.so_trang,
				])
			);
		else if (!t.da_doc) ghi_chu.push(__("The machine could not read the whole file."));
		if (t.ghi_han) ghi_chu.push(__("The document is recorded without this expiry date."));
		const het = t.ngay_het_han_doan && t.ngay_het_han_doan < hom_nay;
		const nut = [];
		if (duoc_ghi && t.tep && t.trang_thai !== "Không cần") {
			nut.push(
				`<button type="button" class="btn btn-xs btn-primary" data-tbyt-tep="${chu(
					t.name
				)}" data-viec="xac_nhan">${__("Check and Record")}</button>`
			);
		}
		if (duoc_ghi && t.trang_thai === "Chờ xác nhận") {
			nut.push(
				`<button type="button" class="btn btn-xs btn-default" data-tbyt-tep="${chu(
					t.name
				)}" data-viec="bo_qua">${__("Not Needed")}</button>`
			);
		}
		return `<tr>
			<td><a href="${chu(mo)}" target="_blank" rel="noopener">${chu(t.ten_goc || t.nhom)}</a>
				${t.ten_goc ? `<div class="text-muted small">${chu(t.nhom)}</div>` : ""}
				${ghi_chu.map((c) => `<div class="text-warning small">${c}</div>`).join("")}</td>
			<td>${t.lan_cap_nhat || __("Original", null, "TBYT VIMDA File")}</td>
			<td>${t.ten_loai ? chu(__(t.ten_loai)) : `<b>${__("Unknown")}</b>`}
				${
					t.can_cu
						? `<div class="text-muted small">${__(
								t.can_cu,
								null,
								"TBYT VIMDA File"
						  )}</div>`
						: ""
				}</td>
			<td class="${het ? "text-danger" : ""}">${ngay(t.ngay_het_han_doan)}
				${het ? `<div class="small">${__("Expired")}</div>` : ""}</td>
			<td>${__(t.trang_thai, null, "TBYT VIMDA File")}</td>
			<td class="text-nowrap">${nut.join(" ")}</td>
		</tr>`;
	});
	return `<table class="table table-bordered table-sm">
		<thead><tr>
			<th>${__("File")}</th>
			<th>${__("Dossier Version", null, "TBYT VIMDA File")}</th>
			<th>${__("Document Type", null, "miyano_erp")}</th>
			<th>${__("Expiry Date Read", null, "TBYT VIMDA File")}</th>
			<th>${__("Status")}</th>
			<th></th>
		</tr></thead>
		<tbody>${dong.join("")}</tbody>
	</table>`;
}

function tbyt_hoi_loai_tep(frm, tep) {
	const hop = new frappe.ui.Dialog({
		title: __("Check and Record"),
		fields: [
			{
				fieldname: "mo_tep",
				fieldtype: "HTML",
				options: `<p><a href="${frappe.utils.escape_html(
					tep.tep
				)}" target="_blank" rel="noopener">${__("Open the file")}</a>. ${__(
					"Compare the type and the dates with the paper before recording."
				)}</p>`,
			},
			{
				fieldname: "loai",
				fieldtype: "Link",
				options: "TBYT Document Type",
				label: __("Document Type", null, "miyano_erp"),
				reqd: 1,
				default: tep.loai_doan,
				get_query: () => ({
					filters: { scope_level: ["in", ["Authorization", "Owner"]] },
				}),
			},
			{ fieldname: "so_hieu", fieldtype: "Data", label: __("Document Number") },
			{ fieldname: "cot", fieldtype: "Column Break" },
			{
				fieldname: "ngay_cap",
				fieldtype: "Date",
				label: __("Issue Date"),
				reqd: 1,
				default: tep.ngay_cap_doan,
			},
			{
				fieldname: "khong_thoi_han",
				fieldtype: "Check",
				label: __("No Expiry"),
			},
			{
				fieldname: "ngay_het_han",
				fieldtype: "Date",
				label: __("Expiry Date"),
				default: tep.ngay_het_han_doan,
				depends_on: "eval:!doc.khong_thoi_han",
				mandatory_depends_on: "eval:!doc.khong_thoi_han",
			},
		],
		primary_action_label: __("Record", null, "TBYT VIMDA File"),
		async primary_action(gia_tri) {
			hop.disable_primary_action();
			try {
				await frappe.xcall("miyano_erp.tbyt.tep_ho_so.xac_nhan", {
					tep: tep.name,
					loai: gia_tri.loai,
					ngay_cap: gia_tri.ngay_cap,
					khong_thoi_han: gia_tri.khong_thoi_han || 0,
					ngay_het_han: gia_tri.ngay_het_han,
					so_hieu: gia_tri.so_hieu,
				});
			} catch (e) {
				hop.enable_primary_action(); // máy chủ đã hiện lý do
				return;
			}
			hop.hide();
			frappe.show_alert({ message: __("Document recorded."), indicator: "green" });
			frm.trigger("render_chung_tu_html");
			tbyt_ve_tep_vimda(frm);
		},
	});
	hop.show();
}

function tbyt_bo_qua_tep(frm, tep) {
	frappe.confirm(
		__("Mark {0} as not needed? It stays in the list of other files.", [
			`<b>${frappe.utils.escape_html(tep.ten_goc || tep.nhom)}</b>`,
		]),
		async () => {
			await frappe.xcall("miyano_erp.tbyt.tep_ho_so.bo_qua", { tep: tep.name });
			tbyt_ve_tep_vimda(frm);
		}
	);
}

// Form dùng chung một `frm` cho mọi bản ghi: kết quả tra chỉ có nghĩa với đúng bản ghi đã tra.
function tbyt_ket_qua_vimda(frm) {
	return frm.tbyt_vimda?.ten === frm.doc.name ? frm.tbyt_vimda : null;
}

function tbyt_bo_ket_qua_vimda(frm) {
	frm.tbyt_vimda = null;
	frm.set_intro("");
	tbyt_khoa_o_vimda(frm);
}

function tbyt_khoa_o_vimda(frm) {
	const ho_so = tbyt_ket_qua_vimda(frm)?.ho_so;
	const da_dien = ho_so?.truong || {};
	for (const o of TBYT_O_VIMDA) {
		const cho_tao_hang = o === "chu_so_huu" && Boolean(ho_so?.ten_hang);
		frm.set_df_property(o, "read_only", o in da_dien || cho_tao_hang ? 1 : 0);
	}
	const tao_hang = Boolean(ho_so?.ten_hang) && !da_dien.chu_so_huu;
	frm.set_df_property(
		"chu_so_huu",
		"description",
		tao_hang
			? __("{0} (from VIMDA, created when you save)", [
					frappe.utils.escape_html(ho_so.ten_hang),
			  ])
			: ""
	);
	frm.set_df_property("chu_so_huu", "reqd", tao_hang ? 0 : 1);
}

async function tbyt_dien_tu_vimda(frm) {
	const luot = { ten: frm.doc.name, so: frm.doc.so_luu_hanh, dang_tra: true };
	frm.tbyt_vimda = luot;
	const con_dung = () =>
		frm.tbyt_vimda === luot && frm.doc.name === luot.ten && frm.doc.so_luu_hanh === luot.so;
	const bao = (cau, mau) => {
		frm.set_intro("");
		frm.set_intro(cau, mau);
	};

	bao(__("Looking up this number on VIMDA. The other details will be filled in."), "blue");
	let kq;
	try {
		for (let lan = 0; lan < TBYT_SO_LAN_CHO; lan++) {
			kq = await frappe.xcall("miyano_erp.tbyt.dien_so.tra_de_dien", {
				so: luot.so,
				ban_ghi: frm.is_new() ? null : luot.ten,
			});
			if (!con_dung()) return;
			if (kq.buoc !== "ban") break;
		}
	} catch (e) {
		// Máy chủ đã hiện lỗi (số sai dạng, không có quyền)
		if (con_dung()) tbyt_bo_ket_qua_vimda(frm);
		return;
	} finally {
		luot.dang_tra = false;
	}

	if (kq.buoc === "thay") {
		const ho_so = kq.ho_so.length === 1 ? kq.ho_so[0] : await tbyt_chon_ho_so(kq.ho_so);
		if (!con_dung()) return;
		if (!ho_so) {
			bao(
				__(
					"This number has more than one dossier on VIMDA. Press Look Up on VIMDA to choose."
				),
				"orange"
			);
			return;
		}
		luot.ho_so = ho_so;
		await tbyt_dien_ho_so(frm, ho_so);
		if (con_dung()) tbyt_bao_da_dien(ho_so, bao);
	} else if (kq.buoc === "trung") {
		const link = frappe.utils.get_form_link(frm.doctype, kq.ban_ghi, true);
		bao(__("This number already exists: {0}. Use that record.", [link]), "red");
	} else if (kq.buoc === "khong_thay") {
		bao(__("VIMDA does not have this number. Check it again, including the suffix."), "red");
	} else if (kq.buoc === "tat") {
		bao(
			__("VIMDA lookup is turned off in TBYT Settings. Enter the details by hand."),
			"orange"
		);
	} else {
		bao(
			__("VIMDA cannot be reached now. Try again later or enter the details by hand."),
			"orange"
		);
	}
}

async function tbyt_dien_ho_so(frm, ho_so) {
	// Bỏ giá trị của số cũ ở những ô VIMDA không ghi, để không lẫn hai số
	const trong = { chu_so_huu: null, chu_so_huu_so: null, ngay_cap: null };
	const gia_tri = { ...trong, ...ho_so.truong };
	if (!frm.doc.ngay_het_han && !frm.doc.loai_co_thoi_han) gia_tri.khong_thoi_han = 1;
	await frm.set_value(gia_tri);
	tbyt_khoa_o_vimda(frm);
}

function tbyt_bao_da_dien(ho_so, bao) {
	const chu = frappe.utils.escape_html;
	const cau = [
		__("Filled in from VIMDA: {0}. Check that this is the right product before saving.", [
			`<b>${chu(ho_so.ten || ho_so.ma_ho_so)}</b>`,
		]),
	];
	let mau = "green";
	if (ho_so.truong.trang_thai !== "Còn hiệu lực") {
		cau.push(__("Status on VIMDA: {0}.", [`<b>${__(ho_so.truong.trang_thai)}</b>`]));
		mau = "red";
	} else if (ho_so.canh_bao || ho_so.nghi_thu_hoi) {
		mau = "orange";
	}
	if (ho_so.canh_bao) cau.push(chu(ho_so.canh_bao));
	if (ho_so.nghi_thu_hoi)
		cau.push(__("This number may be on the revoked list. Check on VIMDA."));
	if (ho_so.url) {
		cau.push(
			`<a href="${chu(ho_so.url)}" target="_blank" rel="noopener">${__("Open on VIMDA")}</a>`
		);
	}
	bao(cau.join("<br>"), mau);
}

// Một số có hồ sơ của nhiều công ty: người nhập chọn đúng hồ sơ. Đóng hộp thì trả null.
function tbyt_chon_ho_so(cac_ho_so) {
	return new Promise((xong) => {
		const chu = frappe.utils.escape_html;
		const hop = new frappe.ui.Dialog({
			title: __("This number has more than one dossier"),
			fields: [{ fieldname: "bang", fieldtype: "HTML" }],
		});
		hop.fields_dict.bang.$wrapper.html(
			`<table class="table table-bordered"><tbody>${cac_ho_so
				.map(
					(h, i) => `<tr>
						<td><b>${chu(h.ten || "")}</b><br>${chu(h.ten_hang || "")}<br>
							<span class="text-muted">${chu(h.ma_ho_so)} · ${__(h.truong.trang_thai)}</span></td>
						<td><button type="button" class="btn btn-sm btn-primary" data-ho-so="${i}">
							${__("Choose")}</button></td>
					</tr>`
				)
				.join("")}</tbody></table>`
		);
		hop.$wrapper.on("click", "[data-ho-so]", (e) => {
			xong(cac_ho_so[e.currentTarget.dataset.hoSo]);
			hop.hide();
		});
		hop.onhide = () => xong(null);
		hop.show();
	});
}
