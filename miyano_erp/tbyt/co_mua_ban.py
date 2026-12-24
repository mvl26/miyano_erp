# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Cờ mua, cờ bán của mặt hàng: tính theo trạng thái kiểm soát và cờ tay của người duyệt (FR-13)."""

from collections import defaultdict
from collections.abc import Iterator
from datetime import date
from typing import NamedTuple

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_months, cint, getdate, now, today

from miyano_erp.tbyt.cai_dat import dang_kiem_soat, kich_hoat, kiem_nguoi_duyet
from miyano_erp.tbyt.constants import (
	AUTH_STATUS_REVOKED,
	CHON_CHUA_RO,
	TH_TON_TRUOC_2022,
	TRANG_THAI_CHO_PHEP,
)
from miyano_erp.tbyt.phien import bao_phien_khac_vua_doi

BAT = "Bật"
TAT = "Tắt"
BO = "Bỏ"

SO_THANG_TOI_DA = 12

SO_LAN_CHAY_DEM = 3
XUNG_DOT = (frappe.QueryDeadlockError, frappe.QueryTimeoutError)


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
	return _xet(item, khai_bao, co_tay, bool(co_tay) and so_bi_thu_hoi(item))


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
	return dong[0] if dong and _con_hieu_luc(dong[0], ngay) else None


# --- Mọi mặt hàng: Ngày chạy và job đêm ---


def tac_vu_hang_dem() -> None:
	"""Job đêm: kích hoạt nếu đến Ngày chạy, không thì tính lại cờ mọi mặt hàng (cờ tay hết hạn, cờ lệch).

	Chỉ gọi từ scheduler, vốn không tự chạy lại job hỏng: gặp deadlock hoặc chờ khoá quá giờ thì
	rollback cả giao dịch rồi chạy lại. Thư của lần hỏng mất theo rollback nên không gửi lặp.
	"""
	for lan in range(1, SO_LAN_CHAY_DEM + 1):
		try:
			if not kich_hoat() and dang_kiem_soat():
				ghi_co_moi_mat_hang()
			break
		except Exception as loi:
			if isinstance(loi, XUNG_DOT) and lan < SO_LAN_CHAY_DEM:
				frappe.db.rollback()
				continue
			# Scheduler sẽ rollback: việc phải xếp ngay, chờ commit là mất.
			_xep_viec_xoa_ho_so_cu(sau_commit=False)
			_xep_viec_bao_hong(str(loi), frappe.get_traceback())
			raise
	_xep_viec_xoa_ho_so_cu()


def _xep_viec_bao_hong(ly_do: str, chi_tiet: str) -> None:
	try:
		frappe.enqueue(
			"miyano_erp.tbyt.thu_ngay_chay.bao_job_dem_hong", queue="short", ly_do=ly_do, chi_tiet=chi_tiet
		)
	except Exception:
		# Không che lỗi gốc sắp được ném. Error Log sẽ mất theo rollback nên ghi ra tệp log.
		frappe.logger("tbyt").exception("TBYT: không xếp được việc báo tác vụ đêm hỏng")


def _xep_viec_xoa_ho_so_cu(sau_commit: bool = True) -> None:
	"""Xoá ZIP hồ sơ truy vết quá hạn ở tác vụ riêng: việc đó hỏng không mất phần tính cờ."""
	try:
		frappe.enqueue(
			"miyano_erp.tbyt.xuat_ho_so.xoa_file_cu", queue="long", enqueue_after_commit=sau_commit
		)
	except Exception:
		frappe.log_error(title="TBYT: không xếp được việc xoá hồ sơ truy vết cũ")


def ghi_co_moi_mat_hang() -> None:
	"""`ghi_co` cho mọi mặt hàng, bằng vài câu lệnh. Người gọi bảo đảm kiểm soát đang bật."""
	lech = [item.name for item, moi in _tinh_nhieu() if _lech(item, moi)]
	if not lech:
		return
	# Khoá rồi tính lại: mặt hàng có thể vừa được duyệt sau lần đọc đầu.
	theo_co = defaultdict(list)
	for item, moi in _tinh_nhieu(lech):
		if _lech(item, moi):
			theo_co[tuple(moi.items())].append(item.name)
	for co, ten in theo_co.items():
		frappe.db.set_value("Item", {"name": ["in", ten]}, dict(co))


def chep_co_vao_da_khai() -> None:
	"""Lúc kích hoạt: cờ hiện có là giá trị người dùng đã khai; ô lựa chọn trống là "Chưa rõ"."""
	khoa_so_cua()  # `ghi_co_moi_mat_hang` ngay sau đó cần, mà ở đây đã bắt đầu khoá Item
	_chep_cot({co.da_khai: co.truong for co in CAC_CO.values()})
	item = frappe.qb.DocType("Item")
	_cap_nhat_item(
		frappe.qb.update(item)
		.set(item.tbyt_lua_chon, CHON_CHUA_RO)
		.where(item.tbyt_lua_chon.isnull() | (item.tbyt_lua_chon == ""))
	)


def tra_co_ve_da_khai() -> None:
	_chep_cot({co.truong: co.da_khai for co in CAC_CO.values()})


def mat_hang_bi_tat() -> dict[str, list[str]]:
	"""Mặt hàng đang dùng mà kiểm soát tắt (hoặc sẽ tắt, khi chưa kích hoạt) cờ mua, cờ bán."""
	# Chưa kích hoạt thì cờ đang có chính là giá trị sẽ được chép làm giá trị đã khai.
	theo_co = not dang_kiem_soat()
	bi_tat = {co: [] for co in CAC_CO}
	for item, moi in _tinh_nhieu(da_khai_theo_co=theo_co):
		if item.disabled:
			continue
		for co, khai_bao in CAC_CO.items():
			if cint(item[khai_bao.da_khai]) and not moi[khai_bao.truong]:
				bi_tat[co].append(item.name)
	return bi_tat


class Chan(NamedTuple):
	"""Vì sao kiểm soát không cho mua, hoặc bán. Cả hai trống: vì trạng thái kiểm soát."""

	tat_den: date | None  # cờ tay Tắt còn hạn đến ngày này
	bi_thu_hoi: bool


def kiem_soat_chan(ngay=None) -> dict[str, dict[str, Chan | None]]:
	"""`{mã: {"mua": …, "ban": …}}` vào `ngay`: None là được phép, không thì `Chan`.

	Không xét người dùng khai mặt hàng có mua, có bán hay không: việc đó không do kiểm soát.
	"""
	return {
		item.name: {
			co: None if moi[khai_bao.truong] else Chan(item.tat_den.get(co), item.bi_thu_hoi)
			for co, khai_bao in CAC_CO.items()
		}
		for item, moi in _tinh_nhieu(bo_qua_da_khai=True, ngay=ngay)
	}


def khoa_so_cua(mat_hang: list[str] | None = None) -> dict[str, str]:
	"""Khoá các bản ghi số lưu hành của `mat_hang` (trống: mọi mặt hàng), trả {bản ghi số: trạng thái}.

	Phải gọi TRƯỚC khi khoá Item: lưu bản ghi số khoá số rồi mới tới các mặt hàng dùng nó
	(`trang_thai.tam_ngung_theo_so`), khoá ngược lại là deadlock. Số vừa bị phiên khác đổi sau khi
	phiên này đọc thì MariaDB báo `QueryDeadlockError`.

	Danh sách lớn (hoặc mọi mặt hàng) thì MariaDB khoá gần như cả bảng số: tới khi commit, phiên khác
	không sửa được số nào và cũng không thêm được số mới.
	"""
	loc = {"so_luu_hanh": ["is", "set"]}
	if mat_hang is not None:
		loc["name"] = ["in", mat_hang]
	so = frappe.get_all("Item", loc, pluck="so_luu_hanh", distinct=True, order_by=None)
	if not so:
		return {}
	return dict(
		frappe.db.get_values(
			"TBYT Marketing Authorization",
			{"name": ["in", so]},
			["name", "trang_thai"],
			order_by="name",
			for_update=True,
		)
	)


def _tinh_nhieu(
	ten: list[str] | None = None, *, da_khai_theo_co: bool = False, bo_qua_da_khai: bool = False, ngay=None
) -> Iterator[tuple[frappe._dict, dict]]:
	"""(mặt hàng, cờ phải có vào `ngay`) của mọi mặt hàng, hoặc của `ten` và khoá mọi dòng đã đọc.

	Cùng luật `_xet` với `duoc_phep`, chỉ khác là đọc dữ liệu một lần cho cả loạt. `ngay` mặc định hôm
	nay; `bo_qua_da_khai` coi mọi mặt hàng như được khai có mua, có bán. Mặt hàng có thêm `bi_thu_hoi`
	và `tat_den` (`{"mua" | "ban": hạn của cờ tay Tắt}`).
	"""
	khoa = ten is not None
	if khoa:
		thu_hoi = {so for so, trang_thai in khoa_so_cua(ten).items() if trang_thai == AUTH_STATUS_REVOKED}
	else:
		thu_hoi = set(
			frappe.get_all("TBYT Marketing Authorization", {"trang_thai": AUTH_STATUS_REVOKED}, pluck="name")
		)
	co_tay = {}
	mat_hang = frappe.db.get_values(
		"Item",
		{"name": ["in", ten]} if khoa else {},
		(*TRUONG_ITEM, "disabled"),
		as_dict=True,
		for_update=khoa,
	)
	for dong in frappe.db.get_values(
		"TBYT Manual Flag",
		{"mat_hang": ["in", ten]} if khoa else {},
		("mat_hang", "co", "hanh_dong", "ngay_het_han"),
		order_by="creation asc",
		as_dict=True,
		for_update=khoa,
	):
		co_tay[dong.mat_hang, dong.co] = dong  # dòng mới nhất thắng

	for item in mat_hang:
		moi = {}
		item.bi_thu_hoi = item.so_luu_hanh in thu_hoi
		item.tat_den = {}
		for co, khai_bao in CAC_CO.items():
			if da_khai_theo_co:
				item[khai_bao.da_khai] = item[khai_bao.truong]
			elif bo_qua_da_khai:
				item[khai_bao.da_khai] = 1
			dong = co_tay.get((item.name, khai_bao.luu))
			if dong and not _con_hieu_luc(dong, ngay):
				dong = None
			if dong and dong.hanh_dong == TAT:
				item.tat_den[co] = dong.ngay_het_han
			moi[khai_bao.truong] = cint(_xet(item, khai_bao, dong, item.bi_thu_hoi))
		yield item, moi


def _lech(item: dict, moi: dict) -> bool:
	return any(cint(item[truong]) != gia_tri for truong, gia_tri in moi.items())


def _chep_cot(cac_cot: dict[str, str]) -> None:
	"""Chép cột sang cột (`{đích: nguồn}`) trên mọi mặt hàng có giá trị khác nhau."""
	item = frappe.qb.DocType("Item")
	lenh = frappe.qb.update(item)
	khac = None
	for dich, nguon in cac_cot.items():
		lenh = lenh.set(item[dich], item[nguon])
		dieu_kien = item[dich] != item[nguon]
		khac = dieu_kien if khac is None else khac | dieu_kien
	_cap_nhat_item(lenh.where(khac))


def _cap_nhat_item(lenh) -> None:
	# Có đổi `modified`, cùng lý do với `ghi_co`.
	item = frappe.qb.DocType("Item")
	lenh.set(item.modified, now()).set(item.modified_by, frappe.session.user).run()
	frappe.clear_document_cache("Item")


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

	# Khoá số: số vừa bị thu hồi ở phiên khác thì cờ Bật không được tính theo trạng thái cũ.
	# Khoá dòng Item: hai người cùng đặt cờ một mặt hàng thì lần lượt, dòng sau là dòng hiện hành.
	with bao_phien_khac_vua_doi():
		khoa_so_cua([item_code])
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


def _xet(item: dict, khai_bao: Co, co_tay: dict | None, bi_thu_hoi: bool) -> bool:
	"""Luật cờ mua bán. `co_tay` là dòng còn hiệu lực, hoặc None."""
	if co_tay and co_tay.hanh_dong == TAT:
		return False
	if co_tay and not bi_thu_hoi:
		return True
	return item.get("tbyt_trang_thai") in TRANG_THAI_CHO_PHEP and bool(cint(item.get(khai_bao.da_khai)))


def _con_hieu_luc(dong: dict, ngay=None) -> bool:
	"""Dòng cờ tay này còn là cờ tay không: Bật hoặc Tắt, chưa qua ngày hết hạn."""
	return bool(
		dong.hanh_dong in (BAT, TAT) and dong.ngay_het_han and getdate(ngay) <= getdate(dong.ngay_het_han)
	)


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


def so_bi_thu_hoi(item: dict) -> bool:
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
