# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Trạng thái kiểm soát của mặt hàng (SRS mục 3, FR-01, FR-10).

Trạng thái chỉ đổi qua `chuyen`, nơi duy nhất ghi lịch sử và tính lại cờ mua bán.

Lưu mặt hàng đi qua hai móc: `khi_luu` (cuối `validate`) chặn người dùng tự đổi trường hệ thống và
xét bảng luật xem phải chuyển gì; `sau_khi_luu` (đầu `on_update`, trước khi mặt hàng có thể đổi mã)
mới ghi, vì lúc đó bản ghi đã nằm trong DB và đã bị khoá.
"""

from typing import NamedTuple

import frappe
from frappe import _
from frappe.utils import cint, cstr, escape_html, getdate, now_datetime

from miyano_erp.tbyt.cai_dat import dang_kiem_soat, la_nguoi_duyet
from miyano_erp.tbyt.co_mua_ban import CAC_CO, co_tay_hien_hanh, ghi_co
from miyano_erp.tbyt.constants import (
	CHON_CHUA_RO,
	CHON_CO,
	CHON_KHONG,
	PL_KHONG_PHAI,
	QD_DA_HUY,
	TT_CHO_NCC,
	TT_CHO_TRA,
	TT_CHUA_PHAN_LOAI,
	TT_DU_DIEU_KIEN,
	TT_KHONG_PHAI,
	TT_TAM_NGUNG,
)
from miyano_erp.tbyt.so_luu_hanh import co_so

# Trạng thái "trước" của mặt hàng vừa tạo, chưa chuyển lần nào.
MOI = ""

NCC_MAC_DINH = "ncc_mac_dinh"
THEN_CHOT_PHAN_LOAI = ("item_name", "default_manufacturer_part_no", "tbyt_model", "item_group")
THEN_CHOT = (*THEN_CHOT_PHAN_LOAI, "so_luu_hanh", NCC_MAC_DINH)

TRUONG_HE_THONG = (
	"tbyt_trang_thai",
	"tbyt_can_duyet_lai",
	"tbyt_ngay_tra",
	"la_thiet_bi_y_te",
	"tbyt_ruo",
	"tbyt_hang_hoa_thong_thuong",
)
TRUONG_CO = tuple(co.truong for co in CAC_CO.values())


class PhienKhacVuaDoi(frappe.ValidationError):
	"""Phiên khác vừa đổi mặt hàng: MariaDB đã huỷ CẢ giao dịch, kể cả savepoint, nên không được làm tiếp."""


class Buoc(NamedTuple):
	"""Một lần chuyển phải làm sau khi lưu; các trường là đối số của `chuyen`."""

	ma: str
	den: str
	tu: tuple[str, ...]
	ly_do: str | None = None


# --- Chuyển trạng thái ---


def chuyen(
	item_code: str,
	ma: str,
	den: str,
	*,
	tu: tuple[str, ...],
	ly_do: str | None = None,
	tac_vu: str | None = None,
	**truong,
) -> None:
	"""Chuyển mặt hàng sang `den` theo mã chuyển `ma` (T01 đến T17), ghi lịch sử, tính lại cờ mua bán.

	Ném `frappe.ValidationError` nếu trạng thái hiện tại không thuộc `tu`, `PhienKhacVuaDoi` nếu
	phiên khác vừa đổi mặt hàng. `truong` là các trường khác của Item ghi cùng lúc.
	Hàm không kiểm quyền: nơi gọi phải kiểm.
	"""
	hien_tai = _khoa_va_doc_trang_thai(item_code)
	if not hien_tai and MOI not in tu:
		hien_tai = TT_CHUA_PHAN_LOAI
	if hien_tai not in tu:
		frappe.throw(
			_("The control status of item {0} is now {1}. Please reload and try again.").format(
				escape_html(item_code), _(hien_tai)
			)
		)

	# Có đổi `modified`: form Item mở từ trước không được lưu đè trạng thái cũ.
	frappe.db.set_value("Item", item_code, {"tbyt_trang_thai": den, **_truong_theo_trang_thai(den), **truong})
	_ghi_lich_su(item_code, hien_tai, den, ma, ly_do, tac_vu)
	ghi_co(item_code)


def _khoa_va_doc_trang_thai(item_code: str) -> str:
	try:
		dong = frappe.db.get_value("Item", item_code, ["name", "tbyt_trang_thai"], for_update=True)
	except frappe.QueryDeadlockError:
		# Phiên khác đã sửa mặt hàng sau khi phiên này đọc. MariaDB đã huỷ cả giao dịch nên không
		# đọc lại được ở đây; người dùng phải mở lại rồi mới quyết.
		frappe.throw(
			_("Item {0} has just been changed by someone else. Please reload and try again.").format(
				escape_html(item_code)
			),
			PhienKhacVuaDoi,
		)
	if not dong:
		frappe.throw(_("Item {0} not found").format(escape_html(item_code)), frappe.DoesNotExistError)
	return dong[1] or MOI


def _truong_theo_trang_thai(den: str) -> dict:
	"""Các trường suy ra từ trạng thái, để không nơi gọi `chuyen` nào quên."""
	truong = {}
	if den != TT_DU_DIEU_KIEN:
		truong["tbyt_can_duyet_lai"] = 0
	if den != TT_CHUA_PHAN_LOAI:  # chưa phân loại thì giữ giá trị cũ
		truong["la_thiet_bi_y_te"] = cint(den != TT_KHONG_PHAI)
	if den == TT_KHONG_PHAI:
		truong["tinh_trang_ho_so"] = None
	# Hai cờ này là của một kết luận phân loại; kết luận đó không còn thì cờ cũng thôi.
	if den != TT_KHONG_PHAI:
		truong["tbyt_ruo"] = 0
	if den in (TT_CHUA_PHAN_LOAI, TT_KHONG_PHAI):
		truong["tbyt_hang_hoa_thong_thuong"] = 0
	return truong


def _ghi_lich_su(item_code, tu, den, ma, ly_do, tac_vu) -> None:
	frappe.get_doc(
		{
			"doctype": "TBYT Status Log",
			"mat_hang": item_code,
			"tu": tu,
			"den": den,
			"ma_chuyen": ma,
			"ly_do": ly_do,
			"tac_vu": tac_vu,
			# Ghi rõ: khi nhập dữ liệu, Frappe không điền giá trị mặc định của trường.
			"nguoi": frappe.session.user,
			"thoi_diem": now_datetime(),
		}
	).insert(ignore_permissions=True)


def ghi_phan_loai(item_code: str, **gia_tri) -> None:
	"""Thêm một bản ghi TBYT Classification: lựa chọn của người tạo hoặc kết luận của người duyệt."""
	frappe.get_doc(
		{
			"doctype": "TBYT Classification",
			"mat_hang": item_code,
			# Ghi rõ, cùng lý do với `_ghi_lich_su`.
			"nguoi": frappe.session.user,
			"thoi_diem": now_datetime(),
			**gia_tri,
		}
	).insert(ignore_permissions=True)


def huy_ket_luan_dang_cho(item_code: str) -> None:
	"""Huỷ các kết luận đối chiếu chưa ai quyết của mặt hàng."""
	for ten in frappe.get_all(
		"TBYT VIMDA Check", {"mat_hang": item_code, "quyet_dinh": ("is", "not set")}, pluck="name"
	):
		frappe.get_doc("TBYT VIMDA Check", ten).ghi_quyet_dinh(
			quyet_dinh=QD_DA_HUY, thoi_diem_duyet=now_datetime()
		)


# --- Đọc mặt hàng ---


def trang_thai_tbyt(item: dict) -> str:
	"""Trạng thái khởi đầu của một mặt hàng là TBYT: có số thì chờ tra, chưa có thì chờ NCC."""
	return TT_CHO_TRA if co_so(item) else TT_CHO_NCC


def lua_chon(item: dict) -> str:
	return item.get("tbyt_lua_chon") or CHON_CHUA_RO


def la_hang_tbyt(doc) -> bool:
	"""Mặt hàng đang lưu có được theo dõi như TBYT không, tính cả lần chuyển sắp làm sau khi lưu."""
	if doc.is_new() and doc.get("tbyt_lua_chon"):
		return lua_chon(doc) == CHON_CO  # `la_thiet_bi_y_te` gửi vào sẽ bị `khi_luu` bỏ
	if cint(doc.get("la_thiet_bi_y_te")):
		return True
	chua_phan_loai = doc.get("tbyt_trang_thai") in (None, MOI, TT_CHUA_PHAN_LOAI)
	return chua_phan_loai and lua_chon(doc) == CHON_CO


def _ncc_mac_dinh(item: dict) -> str | None:
	"""NCC ở dòng Supplier Items được tích; chưa tích dòng nào thì NCC khai ở Item Defaults.

	Mặt hàng chưa có Item Defaults thì theo nhóm hàng, vì lần lưu tới ERPNext chép từ đó sang.
	Đọc đủ các chỗ để việc hệ thống dời NCC từ chỗ này sang chỗ kia không bị coi là người dùng sửa.
	"""
	for dong in item.get("supplier_items") or []:
		if cint(dong.get("is_default")):
			return dong.supplier
	mac_dinh = item.get("item_defaults")
	if not mac_dinh and item.get("item_group"):
		mac_dinh = frappe.get_all(
			"Item Default",
			{"parenttype": "Item Group", "parent": item.get("item_group")},
			["default_supplier"],
			order_by="idx",
		)
	return next((dong.default_supplier for dong in mac_dinh or [] if dong.default_supplier), None)


def _then_chot_da_doi(truoc, doc) -> set[str]:
	doi = {truong for truong in THEN_CHOT if truong != NCC_MAC_DINH and _khac(truoc, doc, truong)}
	if cstr(_ncc_mac_dinh(truoc)) != cstr(_ncc_mac_dinh(doc)):
		doi.add(NCC_MAC_DINH)
	return doi


def _khac(truoc, doc, truong: str) -> bool:
	"""Hai bản có khác nhau thật không, bỏ qua khác kiểu ("1" với 1, chuỗi ngày với ngày, trống với None)."""
	kieu = doc.meta.get_field(truong).fieldtype
	cu, moi = truoc.get(truong), doc.get(truong)
	if kieu == "Check":
		return cint(cu) != cint(moi)
	if kieu == "Date":
		return (getdate(cu) if cu else None) != (getdate(moi) if moi else None)
	return cstr(cu) != cstr(moi)


# --- Bảng luật: không ghi gì ---


def _buoc_khi_tao(doc) -> list[Buoc]:
	if lua_chon(doc) == CHON_CO:
		return [_buoc_vao_tbyt(doc, MOI)]
	ly_do = cstr(doc.get("tbyt_ly_do")).strip()
	cac_buoc = [Buoc("T01", TT_CHUA_PHAN_LOAI, (MOI,), ly_do or None)]
	if lua_chon(doc) == CHON_KHONG and ly_do and la_nguoi_duyet():
		cac_buoc.append(Buoc("T02", TT_KHONG_PHAI, (TT_CHUA_PHAN_LOAI,), ly_do))
	return cac_buoc


def _buoc_khi_sua(truoc, doc, doi: set[str]) -> Buoc | None:
	"""`doi` là các trường then chốt vừa đổi."""
	hien_tai = truoc.get("tbyt_trang_thai") or TT_CHUA_PHAN_LOAI
	if hien_tai == TT_CHUA_PHAN_LOAI:
		# Chỉ khi vừa đổi: mặt hàng được mở lại phân loại (T16) vẫn còn lựa chọn "Có" cũ.
		vua_chon_co = lua_chon(doc) == CHON_CO and lua_chon(truoc) != CHON_CO
		return _buoc_vao_tbyt(doc, hien_tai) if vua_chon_co else None
	if hien_tai == TT_KHONG_PHAI:
		return Buoc("T14", TT_CHUA_PHAN_LOAI, (hien_tai,)) if doi & set(THEN_CHOT_PHAN_LOAI) else None
	if not doi:
		return None

	den = trang_thai_tbyt(doc)
	if den == hien_tai:
		return None
	ma = "T10"
	if "so_luu_hanh" in doi:
		ma = {TT_CHO_NCC: "T08", TT_TAM_NGUNG: "T13"}.get(hien_tai, ma)
	return Buoc(ma, den, (hien_tai,))


def _buoc_vao_tbyt(doc, tu: str) -> Buoc:
	den = trang_thai_tbyt(doc)
	return Buoc("T03" if den == TT_CHO_TRA else "T04", den, (tu,))


# --- Móc của Item ---


def khi_luu(doc, method=None) -> None:
	"""Cuối `validate`: sau khi module mã vật tư đã dời NCC mặc định sang Supplier Items."""
	doc.flags.tbyt_cac_buoc = []
	doc.flags.tbyt_huy_ket_luan = False
	doc.flags.tbyt_vua_chon = False
	if not _da_co_truong(doc):
		return
	if doc.is_new():
		_chuan_bi_ban_moi(doc)
		doc.flags.tbyt_vua_chon = True
		doc.flags.tbyt_cac_buoc = _buoc_khi_tao(doc)
		return

	truoc = doc.get_doc_before_save()
	if not truoc:
		return
	_giu_truong_he_thong(truoc, doc)
	doi = _then_chot_da_doi(truoc, doc)
	doc.flags.tbyt_huy_ket_luan = bool(doi)
	doc.flags.tbyt_vua_chon = _khac(truoc, doc, "tbyt_lua_chon")
	buoc = _buoc_khi_sua(truoc, doc, doi)
	if buoc:
		doc.flags.tbyt_cac_buoc = [buoc]


def sau_khi_luu(doc, method=None) -> None:
	"""Đầu `on_update`: ghi các bước `khi_luu` đã xét, rồi đưa kết quả về bản trong bộ nhớ."""
	if not _da_co_truong(doc):
		return
	cac_buoc = doc.flags.pop("tbyt_cac_buoc", None) or []
	if doc.flags.pop("tbyt_huy_ket_luan", False):
		huy_ket_luan_dang_cho(doc.name)
	if doc.flags.pop("tbyt_vua_chon", False):
		_ghi_lua_chon(doc, cac_buoc)
	for buoc in cac_buoc:
		chuyen(doc.name, **buoc._asdict())
	if not cac_buoc:
		ghi_co(doc.name)  # giá trị đã khai có thể vừa đổi
	_nap_lai(doc)


def _ghi_lua_chon(doc, cac_buoc: list[Buoc]) -> None:
	"""Lựa chọn của người tạo; người tạo cũng là người duyệt thì đó là kết luận luôn (T02)."""
	ghi_phan_loai(
		doc.name,
		lua_chon=lua_chon(doc),
		ket_luan=PL_KHONG_PHAI if any(buoc.ma == "T02" for buoc in cac_buoc) else None,
		nhom=doc.get("tbyt_nhom"),
		may_chu=doc.get("tbyt_may_chu"),
		ly_do=cstr(doc.get("tbyt_ly_do")).strip() or None,
	)


def _da_co_truong(doc) -> bool:
	"""Site đã có code mới nhưng chưa migrate xong thì chưa có trường nào để kiểm soát."""
	return doc.meta.has_field("tbyt_trang_thai")


def _chuan_bi_ban_moi(doc) -> None:
	"""Đặt lại trường hệ thống, bỏ giá trị gửi vào; ghi lại mặt hàng dùng để mua, để bán hay không."""
	if not doc.get("tbyt_lua_chon"):
		# Đường ghi cũ qua API chỉ biết ô `la_thiet_bi_y_te`.
		doc.tbyt_lua_chon = CHON_CO if cint(doc.get("la_thiet_bi_y_te")) else CHON_CHUA_RO
	for truong in TRUONG_HE_THONG:
		doc.set(truong, 0 if doc.meta.get_field(truong).fieldtype == "Check" else None)
	for co in CAC_CO.values():
		if _chep_tu_mau(doc, co.truong):
			# Cờ của hàng mẫu đang tắt theo trạng thái của mẫu, không phải do khai.
			da_khai = frappe.db.get_value("Item", doc.variant_of, co.da_khai)
		else:
			da_khai = doc.get(co.truong)
		doc.set(co.da_khai, int(_bat(doc.get(co.da_khai)) and _bat(da_khai)))


def _bat(gia_tri) -> bool:
	"""Ô mua, bán để trống là bật, như mặc định của trường."""
	return gia_tri is None or bool(cint(gia_tri))


def _giu_truong_he_thong(truoc, doc) -> None:
	"""Chặn người dùng tự đổi trường hệ thống; giá trị giống DB thì cho qua."""
	giu = list(TRUONG_HE_THONG)
	if (truoc.get("tbyt_trang_thai") or TT_CHUA_PHAN_LOAI) != TT_CHUA_PHAN_LOAI:
		giu.append("tbyt_lua_chon")
	if dang_kiem_soat():
		giu.extend(TRUONG_CO)

	tu_doi = []
	for truong in giu:
		if not _khac(truoc, doc, truong):
			continue
		if _chep_tu_mau(doc, truong):
			doc.set(truong, truoc.get(truong))
		else:
			tu_doi.append(_(doc.meta.get_label(truong)))
	if tu_doi:
		frappe.throw(
			_("These fields are set by the system and cannot be edited directly: {0}").format(
				", ".join(tu_doi)
			)
		)


def _chep_tu_mau(doc, truong: str) -> bool:
	"""ERPNext chép cờ của hàng mẫu sang biến thể khi tạo biến thể và mỗi khi lưu hàng mẫu.

	Khi đang kiểm soát, cờ đó là kết quả tính cho hàng mẫu, không phải cho biến thể.
	"""
	return bool(
		doc.get("variant_of")
		and truong in TRUONG_CO
		and dang_kiem_soat()
		and cint(doc.get(truong)) == cint(frappe.db.get_value("Item", doc.variant_of, truong))
	)


def _nap_lai(doc) -> None:
	"""Đưa các trường vừa ghi thẳng DB về `doc`: client nhận đúng giá trị và lưu tiếp được ngay."""
	doc.update(
		frappe.db.get_value(
			"Item", doc.name, [*TRUONG_HE_THONG, *TRUONG_CO, "modified", "modified_by"], as_dict=True
		)
	)


# --- Mã hãng mặc định: ERPNext ghi thẳng lên Item từ Item Manufacturer, không qua `khi_luu` ---


def nho_ma_hang(doc, method=None) -> None:
	"""`before_validate` của Item Manufacturer: nhớ mã hãng đang có trên Item.

	Phải sớm như vậy vì `validate` của ERPNext đã ghi mã mới. Dòng có thể vừa chuyển sang mặt hàng
	khác nên nhớ cả mặt hàng cũ.
	"""
	truoc = doc.get_doc_before_save()
	mat_hang = {doc.item_code, truoc.item_code if truoc else None} - {None, ""}
	doc.flags.tbyt_ma_hang_cu = {
		ten: frappe.db.get_value("Item", ten, "default_manufacturer_part_no") for ten in sorted(mat_hang)
	}


def xet_ma_hang(doc, method=None) -> None:
	"""`on_update` của Item Manufacturer."""
	for ten, ma_cu in (doc.flags.pop("tbyt_ma_hang_cu", None) or {}).items():
		_xet_sau_khi_ghi_thang(ten, default_manufacturer_part_no=ma_cu)


def xet_ma_hang_khi_xoa(doc, method=None) -> None:
	"""`on_trash` của Item Manufacturer: ERPNext vừa xoá trắng mã trên Item nếu đây là dòng mặc định.

	Không có móc nào chạy trước lúc xoá trắng nên mã cũ lấy từ chính dòng này. Dữ liệu lệch từ trước
	(dòng mặc định mà Item vốn trống mã) vì thế cũng bị coi là vừa đổi: thà tra lại còn hơn bỏ sót.
	"""
	if not cint(doc.is_default):
		return
	if frappe.db.get_value("Item", doc.item_code, "default_manufacturer_part_no"):
		return
	_xet_sau_khi_ghi_thang(doc.item_code, default_manufacturer_part_no=doc.manufacturer_part_no)


def _xet_sau_khi_ghi_thang(item_code: str, **gia_tri_cu) -> None:
	"""Áp bảng luật của `khi_luu` cho mặt hàng có trường then chốt vừa bị ghi thẳng DB."""
	if not frappe.db.exists("Item", item_code):
		return
	item = frappe.get_doc("Item", item_code)
	if not _da_co_truong(item):
		return
	truoc = {**item.as_dict(), **gia_tri_cu}
	doi = {truong for truong in gia_tri_cu if _khac(truoc, item, truong)}
	if not doi:
		return
	huy_ket_luan_dang_cho(item_code)
	buoc = _buoc_khi_sua(truoc, item, doi)
	if buoc:
		chuyen(item_code, **buoc._asdict())


# --- Gộp mã: Frappe kéo cờ tay, kết luận đối chiếu của mã cũ sang mã đích ---


def truoc_khi_gop(doc, method=None, old=None, new=None, merge=False) -> None:
	"""`before_rename` của Item: không để cờ tay, kết luận của mã cũ có tác dụng trên mã đích.

	Cờ tay hiện hành là dòng mới nhất, nên dòng Bật hoặc Bỏ của mã này sẽ mở mua bán cho mã kia mà
	không ai duyệt. Hai mã đều không còn cờ hiệu lực thì gộp xong dòng mới nhất cũng vô hiệu.
	"""
	if not merge or not _da_co_truong(doc):
		return
	for ten in sorted({old, new}):
		_khoa_va_doc_trang_thai(ten)  # đặt cờ tay cũng khoá Item: không ai chen vào giữa được
	con_co_tay = [ten for ten in (old, new) if any(co_tay_hien_hanh(ten, co) for co in CAC_CO)]
	if con_co_tay:
		frappe.throw(
			_(
				"Cannot merge: {0} still has a manual buying or selling flag in effect. A medical device approver must remove it first."
			).format(", ".join(escape_html(ten) for ten in con_co_tay)),
			title=_("Cannot Merge"),
		)
	huy_ket_luan_dang_cho(old)


def sau_khi_gop(doc, method=None, old=None, new=None, merge=False) -> None:
	"""`after_rename` của Item: cờ mua bán của mã đích theo trạng thái của chính nó."""
	if merge and _da_co_truong(doc):
		ghi_co(new)
