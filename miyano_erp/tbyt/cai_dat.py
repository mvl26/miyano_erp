# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""TBYT Settings: đang kiểm soát hay chưa, ai là người duyệt; kích hoạt và tắt kiểm soát."""

import erpnext
import frappe
from frappe import _
from frappe.query_builder.functions import Coalesce, NullIf
from frappe.utils import cint, getdate, today

from miyano_erp.tbyt import core_patches

CAI_DAT = "TBYT Settings"
VAI_TRO_DUYET = "Item Manager"

# Đơn đã duyệt ở các trạng thái này không còn chờ giao, nhận.
DON_DA_XONG = ("Closed", "Completed", "Delivered", "Cancelled")


def dang_kiem_soat() -> bool:
	"""Kiểm soát đã kích hoạt chưa. Chưa thì không chặn, không cảnh báo, không đổi cờ mua bán."""
	return bool(cint(frappe.get_cached_doc(CAI_DAT).da_kich_hoat))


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

	Lưu Settings và job đêm cùng đi qua khoá này: bên đến sau thấy kết quả của bên trước, nên không
	bao giờ kích hoạt hai lần.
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
	Không commit; hỏng ở bước nào thì người gọi rollback cả giao dịch.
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
	return True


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
	"""Số mặt hàng, và các PO, SO đang mở, bị kiểm soát tắt nếu chạy theo dữ liệu hôm nay."""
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
	return _don_dang_mo("Purchase Order", "supplier", "received_qty", mat_hang)


def _don_ban_dang_mo(mat_hang: list[str]) -> list[dict]:
	return _don_dang_mo("Sales Order", "customer", "delivered_qty", mat_hang)


def _don_dang_mo(loai: str, doi_tac: str, da_xong: str, mat_hang: list[str]) -> list[dict]:
	if not mat_hang:
		return []
	don = frappe.qb.DocType(loai)
	dong = frappe.qb.DocType(f"{loai} Item")
	return (
		frappe.qb.from_(don)
		.join(dong)
		.on((dong.parent == don.name) & (dong.parenttype == loai))
		.select(
			don.name,
			Coalesce(NullIf(don[f"{doi_tac}_name"], ""), don[doi_tac]).as_("doi_tac"),
			don.transaction_date.as_("ngay"),
			don.status.as_("trang_thai"),
		)
		.distinct()
		.where(dong.item_code.isin(list(mat_hang)))
		.where(
			(don.docstatus == 0)
			| ((don.docstatus == 1) & don.status.notin(DON_DA_XONG) & (dong[da_xong] < dong.qty))
		)
		.orderby(don.transaction_date)
		.orderby(don.name)
	).run(as_dict=True)
