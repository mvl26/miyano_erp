"""N_(): đánh dấu chuỗi để trích vào main.pot mà không dịch ngay.

Dùng cho hằng cấp module (chạy lúc import, chưa biết người dùng): khai báo N_("English"), chỗ hiển thị gọi
_(hằng) lúc chạy. Frappe 16 có sẵn N_; Frappe 15 chưa có thì dùng hàm trả nguyên chuỗi (bộ trích của Frappe
nhận theo TÊN hàm N_, không theo chỗ import).
"""

try:
	from frappe import N_
except ImportError:  # Frappe 15

	def N_(msg: str, context: str | None = None) -> str:
		return msg


__all__ = ["N_"]
