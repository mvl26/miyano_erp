# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Tính trạng thái hiệu lực của một chứng từ.

Hàm thuần, không chạm DB — để test được mọi mốc thời gian mà không phải dựng
bản ghi. Job hằng ngày (Task 12) dùng lại chính hàm này, nên trạng thái lúc lưu
và trạng thái do job đặt không bao giờ lệch nhau.
"""

import frappe
from frappe.utils import add_days, cint, getdate
from rq.timeouts import JobTimeoutException

from miyano_erp.tbyt.constants import (
	AUTH_STATUS_VALID,
	DOC_STATUS_EXPIRED,
	DOC_STATUS_EXPIRING,
	DOC_STATUS_SUPERSEDED,
	DOC_STATUS_VALID,
	EXPIRY_WARNING_DAYS,
	KHONG_TINH_HAN,
)

SO_LUU_HANH = "TBYT Marketing Authorization"


def compute_document_status(is_active, khong_thoi_han, ngay_het_han, today=None, document_type=None) -> str:
	"""Trả về một trong bốn giá trị DOC_STATUS_*.

	`today` để test bơm ngày cố định; bỏ trống thì lấy ngày hệ thống.
	Loại trong `KHONG_TINH_HAN` không bao giờ hết hạn.
	"""
	if not cint(is_active):
		return DOC_STATUS_SUPERSEDED

	if document_type in KHONG_TINH_HAN:
		return DOC_STATUS_VALID

	# Vô thời hạn: thoát sớm, không bao giờ so ngày. Đây là nhánh giữ cho giấy
	# cấp vô thời hạn khỏi bị job réo hằng ngày.
	if cint(khong_thoi_han):
		return DOC_STATUS_VALID

	if not ngay_het_han:
		# Không lưu được trạng thái này qua form, nhưng dữ liệu cũ có thể lọt.
		return DOC_STATUS_VALID

	reference = getdate(today)
	expiry = getdate(ngay_het_han)

	if expiry < reference:
		return DOC_STATUS_EXPIRED
	if expiry <= getdate(add_days(reference, EXPIRY_WARNING_DAYS - 1)):
		return DOC_STATUS_EXPIRING
	return DOC_STATUS_VALID


def update_document_status() -> dict:
	"""Job hằng ngày: đồng bộ trạng thái hiệu lực và trạng thái hồ sơ Item.

	Bản ghi vô thời hạn bị loại khỏi truy vấn NGAY TỪ ĐẦU — không đọc lên rồi
	mới bỏ qua. Đây là lý do cảnh báo hằng ngày giữ được uy tín.

	Có commit giữa chừng: chỉ gọi từ tác vụ nền.
	"""
	from miyano_erp.tbyt.refresh import refresh_items

	# Trước tiên: việc tạm ngưng mua bán không chờ các việc khác.
	authorizations = het_han_so_luu_hanh()
	bao_so_sap_het_han()

	documents = _cap_nhat_chung_tu()
	frappe.db.commit()  # không giữ khoá chứng từ, số lưu hành trong lúc làm mới mặt hàng

	# Lưới an toàn cho việc làm mới tức thời (Task 11): nếu một job nền chết
	# giữa chừng thì đêm nay hệ thống tự sửa lại.
	items = frappe.get_all("Item", filters={"la_thiet_bi_y_te": 1}, pluck="name")
	refresh_items(items)

	return {"documents": documents, "authorizations": len(authorizations), "items": len(items)}


def _cap_nhat_chung_tu() -> int:
	"""Đồng bộ trạng thái hiệu lực của chứng từ có thời hạn; trả số chứng từ đã đổi."""
	documents = 0
	for row in frappe.get_all(
		"TBYT Regulatory Document",
		filters={"is_active": 1, "khong_thoi_han": 0, "ngay_het_han": ("is", "set")},
		fields=["name", "document_type", "is_active", "khong_thoi_han", "ngay_het_han", "trang_thai"],
	):
		wanted = compute_document_status(
			is_active=row.is_active,
			khong_thoi_han=row.khong_thoi_han,
			ngay_het_han=row.ngay_het_han,
			document_type=row.document_type,
		)
		if wanted != row.trang_thai:
			frappe.db.set_value(
				"TBYT Regulatory Document", row.name, "trang_thai", wanted, update_modified=False
			)
			documents += 1
	return documents


def het_han_so_luu_hanh(ngay=None) -> list[str]:
	"""Số có thời hạn đã đến ngày hết hạn: Hết hiệu lực, mọi mặt hàng dùng số đó Tạm ngưng (T09).

	Trả các bản ghi số vừa đổi. Mỗi số một giao dịch, theo thứ tự tên; số nào lỗi thì có Error Log và
	đêm sau làm lại. Bản ghi cũ không lưu qua form được thì mặt hàng vẫn bị tạm ngưng.
	"""
	from miyano_erp.tbyt.tac_vu_vimda import ghi_co_lam_lai

	ngay = getdate(ngay)
	da_doi = []
	for so in _cac_so_het_han(ngay):
		try:
			if ghi_co_lam_lai(_het_han_mot_so, so, ngay):
				da_doi.append(so)
		except JobTimeoutException:
			raise
		except Exception:
			frappe.db.rollback()
			frappe.log_error(title=f"TBYT: không chuyển được số {so} sang Hết hiệu lực")
			frappe.db.commit()
	return da_doi


def _cac_so_het_han(ngay) -> list[str]:
	return frappe.get_all(
		SO_LUU_HANH,
		filters={"trang_thai": AUTH_STATUS_VALID, "khong_thoi_han": 0, "ngay_het_han": ("<=", ngay)},
		pluck="name",
		order_by="name",
	)


def bao_so_sap_het_han(ngay=None) -> int:
	"""Email báo số sắp hết hạn (FR-12 điểm 2); trả số thư đã xếp. Lỗi thì có Error Log, hôm sau báo bù."""
	from miyano_erp.tbyt.tac_vu_vimda import ghi_co_lam_lai
	from miyano_erp.tbyt.thu_su_kien import gui_so_sap_het_han

	try:
		return ghi_co_lam_lai(gui_so_sap_het_han, getdate(ngay))
	except JobTimeoutException:
		raise
	except Exception:
		frappe.db.rollback()
		frappe.log_error(title="TBYT: không gửi được email số sắp hết hạn", message=frappe.get_traceback())
		frappe.db.commit()
		return 0


def _het_han_mot_so(so: str, ngay) -> bool:
	from miyano_erp.tbyt.doi_chieu import TAC_VU_HET_HAN, ghi_so_mat_hieu_luc

	# Đọc lại dưới khoá: người dùng có thể vừa gia hạn.
	hien_tai = frappe.db.get_value(
		SO_LUU_HANH, so, ["trang_thai", "khong_thoi_han", "ngay_het_han"], as_dict=True, for_update=True
	)
	if (
		not hien_tai
		or hien_tai.trang_thai != AUTH_STATUS_VALID
		or cint(hien_tai.khong_thoi_han)
		or not hien_tai.ngay_het_han
		or getdate(hien_tai.ngay_het_han) > ngay
	):
		return False
	ghi_so_mat_hieu_luc(so, bi_thu_hoi=False, tac_vu=TAC_VU_HET_HAN)
	return True


def get_expiring_documents(days=None) -> list[dict]:
	"""Chứng từ sắp hết hạn trong `days` ngày tới. Vô thời hạn và loại không tính hạn không lọt vào."""
	window = EXPIRY_WARNING_DAYS if days is None else days
	return frappe.get_all(
		"TBYT Regulatory Document",
		filters={
			"is_active": 1,
			"khong_thoi_han": 0,
			"document_type": ("not in", KHONG_TINH_HAN),
			"ngay_het_han": ("between", [getdate(), add_days(getdate(), window)]),
		},
		fields=["name", "document_type", "so_hieu", "ngay_het_han", "trang_thai"],
		order_by="ngay_het_han asc",
	)
