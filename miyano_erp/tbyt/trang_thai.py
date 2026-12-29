# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Trạng thái kiểm soát của mặt hàng (SRS mục 3, FR-01, FR-10).

Trạng thái chỉ đổi qua `chuyen`, nơi duy nhất ghi lịch sử và tính lại cờ mua bán.

Lưu mặt hàng đi qua hai móc: `khi_luu` (cuối `validate`) chặn người dùng tự đổi trường hệ thống và
xét bảng luật xem phải chuyển gì; `sau_khi_luu` (đầu `on_update`, trước khi mặt hàng có thể đổi mã)
mới ghi, vì lúc đó bản ghi đã nằm trong DB và đã bị khoá.

Sửa bản ghi số lưu hành đi qua `khi_so_luu_hanh_doi`, chạm mọi mặt hàng dùng chung số đó.
"""

from typing import NamedTuple

import frappe
from frappe import _
from frappe.utils import cint, cstr, escape_html, formatdate, getdate, now_datetime
from rq.timeouts import JobTimeoutException

from miyano_erp.tbyt import cau_ly_do, refresh
from miyano_erp.tbyt.cai_dat import dang_kiem_soat, la_nguoi_duyet
from miyano_erp.tbyt.co_mua_ban import BAT, BO, CAC_CO, co_tay_hien_hanh, ghi_co
from miyano_erp.tbyt.constants import (
	AUTH_STATUS_EXPIRED,
	AUTH_STATUS_REVOKED,
	CHON_CHUA_RO,
	CHON_CO,
	CHON_KHONG,
	KET_LUAN_DUYET_DUOC,
	PL_KHONG_PHAI,
	QD_DA_HUY,
	TT_CHO_NCC,
	TT_CHO_TRA,
	TT_CHUA_PHAN_LOAI,
	TT_DU_DIEU_KIEN,
	TT_KHONG_PHAI,
	TT_TAM_NGUNG,
)
from miyano_erp.tbyt.phien import PhienKhacVuaDoi
from miyano_erp.tbyt.so_luu_hanh import co_so, so_de_so_sanh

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
# Người tạo chọn được, trống thì lấy của nhóm hàng; sau đó chỉ người duyệt đổi.
NHOM_NHAP_HANG = "tbyt_nhom_nhap_hang"

# Mã chuyển khi số lưu hành của mặt hàng đổi; trạng thái khác là T10.
MA_KHI_DOI_SO = {TT_CHO_NCC: "T08", TT_TAM_NGUNG: "T13"}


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
	hien_tai = khoa_va_doc_trang_thai(item_code)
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
	# Lần chuyển ghi thẳng cờ TBYT, nhóm, không lưu form: tính lại chỉ báo chứng từ sau khi commit.
	refresh.xep_lam_moi([item_code])
	_cap_nhat_yeu_cau_ncc(item_code, ma, den, ly_do)
	_bao_email(item_code, ma, hien_tai, den, ly_do)
	if den == TT_CHO_TRA:
		_xep_tra(item_code)


def _xep_tra(item_code: str) -> None:
	"""Tra VIMDA ngay sau khi giao dịch này commit, không chờ lượt mỗi giờ."""
	from miyano_erp.tbyt.tac_vu_vimda import xep_tra_ngay

	xep_tra_ngay(frappe.db.get_value("Item", item_code, "so_luu_hanh"))


def _cap_nhat_yeu_cau_ncc(item_code: str, ma: str, den: str, ly_do: str | None) -> None:
	"""Việc kèm theo của lần chuyển: hỏng thì có Error Log, trạng thái và cờ mua bán vẫn đổi."""
	from miyano_erp.tbyt import yeu_cau_ncc

	if ma in yeu_cau_ncc.MA_LIEN_QUAN:
		lam_rieng(
			f"TBYT: không cập nhật được Yêu cầu NCC của {item_code}",
			yeu_cau_ncc.khi_chuyen,
			item_code,
			ma,
			den,
			ly_do,
		)


def _bao_email(item_code: str, ma: str, tu: str, den: str, ly_do: str | None) -> None:
	"""Thư báo ngay (T09, T12), sau khi có nháp Yêu cầu NCC để nhắc tới. Hỏng thì chỉ mất thư, có Error Log."""
	from miyano_erp.tbyt import thu_su_kien

	if ma in thu_su_kien.MA_GUI_NGAY:
		lam_rieng(
			f"TBYT: không gửi được email {ma} của {item_code}",
			thu_su_kien.khi_chuyen,
			item_code,
			ma,
			tu,
			den,
			ly_do,
		)


def khoa_va_doc_trang_thai(item_code: str) -> str:
	"""Khoá dòng Item đến hết giao dịch rồi trả trạng thái, `MOI` nếu chưa có."""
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
		truong["tbyt_chi_bao_chung_tu"] = None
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


def huy_ket_luan_dang_cho(item_code: str, **loc) -> None:
	"""Huỷ các kết luận đối chiếu chưa ai quyết của mặt hàng; `loc` là điều kiện lọc thêm."""
	for ten in frappe.get_all(
		"TBYT VIMDA Check", {"mat_hang": item_code, "quyet_dinh": ("is", "not set"), **loc}, pluck="name"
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
	ma = MA_KHI_DOI_SO.get(hien_tai, "T10") if "so_luu_hanh" in doi else "T10"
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
	# Hãng không phải trường then chốt: mặt hàng đã duyệt giữ nguyên, chỉ mặt hàng đang chờ mới so lại.
	doi_hang = doc.get("tbyt_trang_thai") == TT_CHO_TRA and _khac(truoc, doc, "default_item_manufacturer")
	doc.flags.tbyt_huy_ket_luan = bool(doi) or doi_hang
	doc.flags.tbyt_vua_chon = _khac(truoc, doc, "tbyt_lua_chon")
	buoc = _buoc_khi_sua(truoc, doc, doi)
	if buoc:
		doc.flags.tbyt_cac_buoc = [buoc]


def sau_khi_luu(doc, method=None) -> None:
	"""Đầu `on_update`: ghi các bước `khi_luu` đã xét, rồi đưa kết quả về bản trong bộ nhớ."""
	if not _da_co_truong(doc):
		return
	cac_buoc = doc.flags.pop("tbyt_cac_buoc", None) or []
	tra_lai = doc.flags.pop("tbyt_huy_ket_luan", False)
	if tra_lai:
		huy_ket_luan_dang_cho(doc.name)
	if doc.flags.pop("tbyt_vua_chon", False):
		_ghi_lua_chon(doc, cac_buoc)
	for buoc in cac_buoc:
		chuyen(doc.name, **buoc._asdict())
	if not cac_buoc:
		ghi_co(doc.name)  # giá trị đã khai có thể vừa đổi
		# Đang chờ tra mà sửa trường then chốt thì tra lại; vừa điền nhóm thì kết luận đang chờ có thể đủ.
		if doc.get("tbyt_trang_thai") == TT_CHO_TRA and (tra_lai or _vua_dien_nhom(doc)):
			_xep_tra(doc.name)
	_nap_lai(doc)


def _vua_dien_nhom(doc) -> bool:
	truoc = doc.get_doc_before_save()
	return bool(truoc) and any(_khac(truoc, doc, truong) for truong in ("tbyt_nhom", "tbyt_may_chu"))


def _ghi_lua_chon(doc, cac_buoc: list[Buoc]) -> None:
	"""Lựa chọn của người tạo; người tạo cũng là người duyệt thì đó là kết luận luôn (T02).

	Khi sửa mặt hàng, nhóm, máy chủ, lý do có sẵn có thể do người duyệt đặt: chỉ ghi thứ vừa đổi.
	"""
	truoc = doc.get_doc_before_save()

	def vua_dat(truong: str) -> str | None:
		return cstr(doc.get(truong)).strip() or None if not truoc or _khac(truoc, doc, truong) else None

	ghi_phan_loai(
		doc.name,
		lua_chon=lua_chon(doc),
		ket_luan=PL_KHONG_PHAI if any(buoc.ma == "T02" for buoc in cac_buoc) else None,
		nhom=vua_dat("tbyt_nhom"),
		may_chu=vua_dat("tbyt_may_chu"),
		ly_do=vua_dat("tbyt_ly_do"),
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
	if not doc.get(NHOM_NHAP_HANG):
		doc.set(NHOM_NHAP_HANG, frappe.db.get_value("Item Group", doc.item_group, NHOM_NHAP_HANG))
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
	if _khac(truoc, doc, NHOM_NHAP_HANG):
		frappe.throw(
			_(
				"The Receipt Check Group can only be changed by a medical device approver, with the button Change Receipt Check Group under Medical Device Approval."
			)
		)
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
	elif item.tbyt_trang_thai == TT_CHO_TRA:
		_xep_tra(item_code)


# --- Gộp mã: Frappe kéo cờ tay, kết luận đối chiếu của mã cũ sang mã đích ---


def truoc_khi_gop(doc, method=None, old=None, new=None, merge=False) -> None:
	"""`before_rename` của Item: không để cờ tay, kết luận của mã cũ có tác dụng trên mã đích.

	Cờ tay hiện hành là dòng mới nhất, nên dòng Bật hoặc Bỏ của mã này sẽ mở mua bán cho mã kia mà
	không ai duyệt. Hai mã đều không còn cờ hiệu lực thì gộp xong dòng mới nhất cũng vô hiệu.
	"""
	if not merge or not _da_co_truong(doc):
		return
	for ten in sorted({old, new}):
		khoa_va_doc_trang_thai(ten)  # đặt cờ tay cũng khoá Item: không ai chen vào giữa được
	con_co_tay = [ten for ten in (old, new) if any(co_tay_hien_hanh(ten, co) for co in CAC_CO)]
	if con_co_tay:
		frappe.throw(
			_(
				"Cannot merge: {0} still has a manual buying or selling flag in effect. A medical device approver must remove it first."
			).format(", ".join(escape_html(ten) for ten in con_co_tay)),
			title=_("Cannot Merge"),
		)
	huy_ket_luan_dang_cho(old)
	from miyano_erp.tbyt import yeu_cau_ncc

	yeu_cau_ncc.gop_nhap(old, new)


def sau_khi_gop(doc, method=None, old=None, new=None, merge=False) -> None:
	"""`after_rename` của Item: cờ mua bán của mã đích theo trạng thái của chính nó."""
	if merge and _da_co_truong(doc):
		ghi_co(new)


# --- Bản ghi số lưu hành đổi ---


def khi_so_luu_hanh_doi(doc, method=None) -> None:
	"""`on_update` của TBYT Marketing Authorization.

	- Số mất hiệu lực, bị thu hồi: T09 cho mọi mặt hàng Đủ điều kiện dùng số này.
	- Đổi chính số lưu hành: như khi mặt hàng đổi số (T08, T10, T13), huỷ kết luận đang chờ.
	- Đổi chủ sở hữu: chủ sai làm kết luận thành Không khớp, nên mặt hàng Chờ tra, Chờ NCC được tra lại.

	Duyệt đối chiếu ghi "Còn hiệu lực", phân loại, ngày cấp nên không rơi vào trường hợp nào.
	"""
	truoc = doc.get_doc_before_save()
	if not truoc or not frappe.get_meta("Item").has_field("tbyt_trang_thai"):
		return
	if doc.trang_thai != truoc.trang_thai and doc.trang_thai in (AUTH_STATUS_EXPIRED, AUTH_STATUS_REVOKED):
		tam_ngung_theo_so(doc.name, doc.trang_thai, doc.flags.tbyt_tac_vu)
	if so_de_so_sanh(truoc.so_luu_hanh) != so_de_so_sanh(doc.so_luu_hanh):
		_doi_so_cua_mat_hang(doc.name, f"{truoc.so_luu_hanh or '-'} → {doc.so_luu_hanh or '-'}")
	elif cstr(truoc.chu_so_huu) != cstr(doc.chu_so_huu):
		ly_do = cau_ly_do.DOI_CHU.format(truoc.chu_so_huu or "-", doc.chu_so_huu or "-")
		_doi_so_cua_mat_hang(doc.name, ly_do, chi_tu=(TT_CHO_TRA, TT_CHO_NCC))


def tam_ngung_theo_so(
	so: str, trang_thai_so: str, tac_vu: str | None = None, chi_mat_hang: list[str] | None = None
) -> None:
	"""T09 cho mọi mặt hàng Đủ điều kiện dùng bản ghi số `so`; bị thu hồi thì bỏ cả cờ tay đang Bật.

	Mặt hàng nào không chuyển được theo đường thường vẫn bị chặn mua bán, có Error Log và thông báo;
	các mặt hàng khác không bị ảnh hưởng. Chạy lại không sao. `chi_mat_hang` giới hạn các mặt hàng.
	"""
	from miyano_erp.tbyt.doi_chieu import TAC_VU_HET_HAN

	co_loi = []
	so_hien_thi, het_han = frappe.db.get_value(
		"TBYT Marketing Authorization", so, ["so_luu_hanh", "ngay_het_han"]
	) or (None, None)
	ly_do = cau_ly_do.SO_MAT_HIEU_LUC.format(so_hien_thi or so, trang_thai_so)
	if tac_vu == TAC_VU_HET_HAN and het_han:
		han = formatdate(het_han, "dd/MM/yyyy")
		ly_do = cau_ly_do.SO_HET_HAN.format(so_hien_thi or so, trang_thai_so, han)
	thu_hoi = trang_thai_so == AUTH_STATUS_REVOKED
	for item in _khoa_mat_hang_cung_so(so):
		if chi_mat_hang is not None and item.name not in chi_mat_hang:
			continue
		if not lam_rieng(
			f"TBYT: tạm ngưng {item.name} không theo đường thường",
			_mat_hieu_luc,
			item,
			thu_hoi,
			ly_do,
			tac_vu,
		):
			_mat_hieu_luc_du_phong(item, thu_hoi, ly_do, tac_vu)
			co_loi.append(item.name)
	if co_loi:
		frappe.msgprint(
			_("Buying and selling were blocked for these items, but with errors: {0}. See Error Log.").format(
				", ".join(escape_html(ten) for ten in co_loi)
			),
			indicator="red",
		)


def lam_rieng(tieu_de_loi: str, ham, *args) -> bool:
	"""Chạy `ham` trong savepoint riêng; hỏng thì bỏ phần nó đã ghi, ghi Error Log và trả False.

	Xung đột với phiên khác vẫn ném tiếp: cả giao dịch đã mất, người gọi phải làm lại. Tác vụ nền hết giờ
	cũng vậy: phải dừng cả tác vụ. Error Log không kèm biến cục bộ, trong đó có thể có dữ liệu cá nhân.
	"""
	diem = f"tbyt_{frappe.generate_hash(length=8)}"  # lồng nhau được
	so_thong_bao = len(frappe.local.message_log)
	frappe.db.savepoint(diem)
	try:
		ham(*args)
	except (frappe.QueryDeadlockError, PhienKhacVuaDoi, JobTimeoutException):
		raise
	except Exception:
		frappe.db.rollback(save_point=diem)
		# Lỗi đã được xử lý: bỏ hộp thoại mà frappe.throw xếp sẵn.
		del frappe.local.message_log[so_thong_bao:]
		frappe.log_error(title=tieu_de_loi, message=frappe.get_traceback())
		return False
	frappe.db.release_savepoint(diem)
	return True


def _mat_hieu_luc(item: dict, thu_hoi: bool, ly_do: str, tac_vu: str | None) -> None:
	_huy_ket_luan_dat(item.name)
	da_bo = thu_hoi and _bo_co_tay_dang_bat(item.name, ly_do)
	if item.tbyt_trang_thai == TT_DU_DIEU_KIEN:
		chuyen(item.name, "T09", TT_TAM_NGUNG, tu=(TT_DU_DIEU_KIEN,), ly_do=ly_do, tac_vu=tac_vu)
	elif da_bo:
		ghi_co(item.name)


def _mat_hieu_luc_du_phong(item: dict, thu_hoi: bool, ly_do: str, tac_vu: str | None) -> None:
	"""Khi `_mat_hieu_luc` hỏng: chặn mua bán bằng cách ghi thẳng, rồi thử riêng từng việc còn lại."""
	_chan_mua_ban(item)
	if item.tbyt_trang_thai == TT_DU_DIEU_KIEN:
		lam_rieng(
			f"TBYT: không ghi được lịch sử T09 của {item.name}",
			_ghi_lich_su,
			item.name,
			TT_DU_DIEU_KIEN,
			TT_TAM_NGUNG,
			"T09",
			ly_do,
			tac_vu,
		)
		_cap_nhat_yeu_cau_ncc(item.name, "T09", TT_TAM_NGUNG, ly_do)
		_bao_email(item.name, "T09", TT_DU_DIEU_KIEN, TT_TAM_NGUNG, ly_do)
	if thu_hoi:
		lam_rieng(f"TBYT: không bỏ được cờ tay của {item.name}", _bo_co_tay_dang_bat, item.name, ly_do)
	lam_rieng(f"TBYT: không huỷ được kết luận đang chờ của {item.name}", _huy_ket_luan_dat, item.name)


def _huy_ket_luan_dat(item_code: str) -> None:
	"""Kết luận đạt đang chờ dựa trên lúc số còn hiệu lực: phải tra lại."""
	huy_ket_luan_dang_cho(item_code, ket_luan=("in", KET_LUAN_DUYET_DUOC))


def _bo_co_tay_dang_bat(item_code: str, ly_do: str) -> bool:
	"""Thêm dòng "Bỏ" để cờ Bật không sống lại khi số rời trạng thái thu hồi. Trả về có bỏ dòng nào không."""
	da_bo = False
	for co in CAC_CO.values():
		# Đọc có khoá: người duyệt có thể vừa bật cờ ở phiên khác mà không đổi dòng Item.
		dong = frappe.db.get_values(
			"TBYT Manual Flag",
			{"mat_hang": item_code, "co": co.luu},
			["hanh_dong", "ngay_het_han"],
			order_by="creation desc",
			limit=1,
			as_dict=True,
			for_update=True,
		)
		if not dong or dong[0].hanh_dong != BAT or getdate(dong[0].ngay_het_han) < getdate():
			continue
		frappe.get_doc(
			{
				"doctype": "TBYT Manual Flag",
				"mat_hang": item_code,
				"co": co.luu,
				"hanh_dong": BO,
				"ly_do": ly_do,
				"nguoi": frappe.session.user,
				"thoi_diem": now_datetime(),
			}
		).insert(ignore_permissions=True)
		da_bo = True
	return da_bo


def _chan_mua_ban(item: dict) -> None:
	"""Ghi thẳng Tạm ngưng và cờ 0. Job đêm tính lại cờ theo trạng thái và cờ tay."""
	gia_tri = dict.fromkeys(TRUONG_CO, 0) if dang_kiem_soat() else {}
	if item.tbyt_trang_thai == TT_DU_DIEU_KIEN:
		gia_tri.update({"tbyt_trang_thai": TT_TAM_NGUNG, **_truong_theo_trang_thai(TT_TAM_NGUNG)})
	if gia_tri:
		frappe.db.set_value("Item", item.name, gia_tri)


def _doi_so_cua_mat_hang(so: str, ly_do: str, chi_tu: tuple[str, ...] | None = None) -> None:
	"""Một mặt hàng lỗi thì cả lần sửa số bị từ chối: người sửa thấy lỗi, không mặt hàng nào đổi dở.

	`chi_tu`: chỉ các mặt hàng đang ở những trạng thái này.
	"""
	den = trang_thai_tbyt({"so_luu_hanh": so})
	for item in _khoa_mat_hang_cung_so(so):
		tu = item.tbyt_trang_thai or TT_CHUA_PHAN_LOAI
		if chi_tu and tu not in chi_tu:
			continue
		huy_ket_luan_dang_cho(item.name)
		if tu not in (TT_CHUA_PHAN_LOAI, TT_KHONG_PHAI, den):
			chuyen(item.name, MA_KHI_DOI_SO.get(tu, "T10"), den, tu=(tu,), ly_do=ly_do)
		elif tu == TT_CHO_TRA == den:
			_xep_tra(item.name)


def _khoa_mat_hang_cung_so(so: str) -> list[frappe._dict]:
	# Tìm trước rồi khoá theo tên: `so_luu_hanh` không có chỉ mục, khoá theo cột đó là khoá cả bảng Item.
	ten = frappe.get_all("Item", {"so_luu_hanh": so}, pluck="name")
	if not ten:
		return []
	try:
		return frappe.db.get_values(
			"Item",
			{"name": ("in", ten)},
			["name", "tbyt_trang_thai"],
			order_by="name",
			as_dict=True,
			for_update=True,
		)
	except frappe.QueryDeadlockError:
		frappe.throw(
			_(
				"An item using this marketing authorization has just been changed by someone else. Nothing was saved. Please reload and try again."
			),
			PhienKhacVuaDoi,
		)
