# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Kế toán Việt Nam theo TT99 — chuyển từ erpnext/regional/vietnam của bản erpnext đã sửa.

Nạp module này áp các bản vá lõi của app (hệ thống tài khoản TT99, mẫu thuế GTGT,
thiết lập công ty VN, khoá kỳ) để mọi đường vào code kế toán VN đều có chúng.
"""

from miyano_erp.vietnam_accounting import core_patches

core_patches.apply()
