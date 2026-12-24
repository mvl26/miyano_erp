# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Hồ sơ TBYT của nhà cung cấp: bản cam kết, số công bố đủ điều kiện mua bán (CBMB) (FR-17).

Đọc qua cache bản ghi của Frappe: đơn có bao nhiêu dòng cũng chỉ nạp NCC một lần. Phần tra số CBMB
trên VIMDA chạy trong lượt đêm của `tac_vu_vimda`; kết quả chỉ ghi trên NCC, không đụng mặt hàng.
"""

import frappe
from frappe.utils import add_days, cstr, getdate

from miyano_erp.miyano_material_code.default_supplier import get_items_with_default_supplier
from miyano_erp.tbyt.so_luu_hanh import so_de_so_sanh

CBMB_CON_HIEU_LUC = "Còn hiệu lực"
CBMB_HET_HIEU_LUC = "Không còn hiệu lực"
KET_QUA_CBMB = ("tbyt_cbmb_trang_thai", "tbyt_cbmb_ngay_tra")
SO_NGAY_TRA_LAI = 30


def co_cam_ket(supplier: str) -> bool:
	"""NCC có bản cam kết đã ký: đủ tệp và ngày ký."""
	ho_so = frappe.get_cached_value("Supplier", supplier, ["tbyt_cam_ket_tep", "tbyt_cam_ket_ngay_ky"])
	return bool(ho_so) and du_cam_ket(*ho_so)


def du_cam_ket(tep: str | None, ngay_ky) -> bool:
	"""`co_cam_ket` cho người gọi đã đọc sẵn hồ sơ (báo cáo đọc gộp)."""
	return bool(tep and ngay_ky)


def cbmb_dat(supplier: str) -> bool:
	"""NCC có số CBMB và lần tra gần nhất không báo hết hiệu lực. Chưa tra lần nào vẫn là đạt."""
	so, trang_thai = frappe.get_cached_value(
		"Supplier", supplier, ["tbyt_so_cbmb", "tbyt_cbmb_trang_thai"]
	) or (None, None)
	return so_cbmb_dat(so, trang_thai)


def so_cbmb_dat(so: str | None, trang_thai: str | None) -> bool:
	"""`cbmb_dat` cho người gọi đã đọc sẵn hồ sơ."""
	return bool(cstr(so).strip()) and trang_thai != CBMB_HET_HIEU_LUC


def email_lien_he(supplier: str) -> str | None:
	"""Email người liên hệ về TBYT, ghi theo bản cam kết. Chưa kiểm là địa chỉ hợp lệ."""
	return cstr(frappe.get_cached_value("Supplier", supplier, "tbyt_lien_he_email")).strip() or None


# --- Tra số CBMB trên VIMDA ---


def giu_ket_qua_cbmb(doc, method=None) -> None:
	"""`validate` của Supplier: kết quả tra đi theo số.

	Đổi số thì bỏ kết quả của số cũ. Số không đổi thì giữ kết quả đang có trong DB: form mở từ trước
	lượt đêm gửi lại giá trị cũ của hai ô chỉ đọc này.
	"""
	truoc = doc.get_doc_before_save()
	if not truoc:
		return
	cung_so = so_de_so_sanh(doc.get("tbyt_so_cbmb")) == so_de_so_sanh(truoc.get("tbyt_so_cbmb"))
	for truong in KET_QUA_CBMB:
		doc.set(truong, truoc.get(truong) if cung_so else None)


def den_han(ngay) -> list[str]:
	"""NCC đang dùng có số CBMB chưa tra lần nào hoặc đã tra từ 30 ngày trước, lâu chưa tra nhất đi trước."""
	han = add_days(getdate(ngay), -SO_NGAY_TRA_LAI)
	return [
		ncc.name
		for ncc in frappe.get_all(
			"Supplier",
			{"disabled": 0, "tbyt_so_cbmb": ("is", "set")},
			["name", "tbyt_so_cbmb", "tbyt_cbmb_ngay_tra"],
			order_by="tbyt_cbmb_ngay_tra, name",  # MariaDB xếp ô trống lên đầu
		)
		if so_de_so_sanh(ncc.tbyt_so_cbmb) and (not ncc.tbyt_cbmb_ngay_tra or ncc.tbyt_cbmb_ngay_tra <= han)
	]


def tra_cbmb(phien, supplier: str) -> str | None:
	"""Tra số CBMB của NCC rồi ghi kết quả, trả trạng thái vừa ghi. Có commit.

	None: không ghi gì, vì NCC vừa bị xoá, vô hiệu hoặc đổi số. Cổng lỗi thì ném LoiVimda, kết quả cũ
	giữ nguyên.
	"""
	# Nạp ở đây: đơn mua dùng file này mà không cần phần tra cổng, và `tac_vu_vimda` nạp lại file này
	from miyano_erp.tbyt.doi_chieu import con_hieu_luc_tren_vimda
	from miyano_erp.tbyt.tac_vu_vimda import ghi_co_lam_lai
	from miyano_erp.tbyt.vimda import tra_so

	so = frappe.db.get_value("Supplier", {"name": supplier, "disabled": 0}, "tbyt_so_cbmb")
	if not so_de_so_sanh(so):
		return None
	frappe.db.commit()  # không giữ giao dịch đọc trong lúc chờ mạng

	dong = tra_so.tra_cbmb(phien, so)
	con_hieu_luc = dong and con_hieu_luc_tren_vimda(dong.trang_thai)
	return ghi_co_lam_lai(_ghi_cbmb, supplier, so, CBMB_CON_HIEU_LUC if con_hieu_luc else CBMB_HET_HIEU_LUC)


def _ghi_cbmb(supplier: str, so: str, trang_thai: str) -> str | None:
	hien_tai = frappe.db.get_value("Supplier", supplier, "tbyt_so_cbmb", for_update=True)
	if so_de_so_sanh(hien_tai) != so_de_so_sanh(so):
		return None
	# Không đổi `modified`: người đang mở form NCC vẫn lưu được, `giu_ket_qua_cbmb` giữ kết quả này
	frappe.db.set_value(
		"Supplier",
		supplier,
		dict(zip(KET_QUA_CBMB, (trang_thai, getdate()), strict=True)),
		update_modified=False,
	)
	return trang_thai


def cbmb_het_hieu_luc(cac_ncc: list[str]) -> list[dict]:
	"""Các NCC trong `cac_ncc` có số CBMB không còn hiệu lực, cho email gộp theo nhóm hàng (FR-19).

	Mỗi dòng: `supplier`, `supplier_name`, `so_cbmb`, `nhom_hang`: các nhóm có mặt hàng TBYT đang dùng
	nhận NCC này làm mặc định, có thể trống.
	"""
	from miyano_erp.tbyt.don_hang import la_tbyt

	ket_qua = []
	for ncc in frappe.get_all(
		"Supplier",
		{"name": ("in", cac_ncc), "tbyt_cbmb_trang_thai": CBMB_HET_HIEU_LUC},
		["name", "supplier_name", "tbyt_so_cbmb"],
		order_by="name",
	):
		mat_hang = frappe.get_all(
			"Item",
			{"name": ("in", get_items_with_default_supplier(ncc.name)), "disabled": 0},
			["item_group", "tbyt_trang_thai", "la_thiet_bi_y_te"],
		)
		ket_qua.append(
			{
				"supplier": ncc.name,
				"supplier_name": ncc.supplier_name,
				"so_cbmb": ncc.tbyt_so_cbmb,
				"nhom_hang": sorted({item.item_group for item in mat_hang if la_tbyt(item)}),
			}
		)
	return ket_qua
