# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Lần migrate đầu có module: trường tuỳ biến (site có helpdesk) và danh mục Phân hệ ERP."""

from miyano_erp.miyano_helpdesk import setup


def execute():
	setup.dam_bao_cau_truc()
	setup.gieo_phan_he()
