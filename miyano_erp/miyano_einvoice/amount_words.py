# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Đọc số tiền thành chữ tiếng Việt cho thẻ "số tiền bằng chữ" của HĐĐT.

Chép nguyên từ `erpnext.regional.vietnam.utils.so_thanh_chu` của fork mvl26 để
miyano_erp không phải phụ thuộc fork. Hai bản phải đọc giống hệt nhau: báo cáo
và mẫu in phía erpnext vẫn dùng bản kia.
"""

from frappe.utils import flt

_ONES = ["không", "một", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín"]


def _read_three(n, full):
	"""Đọc một nhóm 0-999. ``full`` ép đọc "không trăm" cho các nhóm không đứng đầu."""
	hundreds, rem = divmod(n, 100)
	tens, ones = divmod(rem, 10)
	words = []

	if hundreds > 0:
		words += [_ONES[hundreds], "trăm"]
	elif full:
		words += ["không", "trăm"]

	if tens == 0:
		if ones > 0:
			if hundreds > 0 or full:
				words.append("lẻ")
			words.append(_ONES[ones])
	elif tens == 1:
		words.append("mười")
		if ones == 5:
			words.append("lăm")
		elif ones > 0:
			words.append(_ONES[ones])
	else:
		words += [_ONES[tens], "mươi"]
		if ones == 1:
			words.append("mốt")
		elif ones == 5:
			words.append("lăm")
		elif ones > 0:
			words.append(_ONES[ones])

	return words


def _unit_for(group_index):
	"""Đơn vị của một nhóm: nghìn / triệu / tỷ (lặp lại theo tỷ)."""
	base = ["", "nghìn", "triệu"][group_index % 3]
	words = [base] if base else []
	words += ["tỷ"] * (group_index // 3)
	return " ".join(words)


def so_thanh_chu(amount, currency_label="đồng"):
	"""Số tiền bằng chữ, ví dụ 1_000_000 -> 'Một triệu đồng'."""
	amount = round(flt(amount))

	if amount == 0:
		text = "không"
	else:
		negative = amount < 0
		n = abs(amount)
		groups = []
		while n > 0:
			groups.append(n % 1000)
			n //= 1000

		parts = []
		last = len(groups) - 1
		for i in range(last, -1, -1):
			if groups[i] == 0:
				continue
			words = _read_three(groups[i], full=(i != last))
			unit = _unit_for(i)
			if unit:
				words.append(unit)
			parts += words

		text = " ".join(parts)
		if negative:
			text = "âm " + text

	text = f"{text} {currency_label}".strip()
	return text[0].upper() + text[1:]
