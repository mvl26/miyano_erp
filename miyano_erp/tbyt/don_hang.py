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
from frappe.utils import cint, cstr, date_diff, escape_html, formatdate, getdate, now_datetime, today

from miyano_erp.miyano_material_code.default_supplier import get_default_supplier
from miyano_erp.tbyt.cai_dat import CAI_DAT, dang_kiem_soat, so_ngay_tra_lai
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
	TT_DU_DIEU_KIEN,
	TT_KHONG_PHAI,
	TT_TAM_NGUNG,
)
from miyano_erp.tbyt.ho_so_ncc import cbmb_dat, co_cam_ket
from miyano_erp.tbyt.intake import escape_like
from miyano_erp.tbyt.yeu_cau_ncc import dang_mo_nhieu

CO_THEO_DON = {"Purchase Order": "mua", "Sales Order": "ban"}
CAC_DON = (*CO_THEO_DON, "Quotation")

TRUONG_CANH_BAO = (
	"name",
	"tbyt_trang_thai",
	"la_thiet_bi_y_te",
	"so_luu_hanh",
	"tbyt_ngay_tra",
	"tbyt_can_duyet_lai",
	"tbyt_ruo",
	"phan_loai_tbyt",
	"tbyt_hang_hoa_thong_thuong",
)
LOAI_CAN_CBMB = ("B", "C", "D")
DIEM_LUU_NHAT_KY = "tbyt_nhat_ky_canh_bao"

SO_LY_DO_TOI_DA = 5
SO_KY_TU_TOI_THIEU = 3
SO_UNG_VIEN = 100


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
		cau = _cac_thong_bao(canh_bao, co)
		cau.append(_("The order can be saved as a draft but cannot be submitted yet."))
		frappe.msgprint("<br>".join(cau), indicator="orange")


def kiem_dong_them_sau_duyet(doc: Document, method=None) -> None:
	"""`before_insert` của dòng PO, SO: "Update Items" chèn thẳng dòng, không qua `validate` của đơn.

	Lưu đơn bình thường không chạy móc này.
	"""
	if not doc.item_code or not dang_kiem_soat():
		return
	co = CO_THEO_DON[doc.parenttype]
	bi_tat = _mat_hang_bi_tat({doc.item_code}, co)
	if bi_tat:
		_chan(bi_tat, co)


def _chan(mat_hang: Iterable[str], co: str) -> None:
	frappe.throw("<br>".join(_cac_thong_bao(mat_hang, co)))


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
	return _cac_thong_bao([item_code], co)[0]


def _cac_thong_bao(mat_hang: Iterable[str], co: str) -> list[str]:
	"""`thong_bao` của từng mặt hàng, đúng thứ tự. Yêu cầu NCC đọc một lần cho cả đơn."""
	mat_hang = list(mat_hang)
	trang_thai = dict(
		frappe.get_all("Item", {"name": ["in", mat_hang]}, ["name", "tbyt_trang_thai"], as_list=True)
	)
	yeu_cau = dang_mo_nhieu([ma for ma in mat_hang if trang_thai.get(ma) == TT_CHO_NCC], chi_xin_so=True)
	cau = []
	for ma in mat_hang:
		hien_tai = trang_thai.get(ma) or TT_CHUA_PHAN_LOAI
		cau.append(
			_("Item {0} is in control status {1}; waiting for {2}.").format(
				escape_html(ma), _(hien_tai), _dang_cho(ma, hien_tai, co, yeu_cau.get(ma))
			)
		)
	return cau


def _dang_cho(item_code: str, trang_thai: str, co: str, yeu_cau: dict | None) -> str:
	if trang_thai == TT_CHUA_PHAN_LOAI:
		return _("the approver to classify it")
	if trang_thai == TT_CHO_TRA:
		if frappe.db.exists("TBYT VIMDA Check", {"mat_hang": item_code, "quyet_dinh": ["is", "not set"]}):
			return _("the approver to review the comparison result")
		return _("the system to look it up on VIMDA")
	if trang_thai == TT_CHO_NCC:
		return _dang_cho_ncc(item_code, yeu_cau)
	if trang_thai == TT_TAM_NGUNG:
		return _("a new marketing authorization number")
	# Trạng thái cho phép mà vẫn bị tắt: do cờ tay Tắt, hoặc cờ tay Bật vừa hết hạn.
	if co == "mua":
		return _("the approver to turn purchasing back on")
	return _("the approver to turn selling back on")


def _dang_cho_ncc(item_code: str, yeu_cau: dict | None) -> str:
	ncc = (yeu_cau and yeu_cau["supplier"]) or get_default_supplier(item_code)
	ten_ncc = escape_html(frappe.db.get_value("Supplier", ncc, "supplier_name") or ncc) if ncc else None
	if not yeu_cau:
		if not ncc:
			return _("the supplier to provide the marketing authorization number")
		return _("supplier {0} to provide the marketing authorization number").format(ten_ncc)

	so = escape_html(yeu_cau["name"])
	if not ncc:
		return _(
			"the supplier to provide a marketing authorization number whose appendix contains the product code (Request {0})"
		).format(so)
	if not yeu_cau["han_phan_hoi"]:
		return _(
			"supplier {0} to provide a marketing authorization number whose appendix contains the product code (Request {1})"
		).format(ten_ncc, so)
	return _(
		"supplier {0} to provide a marketing authorization number whose appendix contains the product code (Request {1}, due {2})"
	).format(ten_ncc, so, formatdate(yeu_cau["han_phan_hoi"]))


# --- Cảnh báo trên dòng đơn, không chặn (FR-14) ---


def canh_bao(item: dict, loai_don: str, ngay=None, ncc: str | None = None) -> list[str]:
	"""Mã các cảnh báo vàng của một mặt hàng trên PO, SO vào `ngay` (mặc định hôm nay).

	`qua_30_ngay` là mã đã lưu trong nhật ký nên giữ tên; số ngày thật theo TBYT Settings.

	`item` phải có các trường `TRUONG_CANH_BAO`. Báo giá không có cảnh báo, chỉ có nhãn trạng thái.
	`ncc` là nhà cung cấp trên PO; chưa chọn thì chưa xét hồ sơ NCC.
	"""
	if loai_don not in CO_THEO_DON:
		return []
	ma = []
	if qua_han_tra(item, ngay):
		ma.append("qua_30_ngay")
	if la_tbyt(item):
		if cint(item.get("tbyt_can_duyet_lai")):
			ma.append("can_duyet_lai")
		if loai_don == "Purchase Order" and ncc:
			if not co_cam_ket(ncc):
				ma.append("chua_cam_ket")
			if _can_cbmb(item) and not cbmb_dat(ncc):
				ma.append("cbmb")
	if loai_don == "Sales Order" and cint(item.get("tbyt_ruo")):
		ma.append("ruo")
	return ma


def qua_han_tra(item: dict, ngay=None) -> bool:
	"""Mặt hàng TBYT chưa tra VIMDA lần nào, hoặc tra lần cuối đã quá `so_ngay_tra_lai` ngày."""
	if not la_tbyt(item):
		return False
	ngay_tra = item.get("tbyt_ngay_tra")
	return not ngay_tra or date_diff(ngay or today(), ngay_tra) > so_ngay_tra_lai()


def la_tbyt(item: dict) -> bool:
	trang_thai = item.get("tbyt_trang_thai") or TT_CHUA_PHAN_LOAI
	if trang_thai == TT_CHUA_PHAN_LOAI:
		return bool(cint(item.get("la_thiet_bi_y_te")))
	return trang_thai != TT_KHONG_PHAI


def _can_cbmb(item: dict) -> bool:
	return item.get("phan_loai_tbyt") in LOAI_CAN_CBMB and not cint(item.get("tbyt_hang_hoa_thong_thuong"))


def _cau_canh_bao(ma: str, item: dict) -> str:
	if ma == "qua_30_ngay":
		if not item["tbyt_ngay_tra"]:
			return _("The marketing authorization has not been checked on VIMDA yet.")
		return _("The marketing authorization was last checked more than {0} days ago.").format(
			so_ngay_tra_lai()
		)
	if ma == "can_duyet_lai":
		return _("The information on VIMDA has changed; the item is waiting for re-approval.")
	if ma == "ruo":
		return _("For research use only (RUO), not to be sold for diagnostic purposes.")
	if ma == "chua_cam_ket":
		return _("The supplier does not have a signed commitment yet.")
	if ma == "cbmb":
		return _(
			"The supplier's trading eligibility declaration (CBMB) is missing, not in the right format, or no longer valid."
		)
	raise ValueError(f"Cảnh báo chưa có câu: {ma}")


def ghi_nhat_ky(doc: Document, method=None) -> None:
	"""`on_update` của PO, SO: mỗi cảnh báo trên mỗi dòng là một dòng nhật ký.

	Nhật ký hỏng thì đơn vẫn lưu, có Error Log. Deadlock, quá giờ truy vấn thì DB đã hỏng giao dịch:
	ném tiếp.
	"""
	if not dang_kiem_soat():
		return
	so_thong_bao = len(frappe.local.message_log)
	frappe.db.savepoint(DIEM_LUU_NHAT_KY)
	try:
		ncc = doc.get("supplier")
		mat_hang = _doc_mat_hang({dong.item_code for dong in doc.items if dong.item_code})
		for dong in doc.items:
			item = mat_hang.get(dong.item_code)
			for ma in canh_bao(item, doc.doctype, ncc=ncc) if item else ():
				_ghi_mot_canh_bao(doc, dong, item, ma)
	except (frappe.QueryDeadlockError, frappe.QueryTimeoutError):
		raise
	except Exception:
		frappe.db.rollback(save_point=DIEM_LUU_NHAT_KY)
		del frappe.local.message_log[so_thong_bao:]
		frappe.log_error(
			title="TBYT: không ghi được nhật ký cảnh báo",
			reference_doctype=doc.doctype,
			reference_name=doc.name,
		)
		return
	frappe.db.release_savepoint(DIEM_LUU_NHAT_KY)


def _ghi_mot_canh_bao(doc: Document, dong: Document, item: dict, ma: str) -> None:
	frappe.get_doc(
		{
			"doctype": "TBYT Alert Log",
			"loai_chung_tu": doc.doctype,
			"so_chung_tu": doc.name,
			"dong": dong.idx,
			"mat_hang": item.name,
			"trang_thai": item.tbyt_trang_thai or TT_CHUA_PHAN_LOAI,
			"ngay_tra": item.tbyt_ngay_tra,
			"loai_canh_bao": ma,
			"su_kien": "submit" if doc._action == "submit" else "lưu",
			# Ghi rõ: khi nhập dữ liệu, Frappe không điền giá trị mặc định của trường.
			"nguoi": frappe.session.user,
			"thoi_diem": now_datetime(),
		}
	).insert(ignore_permissions=True)


def _doc_mat_hang(ten: set[str]) -> dict[str, frappe._dict]:
	if not ten:
		return {}
	mat_hang = {}
	for item in frappe.get_all(
		"Item", {"name": ["in", list(ten)]}, [*TRUONG_CANH_BAO, "so_luu_hanh.phan_loai as loai_cua_so"]
	):
		# Loại trên mặt hàng là fetch_from, chỉ đồng bộ khi lưu mặt hàng: lấy loại đang có của số.
		item.phan_loai_tbyt = item.pop("loai_cua_so")
		mat_hang[item.name] = item
	return mat_hang


# --- API cho script của form ---


@frappe.whitelist()
def kiem_soat_dang_bat() -> bool:
	"""Script của form hỏi trước khi đổi bộ lọc ô chọn mặt hàng."""
	return dang_kiem_soat()


@frappe.whitelist()
def thong_tin_dong(
	doctype: str, mat_hang: str | list, supplier: str | None = None, don: str | None = None
) -> dict:
	"""`{mã: trạng thái, màu, ngày tra, link kết quả, câu cảnh báo}` để vẽ lên dòng đơn.

	Không có mặt hàng Không phải TBYT mà không có cảnh báo. Mọi giá trị là chữ thường, nơi hiển thị
	tự escape. Đọc gộp cho cả đơn, không gọi VIMDA. Người gọi không đọc được `supplier` thì không có
	cảnh báo về NCC trên form; nhật ký lúc lưu đơn vẫn ghi đủ. Mã người gọi không được xem thì bỏ qua,
	trừ mã đã lưu trên `don` (tên đơn) mà người đó đọc được.
	"""
	_kiem_quyen_don(doctype)
	if not dang_kiem_soat():
		return {}
	cac_ma = {cstr(ma) for ma in frappe.parse_json(mat_hang) or [] if ma}
	items = _doc_mat_hang(_ma_tren_don(doctype, don, cac_ma) | set(_ma_duoc_xem(cac_ma)))
	ket_qua = _ket_qua_tra_moi_nhat(items)
	ncc = _ncc_duoc_xem(supplier) if doctype == "Purchase Order" else None
	xem_duoc_ket_qua = frappe.has_permission("TBYT VIMDA Check", "read")

	thong_tin = {}
	for ma, item in items.items():
		cac_canh_bao = canh_bao(item, doctype, ncc=ncc)
		trang_thai = item.tbyt_trang_thai or TT_CHUA_PHAN_LOAI
		if trang_thai == TT_KHONG_PHAI and not cac_canh_bao:
			continue
		tra = ket_qua.get(ma) or frappe._dict()
		thong_tin[ma] = {
			"trang_thai": trang_thai,
			"mau": "green" if trang_thai == TT_DU_DIEU_KIEN and not cac_canh_bao else "yellow",
			"ngay_tra": item.tbyt_ngay_tra,
			"url": tra.url if cstr(tra.url).startswith(("https://", "http://")) else None,
			"ket_qua": tra.name if xem_duoc_ket_qua else None,
			"canh_bao": [_cau_canh_bao(ma_canh_bao, item) for ma_canh_bao in cac_canh_bao],
		}
	return thong_tin


@frappe.whitelist()
def ly_do_khong_chon(doctype: str, txt: str) -> list[str]:
	"""Vì sao gõ `txt` vào ô mã hàng không ra gợi ý: câu `thong_bao` (HTML) của các mặt hàng bị tắt.

	Chỉ xét mặt hàng do kiểm soát tắt và người gọi được xem. Báo giá vẫn chọn được nên không có lý do.
	"""
	_kiem_quyen_don(doctype)
	txt = cstr(txt).strip()
	co = CO_THEO_DON.get(doctype)
	if not co or len(txt) < SO_KY_TU_TOI_THIEU or not dang_kiem_soat():
		return []

	khai_bao = CAC_CO[co]
	item = frappe.qb.DocType("Item")
	mau = f"%{escape_like(txt)}%"
	ung_vien = (
		frappe.qb.from_(item)
		.select(item.name)
		.where(item[khai_bao.truong] == 0)
		.where(item[khai_bao.da_khai] == 1)
		.where(item.disabled == 0)
		.where(item.has_variants == 0)
		.where(item.name.like(mau) | item.item_name.like(mau))
		.orderby(item.name)
		.limit(SO_UNG_VIEN)
		.run(pluck=True)
	)
	return _cac_thong_bao(_ma_duoc_xem(ung_vien)[:SO_LY_DO_TOI_DA], co)


def _kiem_quyen_don(doctype: str) -> None:
	if doctype not in CAC_DON:
		frappe.throw(_("Not available for {0}.").format(escape_html(doctype)))
	frappe.has_permission(doctype, "read", throw=True)


def _ma_duoc_xem(cac_ma: Iterable[str]) -> list[str]:
	"""Các mã có thật mà người gọi được xem, tính cả User Permission trên Item."""
	if not cac_ma or not (frappe.has_permission("Item", "select") or frappe.has_permission("Item", "read")):
		return []
	return frappe.get_list("Item", {"name": ["in", list(cac_ma)]}, pluck="name", order_by="name", limit=0)


def _ma_tren_don(doctype: str, don: str | None, cac_ma: set[str]) -> set[str]:
	"""Những mã trong `cac_ma` đã lưu trên đơn `don`; đơn không có hoặc không đọc được thì rỗng."""
	don = cstr(don)
	if not don or not cac_ma or not frappe.db.exists(doctype, don):
		return set()
	if not frappe.has_permission(doctype, "read", don):
		return set()
	return set(
		frappe.get_all(
			f"{doctype} Item",
			{"parent": don, "parenttype": doctype, "item_code": ["in", list(cac_ma)]},
			pluck="item_code",
		)
	)


def _ncc_duoc_xem(supplier: str | None) -> str | None:
	"""`supplier` do client gửi: chỉ dùng khi có thật và người gọi đọc được."""
	ncc = cstr(supplier)
	if ncc and frappe.db.exists("Supplier", ncc) and frappe.has_permission("Supplier", "read", ncc):
		return ncc
	return None


def _ket_qua_tra_moi_nhat(items: dict[str, frappe._dict]) -> dict[str, frappe._dict]:
	"""Lần tra mới nhất của từng mặt hàng với đúng số lưu hành đang gắn."""
	if not items:
		return {}
	moi_nhat = {}
	for tra in frappe.get_all(
		"TBYT VIMDA Check",
		{"mat_hang": ["in", list(items)]},
		["name", "mat_hang", "so_luu_hanh", "url"],
		order_by="thoi_diem asc, creation asc",
	):
		if (tra.so_luu_hanh or None) == (items[tra.mat_hang].so_luu_hanh or None):
			moi_nhat[tra.mat_hang] = tra
	return moi_nhat
