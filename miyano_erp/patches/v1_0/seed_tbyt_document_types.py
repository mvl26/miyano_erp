# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Nạp danh mục 23 loại chứng từ TBYT và bảng quy tắc theo phân loại cho site chưa có.

Bên bản erpnext đã sửa là patch `erpnext.patches.v15_0.seed_tbyt_document_types`. Site đã cài
miyano_erp trước khi có bước nạp ở `after_install` thì chưa có danh mục; site đã có (site chạy
bản đã sửa) thì không đụng — xem `miyano_erp.tbyt.setup.gieo_danh_muc_lan_dau`.
"""

from miyano_erp.tbyt.setup import gieo_danh_muc_lan_dau


def execute():
	gieo_danh_muc_lan_dau()
