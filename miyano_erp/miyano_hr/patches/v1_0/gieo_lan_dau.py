# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Lần migrate đầu có module: trường tuỳ biến, khối HTML lịch tháng và mẫu in HĐLĐ (nếu chưa có)."""

from miyano_erp.miyano_hr import setup


def execute():
	setup.dam_bao_cau_truc()
	setup.gieo_du_lieu()
