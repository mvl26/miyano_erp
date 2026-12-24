# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Vá hàm lõi ERPNext mà kiểm soát số lưu hành cần (FR-15 điểm 2, 5, 6).

ERPNext gọi `buying_controller.validate_item_type` khi lưu mọi chứng từ mua, bán: mặt hàng có cờ
mua, cờ bán tắt thì chặn. Khi kiểm soát tắt cờ đó, chỉ PO, SO được chặn (`don_hang.kiem_tra_don`,
theo luật riêng cho đơn tạo trước Ngày chạy); báo giá, phiếu nhập, phiếu giao, hoá đơn, phiếu trả
hàng phải đi tiếp. ERPNext gọi thẳng hàm này trong `validate` của controller nên không có hook nào
xen vào được: bản vá bỏ các mặt hàng do kiểm soát tắt cờ ra khỏi danh sách ERPNext sắp kiểm.
Mặt hàng người dùng khai không mua, không bán vẫn ở lại và vẫn bị ERPNext chặn.

Cách vá và cách nâng ERPNext: xem `miyano_erp/miyano_core/core_patches.py`. Khác ở `da_va`: Ngày
chạy chỉ được đặt khi bản vá áp được, và hỏi `da_va` là áp luôn, vì `bench console` lưu TBYT
Settings mà không qua hook `before_request`, `before_job`.

`cai_dat` nạp module này ngay lúc import, nên ở đây không import `cai_dat`, `co_mua_ban`,
`don_hang` ở đầu file.
"""

import sys

from miyano_erp.miyano_core.core_patches import CorePatch, _prepare, _resolve, source_hash

__all__ = ["FAILED", "PATCH", "apply", "da_va", "source_hash"]

NEO = "\n\tif not items:\n\t\treturn\n"

PATCH = CorePatch(
	key="tbyt_validate_item_type",
	module="erpnext.controllers.buying_controller",
	attr="validate_item_type",
	sha256=(
		"90b8af2b74610e58f459749a07069441b59dfdd953af9d94b871c4b8c7593834",  # v15.128.0
		# v16.63.0: chỉ đổi câu báo lỗi, không đụng đoạn neo.
		"0bc54f33b9cabbcd7a15e4a489b905f631d1d40049885d1410a41ea7d7416c00",
	),
	edits=(
		(
			NEO,
			"\n\t# Miyano: xem miyano_erp/tbyt/core_patches.py\n"
			"\tfrom miyano_erp.tbyt.don_hang import loc_mat_hang_kiem_co\n\n"
			"\titems = loc_mat_hang_kiem_co(items, fieldname)" + NEO,
		),
	),
)

FAILED: dict[str, str] = {}


def apply() -> None:
	if FAILED:
		return
	try:
		_patch, owner, name, replacement = _prepare(PATCH)
	except Exception as e:
		FAILED[PATCH.key] = repr(e)
		print(f"miyano_erp.tbyt.core_patches: KHÔNG vá kiểm cờ mua bán: {e}", file=sys.stderr)
		return
	if replacement is not None:
		setattr(owner, name, replacement)


def da_va() -> bool:
	"""Bản vá có đang hiệu lực trong tiến trình này không; chưa áp thì áp."""
	apply()
	if FAILED:
		return False
	_module, owner, name = _resolve(PATCH)
	return getattr(getattr(owner, name), "_miyano_core_patch", None) == PATCH.key
