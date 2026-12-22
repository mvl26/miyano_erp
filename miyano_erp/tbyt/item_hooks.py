# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Móc nối hồ sơ TBYT vào Item.

Để ở module `tbyt` chứ không nhồi vào `item.py`: logic TBYT thay đổi theo thông
tư, còn `item.py` là controller dùng chung — trộn vào nhau thì mỗi lần Bộ Y tế
sửa quy định lại phải mở một file 1000 dòng của core.
"""

import frappe
from frappe import _
from frappe.utils import cint


def require_authorization_for_medical_item(doc, method=None):
	"""Số lưu hành là ràng buộc CỨNG duy nhất của cả tính năng — chặn thật.

	`mandatory_depends_on` trên trường chỉ chặn ở trình duyệt: không chỗ nào trong
	`frappe/model/` đọc nó. ERPNext core cũng không tin nó — `Item.asset_category`
	có `mandatory_depends_on`, nhưng `item.py` vẫn viết riêng một kiểm tra server.
	Thiếu hàm này thì mọi đường ghi không qua form đều lọt.
	"""
	if not cint(doc.get("la_thiet_bi_y_te")):
		return
	if doc.get("so_luu_hanh"):
		return
	frappe.throw(
		_("A medical device item must have a Marketing Authorization Number."),
		frappe.MandatoryError,
	)


def warn_about_missing_documents(doc, method=None):
	"""Cảnh báo thiếu chứng từ — KHÔNG BAO GIỜ chặn lưu.

	Ràng buộc cứng duy nhất là số lưu hành, và nó đã do
	`mandatory_depends_on` trên chính trường đó lo. Chứng từ thì phụ thuộc nhà
	cung cấp gửi, chặn lưu ở đây sẽ chặn cả việc tạo mã hàng để báo giá.
	"""
	from miyano_erp.tbyt.constants import (
		AUTH_STATUS_EXPIRED,
		AUTH_STATUS_PENDING,
		AUTH_STATUS_REVOKED,
		DOC_STATUS_EXPIRED,
		LEVEL_BB,
		LEVEL_BB_STAR,
		LEVEL_NC,
	)
	from miyano_erp.tbyt.resolver import get_item_documents
	from miyano_erp.tbyt.status import get_item_status

	if not cint(doc.get("la_thiet_bi_y_te")):
		doc.tinh_trang_ho_so = None
		warn_about_untracked_medical_group(doc)
		return

	snapshot = {
		"name": doc.name,
		"la_thiet_bi_y_te": doc.la_thiet_bi_y_te,
		"so_luu_hanh": doc.so_luu_hanh,
	}

	if not doc.so_luu_hanh:
		doc.tinh_trang_ho_so = get_item_status(doc.name, item=snapshot)
		return

	auth_status = frappe.db.get_value("TBYT Marketing Authorization", doc.so_luu_hanh, "trang_thai")

	if auth_status == AUTH_STATUS_PENDING:
		# Chưa có phân loại chắc chắn thì liệt kê thiếu gì chỉ gây nhiễu. Thoát
		# trước khi phân giải luôn — không có gì để liệt kê thì đừng tốn truy vấn.
		doc.tinh_trang_ho_so = get_item_status(doc.name, item=snapshot)
		frappe.msgprint(
			_(
				"Marketing authorization number not yet granted (registration in progress). Documents will be checked once the official number is issued."
			),
			indicator="orange",
			alert=True,
		)
		return

	# Phân giải ĐÚNG MỘT LẦN rồi đưa lại cho `get_item_status`. Gọi tách hai lần
	# là trả giá khoảng trăm truy vấn thừa trên MỌI lần lưu một mặt hàng TBYT.
	rows = get_item_documents(doc.name, item=snapshot)
	doc.tinh_trang_ho_so = get_item_status(doc.name, item=snapshot, documents=rows)

	lines = []
	if auth_status in (AUTH_STATUS_EXPIRED, AUTH_STATUS_REVOKED):
		lines.append(
			_(
				"<b style='color:var(--red-600)'>The marketing authorization number has status “{0}”.</b>"
			).format(auth_status)
		)

	expired = [r for r in rows if r["is_required"] and r["trang_thai"] == DOC_STATUS_EXPIRED]
	missing_bb = [r for r in rows if not r["document"] and r["level"] == LEVEL_BB]
	missing_star = [r for r in rows if not r["document"] and r["level"] == LEVEL_BB_STAR and r["is_required"]]
	missing_nc = [r for r in rows if not r["document"] and r["level"] == LEVEL_NC]

	if expired:
		names = ", ".join(r["document_name"] for r in expired)
		lines.append(_("<b style='color:var(--red-600)'>Expired documents:</b> {0}").format(names))
	if missing_bb:
		names = ", ".join(r["document_name"] for r in missing_bb)
		lines.append(_("<b style='color:var(--red-600)'>Missing required documents:</b> {0}").format(names))
	if missing_star:
		names = ", ".join(r["document_name"] for r in missing_star)
		lines.append(
			_("<b style='color:var(--orange-600)'>Missing conditionally required documents:</b> {0}").format(
				names
			)
		)
	if missing_nc:
		names = ", ".join(r["document_name"] for r in missing_nc)
		lines.append(_("<span style='color:var(--blue-600)'>Recommended to add:</span> {0}").format(names))

	# Gộp một hộp thoại duy nhất — bốn msgprint liên tiếp sẽ dội vào mặt người dùng.
	if lines:
		frappe.msgprint(
			"<br>".join(lines),
			title=_("Incomplete Medical Device Regulatory Documents"),
			indicator="red" if (expired or missing_bb) else "orange",
		)


def warn_about_untracked_medical_group(doc) -> None:
	"""Nhóm hàng là TBYT mà mặt hàng không tích cờ — chỉ NÓI RA, tuyệt đối không tự sửa.

	Suy cờ phía server đã bị bỏ có chủ đích và quyết định đó vẫn đúng: trường
	Check không phân biệt được "chưa khai" với "cố ý bỏ tích", còn tự bật cờ khi
	nhập hàng loạt thì mọi dòng hỏng ngay vì thiếu số lưu hành.

	Nhưng lỗ hổng nó để lại là có thật: một lần Data Import 500 dòng thiếu cột này
	sinh ra 500 mặt hàng cờ tắt — vắng mặt khỏi báo cáo, vắng mặt khỏi job đêm, và
	không có tín hiệu nào ở đâu cả. Cách thoát duy nhất không ghi đè người dùng là
	cảnh báo: hệ thống nêu nghi vấn, người dùng quyết.
	"""
	if not doc.get("item_group"):
		return
	if not cint(frappe.db.get_value("Item Group", doc.item_group, "la_tbyt")):
		return
	frappe.msgprint(
		_(
			"Item group {0} is a medical device group, but this item is not marked as a medical device — its regulatory documents are NOT tracked."
		).format(doc.item_group),
		title=_("Item Not Covered by Document Tracking"),
		indicator="orange",
	)
