# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Luật PO, SO với mặt hàng không được mua, không được bán (FR-15).

ERPNext không còn tự chặn các mặt hàng bị kiểm soát tắt cờ (`core_patches`), nên PO, SO chặn ở đây:
`kiem_don_moi` khi tạo đơn, `kiem_tra_don` khi lưu, duyệt đơn và `kiem_dong_them_sau_duyet` khi thêm
dòng bằng "Update Items".
Chưa kích hoạt kiểm soát thì không hàm nào chặn hay cảnh báo.
"""

from collections.abc import Iterable

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, escape_html, getdate

from miyano_erp.miyano_material_code.default_supplier import get_default_supplier
from miyano_erp.tbyt.cai_dat import CAI_DAT, dang_kiem_soat
from miyano_erp.tbyt.co_mua_ban import (
	CAC_CO,
	TRUONG_ITEM,
	co_tay_hien_hanh,
	duoc_phep,
	so_bi_thu_hoi,
)
from miyano_erp.tbyt.constants import (
	TT_CHO_NCC,
	TT_CHO_TRA,
	TT_CHUA_PHAN_LOAI,
	TT_TAM_NGUNG,
)

CO_THEO_DON = {"Purchase Order": "mua", "Sales Order": "ban"}


def loc_mat_hang_kiem_co(items: list[str], fieldname: str) -> list[str]:
	"""Các mặt hàng ERPNext vẫn phải tự kiểm cờ `fieldname`.

	Mặt hàng người dùng khai có mua, có bán mà cờ tắt là do kiểm soát tắt: bỏ ra.
	"""
	da_khai = next((co.da_khai for co in CAC_CO.values() if co.truong == fieldname), None)
	if not da_khai or not items or not dang_kiem_soat():
		return items
	bo = set(frappe.get_all("Item", {"name": ["in", items], da_khai: 1}, pluck="name"))
	return [item for item in items if item not in bo]


# --- Móc của PO, SO ---


def kiem_don_moi(doc: Document, method=None) -> None:
	"""`before_insert`: đơn mới thì mọi dòng đều là dòng mới.

	Tạo đơn hàng loạt từ danh sách báo giá và Kế hoạch sản xuất chèn đơn với `ignore_validate`, nên
	`kiem_tra_don` không chạy. Đơn bị chặn ở đây thì không tới `validate`, không báo hai lần.
	"""
	if not dang_kiem_soat():
		return
	co = CO_THEO_DON[doc.doctype]
	ten = dict.fromkeys(dong.item_code for dong in doc.items if dong.item_code)
	bi_tat = _mat_hang_bi_tat(set(ten), co)
	if bi_tat:
		_chan([item for item in ten if item in bi_tat], co)


def kiem_tra_don(doc: Document, method=None) -> None:
	"""`validate`: chặn dòng mới của mặt hàng đang bị tắt; dòng đã có thì theo ngày tạo đơn."""
	if not dang_kiem_soat():
		return
	co = CO_THEO_DON[doc.doctype]
	bi_tat = _mat_hang_bi_tat({dong.item_code for dong in doc.items if dong.item_code}, co)
	if not bi_tat:
		return

	# Dòng cũ là dòng đang có trong DB; bản Amend là đơn mới nên không có dòng cũ nào.
	trong_db = dict(
		frappe.get_all(
			f"{doc.doctype} Item",
			{"parent": doc.name, "parenttype": doc.doctype},
			["name", "item_code"],
			as_list=True,
		)
	)
	# Frappe không cho đổi `creation` của bản đã có.
	truoc_ngay_chay = getdate(doc.creation) < getdate(frappe.get_cached_doc(CAI_DAT).ngay_chay)
	dang_duyet = doc.docstatus.is_submitted()
	chan, canh_bao = {}, {}  # dict để giữ thứ tự dòng, mỗi mặt hàng một câu
	for dong in doc.items:
		item = bi_tat.get(dong.item_code)
		if not item:
			continue
		if trong_db.get(dong.name) != dong.item_code:
			chan[item.name] = None
		elif truoc_ngay_chay:
			if dang_duyet and _tam_ngung_vi_thu_hoi(item):
				chan[item.name] = None
		elif dang_duyet:
			chan[item.name] = None
		else:
			canh_bao[item.name] = None

	if chan:
		_chan(chan, co)
	if canh_bao:
		cau = [thong_bao(item, co) for item in canh_bao]
		cau.append(_("The order can be saved as a draft but cannot be submitted yet."))
		frappe.msgprint("<br>".join(cau), indicator="orange")


def kiem_dong_them_sau_duyet(doc: Document, method=None) -> None:
	"""`before_insert` của dòng PO, SO: "Update Items" chèn thẳng dòng, không qua `validate` của đơn.

	Lưu đơn bình thường không chạy móc này.
	"""
	if not doc.item_code or not dang_kiem_soat():
		return
	co = CO_THEO_DON[doc.parenttype]
	if _mat_hang_bi_tat({doc.item_code}, co):
		_chan([doc.item_code], co)


def _chan(mat_hang: Iterable[str], co: str) -> None:
	frappe.throw("<br>".join(thong_bao(item, co) for item in mat_hang))


def _mat_hang_bi_tat(ten: set[str], co: str) -> dict[str, frappe._dict]:
	"""Các mặt hàng không được mua, bán hôm nay do kiểm soát.

	Mặt hàng khai không mua, không bán và không có cờ tay là việc của ERPNext. Cờ còn bật mà giá trị
	đã khai là 0 thì do cờ tay vừa hết hạn, job đêm chưa tính lại: ERPNext cho qua nên xét ở đây.
	"""
	khai_bao = CAC_CO[co]
	return {
		item.name: item
		for item in frappe.get_all("Item", {"name": ["in", list(ten)]}, list(TRUONG_ITEM))
		if not duoc_phep(item, co)
		and (cint(item[khai_bao.da_khai]) or cint(item[khai_bao.truong]) or co_tay_hien_hanh(item.name, co))
	}


def _tam_ngung_vi_thu_hoi(item: dict) -> bool:
	return item["tbyt_trang_thai"] == TT_TAM_NGUNG and so_bi_thu_hoi(item)


# --- Câu thông báo ---


def thong_bao(item_code: str, co: str) -> str:
	"""Mặt hàng đang ở trạng thái nào, đang chờ ai làm gì. Trả về HTML đã escape."""
	trang_thai = frappe.db.get_value("Item", item_code, "tbyt_trang_thai") or TT_CHUA_PHAN_LOAI
	return _("Item {0} is in control status {1}; waiting for {2}.").format(
		escape_html(item_code), _(trang_thai), _dang_cho(item_code, trang_thai, co)
	)


def _dang_cho(item_code: str, trang_thai: str, co: str) -> str:
	if trang_thai == TT_CHUA_PHAN_LOAI:
		return _("the approver to classify it")
	if trang_thai == TT_CHO_TRA:
		if frappe.db.exists("TBYT VIMDA Check", {"mat_hang": item_code, "quyet_dinh": ["is", "not set"]}):
			return _("the approver to review the comparison result")
		return _("the system to look it up on VIMDA")
	if trang_thai == TT_CHO_NCC:
		ncc = get_default_supplier(item_code)
		if not ncc:
			return _("the supplier to provide the marketing authorization number")
		return _("supplier {0} to provide the marketing authorization number").format(
			escape_html(frappe.db.get_value("Supplier", ncc, "supplier_name") or ncc)
		)
	if trang_thai == TT_TAM_NGUNG:
		return _("a new marketing authorization number")
	# Trạng thái cho phép mà vẫn bị tắt: do cờ tay Tắt, hoặc cờ tay Bật vừa hết hạn.
	if co == "mua":
		return _("the approver to turn purchasing back on")
	return _("the approver to turn selling back on")
