# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Nhập hàng TBYT: nhóm kiểm tra của mặt hàng, chứng từ cần có trên PO và Phiếu nhập (FR-16)."""

import json
import unicodedata

import frappe
from erpnext.stock.doctype.serial_no.serial_no import get_serial_nos
from frappe import _
from frappe.utils import cint, cstr, escape_html, flt, now_datetime

from miyano_erp.tbyt.cai_dat import dang_kiem_soat
from miyano_erp.tbyt.constants import KQ_DU, KQ_LECH, NHOM_NHAP_THIET_BI, NHOM_NHAP_VAT_TU
from miyano_erp.tbyt.don_hang import la_tbyt
from miyano_erp.tbyt.nhap_phu_luc import tep_doc_duoc
from miyano_erp.warehouse_operations.vitri.kho import kho_co_quan_ly_vi_tri

BANG_CHUNG_TU = "tbyt_chung_tu_can"
DONG_CHUNG_TU = "TBYT Required Document"

MUC_CHAN, MUC_THIEU, MUC_LECH = "chan", "thieu", "lech"
SO_MUC_HIEN = 20
TRUONG_KIEM = (
	"name",
	"tbyt_trang_thai",
	"la_thiet_bi_y_te",
	"tbyt_nhom_nhap_hang",
	"tbyt_model",
	"default_manufacturer_part_no",
	"has_serial_no",
	"serial_no_series",
	"has_batch_no",
	"create_new_batch",
	"batch_number_series",
	"has_expiry_date",
	"shelf_life_in_days",
)


def nhom(item: dict) -> str:
	"""Nhóm kiểm tra nhập hàng của mặt hàng; để trống được coi là Vật tư tiêu hao."""
	return item.get("tbyt_nhom_nhap_hang") or NHOM_NHAP_VAT_TU


def dien_chung_tu_can(doc, method=None) -> None:
	"""Cuối `before_validate` của Purchase Receipt: phiếu mới lấy danh sách chứng từ của mọi PO nguồn.

	Chỉ điền khi phiếu mới và bảng còn trống: sau đó danh sách là của người giao nhận, kể cả trên phiếu
	sửa lại từ phiếu đã hủy (nút Amend đã chép danh sách của phiếu đó). Không mang tệp,
	số lô của PO sang, vì chứng từ phải là của lần nhập này. Đọc không theo quyền: người giao nhận có
	thể không đọc được PO.
	"""
	if not doc.is_new() or doc.get("is_return") or doc.get("amended_from") or doc.get(BANG_CHUNG_TU):
		return
	if not dang_kiem_soat():
		return
	cac_po = list(dict.fromkeys(dong.purchase_order for dong in doc.items if dong.get("purchase_order")))
	if not cac_po:
		return

	theo_po = {}
	for dong in frappe.get_all(
		DONG_CHUNG_TU,
		{"parenttype": "Purchase Order", "parentfield": BANG_CHUNG_TU, "parent": ("in", cac_po)},
		["parent", "loai_chung_tu", "mat_hang"],
		order_by="idx",
	):
		theo_po.setdefault(dong.parent, []).append((dong.loai_chung_tu, dong.mat_hang or None))
	for loai_chung_tu, mat_hang in dict.fromkeys(cap for po in cac_po for cap in theo_po.get(po, [])):
		doc.append(BANG_CHUNG_TU, {"loai_chung_tu": loai_chung_tu, "mat_hang": mat_hang})


def kiem_tep_chung_tu(doc, method=None) -> None:
	"""`validate` của Purchase Order, Purchase Receipt: tệp vừa đính phải riêng tư và người lưu đọc được.

	Phải kiểm trước khi lưu, như ở TBYT Supplier Catalogue. Tệp đã có trên phiếu, hoặc trên phiếu đã hủy
	mà phiếu này sửa lại, thì không xét lại: người lưu có thể không đọc được tệp đó.
	"""
	if not dang_kiem_soat():
		return
	truoc = doc.get_doc_before_save()
	if truoc:
		da_co = {dong.tep for dong in truoc.get(BANG_CHUNG_TU) or []}
	elif doc.get("amended_from"):
		da_co = set(
			frappe.get_all(
				DONG_CHUNG_TU, {"parenttype": doc.doctype, "parent": doc.amended_from}, pluck="tep"
			)
		)
	else:
		da_co = set()
	for dong in doc.get(BANG_CHUNG_TU) or []:
		if not dong.tep or dong.tep in da_co:
			continue
		if not tep_doc_duoc(dong.tep).is_private:
			frappe.throw(
				_(
					"Row {0} of Required Documents: file {1} is public. Please attach it as a private file."
				).format(dong.idx, escape_html(dong.tep))
			)


# --- Kiểm tra lúc duyệt Phiếu nhập (FR-16) ---


def serial_va_lo(dong, theo_goi: dict | None = None) -> tuple[list[str], list[str]]:
	"""Số serial, số lô đã khai trên một dòng phiếu nhập.

	Dòng có Serial and Batch Bundle thì đọc trong đó, vì ERPNext ghi kho theo nó; không thì đọc hai ô
	trên dòng. Kiểm cả phiếu thì truyền `theo_goi` của `_doc_goi` để chỉ đọc DB một lần.
	"""
	goi = dong.get("serial_and_batch_bundle")
	if goi:
		return (_doc_goi([goi]) if theo_goi is None else theo_goi).get(goi, ([], []))
	return get_serial_nos(dong.get("serial_no")), [dong.batch_no] if dong.get("batch_no") else []


def kiem_phieu(doc) -> list[dict]:
	"""Các mục thiếu, lệch của phiếu: `dong`, `mat_hang`, `muc` (`chan`/`thieu`/`lech`), `noi_dung`.

	`noi_dung` là chữ thường, nơi hiển thị tự escape. Mục về chứng từ không thuộc dòng nào: `dong` là None.
	"""
	return _kiem(doc, _mat_hang_can_kiem(doc))


def bo_ket_qua_phieu_cu(doc, method=None) -> None:
	"""`before_validate`: bản sửa đổi không mang theo kết quả kiểm của phiếu đã huỷ.

	Nút Amend chép cả trường `no_copy`. Chỉ xoá ở lần lưu đầu và khi còn nguyên như phiếu cũ: người dùng
	đã chọn hoặc ghi khác đi thì đó là quyết định mới.
	"""
	if not dang_kiem_soat():
		return
	if not doc.is_new() or not doc.get("amended_from"):
		return
	hai_o = ("tbyt_ket_qua_kiem", "tbyt_ly_do_kiem")
	cu = frappe.db.get_value("Purchase Receipt", doc.amended_from, hai_o)
	if cu and [cstr(doc.get(o)) for o in hai_o] == [cstr(gia_tri) for gia_tri in cu]:
		doc.update(dict.fromkeys(hai_o))


def canh_bao_phieu(doc, method=None) -> None:
	"""`validate` của Purchase Receipt: báo các mục thiếu, lệch, không chặn lưu.

	Danh sách như lần lưu trước thì thôi: trên form đã có bảng. Lúc duyệt thì `chan_khi_duyet` lo.
	"""
	if doc._action == "submit":
		return
	cac_muc = kiem_phieu(doc)
	truoc = doc.get_doc_before_save()
	if cac_muc and not (truoc and kiem_phieu(truoc) == cac_muc):
		frappe.msgprint(_liet_ke(cac_muc), title=_("Medical device document check"), indicator="orange")


def chan_khi_duyet(doc, method=None) -> None:
	"""Đầu `before_submit`: thiếu serial, lô, hạn dùng thì chặn; mục khác phải được chấp nhận kèm lý do.

	Không còn mục nào thì kết quả là Đủ, kể cả khi người nhận đã chọn chấp nhận từ lúc nháp. Còn mục lệch
	thì chỉ nhận `KQ_LECH`.
	"""
	mat_hang = _mat_hang_can_kiem(doc)
	if not mat_hang:
		return
	cac_muc = _kiem(doc, mat_hang)
	chan = [muc for muc in cac_muc if muc["muc"] == MUC_CHAN]
	if chan:
		frappe.throw(_liet_ke(chan), title=_("Medical device document check"))

	lech = [muc for muc in cac_muc if muc["muc"] == MUC_LECH]
	if not cac_muc:
		doc.update({"tbyt_ket_qua_kiem": KQ_DU, "tbyt_ly_do_kiem": None})
	elif lech and doc.get("tbyt_ket_qua_kiem") != KQ_LECH:
		frappe.throw(
			_(
				"The goods do not match the item. Correct the rows below, or choose {0} in Document Check Result and enter the reason."
			).format(_(KQ_LECH, context="Purchase Receipt"))
			+ "<br>"
			+ _liet_ke(lech),
			title=_("Medical device document check"),
		)
	elif doc.get("tbyt_ket_qua_kiem") in (None, "", KQ_DU):
		frappe.throw(
			_(
				"The document check found missing items. Complete them, or choose an accepted result in Document Check Result and enter the reason."
			)
			+ "<br>"
			+ _liet_ke(cac_muc),
			title=_("Medical device document check"),
		)
	elif not cstr(doc.get("tbyt_ly_do_kiem")).strip():
		frappe.throw(_("Enter the Document Check Reason for the accepted result."))
	doc.flags.tbyt_muc_kiem = cac_muc


def ghi_ket_qua(doc, method=None) -> None:
	"""`on_submit`: mỗi lần duyệt phiếu có mặt hàng TBYT là một TBYT Receipt Check."""
	cac_muc = doc.flags.pop("tbyt_muc_kiem", None)
	if cac_muc is None:  # phiếu không thuộc diện kiểm
		return
	frappe.get_doc(
		{
			"doctype": "TBYT Receipt Check",
			"phieu_nhap": doc.name,
			"ket_qua": doc.tbyt_ket_qua_kiem,
			"ly_do": doc.tbyt_ly_do_kiem,
			"chi_tiet": json.dumps(cac_muc, ensure_ascii=False, indent=1),
			# Ghi rõ: khi nhập dữ liệu, Frappe không điền giá trị mặc định của trường.
			"nguoi": frappe.session.user,
			"thoi_diem": now_datetime(),
		}
	).insert(ignore_permissions=True)


@frappe.whitelist()
def thong_tin_kiem(phieu_nhap: str) -> dict:
	"""Phần kiểm chứng từ để vẽ lên form: `chung_tu` cần có, `muc` thiếu lệch. Rỗng khi không phải kiểm.

	Theo bản đã lưu của phiếu. Chỉ cần quyền đọc phiếu: người giao nhận có thể không đọc được mặt hàng
	hay loại chứng từ. Không trả về giá.
	"""
	doc = frappe.get_doc("Purchase Receipt", cstr(phieu_nhap))
	doc.check_permission("read")
	mat_hang = _mat_hang_can_kiem(doc)
	if not mat_hang:
		return {}
	chung_tu = _chung_tu_can_kiem(doc, mat_hang)
	return {
		"chung_tu": [
			{
				"ma": loai.short_code or dong.loai_chung_tu,
				"ten": loai.document_name,
				"mat_hang": dong.mat_hang,
				"da_dinh": bool(dong.tep),
			}
			for dong, loai in chung_tu
		],
		"muc": _kiem(doc, mat_hang),
	}


def _mat_hang_can_kiem(doc) -> dict[str, frappe._dict]:
	"""Các mặt hàng TBYT được nhận vào kho trên phiếu; rỗng khi phiếu không phải kiểm."""
	if doc.get("is_return") or not dang_kiem_soat():
		return {}
	ten = {dong.item_code for dong in doc.items if dong.item_code and flt(dong.qty) > 0}
	if not ten:
		return {}
	return {
		item.name: item
		for item in frappe.get_all("Item", {"name": ["in", list(ten)]}, list(TRUONG_KIEM))
		if la_tbyt(item)
	}


def _kiem(doc, mat_hang: dict[str, frappe._dict]) -> list[dict]:
	if not mat_hang:
		return []
	# Dòng chỉ có hàng bị loại không vào kho nên không xét.
	cac_dong = [dong for dong in doc.items if dong.item_code in mat_hang and flt(dong.qty) > 0]
	theo_goi = _doc_goi({d.serial_and_batch_bundle for d in cac_dong if d.get("serial_and_batch_bundle")})
	da_khai = [(dong, *serial_va_lo(dong, theo_goi)) for dong in cac_dong]
	chua_co_han = _lo_chua_co_han({lo for _dong, _serial, cac_lo in da_khai for lo in cac_lo})

	cac_muc = []
	for dong, serial, cac_lo in da_khai:
		item = mat_hang[dong.item_code]
		if nhom(item) == NHOM_NHAP_THIET_BI:
			tim_thay = [*_kiem_serial(dong, item, serial), *_so_ma(dong, item, "tbyt_model", "tbyt_model")]
		else:
			tim_thay = _kiem_lo(dong, item, serial, cac_lo, chua_co_han)
		tim_thay += _so_ma(dong, item, "manufacturer_part_no", "default_manufacturer_part_no")
		cac_muc += [
			{"dong": dong.idx, "mat_hang": item.name, "muc": muc, "noi_dung": noi_dung}
			for muc, noi_dung in tim_thay
		]

	for dong, loai in _chung_tu_can_kiem(doc, mat_hang):
		if not dong.tep:
			noi_dung = _("Document {0} has no file attached.").format(
				loai.document_name or dong.loai_chung_tu
			)
			cac_muc.append(
				{"dong": None, "mat_hang": dong.mat_hang or None, "muc": MUC_THIEU, "noi_dung": noi_dung}
			)
	return cac_muc


def _kiem_serial(dong, item: dict, serial: list[str]) -> list[tuple[str, str]]:
	if not cint(item.has_serial_no):
		return [(MUC_THIEU, _("The item does not track serial numbers."))]
	# Dòng trống và mặt hàng có Serial No Series: ERPNext tự sinh serial lúc ghi kho (v15, v16).
	if not serial and item.serial_no_series:
		return []
	can = flt(dong.stock_qty) or flt(dong.qty)
	if len(set(serial)) < can:
		return [
			(
				MUC_CHAN,
				_("Serial numbers are missing: {0} of {1} entered.").format(len(set(serial)), f"{can:g}"),
			)
		]
	return []


def _kiem_lo(dong, item: dict, serial: list, cac_lo: list, chua_co_han: set) -> list[tuple[str, str]]:
	if not cint(item.has_batch_no):
		return [(MUC_THIEU, _("The item does not track batch numbers."))]
	if cac_lo:
		return [
			(MUC_CHAN, _("Batch {0} has no expiry date.").format(lo))
			for lo in dict.fromkeys(cac_lo)
			if lo in chua_co_han
		]
	# Kho có vị trí không nhận lô tự sinh: `phieu_nhap.chan_lo_go_tay_khi_duyet`.
	if kho_co_quan_ly_vi_tri(dong.warehouse):
		return [(MUC_CHAN, _("The batch number is missing. Enter it with a Batch Entry."))]
	if serial or not _tu_sinh_lo(item):
		return [(MUC_CHAN, _("The batch number is missing."))]
	if not (cint(item.has_expiry_date) and cint(item.shelf_life_in_days)):
		return [
			(
				MUC_CHAN,
				_(
					"The batch created automatically would have no expiry date. Enter a batch that has an expiry date."
				),
			)
		]
	return []


def _tu_sinh_lo(item: dict) -> bool:
	"""ERPNext có tự sinh lô cho dòng để trống không.

	Theo `SerialBatchBundle.process_batch_no` và `validate_item` của ERPNext, v15 và v16 như nhau.
	"""
	return bool(
		cint(item.create_new_batch)
		and (item.batch_number_series or frappe.db.get_single_value("Stock Settings", "naming_series_prefix"))
	)


def _so_ma(dong, item: dict, truong: str, truong_item: str) -> list[tuple[str, str]]:
	"""So mã, model trên dòng với mặt hàng. Mặt hàng chưa khai thì không có gì để so."""
	dung, tren_phieu = cstr(item[truong_item]).strip(), cstr(dong.get(truong)).strip()
	if not _gon_ma(dung):
		return []
	la_model = truong == "tbyt_model"
	if not tren_phieu:
		cau = (
			_("The model is not entered; the item has {0}.")
			if la_model
			else _("The manufacturer part number is not entered; the item has {0}.")
		)
		return [(MUC_THIEU, cau.format(dung))]
	if _gon_ma(tren_phieu) != _gon_ma(dung):
		cau = (
			_("Model {0} differs from the item's model {1}.")
			if la_model
			else _("Manufacturer part number {0} differs from the item's number {1}.")
		)
		return [(MUC_LECH, cau.format(tren_phieu, dung))]
	return []


def _gon_ma(ma: str) -> str:
	return "".join(unicodedata.normalize("NFC", ma).split()).casefold()


def _chung_tu_can_kiem(doc, mat_hang: dict) -> list[tuple]:
	"""Các dòng chứng từ của mặt hàng đang nhận, kèm loại chứng từ.

	Danh sách từ PO có thể còn dòng của mặt hàng chưa về trong lần nhận này: bỏ qua.
	"""
	cac_dong = [d for d in doc.get(BANG_CHUNG_TU) or [] if not d.mat_hang or d.mat_hang in mat_hang]
	if not cac_dong:
		return []
	loai = {
		d.name: d
		for d in frappe.get_all(
			"TBYT Document Type",
			{"name": ["in", list({d.loai_chung_tu for d in cac_dong})]},
			["name", "short_code", "document_name"],
		)
	}
	return [(d, loai.get(d.loai_chung_tu) or frappe._dict()) for d in cac_dong]


def _doc_goi(cac_goi) -> dict[str, tuple[list[str], list[str]]]:
	"""`{Serial and Batch Bundle: (số serial, số lô)}`, một câu truy vấn cho cả phiếu."""
	theo_goi = {}
	if not cac_goi:
		return theo_goi
	for dong in frappe.get_all(
		"Serial and Batch Entry",
		{"parent": ["in", list(cac_goi)], "parenttype": "Serial and Batch Bundle"},
		["parent", "serial_no", "batch_no"],
		order_by="idx",
	):
		serial, lo = theo_goi.setdefault(dong.parent, ([], []))
		if dong.serial_no:
			serial.append(dong.serial_no)
		if dong.batch_no:
			lo.append(dong.batch_no)
	return theo_goi


def _lo_chua_co_han(cac_lo: set[str]) -> set[str]:
	if not cac_lo:
		return set()
	return set(
		frappe.get_all(
			"Batch", {"name": ["in", list(cac_lo)], "expiry_date": ["is", "not set"]}, pluck="name"
		)
	)


def _liet_ke(cac_muc: list[dict]) -> str:
	"""HTML đã escape, mỗi mục một dòng."""
	cau = []
	for muc in cac_muc[:SO_MUC_HIEN]:
		dau = [_("Row {0}", context="TBYT Receipt Check").format(muc["dong"])] if muc["dong"] else []
		if muc["mat_hang"]:
			dau.append(muc["mat_hang"])
		cau.append(escape_html(": ".join(filter(None, [", ".join(dau), muc["noi_dung"]]))))
	if len(cac_muc) > SO_MUC_HIEN:
		cau.append(_("and {0} more").format(len(cac_muc) - SO_MUC_HIEN))
	return "<br>".join(cau)
