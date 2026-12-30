# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""TBYT Settings: đang kiểm soát hay chưa, ai là người duyệt; kích hoạt và tắt kiểm soát; mức sẵn sàng
cho Ngày chạy."""

import erpnext
import frappe
from frappe import _
from frappe.query_builder.functions import Coalesce, NullIf
from frappe.utils import add_months, cint, getdate, today

from miyano_erp.tbyt import core_patches
from miyano_erp.tbyt.constants import NHOM_NHAP_THIET_BI, TRANG_THAI_CHO_PHEP, TT_CHUA_PHAN_LOAI

CAI_DAT = "TBYT Settings"
VAI_TRO_DUYET = "Item Manager"

# Chu kỳ tra lại VIMDA khi ô trong TBYT Settings để trống, và mức thấp nhất được đặt.
SO_NGAY_TRA_LAI_MAC_DINH = 30
SO_NGAY_TRA_LAI_TOI_THIEU = 7

# Đơn đã duyệt ở các trạng thái này không còn chờ giao, nhận.
DON_DA_XONG = ("Closed", "Completed", "Delivered", "Cancelled")

# Nhóm ưu tiên phân loại trước Ngày chạy (SRS mục 10 điểm 2).
NHOM_DON_MO, NHOM_PHAT_SINH, NHOM_CON_LAI = "a", "b", "c"
CAC_NHOM_UU_TIEN = (NHOM_DON_MO, NHOM_PHAT_SINH, NHOM_CON_LAI)
SO_THANG_PHAT_SINH = 6
# Đơn đang mở nào cần cờ nào.
DON_THEO_CO = {"mua": "Purchase Order", "ban": "Sales Order"}


def dang_kiem_soat() -> bool:
	"""Kiểm soát đã kích hoạt chưa. Chưa thì không chặn, không cảnh báo, không đổi cờ mua bán."""
	return bool(cint(frappe.get_cached_doc(CAI_DAT).da_kich_hoat))


def so_ngay_tra_lai() -> int:
	"""Số ngày giữa hai lần tra lại VIMDA; quá chừng này mà chưa tra được thì cảnh báo.

	Ô trống, hoặc site chưa migrate nên chưa có ô, thì theo mặc định.
	"""
	so_ngay = cint(frappe.get_cached_doc(CAI_DAT).get("so_ngay_tra_lai"))
	return max(so_ngay, SO_NGAY_TRA_LAI_TOI_THIEU) if so_ngay else SO_NGAY_TRA_LAI_MAC_DINH


def la_nguoi_duyet(user: str | None = None) -> bool:
	"""Người duyệt phải có vai trò Item Manager VÀ có tên trong danh sách ở TBYT Settings.

	Administrator có mọi vai trò nhưng vẫn phải có tên: quyền duyệt là việc phân công người.
	"""
	user = user or frappe.session.user
	if user not in {dong.user for dong in frappe.get_cached_doc(CAI_DAT).nguoi_duyet}:
		return False
	return VAI_TRO_DUYET in frappe.get_roles(user)


def kiem_nguoi_duyet() -> None:
	if not la_nguoi_duyet():
		frappe.throw(
			_("Only a medical device approver listed in TBYT Settings can do this."),
			frappe.PermissionError,
		)


# --- Ngày chạy: kích hoạt và tắt ---


def doc_ngay_chay() -> tuple:
	"""(Ngày chạy, đã kích hoạt) đang có trong DB, khoá lại đến hết giao dịch.

	Lưu Settings và job đêm cùng đi qua khoá này: bên đến sau chờ rồi đọc kết quả của bên trước, hoặc
	bị DB báo deadlock; cả hai đều không kích hoạt lần thứ hai. Settings chưa lưu lần nào thì chưa có
	dòng để khoá, nhưng khi đó trong DB cũng chưa có Ngày chạy nên job đêm không làm gì.
	"""
	dong = dict(
		frappe.db.sql(
			"""select field, value from `tabSingles`
			where doctype = %s and field in ('ngay_chay', 'da_kich_hoat') for update""",
			CAI_DAT,
		)
	)
	ngay = dong.get("ngay_chay")
	return getdate(ngay) if ngay else None, bool(cint(dong.get("da_kich_hoat")))


def kiem_co_nguoi_duyet(users: list[str]) -> None:
	for user in users:
		if frappe.db.get_value("User", user, "enabled") and VAI_TRO_DUYET in frappe.get_roles(user):
			return
	frappe.throw(
		_("The Go-live Date needs at least one approver who is enabled and has the {0} role.").format(
			_(VAI_TRO_DUYET)
		)
	)


def kiem_ban_va() -> None:
	if not core_patches.da_va():
		frappe.throw(
			_(
				"The core patch for the medical device control does not match ERPNext {0}. The Go-live Date cannot be used until the app is updated."
			).format(erpnext.__version__)
		)


def kich_hoat() -> bool:
	"""Bật kiểm soát nếu đã đến Ngày chạy. Trả về True nếu chính lần gọi này kích hoạt.

	Đã kích hoạt rồi thì không làm gì: chép cờ sang giá trị đã khai lần nữa là chép cờ đã bị tắt.
	Không commit; hỏng ở bước nào thì người gọi rollback cả giao dịch. Riêng thư danh sách đơn hỏng thì
	chỉ ghi Error Log, trừ xung đột với phiên khác và job hết giờ: ném tiếp để làm lại cả lượt. Thư nằm cùng giao dịch với `da_kich_hoat`: mỗi lần kích hoạt gửi đúng một lượt.
	"""
	from miyano_erp.tbyt.co_mua_ban import chep_co_vao_da_khai, ghi_co_moi_mat_hang

	ngay_chay, da_kich_hoat = doc_ngay_chay()
	if da_kich_hoat or not ngay_chay or ngay_chay > getdate(today()):
		return False
	kiem_co_nguoi_duyet([dong.user for dong in frappe.get_doc(CAI_DAT).nguoi_duyet])
	kiem_ban_va()

	chep_co_vao_da_khai()
	# `modified` giữ nguyên để form vừa lưu còn lưu tiếp được; form cũ bị TBYTSettings.validate chặn.
	frappe.db.set_single_value(CAI_DAT, "da_kich_hoat", 1, update_modified=False)
	ghi_co_moi_mat_hang()
	_gui_thu_kich_hoat()
	return True


def _gui_thu_kich_hoat() -> None:
	"""`lam_rieng` coi chờ khoá quá giờ là lỗi thường; ở đây phải làm lại cả lượt, không thì mất thư."""
	from miyano_erp.tbyt.trang_thai import lam_rieng

	qua_gio = []

	def gui():
		try:
			gui_danh_sach_don(today())
		except frappe.QueryTimeoutError as loi:
			qua_gio.append(loi)

	lam_rieng("TBYT: không gửi được danh sách đơn đang mở lúc kích hoạt", gui)
	if qua_gio:
		raise qua_gio[0]


def gui_danh_sach_don(ngay) -> int:
	"""Gửi mỗi người phụ trách một thư: PO, SO đang mở có mặt hàng đang bị chặn. Trả về số thư đã xếp."""
	from miyano_erp.tbyt import thu_ngay_chay

	return thu_ngay_chay.gui_danh_sach_don(ngay)


def tat() -> None:
	"""Tắt kiểm soát, trả cờ mua bán về giá trị đã khai, kể cả mặt hàng đang có cờ tay.

	Xoá luôn Ngày chạy, nếu không job đêm sẽ kích hoạt lại.
	"""
	from miyano_erp.tbyt.co_mua_ban import tra_co_ve_da_khai

	ngay_chay, da_kich_hoat = doc_ngay_chay()
	if ngay_chay:
		frappe.db.set_single_value(CAI_DAT, "ngay_chay", None, update_modified=False)
	# Chưa kích hoạt thì giá trị đã khai chưa chép từ cờ, trả ngược lên là làm hỏng cờ.
	if da_kich_hoat:
		tra_co_ve_da_khai()
		frappe.db.set_single_value(CAI_DAT, "da_kich_hoat", 0, update_modified=False)


# --- Ảnh hưởng của Ngày chạy ---


@frappe.whitelist()
def anh_huong() -> dict:
	"""Số mặt hàng, và các PO, SO đang mở, bị kiểm soát tắt nếu chạy theo dữ liệu hôm nay.

	Có thể khác số chưa xong ở `san_sang`: xem docs/tbyt/LUU_Y_QUAN_TRONG.md, mục Bật, tắt kiểm soát.
	"""
	from miyano_erp.tbyt.co_mua_ban import mat_hang_bi_tat

	frappe.has_permission(CAI_DAT, "write", throw=True)
	bi_tat = mat_hang_bi_tat()
	return {
		"mat_hang": len({*bi_tat["mua"], *bi_tat["ban"]}),
		"don_mua": _don_mua_dang_mo(bi_tat["mua"]),
		"don_ban": _don_ban_dang_mo(bi_tat["ban"]),
	}


def don_dang_mo(mat_hang: list[str]) -> dict:
	"""PO, SO còn dòng chưa nhận, chưa giao đủ của các mặt hàng này; mỗi đơn một dòng.

	Gồm đơn nháp và đơn đã duyệt chưa đóng. Không kiểm quyền: người gọi lo.
	"""
	return {"don_mua": _don_mua_dang_mo(mat_hang), "don_ban": _don_ban_dang_mo(mat_hang)}


def _don_mua_dang_mo(mat_hang: list[str]) -> list[dict]:
	return _don_dang_mo("Purchase Order", mat_hang)


def _don_ban_dang_mo(mat_hang: list[str]) -> list[dict]:
	return _don_dang_mo("Sales Order", mat_hang)


def _don_dang_mo(loai: str, mat_hang: list[str]) -> list[dict]:
	if not mat_hang:
		return []
	truy_van, don, _dong = _truy_van_don_mo(loai, mat_hang)
	return _chon_don(truy_van, loai, don).run(as_dict=True)


def _truy_van_don_mo(loai: str, mat_hang: list[str] | None = None) -> tuple:
	"""(truy vấn chưa chọn cột, bảng đơn, bảng dòng) của các dòng đơn đang mở; None là mọi mặt hàng.

	Đang mở: đơn nháp, hoặc đơn đã duyệt chưa đóng mà dòng còn phải nhận, phải giao. SO bỏ qua phiếu
	giao (`skip_delivery_note`) không có số đã giao: dòng còn mở khi chưa xuất hoá đơn hết; dòng giá 0
	không có gì để xuất hoá đơn nên còn mở tới khi đơn xong.
	"""
	don = frappe.qb.DocType(loai)
	dong = frappe.qb.DocType(f"{loai} Item")
	if loai == "Purchase Order":
		con_lai = dong.received_qty < dong.qty
	else:
		bo_phieu_giao = Coalesce(don.skip_delivery_note, 0)
		con_lai = ((bo_phieu_giao == 0) & (dong.delivered_qty < dong.qty)) | (
			(bo_phieu_giao == 1) & ((dong.billed_amt < dong.amount) | (Coalesce(dong.amount, 0) == 0))
		)
	truy_van = (
		frappe.qb.from_(don)
		.join(dong)
		.on((dong.parent == don.name) & (dong.parenttype == loai))
		.where((don.docstatus == 0) | ((don.docstatus == 1) & don.status.notin(DON_DA_XONG) & con_lai))
	)
	if mat_hang is not None:
		truy_van = truy_van.where(dong.item_code.isin(list(mat_hang)))
	return truy_van, don, dong


def _chon_don(truy_van, loai: str, don):
	doi_tac = "supplier" if loai == "Purchase Order" else "customer"
	return (
		truy_van.select(
			don.name,
			Coalesce(NullIf(don[f"{doi_tac}_name"], ""), don[doi_tac]).as_("doi_tac"),
			don.transaction_date.as_("ngay"),
			don.status.as_("trang_thai"),
		)
		.distinct()
		.orderby(don.transaction_date)
		.orderby(don.name)
	)


# --- Sẵn sàng cho Ngày chạy (SRS mục 10) ---


@frappe.whitelist()
def san_sang(ngay: str | None = None) -> dict:
	"""`{"a" | "b" | "c": {tong, da_xong, phan_tram}}` của các mặt hàng đang dùng.

	`ngay` là Ngày chạy định đặt: cờ tay hết hạn trước ngày đó không tính là xong.
	"""
	frappe.has_permission(CAI_DAT, "write", throw=True)
	return tong_hop(danh_sach_mat_hang(ngay))


def tong_hop(mat_hang: list[dict]) -> dict:
	"""Phần trăm làm tròn xuống, nên 100 nghĩa là không còn mặt hàng nào; nhóm trống cũng là 100."""
	ket_qua = {}
	for nhom in CAC_NHOM_UU_TIEN:
		cua_nhom = [item["da_xong"] for item in mat_hang if item["nhom"] == nhom]
		tong, da_xong = len(cua_nhom), sum(cua_nhom)
		ket_qua[nhom] = {
			"tong": tong,
			"da_xong": da_xong,
			"phan_tram": 100 * da_xong // tong if tong else 100,
		}
	return ket_qua


def nhom_uu_tien(item_code: str) -> str:
	"""Nhóm ưu tiên của một mặt hàng, tính đến hôm nay; luật ở `_nhom_a_b`."""
	don_mo, phat_sinh = _nhom_a_b(today(), [item_code])
	return _nhom(item_code, don_mo, phat_sinh)


def danh_sach_mat_hang(ngay=None) -> list[dict]:
	"""Mọi mặt hàng đang dùng, kèm `nhom` (a, b, c) và `da_xong`. Không kiểm quyền: người gọi lo.

	Nhóm (a) đã xong khi kiểm soát không chặn chiều nào mà đơn đang mở của mặt hàng cần: PO cần mua, SO
	cần bán. Nhóm (b), (c) đã xong khi Không phải TBYT, Đủ điều kiện, hoặc có cờ tay đang cho mua hay
	bán. Cờ tay xét vào `ngay`; bỏ trống thì lấy Ngày chạy đã đặt nếu chưa tới, không thì hôm nay.
	"""
	from miyano_erp.tbyt.co_mua_ban import kiem_soat_chan

	if not ngay:
		ngay = max(getdate(today()), getdate(frappe.db.get_single_value(CAI_DAT, "ngay_chay") or today()))
	ngay = getdate(ngay)
	don_mo, phat_sinh = _nhom_a_b(ngay)
	chan = kiem_soat_chan(ngay)
	mat_hang = frappe.get_all(
		"Item",
		filters={"disabled": 0},
		fields=[
			"name",
			"item_name",
			"item_group",
			"tbyt_trang_thai",
			"so_luu_hanh",
			"la_thiet_bi_y_te",
			"tbyt_nhom_nhap_hang",
			"is_stock_item",
			"has_serial_no",
			"has_batch_no",
		],
		order_by="name",
	)
	for item in mat_hang:
		# Mặt hàng có từ trước tính năng này để trống ô trạng thái.
		item.tbyt_trang_thai = item.tbyt_trang_thai or TT_CHUA_PHAN_LOAI
		item.nhom = _nhom(item.name, don_mo, phat_sinh)
		item.chan = chan[item.name]
		if item.nhom == NHOM_DON_MO:
			item.da_xong = not any(item.chan[co] for co, ma in don_mo.items() if item.name in ma)
		else:
			item.da_xong = item.tbyt_trang_thai in TRANG_THAI_CHO_PHEP or not all(item.chan.values())
	return mat_hang


def don_cho_duyet(ngay) -> list[dict]:
	"""Dòng PO có mặt hàng đang không được mua, dòng SO có mặt hàng đang không được bán; không có giá."""
	mat_hang = {item.name: item for item in danh_sach_mat_hang(ngay)}
	ket_qua = []
	for co, loai in DON_THEO_CO.items():
		truy_van, don, dong = _truy_van_don_mo(loai)
		for d in _chon_don(truy_van, loai, don).select(dong.item_code).run(as_dict=True):
			item = mat_hang.get(d.item_code)
			if item and item.chan[co]:
				d.update(
					loai=loai,
					item_name=item.item_name,
					item_group=item.item_group,
					kiem_soat=item.tbyt_trang_thai,
					co=co,
					chan=item.chan[co],
				)
				ket_qua.append(d)
	return ket_qua


def thieu_serial_lo(mat_hang: list[dict]) -> list[dict]:
	"""Các TBYT trong `mat_hang` đã có giao dịch kho mà chưa bật serial, lô theo nhóm kiểm tra.

	Thiết bị cần serial, còn lại cần lô (FR-16). Đã có giao dịch thì ERPNext không cho bật thêm.
	"""
	from miyano_erp.tbyt.don_hang import la_tbyt

	da_giao_dich = _mat_hang_co_giao_dich_kho()
	return [
		item
		for item in mat_hang
		if item.name in da_giao_dich
		and cint(item.is_stock_item)
		and la_tbyt(item)
		and not cint(item[co_can_bat(item)])
	]


def co_can_bat(item: dict) -> str:
	from miyano_erp.tbyt.nhap_hang import nhom

	return "has_serial_no" if nhom(item) == NHOM_NHAP_THIET_BI else "has_batch_no"


def _nhom(item_code: str, don_mo: dict[str, set[str]], phat_sinh: set[str]) -> str:
	if any(item_code in ma for ma in don_mo.values()):
		return NHOM_DON_MO
	return NHOM_PHAT_SINH if item_code in phat_sinh else NHOM_CON_LAI


def _nhom_a_b(ngay, mat_hang: list[str] | None = None) -> tuple[dict[str, set[str]], set[str]]:
	"""(`{"mua": mặt hàng có PO đang mở, "ban": có SO đang mở}`, mặt hàng có phát sinh).

	Mặt hàng ở cả hai thuộc nhóm (a).

	Phát sinh: có giao dịch kho chưa huỷ, hoặc PO, SO đã duyệt, trong 6 tháng tính lùi từ `ngay`. Ngày
	chạy còn ở tương lai thì lùi từ hôm nay, để không bỏ sót các tháng đã qua.
	"""
	moc = add_months(min(getdate(ngay), getdate(today())), -SO_THANG_PHAT_SINH)
	don_mo, phat_sinh = {}, _mat_hang_co_giao_dich_kho(moc, mat_hang)
	for co, loai in DON_THEO_CO.items():
		truy_van, _don, dong = _truy_van_don_mo(loai, mat_hang)
		don_mo[co] = {ma for (ma,) in truy_van.select(dong.item_code).distinct().run()}

		don, dong = frappe.qb.DocType(loai), frappe.qb.DocType(f"{loai} Item")
		truy_van = (
			frappe.qb.from_(don)
			.join(dong)
			.on((dong.parent == don.name) & (dong.parenttype == loai))
			.select(dong.item_code)
			.distinct()
			.where((don.docstatus == 1) & (don.transaction_date >= moc))
		)
		if mat_hang is not None:
			truy_van = truy_van.where(dong.item_code.isin(mat_hang))
		phat_sinh.update(ma for (ma,) in truy_van.run())
	return don_mo, phat_sinh


def _mat_hang_co_giao_dich_kho(tu_ngay=None, mat_hang: list[str] | None = None) -> set[str]:
	so_kho = frappe.qb.DocType("Stock Ledger Entry")
	truy_van = frappe.qb.from_(so_kho).select(so_kho.item_code).distinct().where(so_kho.is_cancelled == 0)
	if tu_ngay:
		truy_van = truy_van.where(so_kho.posting_date >= tu_ngay)
	if mat_hang is not None:
		truy_van = truy_van.where(so_kho.item_code.isin(mat_hang))
	return {ma for (ma,) in truy_van.run()}


@frappe.whitelist()
def thieu_doc_scan() -> list[str]:
	"""Thư viện, dữ liệu máy chủ còn thiếu để đọc tệp scan; rỗng là đủ."""
	from miyano_erp.tbyt.vimda.doc_chu import thieu_thu_vien

	frappe.has_permission(CAI_DAT, "read", throw=True)
	return thieu_thu_vien()
