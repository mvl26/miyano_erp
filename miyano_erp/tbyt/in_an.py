# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Dòng "Chỉ dùng cho nghiên cứu (RUO)" dưới tên mặt hàng trên Phiếu giao hàng, Hóa đơn bán hàng (FR-20).

Chèn bằng sự kiện `before_print`, chỉ đổi `item_name` của dòng đang giữ trong bộ nhớ, nên mọi mẫu in
đang dùng đều có dòng này mà không phải sửa mẫu. Không theo cờ kích hoạt kiểm soát: cờ RUO do người
duyệt đặt, có cờ thì chứng từ in ra phải ghi.
"""

import frappe

# In lên chứng từ cho khách nên luôn là tiếng Việt, không qua `_()`.
NHAN_RUO = "Chỉ dùng cho nghiên cứu (RUO)"
# Dấu cách đầu: ô gộp của mẫu dựng bằng trình thiết kế bỏ hết thẻ, thiếu nó thì chữ dính vào tên hàng.
DUOI_RUO = f" <br><i>{NHAN_RUO}</i>"


def them_dong_ruo(doc, method=None, settings=None):
	"""Nối dòng RUO vào tên hàng của các dòng có mặt hàng mang cờ RUO. Gọi lại không nối thêm."""
	ma_hang = list({dong.item_code for dong in doc.items if dong.item_code})
	if not ma_hang:
		return
	ruo = set(frappe.get_all("Item", filters={"name": ("in", ma_hang), "tbyt_ruo": 1}, pluck="name"))
	for dong in doc.items:
		if dong.item_code in ruo and not (dong.item_name or "").endswith(DUOI_RUO):
			dong.item_name = (dong.item_name or "") + DUOI_RUO


def bo_dong_ruo(doc, method=None):
	"""Gỡ dòng RUO trước khi ghi: đối tượng vừa đem in mà được lưu thì DB vẫn giữ tên hàng gốc."""
	for dong in doc.items:
		if (dong.item_name or "").endswith(DUOI_RUO):
			dong.item_name = dong.item_name.removesuffix(DUOI_RUO)
