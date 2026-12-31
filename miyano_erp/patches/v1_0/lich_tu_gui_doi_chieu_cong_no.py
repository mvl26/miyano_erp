# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Site đã có Cài đặt đối chiếu công nợ: điền ngày giờ tự gửi mặc định (Single đã lưu không tự
nhận giá trị mặc định của trường mới). Ô "Tự động duyệt và gửi" vẫn tắt."""

import frappe

from miyano_erp.miyano_debt_reconciliation import constants as C
from miyano_erp.miyano_debt_reconciliation.setup import SETTINGS_DEFAULTS


def execute():
	co_san = frappe.db.get_singles_dict(C.SETTINGS)
	for truong in ("auto_submit_day", "auto_submit_hour"):
		if co_san.get(truong) in (None, ""):
			frappe.db.set_single_value(C.SETTINGS, truong, SETTINGS_DEFAULTS[truong])
