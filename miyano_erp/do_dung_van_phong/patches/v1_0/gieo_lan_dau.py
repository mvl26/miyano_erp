# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Khối HTML "Đồ dùng văn phòng - Bảng điều khiển" cho site lên module bằng migrate.

Site gốc đã có khối này thì giữ nguyên (xem `setup.gieo_khoi_html`).
"""

from miyano_erp.do_dung_van_phong import setup


def execute():
	setup.gieo_khoi_html()
