# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Lần migrate đầu có module: trường tuỳ biến và thẻ số (nếu site chưa có)."""

from miyano_erp.expiry_alert import setup


def execute():
	setup.dam_bao_cau_truc()
	setup.gieo_the_so()
