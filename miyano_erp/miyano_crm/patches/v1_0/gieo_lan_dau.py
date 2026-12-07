# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Lần migrate đầu có module: trường tuỳ biến trên Lead và Campaign."""

from miyano_erp.miyano_crm import setup


def execute():
	setup.dam_bao_cau_truc()
