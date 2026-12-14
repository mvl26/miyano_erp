# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Gieo mẫu in, mẫu in mặc định và cấu hình làm tròn cho site đã cài miyano_erp TRƯỚC khi có
module này (nhận module qua migrate, không qua `after_install`). Site đã mang các tuỳ biến
mua/bán từ trước (site gốc) thì không gieo gì."""

from miyano_erp.miyano_buying_selling import setup


def execute():
	if setup.da_co_tuy_bien():
		return
	setup.dam_bao_cau_truc()
	setup.gieo_du_lieu()
