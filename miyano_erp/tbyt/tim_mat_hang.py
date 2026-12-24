# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Tìm mặt hàng cho ô mã hàng của các phiếu không bị kiểm soát chặn (FR-15 điểm 5, 6)."""

import json

import frappe
from erpnext.controllers.queries import item_query
from frappe.utils import cint

from miyano_erp.tbyt.cai_dat import dang_kiem_soat
from miyano_erp.tbyt.co_mua_ban import CAC_CO


@frappe.whitelist()
@frappe.validate_and_sanitize_search_inputs
def tim_mat_hang(
	doctype: str,
	txt: str,
	searchfield: str,
	start: int,
	page_len: int,
	filters: dict | list | str | None,
	as_dict: bool = False,
):
	"""`item_query` của ERPNext, nhưng lọc cờ mua (bán) thành "cờ đang bật HOẶC người dùng đã khai".

	Gọi chính `item_query` nên quyền và cách tìm không đổi. Mặt hàng chỉ nhờ cờ tay mà được mua, bán
	đứng trước; hai nhóm không trùng nhau nên phân trang như một danh sách nối liền.
	"""
	if isinstance(filters, str):
		filters = json.loads(filters)

	def goc(tu, so_dong, loc):
		return list(item_query(doctype, txt, searchfield, tu, so_dong, loc, as_dict=as_dict))

	co = None
	if isinstance(filters, dict):
		co = next((co for co in CAC_CO.values() if filters.get(co.truong) in (1, "1", True)), None)
	if not co or not dang_kiem_soat():
		return goc(start, page_len, filters)

	start, page_len = cint(start), cint(page_len)
	# `item_query` sửa bộ lọc nhận vào: mỗi lần gọi một dict riêng.
	nho_co_tay = goc(0, start + page_len, {**filters, co.truong: 1, co.da_khai: 0})
	ket_qua = nho_co_tay[start : start + page_len]
	con_thieu = page_len - len(ket_qua)
	if con_thieu:
		da_khai = {truong: gia_tri for truong, gia_tri in filters.items() if truong != co.truong}
		da_khai[co.da_khai] = 1
		ket_qua += goc(max(0, start - len(nho_co_tay)), con_thieu, da_khai)
	return ket_qua
