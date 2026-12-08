# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Khối HTML "Đồ dùng văn phòng - Bảng điều khiển" và workspace "Đồ dùng văn phòng" cho site lên
module bằng migrate.

Site gốc đã có hai bản ghi này thì giữ nguyên (xem `setup.gieo_khoi_html`, `setup.gieo_workspace`).
"""

from miyano_erp.do_dung_van_phong import setup


def execute():
	setup.gieo_khoi_html()
	setup.gieo_workspace()
