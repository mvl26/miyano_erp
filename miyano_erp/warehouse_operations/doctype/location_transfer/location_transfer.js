// Phiếu xếp / chuyển vị trí trên máy tính.
//
// LUẬT 19/09/2026 (chủ đầu tư): lô CHỈ được xếp vào đúng ô in trên tem lô — sai
// là máy chủ chặn (`vitri/o_tem.py`, gọi từ `LocationTransfer.validate`), không
// ai được vượt. Màn hình này chỉ báo SỚM, luật thật ở máy chủ.
//
// - Nút "Lấy hàng chưa xếp": đổ hàng ở ô "Chưa xếp vị trí" thành dòng, ô đến
//   lấy theo tem. Lô chưa có ô / ô trên tem hỏng thì KHÔNG thêm dòng (lưu sẽ bị
//   chặn) mà liệt kê ra để đi in lại tem.
// - Ô "Quét tem": quét tem lô là tự thêm dòng (chủ đầu tư: "quét mã lô thì auto
//   điền item, không phải chọn item xong chọn lô"); quét tem ô là xác nhận ô
//   đến của dòng vừa thêm — sai ô báo đỏ ngay.
// - Nút "Xếp trên PDA": mở trang `xep-hang-pda` (màn hình điện thoại).

const XEP_API = "miyano_erp.warehouse_operations.vitri.xep.";

frappe.ui.form.on("Location Transfer", {
	refresh(frm) {
		frm.__cho_o = null;
		if (frm.doc.docstatus !== 0) return;
		frm.add_custom_button(__("Put Away on PDA"), () => frappe.set_route("xep-hang-pda"));
		tu_dong_lay_neu_can(frm);
		if (!frm.doc.kho) return;
		frm.add_custom_button(__("Get Stock to Put Away"), () => lay_hang_chua_xep(frm));
	},

	quet_tem(frm) {
		const ma = (frm.doc.quet_tem || "").trim();
		if (!ma) return;
		frm.set_value("quet_tem", "");
		if (!frm.doc.kho) {
			frappe.show_alert({
				message: __("Select a warehouse before scanning."),
				indicator: "orange",
			});
			return;
		}
		frappe
			.xcall(XEP_API + "quet_de_xep", { kho: frm.doc.kho, ma })
			.then((kq) => nhan_ma(frm, kq, ma));
	},

	kho(frm) {
		// Ô của kho cũ không dùng được cho kho mới — phép kiểm K2 phía máy chủ
		// sẽ chặn lúc lưu. Xoá luôn ở đây để người dùng khỏi phải sửa từng
		// dòng rồi mới biết.
		if (frm.doc.items && frm.doc.items.length) {
			frm.clear_table("items");
			frm.refresh_field("items");
			frappe.show_alert({
				message: __("Rows cleared because the warehouse was changed."),
				indicator: "orange",
			});
		}
		// Đến từ nút "Xếp hàng lên kệ": kho được điền SAU `refresh` (Frappe áp
		// `route_options` rồi mới chạy trigger), nên chỗ đổ dòng thật nằm ở đây.
		tu_dong_lay_neu_can(frm);
	},
});

// Nút "Xếp hàng lên kệ" trên phiếu nhập kho (`public/js/warehouse_operations/
// purchase_receipt.js`) mở phiếu xếp mới với kho điền sẵn và đặt cờ này; ở đây
// bấm "Lấy hàng chưa xếp" hộ người dùng.
//
// Cờ là biến trong trang (không phải localStorage): nó chỉ có nghĩa cho ĐÚNG
// lần mở ngay sau cú bấm. Một cờ sống qua lần tải trang sau sẽ tự đổ dòng vào
// một phiếu xếp mà người dùng mở cho việc khác — hàng chưa xếp của cả kho đổ
// vào một phiếu không ai định lập là một phiếu dễ bấm Submit nhầm.
//
// XOÁ CỜ TRƯỚC khi gọi: `lay_hang_chua_xep` gọi máy chủ rồi mới đổ dòng, mà
// `refresh` chạy lại nhiều lần trong một lần mở form (nạp xong, vẽ lại…) —
// không xoá trước thì hai lượt gọi chồng nhau, lượt sau xoá bảng của lượt trước.
function tu_dong_lay_neu_can(frm) {
	const kho = (miyano_erp.warehouse_operations || {}).tu_lay_hang_chua_xep;
	if (!kho || !frm.is_new() || frm.doc.kho !== kho) return;
	if (frm.doc.items && frm.doc.items.length) return;
	miyano_erp.warehouse_operations.tu_lay_hang_chua_xep = null;
	// `chi_dong_xep_duoc`: đường TỰ ĐỘNG chỉ đổ những dòng có ô đến. Đo được trên
	// erptest 23/09/2026 — kho thật còn 57 dòng chờ ở ô Chưa xếp, quá nửa là mặt
	// hàng chưa gán vị trí nên không có ô đến; đổ cả vào thì phiếu mở ra đã không
	// Submit được ("Đến ô is required in rows 4-8, 10-15, …"), và người dùng vừa
	// bấm một nút tên là "Xếp hàng lên kệ". Nút "Lấy hàng chưa xếp" bấm tay vẫn
	// giữ nguyên nết cũ: giữ lại dòng trống ô để người đứng trước kệ tự điền.
	lay_hang_chua_xep(frm, { chi_dong_xep_duoc: true });
}

function lay_hang_chua_xep(frm, tuy_chon) {
	const chi_dong_xep_duoc = !!(tuy_chon || {}).chi_dong_xep_duoc;
	frappe.call({
		method: "miyano_erp.warehouse_operations.vitri.xep.hang_chua_xep",
		args: { kho: frm.doc.kho },
		callback(r) {
			let dong = r.message || [];
			if (!dong.length) {
				frappe.msgprint({
					title: __("No Stock to Put Away"),
					message: __("Warehouse {0} has no stock left in the 'Unassigned' bin.", [
						frm.doc.kho,
					]),
					indicator: "green",
				});
				return;
			}
			// Lô bị luật tem chặn: không đưa vào phiếu (lưu sẽ hỏng), liệt kê ra.
			const bi_chan = dong.filter((d) => d.so_lo && !d.den_o);
			dong = dong.filter((d) => !(d.so_lo && !d.den_o));
			if (bi_chan.length) {
				frappe.msgprint({
					title: __("{0} batches cannot be put away — labels need reprinting", [
						bi_chan.length,
					]),
					indicator: "red",
					message:
						"<ul>" +
						bi_chan
							.map(
								(d) =>
									`<li><b>${frappe.utils.escape_html(
										d.so_lo
									)}</b> (${frappe.utils.escape_html(
										d.vat_tu
									)}): ${frappe.utils.escape_html(d.ly_do_goi_y || "")}</li>`
							)
							.join("") +
						"</ul>",
				});
			}
			// Đường TỰ ĐỘNG: để lại các dòng chưa có ô đến (xem `tu_dong_lay_neu_can`)
			// — chúng làm phiếu không Submit được, mà người dùng vừa bấm "Xếp hàng lên
			// kệ" chứ không phải "mở một phiếu để điền tay".
			const bo_qua = chi_dong_xep_duoc ? dong.filter((d) => !d.den_o) : [];
			if (chi_dong_xep_duoc) dong = dong.filter((d) => d.den_o);
			if (!dong.length) {
				if (bo_qua.length) {
					frappe.msgprint({
						title: __("No Rows Could Be Put Away Automatically"),
						indicator: "orange",
						message: __(
							"Warehouse {0} still has {1} rows waiting to be put away, but none of them has a destination bin (the item has no assigned location, or the batch has no bin on its label). Assign a location to the item, or click 'Get Stock to Put Away' and fill in the bins manually.",
							[frm.doc.kho, bo_qua.length]
						),
					});
				}
				return;
			}
			frm.clear_table("items");
			dong.forEach((d) => {
				const r = frm.add_child("items");
				r.vat_tu = d.vat_tu;
				r.so_lo = d.so_lo;
				r.tu_o = d.tu_o;
				r.so_luong = d.so_luong;
				// Lô: ô in trên tem (bắt buộc). Hàng không lô: gợi ý theo gán vị trí.
				r.den_o = d.den_o;
			});
			frm.refresh_field("items");
			frappe.show_alert({
				message: __("Fetched {0} rows — destination bins follow the batch labels.", [
					dong.length,
				]),
				indicator: "blue",
			});

			// Dòng còn trống ô đến (hàng KHÔNG lô chưa gán vị trí) — gộp theo lý do
			// thật (Ruling O: "chưa gán" / "vùng đã đầy" / lỗi dữ liệu cần ba việc
			// khác nhau). Lô thì không bao giờ tới đây trống ô: đã bị tách ra ở trên.
			const chua_co_goi_y = chi_dong_xep_duoc ? bo_qua : dong.filter((d) => !d.den_o);

			const tom_tat_theo_ly_do = (ds) => {
				const theo_ly_do = {};
				ds.forEach((d) => {
					const ly_do = d.ly_do_goi_y || __("unknown reason");
					theo_ly_do[ly_do] = (theo_ly_do[ly_do] || 0) + 1;
				});
				return Object.keys(theo_ly_do)
					.map((ly_do) => __("{0} rows ({1})", [theo_ly_do[ly_do], ly_do]))
					.join(", ");
			};

			if (chua_co_goi_y.length) {
				frappe.show_alert({
					message: chi_dong_xep_duoc
						? __(
								"Skipped {0} rows without a destination bin: {1}. Add them manually if they need to be put away now.",
								[chua_co_goi_y.length, tom_tat_theo_ly_do(chua_co_goi_y)]
						  )
						: __("{0} rows have no suggestion: {1}.", [
								chua_co_goi_y.length,
								tom_tat_theo_ly_do(chua_co_goi_y),
						  ]),
					indicator: "orange",
				});
			}
		},
	});
}

// ------------------------------------------------------------- ô quét tem

function nhan_ma(frm, kq, ma) {
	const e = frappe.utils.escape_html;
	if (!kq || !kq.loai) {
		frappe.show_alert({ message: __("Code {0} not recognized.", [e(ma)]), indicator: "red" });
		return;
	}
	if (kq.loai === "can_quet_lo") {
		frappe.show_alert({
			message: __("{0} is batch-tracked — scan the BATCH label, not the item code.", [
				e(kq.vat_tu),
			]),
			indicator: "orange",
		});
		return;
	}
	if (kq.loai === "o") return nhan_o(frm, kq);
	return nhan_lo(frm, kq);
}

function nhan_lo(frm, kq) {
	const e = frappe.utils.escape_html;
	const t = kq.o_tem || {};
	if (t.kiem && t.loi) {
		frappe.msgprint({
			title: __("Cannot put away batch {0}", [e(kq.so_lo)]),
			indicator: "red",
			message: e(t.loi),
		});
		return;
	}
	if (!(kq.nguon || []).length) {
		frappe.show_alert({
			message: __(
				"{0}{1}: nothing is left to put away in this warehouse (or it is all already on your PDA put-away documents).",
				[e(kq.vat_tu), kq.so_lo ? " · " + e(kq.so_lo) : ""]
			),
			indicator: "orange",
		});
		return;
	}
	const tu_o = kq.tu_o_mac_dinh;
	const nguon = (kq.nguon || []).find((n) => n.o === tu_o);
	// `con_xep_duoc` của máy chủ chỉ trừ phiếu PDA nháp của người dùng, không
	// biết các dòng CHƯA LƯU trên form này — tự trừ tiếp ở đây.
	const da_len = (frm.doc.items || [])
		.filter(
			(r) =>
				r.vat_tu === kq.vat_tu &&
				(r.so_lo || null) === (kq.so_lo || null) &&
				r.tu_o === tu_o
		)
		.reduce((a, r) => a + flt(r.so_luong), 0);
	const con = nguon ? flt(nguon.con_xep_duoc) - da_len : 0;
	if (tu_o && con <= 0) {
		frappe.show_alert({
			message: __("{0}{1}: the full quantity in bin {2} is already on the document.", [
				e(kq.vat_tu),
				kq.so_lo ? " · " + e(kq.so_lo) : "",
				e(tu_o),
			]),
			indicator: "orange",
		});
		return;
	}
	const r = frm.add_child("items");
	r.vat_tu = kq.vat_tu;
	r.so_lo = kq.so_lo;
	r.tu_o = tu_o || null;
	r.so_luong = tu_o ? con : 0;
	r.den_o = t.kiem ? t.o : (kq.goi_y && kq.goi_y.den_o) || null;
	frm.refresh_field("items");
	frm.dirty();
	frm.__cho_o = { dong: r.name, den_o: r.den_o, ma_in_nhan: t.ma_in_nhan, kiem: !!t.kiem };
	frappe.show_alert({
		message: tu_o
			? t.kiem
				? __("Added {0} · batch {1}. Scan the label of bin {2} to confirm.", [
						e(kq.ten_hang),
						e(kq.so_lo),
						e(t.ma_in_nhan || t.o),
				  ])
				: __("Added {0}. Scan the destination bin label.", [e(kq.ten_hang)])
			: __(
					"Added {0} — the batch is in several bins; select 'From Bin' and the quantity on the row.",
					[e(kq.ten_hang)]
			  ),
		indicator: "blue",
	});
}

function nhan_o(frm, kq) {
	const e = frappe.utils.escape_html;
	const cho = frm.__cho_o;
	const r = cho && (frm.doc.items || []).find((x) => x.name === cho.dong);
	if (!r) {
		frappe.show_alert({
			message: __("Scan the BATCH label first, then the bin label."),
			indicator: "orange",
		});
		return;
	}
	if (cho.kiem) {
		if (kq.ma_o !== cho.den_o) {
			frappe.msgprint({
				title: __("Wrong Bin"),
				indicator: "red",
				message: __(
					"Bin {0} is not the bin printed on the label of batch {1}. The label shows bin <b>{2}</b> — put it away in that bin.",
					[e(kq.ma_in_nhan || kq.ma_o), e(r.so_lo), e(cho.ma_in_nhan || cho.den_o)]
				),
			});
			return;
		}
		frappe.show_alert({
			message: __("Correct bin {0}.", [e(kq.ma_in_nhan || kq.ma_o)]),
			indicator: "green",
		});
	} else {
		frappe.model.set_value(r.doctype, r.name, "den_o", kq.ma_o);
		frappe.show_alert({
			message: __("Destination bin set to {0}.", [e(kq.ma_in_nhan || kq.ma_o)]),
			indicator: "green",
		});
	}
	frm.__cho_o = null;
}
