# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Gieo dữ liệu mặc định của nghiệp vụ hợp đồng cho site đã cài miyano_erp TRƯỚC khi có
module này (site như vậy nhận module qua migrate, không qua `after_install`).

Site đã chạy nghiệp vụ hợp đồng từ trước (site gốc) thì không gieo gì.
"""

from miyano_erp.contract_management import setup


def execute():
	if setup.da_co_nghiep_vu():
		return
	setup.dam_bao_cau_truc()
	setup.gieo_du_lieu()
