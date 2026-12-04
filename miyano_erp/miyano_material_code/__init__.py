# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Sinh mã vật tư theo quy tắc `[Mã nhóm]-[Mã thương hiệu]-[Mã hàng NCC]`.

Tách từ erpnext của fork mvl26 (PR #29). Đặc tả: docs/material_code/ke-hoach-build-sinh-ma-vat-tu.md.
"""

import importlib.util
from functools import cache

#: Module của tính năng này trong erpnext của fork mvl26.
ERPNEXT_MODULE = "erpnext.stock.item_code_rule"


@cache
def erpnext_has_rule() -> bool:
	"""erpnext trên bench còn tự chạy quy tắc này không (bản erpnext của fork mvl26).

	Còn thì erpnext đã gọi quy tắc từ chính controller và đã có sẵn field trên DocType:
	miyano_erp không dựng field, không móc sự kiện, không chạy JS — tránh chạy hai lần.
	"""
	try:
		return importlib.util.find_spec(ERPNEXT_MODULE) is not None
	except ModuleNotFoundError:
		return False


def is_active() -> bool:
	return not erpnext_has_rule()
