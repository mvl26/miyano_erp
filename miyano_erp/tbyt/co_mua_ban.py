# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Cờ mua, cờ bán của mặt hàng: tính theo trạng thái kiểm soát và cờ tay của người duyệt (FR-13)."""

from typing import NamedTuple

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_months, cint, getdate, today

from miyano_erp.tbyt.cai_dat import dang_kiem_soat, kiem_nguoi_duyet
from miyano_erp.tbyt.constants import AUTH_STATUS_REVOKED, TH_TON_TRUOC_2022, TRANG_THAI_CHO_PHEP

BAT = "Bật"
TAT = "Tắt"
BO = "Bỏ"

SO_THANG_TOI_DA = 12


class Co(NamedTuple):
	luu: str  # giá trị ở TBYT Manual Flag.co
	truong: str  # cờ ERPNext trên Item
	da_khai: str  # người dùng khai mặt hàng dùng để mua, để bán


CAC_CO = {
	"mua": Co("mua", "is_purchase_item", "tbyt_dung_de_mua"),
	"ban": Co("bán", "is_sales_item", "tbyt_dung_de_ban"),
}

# Các trường quyết định một mặt hàng được mua, bán hay không.
TRUONG_XET = ("name", "tbyt_trang_thai", "so_luu_hanh", *(co.da_khai for co in CAC_CO.values()))
TRUONG_ITEM = (*TRUONG_XET, *(co.truong for co in CAC_CO.values()))


def duoc_phep(item: Document | dict | str, co: str, ngay=None) -> bool:
	"""Mặt hàng có được mua (`co="mua"`) hay bán (`co="ban"`) vào `ngay` không, mặc định hôm nay.

	Cờ tay còn hạn thắng trạng thái, trừ cờ Bật khi số lưu hành bị thu hồi. `item` là mã, Document
	(kể cả bản mới chưa lưu) hoặc dict. Dict phải có `name`; trường khác trong `TRUONG_XET` mà thiếu
	thì đọc bù từ DB, không đọc được thì không cho phép.
	"""
	khai_bao = _co(co)
	item = _du_truong(item)
	if not item:
		return False

	co_tay = co_tay_hien_hanh(item["name"], co, ngay)
	if co_tay and co_tay.hanh_dong == TAT:
		return False
	if co_tay and not _so_bi_thu_hoi(item):
		return True
	return item.get("tbyt_trang_thai") in TRANG_THAI_CHO_PHEP and bool(cint(item.get(khai_bao.da_khai)))


def tinh_co(item: Document | dict, ngay=None) -> dict:
	return {khai_bao.truong: cint(duoc_phep(item, co, ngay)) for co, khai_bao in CAC_CO.items()}


def ghi_co(item_code: str) -> None:
	"""Ghi cờ mua, bán đang phải có lên Item. Chưa kích hoạt kiểm soát thì không làm gì."""
	if not dang_kiem_soat():
		return
	item = _doc_item(item_code)
	if not item:
		return
	khac = {truong: moi for truong, moi in tinh_co(item).items() if cint(item[truong]) != moi}
	if khac:
		# Có đổi `modified`: form Item mở từ trước không được lưu đè cờ cũ lên cờ vừa tính.
		frappe.db.set_value("Item", item_code, khac)


def co_tay_hien_hanh(item_code: str, co: str, ngay=None) -> frappe._dict | None:
	"""Dòng cờ tay mới nhất, nếu là Bật hoặc Tắt và còn hạn (tính cả ngày hết hạn).

	Dòng mới nhất đã Bỏ hoặc hết hạn thì không có cờ tay, dù dòng cũ hơn còn hạn.
	"""
	khai_bao = _co(co)
	if not item_code:
		return None
	dong = frappe.get_all(
		"TBYT Manual Flag",
		filters={"mat_hang": item_code, "co": khai_bao.luu},
		fields=["name", "hanh_dong", "truong_hop", "ly_do", "chung_tu", "ngay_het_han", "nguoi", "thoi_diem"],
		order_by="creation desc",
		limit=1,
	)
	if not dong or dong[0].hanh_dong not in (BAT, TAT) or not dong[0].ngay_het_han:
		return None
	return dong[0] if getdate(ngay) <= dong[0].ngay_het_han else None


@frappe.whitelist(methods=["POST"])
def dat_co_tay(
	item_code: str,
	co: str,
	hanh_dong: str,
	ly_do: str,
	truong_hop: str | None = None,
	chung_tu: str | None = None,
	ngay_het_han: str | None = None,
) -> str:
	"""Người duyệt bật, tắt hoặc bỏ cờ tay. Trả về tên dòng TBYT Manual Flag vừa ghi."""
	kiem_nguoi_duyet()
	khai_bao = _co(co)
	if hanh_dong not in (BAT, TAT, BO):
		frappe.throw(_("Invalid manual flag action: {0}").format(frappe.utils.escape_html(hanh_dong)))
	ly_do = (ly_do or "").strip()
	if not ly_do:
		frappe.throw(_("Reason is required."))

	chi_tiet = {}
	if hanh_dong != BO:
		if not (truong_hop and chung_tu and ngay_het_han):
			frappe.throw(_("Case, supporting document and expiry date are required to set a manual flag."))
		if not frappe.db.exists("File", {"file_url": chung_tu}):
			frappe.throw(
				_("Supporting document {0} is not a file on this site.").format(
					frappe.utils.escape_html(chung_tu)
				)
			)
		_kiem_ngay_het_han(ngay_het_han, truong_hop)
		chi_tiet = {"truong_hop": truong_hop, "chung_tu": chung_tu, "ngay_het_han": ngay_het_han}

	# Khoá dòng Item: hai người cùng đặt cờ một mặt hàng thì lần lượt, dòng sau là dòng hiện hành.
	if not frappe.db.get_value("Item", item_code, "name", for_update=True):
		frappe.throw(
			_("Item {0} not found").format(frappe.utils.escape_html(item_code)), frappe.DoesNotExistError
		)

	dong = frappe.get_doc(
		{
			"doctype": "TBYT Manual Flag",
			"mat_hang": item_code,
			"co": khai_bao.luu,
			"hanh_dong": hanh_dong,
			"ly_do": ly_do,
			**chi_tiet,
		}
	).insert(ignore_permissions=True)
	ghi_co(item_code)
	return dong.name


def _co(co: str) -> Co:
	if co not in CAC_CO:
		frappe.throw(_("Invalid flag: {0}").format(frappe.utils.escape_html(str(co))))
	return CAC_CO[co]


def _doc_item(item_code: str) -> frappe._dict | None:
	return frappe.db.get_value("Item", item_code, TRUONG_ITEM, as_dict=True)


def _du_truong(item: Document | dict | str) -> dict | None:
	"""Các trường cần để xét cờ, None khi không đủ căn cứ (người gọi coi là không cho phép)."""
	if isinstance(item, str):
		return _doc_item(item)
	if isinstance(item, Document):
		return {truong: item.get(truong) for truong in TRUONG_XET}
	if "name" not in item:
		raise ValueError("duoc_phep: dict mặt hàng phải có khoá `name`")
	if all(truong in item for truong in TRUONG_XET):
		return item
	trong_db = _doc_item(item["name"]) if item["name"] else None
	return {**trong_db, **item} if trong_db else None


def _so_bi_thu_hoi(item: dict) -> bool:
	so = item.get("so_luu_hanh")
	return bool(so) and (
		frappe.db.get_value("TBYT Marketing Authorization", so, "trang_thai") == AUTH_STATUS_REVOKED
	)


def _kiem_ngay_het_han(ngay_het_han: str, truong_hop: str) -> None:
	han = getdate(ngay_het_han)
	if han < getdate(today()):
		frappe.throw(_("Expiry Date cannot be in the past."))
	# Hàng tồn trước 2022 theo hạn dùng của lô tồn, không giới hạn 12 tháng.
	if truong_hop != TH_TON_TRUOC_2022 and han > getdate(add_months(today(), SO_THANG_TOI_DA)):
		frappe.throw(
			_("Expiry Date cannot be more than {0} months from today for this case.").format(SO_THANG_TOI_DA)
		)
