# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Khối HTML "Mạng nội bộ - chuyển trang" cho site lên module bằng migrate.

Site gốc đã có khối này thì giữ nguyên (xem `setup.gieo_khoi_html`).
"""

from miyano_erp.miyano_truyen_thong_noi_bo import setup


def execute():
	setup.gieo_khoi_html()
