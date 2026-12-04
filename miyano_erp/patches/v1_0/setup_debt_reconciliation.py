# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Site đã cài miyano_erp từ trước: dựng custom field, mẫu email, cài đặt mặc định của
Đối chiếu công nợ. Site cài mới thì `after_install` đã làm việc này."""

from miyano_erp.miyano_debt_reconciliation.setup import run


def execute():
	run()
