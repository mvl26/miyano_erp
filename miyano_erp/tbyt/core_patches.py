# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Vá hàm lõi ERPNext mà kiểm soát số lưu hành cần.

Chưa có bản vá nào: `da_va` trả False nên chưa đặt được Ngày chạy. `cai_dat` nạp module này ngay
lúc import, nên ở đây không import ngược `cai_dat` ở đầu file.
"""


def da_va() -> bool:
	"""Các bản vá lõi đã áp được trên bản ERPNext đang chạy chưa."""
	return False
