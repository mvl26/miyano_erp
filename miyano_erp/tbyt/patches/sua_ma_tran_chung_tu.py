# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Sửa ma trận chứng từ của site đã có danh mục (FR-07 điểm 2; QĐ-05).

CO, CQ từ BB xuống TH (chỉ xét ở Phiếu nhập); GPNK, UQNK chỉ xét hàng nhập khẩu, IVD chỉ xét mặt
hàng nhóm IVD. Chỉ sửa dòng còn nguyên mức và điều kiện cũ: dòng người dùng đã chỉnh tay giữ nguyên.
Site cài mới lấy thẳng từ `tbyt.setup`.
"""

import frappe

from miyano_erp.tbyt.constants import LEVEL_BB, LEVEL_TH
from miyano_erp.tbyt.setup import CONDITIONS, DOCTYPE

XUONG_TH = ("co_chung_nhan_xuat_xu", "cq_chung_nhan_chat_luong")
THEM_DIEU_KIEN = ("giay_phep_nhap_khau", "uy_quyen_nhap_khau", "danh_gia_chat_luong_ivd")


def execute():
	for loai in XUONG_TH:
		_sua_dong_con_nguyen(loai, LEVEL_BB, {"level": LEVEL_TH})
	for loai in THEM_DIEU_KIEN:
		_sua_dong_con_nguyen(loai, LEVEL_TH, {"condition": CONDITIONS[loai]})


def _sua_dong_con_nguyen(loai: str, muc_cu: str, gia_tri: dict) -> None:
	for dong in frappe.get_all(
		"TBYT Document Rule",
		{"parenttype": DOCTYPE, "parent": loai, "level": muc_cu},
		["name", "condition"],
	):
		if not dong.condition:
			frappe.db.set_value("TBYT Document Rule", dong.name, gia_tri)
