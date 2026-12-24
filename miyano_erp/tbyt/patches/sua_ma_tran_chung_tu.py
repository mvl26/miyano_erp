# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Sửa ma trận chứng từ của site đã có danh mục (FR-07 điểm 2; QĐ-05).

CO, CQ từ BB xuống TH (chỉ xét ở Phiếu nhập); GPNK, UQNK chỉ xét hàng nhập khẩu, IVD chỉ xét mặt
hàng nhóm IVD. Chỉ sửa dòng còn nguyên mức và điều kiện cũ: dòng người dùng đã chỉnh tay giữ nguyên.
Site cài mới lấy thẳng từ `tbyt.setup`.
"""

import frappe

from miyano_erp.tbyt.constants import DEVICE_CLASSES, LEVEL_BB, LEVEL_TH
from miyano_erp.tbyt.setup import CONDITIONS, DOCTYPE

XUONG_TH = ("co_chung_nhan_xuat_xu", "cq_chung_nhan_chat_luong")
# Loại chứng từ -> các phân loại mà ma trận cũ để TH; ở phân loại khác, dòng TH là do site đổi tay.
THEM_DIEU_KIEN = {
	"giay_phep_nhap_khau": ("C", "D"),
	"uy_quyen_nhap_khau": DEVICE_CLASSES,
	"danh_gia_chat_luong_ivd": ("C", "D"),
}


def execute():
	for loai in XUONG_TH:
		_sua_dong_con_nguyen(loai, DEVICE_CLASSES, LEVEL_BB, {"level": LEVEL_TH})
	for loai, cac_loai in THEM_DIEU_KIEN.items():
		_sua_dong_con_nguyen(loai, cac_loai, LEVEL_TH, {"condition": CONDITIONS[loai]})


def _sua_dong_con_nguyen(loai: str, cac_loai: tuple[str, ...], muc_cu: str, gia_tri: dict) -> None:
	for dong in frappe.get_all(
		"TBYT Document Rule",
		{"parenttype": DOCTYPE, "parent": loai, "device_class": ("in", cac_loai), "level": muc_cu},
		["name", "condition"],
	):
		if not dong.condition:
			frappe.db.set_value("TBYT Document Rule", dong.name, gia_tri)
