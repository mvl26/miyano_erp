# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Chỉ báo đủ, thiếu chứng từ của một Item và bảng hiển thị trên form (FR-07 điểm 2, 3).

Chỉ báo đứng riêng, không ảnh hưởng trạng thái kiểm soát. Chỉ xét chứng từ cấp mặt hàng đang bắt
buộc; CO, CQ theo lô xét ở Phiếu nhập (QĐ-05).
"""

import frappe
from frappe.utils import cint

from miyano_erp.tbyt.constants import CHUNG_TU_DU, CHUNG_TU_THIEU, DOC_STATUS_EXPIRED
from miyano_erp.tbyt.resolver import get_item_documents


def chi_bao_chung_tu(
	item_code: str, item: dict | None = None, documents: list[dict] | None = None
) -> str | None:
	"""`CHUNG_TU_DU`, `CHUNG_TU_THIEU`, hoặc None nếu không phải hàng y tế.

	Thiếu: có chứng từ bắt buộc chưa nộp hoặc đã hết hạn.

	`documents` cho người gọi đã phân giải sẵn bộ chứng từ truyền lại vào đây thay
	vì bắt phân giải lần hai — mỗi lần phân giải tốn khoảng trăm truy vấn.

	Bộ chứng từ RỖNG của một mặt hàng y tế là THIẾU, không phải ĐỦ. Resolver chỉ trả
	rỗng khi chưa có số lưu hành, số đọc không ra, số chưa có phân loại hay danh mục
	chứng từ vắng mặt: lúc đó không có gì để đối chiếu, báo "đủ" là nói dối.
	"""
	if item is None:
		item = frappe.db.get_value(
			"Item", item_code, ["name", "la_thiet_bi_y_te", "so_luu_hanh", "tbyt_nhom"], as_dict=True
		)
	if not item or not cint(item.get("la_thiet_bi_y_te")):
		return None

	rows = documents if documents is not None else get_item_documents(item_code, item=item)
	if not rows:
		return CHUNG_TU_THIEU
	if any(r["is_required"] and (not r["document"] or r["trang_thai"] == DOC_STATUS_EXPIRED) for r in rows):
		return CHUNG_TU_THIEU
	return CHUNG_TU_DU


def cap_nhat_chi_bao(item_code: str) -> str | None:
	"""Ghi chỉ báo xuống DB mà không đụng `modified`.

	Không dùng `doc.save()`: chỉ báo là giá trị suy ra, không phải người dùng
	sửa — làm bẩn `modified` sẽ phá lịch sử sửa đổi thật của mặt hàng.
	"""
	chi_bao = chi_bao_chung_tu(item_code)
	frappe.db.set_value("Item", item_code, "tbyt_chi_bao_chung_tu", chi_bao, update_modified=False)
	return chi_bao


@frappe.whitelist()
def get_item_dashboard(item_code: str) -> dict:
	"""Dữ liệu cho bảng hồ sơ trên form Item.

	`can_intake` tính sẵn ở đây để client không phải suy lại luật — dòng có nút
	"Nộp giấy" là BẤT KỲ dòng nào chưa có chứng từ, không riêng BB/BB* đang bị
	đòi: NC và TH cũng cần chỗ nộp ngay khi tình huống phát sinh. `missing` thì
	vẫn chỉ đếm những gì THỰC SỰ thiếu — lọc theo `is_required`, không đổi theo
	thay đổi này.
	"""
	from miyano_erp.tbyt import tep_ho_so  # `trang_thai` nạp `refresh`, `refresh` nạp tệp này

	frappe.has_permission("Item", doc=item_code, throw=True)
	rows = get_item_documents(item_code)
	for row in rows:
		row["can_intake"] = not row["document"]
	return {
		"status": chi_bao_chung_tu(item_code, documents=rows),
		"rows": rows,
		"tep_cho": tep_ho_so.so_tep_cho(frappe.db.get_value("Item", item_code, "so_luu_hanh")),
		"missing": sum(1 for r in rows if r["is_required"] and not r["document"]),
		"expired": sum(1 for r in rows if r["is_required"] and r["trang_thai"] == DOC_STATUS_EXPIRED),
	}
