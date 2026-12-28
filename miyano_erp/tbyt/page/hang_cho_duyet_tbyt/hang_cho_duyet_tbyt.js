// Copyright (c) 2026, Công ty TNHH Miyano Việt Nam
//
// Hàng chờ duyệt TBYT (SRS 6.1): danh sách ở trên, chi tiết mặt hàng đang mở ở dưới.
// Trang chỉ quyết định hiện nút nào; quyền và điều kiện do `tbyt/duyet.py` kiểm.

const HCD_API = "miyano_erp.tbyt.page.hang_cho_duyet_tbyt.hang_cho_duyet_tbyt";
const HCD_DUYET = "miyano_erp.tbyt.duyet";

const HCD_LOAI_VIEC = {
	doi_chieu: __("Check Result"),
	xem_lai: __("Re-review"),
	xac_nhan: __("Confirm Not a Medical Device"),
	phan_loai: __("Classify"),
};
const HCD_LOAI_PHAN_LOAI = ["xac_nhan", "phan_loai"];

const HCD_TRUONG = {
	ma: __("Product Code"),
	ten: __("Item Name"),
	model: __("Model", null, "Item"),
	chu_so_huu: __("Product Owner"),
	co_so_san_xuat: __("Manufacturing Site"),
	loai: __("Classification"),
};

// Tên các mục ở `doi_chieu.noi_khac_lan_truoc`.
const HCD_MUC_KHAC = {
	"chủ sở hữu số": __("Marketing Authorization Holder"),
	"chủ sở hữu thiết bị": __("Product Owner"),
	"cơ sở sản xuất": __("Manufacturing Site"),
	"tên thiết bị": __("Item Name"),
	"phụ lục": __("Appendix"),
};

// Giá trị lưu trong DB, khớp `tbyt/constants.py`, `tbyt/so_khop.py`.
const HCD_KHONG_THAY = "Không tìm thấy";
const HCD_HAN_TREN_GIAY = "Hạn trên giấy";
const HCD_NGHI_THU_HOI = "Nghi thu hồi";
const HCD_KHONG_PHAI = "Không phải TBYT";
const HCD_TBYT = "TBYT";
const HCD_CAN_THEM = "Cần thêm thông tin";
const HCD_PHU_KIEN = "Phụ kiện theo máy chủ";
const HCD_CAC_NHOM = ["TBYT thường", "IVD", HCD_PHU_KIEN];
const HCD_LOAI_HANG_THUONG = ["B", "C", "D"];

frappe.pages["hang-cho-duyet-tbyt"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("Medical Device Approval Queue"),
		single_column: true,
	});
	wrapper.hcd_page = page;

	page.hcd = { start: 0, luot_tai: 0, luot_mo: 0, dang_mo: null, can_mo: null };
	const loc = frappe.utils.debounce(() => {
		page.hcd.start = 0;
		hcd_tai(page);
	}, 300);
	const o = (df) => page.add_field({ ...df, change: loc });
	page.hcd.loc = {
		item_group: o({
			fieldname: "item_group",
			label: __("Item Group"),
			fieldtype: "Link",
			options: "Item Group",
		}),
		supplier: o({
			fieldname: "supplier",
			label: __("Supplier"),
			fieldtype: "Link",
			options: "Supplier",
		}),
		loai_viec: o({
			fieldname: "loai_viec",
			label: __("Task Type"),
			fieldtype: "Select",
			options: [
				{ value: "", label: __("All Task Types") },
				...Object.entries(HCD_LOAI_VIEC).map(([value, label]) => ({ value, label })),
			],
		}),
		qua_han: o({
			fieldname: "qua_han",
			label: __("Overdue (more than 2 working days)"),
			fieldtype: "Check",
		}),
	};
	page.set_secondary_action(__("Reload"), () => hcd_tai(page));

	// append, không html(): page.main chứa sẵn .page-form (ô lọc).
	$(`${HCD_CSS}<div class="hcd">
		<div class="hcd-dau"></div><div class="hcd-ds"></div><div class="hcd-ct"></div>
	</div>`).appendTo(page.main);
	hcd_gan_su_kien(page);
};

frappe.pages["hang-cho-duyet-tbyt"].on_page_show = function (wrapper) {
	if (wrapper.hcd_page) hcd_tai(wrapper.hcd_page);
};

// --- Tiện ích ---

function hcd_chu(gia_tri) {
	return gia_tri === null || gia_tri === undefined || gia_tri === ""
		? "—"
		: frappe.utils.escape_html(String(gia_tri));
}

// Giá trị Select lưu tiếng Việt: dịch để hiện, rồi mới thoát ký tự.
function hcd_dich(gia_tri) {
	return hcd_chu(gia_tri ? __(gia_tri) : gia_tri);
}

function hcd_link_item(ma) {
	return ma
		? `<a href="${hcd_chu(frappe.utils.get_form_link("Item", ma))}">${hcd_chu(ma)}</a>`
		: "—";
}

// URL đến từ cổng VIMDA và từ người dùng: chỉ nhận http, https (đường dẫn tệp của site cũng thành vậy).
function hcd_url(url) {
	try {
		const u = new URL(url, window.location.origin);
		return ["http:", "https:"].includes(u.protocol) ? u.href : null;
	} catch (e) {
		return null;
	}
}

function hcd_link(url, nhan) {
	const dich = url && hcd_url(url);
	return dich
		? `<a class="btn btn-default btn-xs" target="_blank" rel="noopener noreferrer" href="${hcd_chu(
				dich
		  )}">${hcd_chu(nhan)}</a>`
		: "";
}

// `cac_dong`: mỗi dòng là mảng các ô đã là HTML an toàn.
function hcd_bang(tieu_de, cac_dong) {
	return `<div class="hcd-cuon hcd-cao"><table class="table table-bordered small">
		<thead><tr>${tieu_de.map((t) => `<th>${hcd_chu(t)}</th>`).join("")}</tr></thead>
		<tbody>${cac_dong
			.map((o) => `<tr>${o.map((html) => `<td>${html}</td>`).join("")}</tr>`)
			.join("")}</tbody>
	</table></div>`;
}

// --- Danh sách ---

function hcd_tai(page) {
	const tt = page.hcd;
	const args = { start: tt.start };
	for (const [ten, field] of Object.entries(tt.loc)) args[ten] = field.get_value() || null;
	args.qua_han = cint(args.qua_han);

	// Đổi bộ lọc liên tiếp: chỉ vẽ kết quả của lần hỏi sau cùng.
	const luot = ++tt.luot_tai;
	return frappe.call(`${HCD_API}.lay_danh_sach`, args).then((r) => {
		if (luot !== tt.luot_tai || !r.message) return;
		const kq = r.message;
		if (!kq.rows.length && kq.tong && kq.start) {
			// Trang cuối vừa được xử lý hết: lùi về trang còn việc.
			tt.start = Math.floor((kq.tong - 1) / kq.so_dong_mot_trang) * kq.so_dong_mot_trang;
			return hcd_tai(page);
		}
		tt.kq = kq;
		hcd_ve_danh_sach(page);
		// Chi tiết đang mở có thể đã cũ: đọc lại, hoặc đóng khi mặt hàng không còn trong danh sách.
		if (!tt.can_mo) return;
		if (kq.rows.some((d) => d.item_code === tt.can_mo)) return hcd_mo(page, tt.can_mo, false);
		hcd_dong_chi_tiet(page);
	});
}

function hcd_ve_danh_sach(page) {
	const { kq, dang_mo } = page.hcd;
	const dem = Object.entries(HCD_LOAI_VIEC)
		.map(([loai, nhan]) => `${hcd_chu(nhan)}: <b>${cint(kq.dem[loai])}</b>`)
		.join(" · ");
	page.main.find(".hcd-dau").html(`
		<div>${dem}</div>
		${
			kq.co_the_duyet
				? `<div class="hcd-lo">
					<span class="hcd-da-chon"></span> ${hcd_nut_phan_loai("lo")}
				</div>`
				: `<div class="text-muted">${__(
						"View only: you are not on the approver list in TBYT Settings."
				  )}</div>`
		}`);

	const tieu_de = [
		__("Item"),
		__("Item Group"),
		__("Supplier"),
		__("Task Type"),
		__("Creator's Choice"),
		__("Conclusion"),
		__("In Queue Since"),
		__("Working Days Waiting"),
	];
	const co_lo = kq.co_the_duyet && kq.rows.some((d) => HCD_LOAI_PHAN_LOAI.includes(d.loai_viec));
	const than = kq.rows.map((d, i) => hcd_dong(d, i, kq.co_the_duyet, dang_mo)).join("");
	const tu = kq.tong ? kq.start + 1 : 0;
	page.main.find(".hcd-ds").html(
		kq.rows.length
			? `<div class="hcd-cuon"><table class="table table-bordered hcd-bang">
				<thead><tr>
					<th>${
						co_lo
							? `<input type="checkbox" class="hcd-chon-het" title="${__(
									"Select all on this page"
							  )}">`
							: ""
					}</th>
					${tieu_de.map((t) => `<th>${hcd_chu(t)}</th>`).join("")}
				</tr></thead>
				<tbody>${than}</tbody>
			</table></div>
			<div class="hcd-trang">
				<span>${__("{0}–{1} of {2}", [tu, kq.start + kq.rows.length, kq.tong])}</span>
				<button class="btn btn-default btn-xs hcd-truoc" ${kq.start ? "" : "disabled"}>
					${__("Previous")}</button>
				<button class="btn btn-default btn-xs hcd-sau"
					${kq.start + kq.rows.length < kq.tong ? "" : "disabled"}>${__("Next")}</button>
			</div>`
			: `<p class="text-muted">${__("Nothing is waiting for approval.")}</p>`
	);
	hcd_cap_nhat_chon(page);
}

function hcd_dong(d, i, co_the_duyet, dang_mo) {
	const chon_duoc = co_the_duyet && HCD_LOAI_PHAN_LOAI.includes(d.loai_viec);
	const ket_luan = d.ket_luan
		? hcd_dich(d.ket_luan)
		: d.da_hoi_ncc
		? hcd_dich(HCD_CAN_THEM)
		: "—";
	return `<tr data-i="${i}" class="${d.item_code === dang_mo ? "hcd-dang-mo" : ""}">
		<td>${chon_duoc ? `<input type="checkbox" class="hcd-chon">` : ""}</td>
		<td><a href="#" class="hcd-mo">${hcd_chu(d.item_code)}</a>
			<div class="text-muted small">${hcd_chu(d.item_name)}</div></td>
		<td>${hcd_chu(d.item_group)}</td>
		<td>${hcd_chu(d.ten_ncc || d.supplier)}</td>
		<td>${hcd_chu(HCD_LOAI_VIEC[d.loai_viec])}</td>
		<td>${hcd_dich(d.lua_chon)}</td>
		<td>${ket_luan}</td>
		<td>${hcd_chu(frappe.datetime.str_to_user(d.ngay_vao))}</td>
		<td class="${d.qua_han ? "hcd-qua-han" : ""}">${cint(d.so_ngay_cho)}</td>
	</tr>`;
}

// `noi`: nút đứng ở thanh chọn nhiều dòng ("lo") hay ở chi tiết ("mot").
function hcd_nut_phan_loai(noi) {
	return [HCD_KHONG_PHAI, HCD_TBYT, HCD_CAN_THEM]
		.map(
			(kl) =>
				`<button class="btn btn-default btn-sm hcd-pl-${noi}" data-ket-luan="${hcd_chu(
					kl
				)}">${hcd_dich(kl)}</button>`
		)
		.join(" ");
}

function hcd_da_chon(page) {
	const { kq } = page.hcd;
	return page.main
		.find(".hcd-chon:checked")
		.toArray()
		.map((o) => kq.rows[cint($(o).closest("tr").attr("data-i"))].item_code);
}

function hcd_cap_nhat_chon(page) {
	const so = hcd_da_chon(page).length;
	page.main
		.find(".hcd-lo")
		.toggle(so > 0)
		.find(".hcd-da-chon")
		.text(__("{0} selected", [so]));
}

function hcd_gan_su_kien(page) {
	const khung = page.main.find(".hcd");
	const lat_trang = (chieu) => {
		page.hcd.start = Math.max(0, page.hcd.start + chieu * page.hcd.kq.so_dong_mot_trang);
		hcd_tai(page);
	};
	khung.on("click", ".hcd-truoc", () => lat_trang(-1));
	khung.on("click", ".hcd-sau", () => lat_trang(1));
	khung.on("change", ".hcd-chon-het", (e) => {
		khung.find(".hcd-chon").prop("checked", e.currentTarget.checked);
		hcd_cap_nhat_chon(page);
	});
	khung.on("change", ".hcd-chon", () => hcd_cap_nhat_chon(page));
	khung.on("click", ".hcd-mo", (e) => {
		e.preventDefault();
		hcd_mo(
			page,
			page.hcd.kq.rows[cint($(e.currentTarget).closest("tr").attr("data-i"))].item_code
		);
	});
	khung.on("click", ".hcd-pl-lo", (e) =>
		hcd_hop_phan_loai(page, hcd_da_chon(page), $(e.currentTarget).attr("data-ket-luan"))
	);
	khung.on("click", ".hcd-pl-mot", (e) =>
		hcd_hop_phan_loai(page, [page.hcd.dang_mo], $(e.currentTarget).attr("data-ket-luan"))
	);
	khung.on("click", ".hcd-dong-y", () => hcd_hop_dong_y(page));
	khung.on("click", ".hcd-khong-dong-y", () =>
		hcd_hop_ly_do(page, __("Disagree"), "duyet_doi_chieu", {
			ket_qua: page.hcd.chi_tiet.ket_qua.name,
			dong_y: 0,
		})
	);
	khung.on("click", ".hcd-van-dat", () =>
		hcd_hop_ly_do(page, __("Still Compliant"), "xem_lai", {
			item_code: page.hcd.dang_mo,
			van_dat: 1,
		})
	);
	khung.on("click", ".hcd-khong-dat", () =>
		hcd_hop_ly_do(page, __("Not Compliant"), "xem_lai", {
			item_code: page.hcd.dang_mo,
			van_dat: 0,
		})
	);
}

// --- Chi tiết ---

// `can_mo` là mặt hàng vừa bấm, `dang_mo` là mặt hàng đang hiện: các nút chỉ dùng `dang_mo`.
function hcd_mo(page, item_code, cuon = true) {
	const tt = page.hcd;
	tt.can_mo = item_code;
	const luot = ++tt.luot_mo;
	return frappe.call(`${HCD_API}.lay_chi_tiet`, { item_code }).then((r) => {
		if (luot !== tt.luot_mo || !r.message) return;
		tt.dang_mo = item_code;
		tt.chi_tiet = r.message;
		page.main.find(".hcd-bang tbody tr").each((_i, tr) => {
			const dong = tt.kq.rows[cint($(tr).attr("data-i"))];
			$(tr).toggleClass("hcd-dang-mo", dong.item_code === item_code);
		});
		const khung = page.main.find(".hcd-ct").html(hcd_chi_tiet(r.message));
		if (cuon) khung[0].scrollIntoView({ behavior: "smooth", block: "nearest" });
	});
}

function hcd_dong_chi_tiet(page) {
	page.hcd.luot_mo++;
	page.hcd.can_mo = null;
	page.hcd.dang_mo = null;
	page.hcd.chi_tiet = null;
	page.main.find(".hcd-ct").empty();
}

// Phần máy chủ chưa trả khi web chưa khởi động lại sau lúc cập nhật app.
const HCD_KET_QUA_TRONG = {
	canh_bao: [],
	ly_do_duyet_lai: [],
	lan_truoc: null,
	cac_tep: [],
	goi_y: [],
	ban_truoc: [],
};

function hcd_chi_tiet(ct) {
	if (ct.ket_qua) ct = { ...ct, ket_qua: { ...HCD_KET_QUA_TRONG, ...ct.ket_qua } };
	const { item, ket_qua } = ct;
	return `<div class="hcd-the">
		<h4>${hcd_link_item(item.item_code)} ${hcd_chu(item.item_name)}</h4>
		<div class="hcd-nut">${hcd_cac_nut(ct)}</div>
		${ket_qua ? hcd_ket_qua(ct) : ""}
		${hcd_thong_tin(ct)}
		${hcd_lich_su(ct.lich_su)}
	</div>`;
}

function hcd_cac_nut(ct) {
	const ghi_chu = (chu) => `<p class="text-muted">${chu}</p>`;
	if (!ct.loai_viec) return ghi_chu(__("This item is no longer waiting for approval."));
	if (!ct.co_the_duyet) return "";
	if (HCD_LOAI_PHAN_LOAI.includes(ct.loai_viec)) return hcd_nut_phan_loai("mot");
	if (ct.loai_viec === "xem_lai")
		return `<button class="btn btn-primary btn-sm hcd-van-dat">${__(
			"Still Compliant"
		)}</button>
			<button class="btn btn-danger btn-sm hcd-khong-dat">${__("Not Compliant")}</button>`;
	if (ct.tu_nhap_so)
		return ghi_chu(
			__("You entered this marketing authorization number, so another approver must decide.")
		);
	return `${
		ct.ket_qua.dong_y_duoc
			? `<button class="btn btn-primary btn-sm hcd-dong-y">${__("Agree")}</button>`
			: ghi_chu(
					__(
						"Only a full or partial match with a number that is valid and not revoked on VIMDA can be approved."
					)
			  )
	} <button class="btn btn-danger btn-sm hcd-khong-dong-y">${__("Disagree")}</button>`;
}

function hcd_ket_qua(ct) {
	const kq = ct.ket_qua;
	return `<p><b>${hcd_dich(kq.ket_luan)}</b>
			<span class="text-muted">${hcd_chu(frappe.datetime.str_to_user(kq.thoi_diem))}</span>
			${
				cint(kq.can_doc_file_goc)
					? `<span class="indicator-pill orange">${__(
							"The original file must be read."
					  )}</span>`
					: ""
			}</p>
		${hcd_canh_bao(kq)}
		${hcd_can_duyet_lai(kq)}
		${hcd_bang_so_sanh(ct)}
		${hcd_dong_phu_luc(kq)}
		${hcd_bang_chung(kq)}
		${hcd_goi_y(kq.goi_y)}
		${hcd_ban_truoc(kq.ban_truoc)}`;
}

function hcd_canh_bao(kq) {
	const noi_bat = [];
	const ghi_chu = [];
	for (const d of kq.canh_bao) {
		if (d.truong === HCD_HAN_TREN_GIAY) {
			noi_bat.push(
				`<b>${__("The expiry date printed on the document has passed: {0}", [
					hcd_chu(d.vimda),
				])}</b>`
			);
		} else if (d.truong === HCD_NGHI_THU_HOI) {
			noi_bat.push(
				`<b>${__(
					"This number may have been revoked. Check the revoked documents page on VIMDA."
				)}</b> ${hcd_chu(d.ghi_chu)}`
			);
		} else {
			const gia_tri = [
				d.erp && `ERP: ${hcd_chu(d.erp)}`,
				d.vimda && `VIMDA: ${hcd_chu(d.vimda)}`,
			].filter(Boolean);
			ghi_chu.push(
				`${hcd_chu(d.ghi_chu)}${gia_tri.length ? ` (${gia_tri.join("; ")})` : ""}`
			);
		}
	}
	if (kq.khong_luu_duoc_trang) {
		noi_bat.push(
			__(
				"The VIMDA page could not be saved as evidence. Open it on VIMDA and keep a copy yourself."
			)
		);
	}
	return `${noi_bat
		.map((html) => `<div class="alert alert-danger" role="alert">${html}</div>`)
		.join("")}
		${ghi_chu.length ? `<ul>${ghi_chu.map((html) => `<li>${html}</li>`).join("")}</ul>` : ""}`;
}

// Mặt hàng có cờ cần duyệt lại: vì sao, và khác gì so với lần người duyệt đã xem.
function hcd_can_duyet_lai(kq) {
	const ly_do = kq.ly_do_duyet_lai.map(
		(d) => `<li>${hcd_chu(frappe.datetime.str_to_user(d.thoi_diem))}: ${hcd_chu(d.ly_do)}</li>`
	);
	const truoc = kq.lan_truoc;
	if (!ly_do.length && !truoc) return "";
	const cot = (cac_gia_tri, tong) =>
		`${cac_gia_tri.map((chu) => `<div>${hcd_chu(chu)}</div>`).join("") || "—"}${
			tong > cac_gia_tri.length
				? `<div class="text-muted">${__("and {0} more", [
						cint(tong - cac_gia_tri.length),
				  ])}</div>`
				: ""
		}`;
	const khac = truoc
		? truoc.khac.map((d) => [
				hcd_chu(HCD_MUC_KHAC[d.muc] || d.muc),
				cot(d.cu, d.so_cu),
				cot(d.moi, d.so_moi),
		  ])
		: [];
	return `<h5>${__("Why Re-review Is Needed")}</h5>
		${ly_do.length ? `<ul>${ly_do.join("")}</ul>` : ""}
		${
			khac.length
				? hcd_bang(
						[
							__("Changed Information"),
							__("Only in the Earlier Check"),
							__("Only in the Latest Check"),
						],
						khac
				  )
				: truoc && kq.ket_luan !== HCD_KHONG_THAY
				? `<p>${
						truoc.so_duoc
							? __("The dossier has not changed since this earlier check.")
							: __(
									"The two checks cannot be compared because one of them has incomplete data."
							  )
				  }</p>`
				: ""
		}
		${
			truoc
				? `<p>${__("Compared with the check on {0}", [
						hcd_chu(frappe.datetime.str_to_user(truoc.thoi_diem)),
				  ])} ${hcd_link(truoc.url, __("Open VIMDA"))}
				${hcd_link(truoc.tep, __("Saved VIMDA Page"))}</p>`
				: ""
		}`;
}

function hcd_tinh_trang_vimda(kq) {
	const nghi = kq.canh_bao.some((d) => d.truong === HCD_NGHI_THU_HOI);
	if (kq.ket_luan === HCD_KHONG_THAY)
		return [__("Not found on VIMDA"), nghi && __("Possibly revoked")]
			.filter(Boolean)
			.join(", ");
	const thu_hoi = cint(kq.bi_thu_hoi)
		? __("Revoked on VIMDA")
		: nghi
		? __("Possibly revoked")
		: __("Not revoked");
	return [kq.trang_thai_vimda && __(kq.trang_thai_vimda), thu_hoi].filter(Boolean).join(", ");
}

function hcd_bang_so_sanh(ct) {
	const kq = ct.ket_qua;
	const phu = (chu) => (chu ? `<div class="small text-muted">${hcd_chu(chu)}</div>` : "");
	const hang = (nhan, erp, vimda, lech, ghi_chu, ghi_chu_erp) => `<tr class="${
		lech ? "hcd-lech" : ""
	}">
		<th>${hcd_chu(nhan)}</th><td>${hcd_chu(erp)}${phu(ghi_chu_erp)}</td>
		<td>${hcd_chu(vimda)}${phu(ghi_chu)}</td>
		<td>${lech ? __("MISMATCH") : ""}</td></tr>`;

	const cac_hang = ct.so_sanh.map((d) =>
		hang(
			HCD_TRUONG[d.truong] || d.truong,
			d.erp,
			d.vimda,
			d.lech,
			d.ghi_chu,
			d.erp_la_hang &&
				(ct.so.chu_so_huu
					? __("This is the manufacturer recorded on the item.")
					: __("This is the manufacturer; no product owner is recorded."))
		)
	);
	cac_hang.push(
		hang(
			__("Marketing Authorization Number"),
			ct.so.so_luu_hanh,
			hcd_tinh_trang_vimda(kq),
			!kq.con_dung_duoc
		)
	);
	return `<div class="hcd-cuon"><table class="table table-bordered hcd-so-sanh">
			<thead><tr><th></th><th>ERP</th><th>VIMDA</th><th></th></tr></thead>
			<tbody>${cac_hang.join("")}</tbody>
		</table></div>`;
}

function hcd_dong_phu_luc(kq) {
	if (kq.ket_luan === HCD_KHONG_THAY || kq.co_dong === undefined) return "";
	const d = kq.dong_phu_luc;
	const chu = (gia_tri) => hcd_chu(Array.isArray(gia_tri) ? gia_tri.join(", ") : gia_tri);
	return `<h5>${__("Matching Appendix Row")}</h5>
		${kq.vi_tri_phu_luc ? `<p>${__("Read from")}: ${hcd_dich(kq.vi_tri_phu_luc)}</p>` : ""}
		${
			kq.co_dong
				? hcd_bang(
						[
							HCD_TRUONG.ma,
							HCD_TRUONG.model,
							HCD_TRUONG.ten,
							__("Specification"),
							HCD_TRUONG.co_so_san_xuat,
							__("Original Text"),
						],
						[
							[
								chu(d.ma),
								chu(d.chung_loai),
								chu(d.ten),
								chu(d.quy_cach),
								chu(d.co_so_san_xuat),
								chu(d.nguyen_van),
							],
						]
				  )
				: `<p class="text-muted">${__(
						"No appendix row was identified for this item."
				  )}</p>`
		}`;
}

function hcd_bang_chung(kq) {
	const co_phu_luc = `<b>(${__("contains the appendix")})</b>`;
	const tep = kq.cac_tep.map((t) => {
		// Nhãn tệp là chữ trên cổng.
		const nhan = `${hcd_chu(t.nhan)}${t.la_phu_luc ? ` ${co_phu_luc}` : ""}${
			t.loi ? ` <span class="text-danger">${hcd_dich(t.loi)}</span>` : ""
		}`;
		return `<li>${nhan} ${hcd_link(t.ban_luu, __("Open Saved File"))} ${hcd_link(
			t.url,
			__("Open VIMDA")
		)}</li>`;
	});
	return `<p>${hcd_link(kq.url, __("Open VIMDA"))} ${hcd_link(kq.tep, __("Saved VIMDA Page"))} ${
		kq.phu_luc_tren_trang ? co_phu_luc : ""
	}</p>
		${tep.length ? `<ul class="hcd-tep">${tep.join("")}</ul>` : ""}`;
}

function hcd_goi_y(goi_y) {
	if (!goi_y.length) return "";
	return `<h5>${__("Similar Numbers on VIMDA")}</h5>${hcd_bang(
		[
			__("Marketing Authorization Number"),
			__("Item Name"),
			__("Marketing Authorization Holder"),
			__("Status"),
			"",
		],
		goi_y.map((d) => [
			hcd_chu(d.so),
			hcd_chu(d.ten),
			hcd_chu(d.doanh_nghiep),
			hcd_dich(d.trang_thai),
			hcd_link(d.url, __("Open VIMDA")),
		])
	)}`;
}

function hcd_ban_truoc(ban_truoc) {
	if (!ban_truoc.length) return "";
	return `<h5>${__("Earlier Versions of the Dossier")}</h5>${hcd_bang(
		[__("Update No."), __("Dossier Code"), __("Status"), ""],
		ban_truoc.map((b) => [
			cint(b.lan) ? String(cint(b.lan)) : __("First issue"),
			hcd_chu(b.ma_ho_so),
			hcd_dich(b.trang_thai),
			`${hcd_link(b.url, __("Open VIMDA"))} ${hcd_link(b.tep, __("Saved VIMDA Page"))}
				${b.loi ? `<span class="text-danger">${hcd_dich(b.loi)}</span>` : ""}`,
		])
	)}`;
}

function hcd_thong_tin(ct) {
	const { item, so, phan_loai } = ct;
	const cac_o = [
		[__("Control Status"), hcd_dich(item.tbyt_trang_thai)],
		[__("Creator's Choice"), hcd_dich(item.tbyt_lua_chon)],
		[__("Creator's Reason"), hcd_chu(item.tbyt_ly_do)],
		[__("Item Group"), hcd_chu(item.item_group)],
		[__("Brand"), hcd_chu(item.brand)],
		[__("Manufacturer"), hcd_chu(item.default_item_manufacturer)],
		[__("Product Code"), hcd_chu(item.default_manufacturer_part_no)],
		[__("Model", null, "Item"), hcd_chu(item.tbyt_model)],
		[__("Marketing Authorization Number"), hcd_chu(so.so_luu_hanh)],
		[__("Device Group"), hcd_dich(item.tbyt_nhom)],
		[__("Host Device"), hcd_link_item(item.tbyt_may_chu)],
		// Mô tả là HTML của người dùng: chỉ lấy phần chữ.
		[__("Description"), hcd_chu(frappe.utils.html2text(item.description || ""))],
	];
	if (phan_loai) {
		cac_o.push([
			__("Last Classification"),
			[hcd_dich(phan_loai.ket_luan), phan_loai.cau_hoi, phan_loai.ly_do]
				.filter(Boolean)
				.map((chu, i) => (i ? hcd_chu(chu) : chu))
				.join("<br>"),
		]);
	}
	const anh = item.image && hcd_url(item.image);
	const tep = ct.tep.map((t) => hcd_link(t.file_url, t.file_name || t.file_url)).join(" ");
	return `<div class="hcd-thong-tin">
		${anh ? `<img src="${hcd_chu(anh)}" alt="">` : ""}
		<dl>${cac_o.map(([nhan, html]) => `<dt>${hcd_chu(nhan)}</dt><dd>${html}</dd>`).join("")}</dl>
	</div>
	${tep ? `<p>${__("Attachments")}: ${tep}</p>` : ""}`;
}

function hcd_lich_su(lich_su) {
	if (!lich_su.length) return "";
	const than = lich_su
		.map(
			(d) => `<tr>
			<td>${hcd_chu(frappe.datetime.str_to_user(d.thoi_diem))}</td>
			<td>${hcd_dich(d.tu)} → ${hcd_dich(d.den)}</td>
			<td>${hcd_chu(d.ma_chuyen)}</td>
			<td>${hcd_chu(d.ly_do)}</td>
			<td>${hcd_chu(d.nguoi)}</td>
		</tr>`
		)
		.join("");
	return `<h5>${__(
		"History"
	)}</h5><div class="hcd-cuon"><table class="table table-bordered small">
		<thead><tr><th>${__("Time")}</th><th>${__("Control Status")}</th><th>${__("Code")}</th>
			<th>${__("Reason")}</th><th>${__("User")}</th></tr></thead>
		<tbody>${than}</tbody>
	</table></div>`;
}

// --- Hộp thoại và ghi ---

function hcd_goi(page, ham, args, hop) {
	hop.disable_primary_action();
	// frappe.call trả promise của jQuery, không có `finally`.
	return Promise.resolve(
		frappe.call({ method: `${HCD_DUYET}.${ham}`, args, type: "POST", freeze: true })
	)
		.then((r) => {
			hop.hide();
			hcd_dong_chi_tiet(page);
			hcd_tai(page);
			return r.message;
		})
		.catch((loi) => {
			// Thường là trạng thái vừa bị người khác đổi: cho thấy dữ liệu mới.
			hcd_tai(page);
			throw loi;
		})
		.finally(() => hop.enable_primary_action());
}

// Lỗi đã hiện bằng hộp thoại của Frappe; hộp nhập còn mở để sửa và gửi lại.
function hcd_bo_qua_loi() {}

const hcd_o_ly_do = (reqd = 1) => ({
	fieldname: "ly_do",
	label: __("Reason"),
	fieldtype: "Small Text",
	reqd,
});

function hcd_o_nhom(mac_dinh) {
	return {
		fieldname: "nhom",
		label: __("Device Group"),
		fieldtype: "Select",
		reqd: 1,
		options: [
			{ value: "", label: "" },
			...HCD_CAC_NHOM.map((value) => ({ value, label: __(value) })),
		],
		default: HCD_CAC_NHOM.includes(mac_dinh) ? mac_dinh : "",
	};
}

function hcd_o_may_chu(mac_dinh) {
	const la_phu_kien = `eval:doc.nhom == "${HCD_PHU_KIEN}"`;
	return {
		fieldname: "may_chu",
		label: __("Host Device"),
		fieldtype: "Link",
		options: "Item",
		depends_on: la_phu_kien,
		mandatory_depends_on: la_phu_kien,
		default: mac_dinh,
	};
}

const hcd_o_hang_thuong = (them) => ({
	fieldname: "hang_hoa_thong_thuong",
	label: __("Traded as Ordinary Goods"),
	fieldtype: "Check",
	...them,
});

// Cần meta của Item: nơi gọi chờ `frappe.model.with_doctype("Item")` trước.
function hcd_o_nhom_nhap(them) {
	const df = frappe.meta.get_docfield("Item", "tbyt_nhom_nhap_hang");
	return {
		fieldname: "nhom_nhap_hang",
		label: __("Receipt Check Group"),
		fieldtype: "Select",
		options: df.options.split("\n").map((value) => ({
			value,
			label: value && __(value, null, "Item"),
		})),
		...them,
	};
}

async function hcd_hop_phan_loai(page, mat_hang, ket_luan) {
	if (!mat_hang.length) return;
	await frappe.model.with_doctype("Item");
	const co_loai_thuong = `eval:${JSON.stringify(HCD_LOAI_HANG_THUONG)}.includes(doc.loai)`;
	const o_rieng = {
		[HCD_KHONG_PHAI]: [
			{ fieldname: "ruo", label: __("Research Use Only (RUO)"), fieldtype: "Check" },
		],
		[HCD_TBYT]: [
			hcd_o_nhom(),
			hcd_o_may_chu(),
			{
				fieldname: "loai",
				label: __("Expected Classification"),
				fieldtype: "Select",
				options: ["", "A", "B", "C", "D"],
			},
			hcd_o_hang_thuong({ depends_on: co_loai_thuong }),
			hcd_o_nhom_nhap({
				description: __("Leave blank to keep the current group of each item."),
			}),
		],
		[HCD_CAN_THEM]: [
			{
				fieldname: "cau_hoi",
				label: __("Question for Supplier"),
				fieldtype: "Small Text",
				reqd: 1,
			},
		],
	}[ket_luan];
	const hop = new frappe.ui.Dialog({
		title: `${hcd_dich(ket_luan)} (${__("{0} items", [mat_hang.length])})`,
		fields: [...o_rieng, hcd_o_ly_do()],
		primary_action_label: __("Save"),
		primary_action(gia_tri) {
			// Ô đã ẩn còn giữ giá trị cũ: không gửi cờ không hợp với loại đang chọn.
			if (!HCD_LOAI_HANG_THUONG.includes(gia_tri.loai)) delete gia_tri.hang_hoa_thong_thuong;
			hcd_goi(page, "phan_loai", { ...gia_tri, mat_hang, ket_luan }, hop)
				.then(hcd_bao_ket_qua_lo)
				.catch(hcd_bo_qua_loi);
		},
	});
	hop.show();
}

function hcd_bao_ket_qua_lo({ xong, loi }) {
	if (!loi.length) {
		frappe.show_alert({
			message: __("{0} items classified.", [xong.length]),
			indicator: "green",
		});
		return;
	}
	// `ly_do` là HTML máy chủ đã thoát ký tự (`duyet.phan_loai`): thoát lần nữa là hỏng chữ.
	const dong = loi.map((d) => `<li><b>${hcd_chu(d.mat_hang)}</b>: ${d.ly_do}</li>`).join("");
	frappe.msgprint({
		title: __("Some items could not be classified"),
		indicator: "orange",
		message: `<p>${__("{0} items classified.", [xong.length])}</p><ul>${dong}</ul>`,
	});
}

async function hcd_hop_dong_y(page) {
	const { item, so, ket_qua } = page.hcd.chi_tiet;
	await frappe.model.with_doctype("Item");
	const fields = [hcd_o_nhom(item.tbyt_nhom), hcd_o_may_chu(item.tbyt_may_chu)];
	const loai = ket_qua.phan_loai_vimda || so.phan_loai;
	if (HCD_LOAI_HANG_THUONG.includes(loai))
		fields.push(hcd_o_hang_thuong({ default: cint(item.tbyt_hang_hoa_thong_thuong) }));
	fields.push(
		hcd_o_nhom_nhap({
			default: item.tbyt_nhom_nhap_hang,
			description: __("Leave blank to keep the current group."),
		})
	);
	const hop = new frappe.ui.Dialog({
		title: `${__("Agree")}: ${hcd_chu(item.item_code)}`,
		fields: [...fields, hcd_o_ly_do(0)],
		primary_action_label: __("Agree"),
		primary_action(gia_tri) {
			hcd_ghi_mot(
				page,
				"duyet_doi_chieu",
				{ ...gia_tri, ket_qua: ket_qua.name, dong_y: 1 },
				hop
			);
		},
	});
	hop.show();
}

function hcd_hop_ly_do(page, nhan, ham, args) {
	const hop = new frappe.ui.Dialog({
		title: `${nhan}: ${hcd_chu(page.hcd.dang_mo)}`,
		fields: [hcd_o_ly_do()],
		primary_action_label: nhan,
		primary_action(gia_tri) {
			hcd_ghi_mot(page, ham, { ...args, ...gia_tri }, hop);
		},
	});
	hop.show();
}

function hcd_ghi_mot(page, ham, args, hop) {
	hcd_goi(page, ham, args, hop)
		.then(() =>
			frappe.show_alert({ message: __("Saved", null, "miyano_erp"), indicator: "green" })
		)
		.catch(hcd_bo_qua_loi);
}

const HCD_CSS = `<style>
	.hcd { padding: 10px 15px; }
	.hcd-dau { display: flex; flex-wrap: wrap; gap: 8px 20px; justify-content: space-between; align-items: center; min-height: 32px; margin-bottom: 8px; }
	.hcd-cuon { overflow-x: auto; }
	.hcd-bang th { white-space: nowrap; }
	.hcd-bang tr.hcd-dang-mo td { background: var(--control-bg); }
	.hcd-qua-han { color: var(--red-600); font-weight: 700; }
	.hcd-trang { display: flex; gap: 8px; align-items: center; justify-content: flex-end; }
	.hcd-the { border-top: 2px solid var(--border-color); margin-top: 16px; padding-top: 12px; }
	.hcd-nut { margin: 8px 0 12px; }
	.hcd-so-sanh tr.hcd-lech td, .hcd-so-sanh tr.hcd-lech th { background: var(--red-100); color: var(--red-800); }
	.hcd-cao { max-height: 420px; overflow-y: auto; margin-bottom: 12px; }
	.hcd-cao td { min-width: 90px; overflow-wrap: anywhere; }
	.hcd-tep li { margin-bottom: 4px; }
	.hcd-thong-tin { display: flex; gap: 16px; align-items: flex-start; }
	.hcd-thong-tin img { max-width: 220px; max-height: 220px; object-fit: contain; }
	.hcd-thong-tin dl { display: grid; grid-template-columns: max-content 1fr; gap: 4px 16px; margin: 0 0 12px; }
	.hcd-thong-tin dt { font-weight: 400; color: var(--text-muted); }
	.hcd-thong-tin dd { margin: 0; overflow-wrap: anywhere; white-space: pre-line; }
</style>`;
