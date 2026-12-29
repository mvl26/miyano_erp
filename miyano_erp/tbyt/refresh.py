# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Làm mới `tbyt_chi_bao_chung_tu` của những Item bị một thay đổi chạm tới.

Chạy nền vì một chứng từ cấp chủ sở hữu có thể chạm hàng trăm mặt hàng — để
đồng bộ thì người dùng ngồi chờ mỗi lần bấm Lưu.
"""

import frappe

# CỐ Ý không import `resolver` và `status` ở cấp module. Controller
# `tbyt_marketing_authorization` import file này, mà `resolver` lại import
# `get_condition_context` từ chính controller đó — thành vòng lặp
# `authorization -> refresh -> resolver -> authorization`. Python sẽ nổ
# ImportError ngay khi Frappe nạp controller, và nổ từ cả hai đầu vào. Hoãn
# import vào trong thân hàm cắt vòng tại đúng một điểm.


def refresh_items(item_codes: list[str]) -> None:
	from miyano_erp.tbyt.status import cap_nhat_chi_bao

	for item_code in item_codes:
		cap_nhat_chi_bao(item_code)


def refresh_for_document(doc, method=None) -> None:
	"""Chứng từ đổi → làm mới mọi Item mà bảng phạm vi của nó phủ."""
	from miyano_erp.tbyt.resolver import find_items_for_scope

	affected = []
	for row in doc.pham_vi:
		affected.extend(find_items_for_scope(row.scope_doctype, row.scope_name))
	xep_lam_moi(sorted(set(affected)))


def refresh_for_authorization(doc, method=None) -> None:
	"""Số lưu hành đổi trạng thái → làm mới mọi Item trỏ tới nó."""
	from miyano_erp.tbyt.resolver import find_items_for_scope

	xep_lam_moi(find_items_for_scope("TBYT Marketing Authorization", doc.name))


def xep_lam_moi(item_codes: list[str]) -> None:
	if not item_codes:
		return
	# `now=in_test` vì enqueue mặc định KHÔNG chạy inline trong test — nó đẩy vào
	# Redis thật và assert ngay sau đó sẽ đọc phải giá trị cũ.
	# `enqueue_after_commit=True` vì nếu đẩy job trước khi giao dịch lưu được commit,
	# worker chạy trên kết nối DB riêng có thể đọc phải dữ liệu CŨ, tính ra trạng thái
	# sai, rồi tự commit cái sai đó. Test không bao giờ bắt được lỗi này vì `now=True`
	# biến mọi thứ thành đồng bộ trong cùng giao dịch.
	frappe.enqueue(
		"miyano_erp.tbyt.refresh.refresh_items",
		queue="short",
		item_codes=item_codes,
		now=bool(frappe.flags.in_test),
		enqueue_after_commit=True,
	)
