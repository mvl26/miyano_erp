# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Kiểm tra hóa đơn đầu vào: mã số thuế, trùng số, số tiền, đối chiếu nhà cung cấp và hóa đơn mua.

Chỉ đọc dữ liệu ERP, không tạo hay sửa chứng từ nào. Nguyên tắc chọn mức: "Sai" gửi email cho kế toán
nên chỉ dùng khi chắc chắn hóa đơn phải làm lại; còn nghi ngờ thì "Cần xem". Trong mức "Cần xem", các mã ở
`MA_CAN_BAO` cũng gửi email: đó là lỗi trên chính hóa đơn, để lâu thì khó xin làm lại.
"""

import re
import unicodedata
from decimal import Decimal
from functools import wraps

import frappe
from frappe import _
from frappe.utils import add_days, flt, fmt_money

from miyano_erp.miyano_einvoice.dau_vao.doc_xml import DIEU_CHINH, THAY_THE, tu_may_tinh_tien
from miyano_erp.miyano_einvoice.fast_settings import SETTINGS_DOCTYPE
from miyano_erp.miyano_einvoice.payload import mst_check_digit_ok

HOP_LE = "Hợp lệ"
CAN_XEM = "Cần xem"
SAI = "Sai"

DOCTYPE = "Incoming EInvoice"

# Hóa đơn mua làm tròn từng dòng nên tổng có thể lệch vài đồng với hóa đơn của nhà cung cấp.
DUNG_SAI_HOA_DON_MUA = 10

# Tiền thuế lệch tới mức này là do cách làm tròn của người bán (vé máy bay làm tròn thuế từng vé): vẫn ghi
# "Cần xem" nhưng không gửi email.
LECH_THUE_NHO = 1000

MA_CAN_BAO = {"BUYER_NAME", "BUYER_ADDRESS", "TOTAL", "LINES", "TAX", "REPLACED"}

_VIET_TAT = {
	"ctcp": "cong ty cp",
	"cong ty": "cty",
	"trach nhiem huu han": "tnhh",
	"co phan": "cp",
	"mot thanh vien": "mtv",
	"ct tnhh": "cty tnhh",
}

# Chữ chỉ loại đơn vị trong địa chỉ, mỗi nơi viết tắt một kiểu ("TP", "Thành phố"; "P.", "Phường").
_CHU_DEM_DIA_CHI = re.compile(
	r"\b(viet nam|vn|thanh pho|tp|tinh|phuong|p|quan|q|huyen|xa|duong|pho|so nha|so)\b"
)

# Dòng người bán ghi số dương nhưng là tiền được trừ (hãng taxi: "Thanh toán bằng điểm_Phí nền tảng").
_DONG_TRU = re.compile(r"^(thanh toan bang|giam gia|chiet khau|khuyen ma[iy])\b")


def bang_tieng_viet(ham):
	"""Chạy hàm với ngôn ngữ tiếng Việt. Kết quả kiểm tra được lưu và gửi email cho kế toán, nên không
	theo ngôn ngữ của việc nền hay của người bấm "Kiểm tra lại"."""

	@wraps(ham)
	def chay(*args, **kwargs):
		# Trong việc nền, Frappe v16 đặt lại `local.lang` theo người chạy ở lần gọi `_()` ĐẦU TIÊN. Gọi
		# trước một lần cho xong bước đó, nếu không nó đè mất "vi" đặt ngay dưới đây.
		_("Invoice")
		cu = frappe.local.lang
		frappe.local.lang = "vi"
		try:
			return ham(*args, **kwargs)
		finally:
			frappe.local.lang = cu

	return chay


@bang_tieng_viet
def kiem_tra(hd, ban_ghi=None):
	"""Chạy mọi kiểm tra với hóa đơn đọc từ XML (`doc_xml.doc`).

	`ban_ghi`: tên bản ghi Incoming EInvoice đang kiểm tra lại, để không tự so với chính nó.
	Trả về trạng thái, các phát hiện, và công ty / nhà cung cấp / hóa đơn mua tìm được.
	"""
	kq = frappe._dict(phat_hien=[], cong_ty=None, nha_cung_cap=None, hoa_don_mua=None)

	def them(muc, ma, noi_dung):
		kq.phat_hien.append(frappe._dict(level=muc, code=ma, message=noi_dung))

	_nguoi_mua(hd, kq, them)
	_nguoi_ban(hd, kq, them)
	_trung_so(hd, ban_ghi, them)
	_so_tien(hd, them)
	_hinh_thuc(hd, them)
	_hoa_don_mua(hd, kq, them)
	_bi_thay_the(hd, kq, ban_ghi, them)

	cac_muc = {p.level for p in kq.phat_hien}
	kq.trang_thai = SAI if SAI in cac_muc else CAN_XEM if CAN_XEM in cac_muc else HOP_LE
	return kq


def chuan_mst(mst):
	"""Mã số thuế chỉ còn chữ số: "0110269067-001" → "0110269067001"."""
	return re.sub(r"\D", "", mst or "")


def chuan_ten(ten):
	"""Tên để so sánh: bỏ dấu, dấu câu, hoa thường; "Công ty TNHH" và "CTY TNHH" là một.

	Bỏ dấu vì cùng một tên hay gõ khác vị trí dấu ("Hoà" và "Hòa").
	"""
	ten = _bo_dau((ten or "").replace("&", " và "))
	for day_du, viet_tat in _VIET_TAT.items():
		ten = re.sub(rf"\b{day_du}\b", viet_tat, ten)
	return ten


def chuan_dia_chi(dia_chi):
	"""Địa chỉ để so sánh: "Số 8, Khu K5, Phường Mẫu Đơn, TP Hà Nội, Việt Nam" → "8 khu k5 mau don ha noi"."""
	return " ".join(_CHU_DEM_DIA_CHI.sub(" ", _bo_dau(dia_chi)).split())


def _bo_dau(chu):
	"""Chữ thường không dấu, chỉ còn chữ và số, cách nhau một dấu cách."""
	chu = unicodedata.normalize("NFD", (chu or "").lower().replace("đ", "d"))
	chu = "".join(c for c in chu if not unicodedata.combining(c))
	return " ".join(re.sub(r"[^0-9a-z]+", " ", chu).split())


def mst_cong_ty():
	"""{mã số thuế: công ty} của các công ty trên ERP đã khai mã số thuế."""
	return {
		chuan_mst(c.tax_id): c.name
		for c in frappe.get_all("Company", fields=["name", "tax_id"])
		if chuan_mst(c.tax_id)
	}


def _nguoi_mua(hd, kq, them):
	cua_ta = mst_cong_ty()
	mst = chuan_mst(hd.mst_mua)
	if not cua_ta:
		them(
			CAN_XEM, "BUYER_TAX_ID", _("No company in ERP has a tax ID, so the buyer tax ID was not checked.")
		)
	elif not mst:
		them(SAI, "BUYER_TAX_ID", _("The invoice has no buyer tax ID."))
	elif mst not in cua_ta:
		them(
			SAI,
			"BUYER_TAX_ID",
			_("Buyer tax ID {0} is wrong. The company tax ID in ERP is {1}.").format(
				hd.mst_mua, ", ".join(cua_ta)
			),
		)
	else:
		kq.cong_ty = cua_ta[mst]

	ten_phap_ly = _cac_dong_cai_dat("buyer_legal_names")
	if ten_phap_ly and chuan_ten(hd.ten_mua) not in {chuan_ten(t) for t in ten_phap_ly}:
		them(
			CAN_XEM,
			"BUYER_NAME",
			_("Buyer name on the invoice is “{0}”, different from the legal name in Settings.").format(
				hd.ten_mua
			),
		)

	cac_dia_chi = _cac_dong_cai_dat("buyer_legal_addresses")
	if cac_dia_chi and not hd.dia_chi_mua:
		them(CAN_XEM, "BUYER_ADDRESS", _("The invoice has no buyer address."))
	elif cac_dia_chi and chuan_dia_chi(hd.dia_chi_mua) not in {chuan_dia_chi(d) for d in cac_dia_chi}:
		them(
			CAN_XEM,
			"BUYER_ADDRESS",
			_("Buyer address on the invoice is “{0}”, different from the legal address in Settings.").format(
				hd.dia_chi_mua
			),
		)


def _cac_dong_cai_dat(truong):
	"""Các dòng có chữ của một ô nhiều dòng trong Cài đặt."""
	chu = frappe.db.get_single_value(SETTINGS_DOCTYPE, truong) or ""
	return [d.strip() for d in chu.splitlines() if d.strip()]


def _nguoi_ban(hd, kq, them):
	mst = chuan_mst(hd.mst_ban)
	# 10 số: doanh nghiệp; 13 số: chi nhánh; 12 số: hộ, cá nhân kinh doanh dùng số định danh.
	if not mst:
		them(SAI, "SELLER_TAX_ID", _("The invoice has no seller tax ID."))
	elif len(mst) not in (10, 12, 13):
		them(SAI, "SELLER_TAX_ID", _("Seller tax ID {0} has {1} digits.").format(hd.mst_ban, len(mst)))
	elif not mst_check_digit_ok(mst):
		them(SAI, "SELLER_TAX_ID", _("Seller tax ID {0} has an invalid check digit.").format(hd.mst_ban))

	cac_ncc = frappe.get_all(
		"Supplier", fields=["name", "supplier_name", "tax_id"], order_by="disabled, name"
	)
	for ncc in cac_ncc:
		ncc.mst = chuan_mst(ncc.tax_id)

	# Đúng mã trước, rồi tới cùng mã 10 số: hóa đơn do chi nhánh của nhà cung cấp xuất.
	khop = next((n for n in cac_ncc if mst and n.mst == mst), None) or next(
		(n for n in cac_ncc if len(mst) in (10, 13) and len(n.mst) in (10, 13) and n.mst[:10] == mst[:10]),
		None,
	)
	if khop:
		kq.nha_cung_cap = khop.name
		# Chi nhánh có tên và địa chỉ riêng, không so với nhà cung cấp mẹ.
		if khop.mst == mst:
			_thong_tin_nguoi_ban(hd, khop, them)
		return

	ten = chuan_ten(hd.ten_ban)
	cung_ten = [n for n in cac_ncc if ten and chuan_ten(n.supplier_name) == ten]
	if khac_ma := next((n for n in cung_ten if n.mst), None):
		kq.nha_cung_cap = khac_ma.name
		them(
			SAI,
			"SUPPLIER_TAX_ID",
			_("Seller tax ID {0} differs from tax ID {1} of supplier {2} in ERP.").format(
				hd.mst_ban, khac_ma.tax_id, khac_ma.name
			),
		)
	elif cung_ten:
		kq.nha_cung_cap = cung_ten[0].name
		them(CAN_XEM, "SUPPLIER", _("Supplier {0} has no tax ID in ERP.").format(cung_ten[0].name))
	else:
		them(CAN_XEM, "SUPPLIER", _("Seller {0} is not a supplier in ERP yet.").format(hd.ten_ban))


def _thong_tin_nguoi_ban(hd, ncc, them):
	"""Mã số thuế đã khớp: so tên và địa chỉ với hồ sơ nhà cung cấp.

	Khác nhau chưa chắc hóa đơn sai, có khi hồ sơ trên ERP đã cũ, nên không gửi email. Địa chỉ chỉ so các cụm
	có chữ số (số nhà, lô, ngõ): tên phường, quận đã đổi sau sáp nhập 2025 và ERP còn ghi tên cũ.
	"""
	if hd.ten_ban and chuan_ten(ncc.supplier_name) != chuan_ten(hd.ten_ban):
		them(
			CAN_XEM,
			"SELLER_NAME",
			_("Seller name on the invoice is “{0}”, but supplier {1} in ERP is “{2}”.").format(
				hd.ten_ban, ncc.name, ncc.supplier_name
			),
		)

	so_nha = _cum_so(hd.dia_chi_ban)
	cac_dia_chi = frappe.get_all(
		"Address",
		filters=[
			["Dynamic Link", "link_doctype", "=", "Supplier"],
			["Dynamic Link", "link_name", "=", ncc.name],
			["disabled", "=", 0],
		],
		fields=["address_line1", "address_line2", "city", "county", "state"],
	)
	tren_erp = [", ".join(p for p in d.values() if p) for d in cac_dia_chi]
	co_so = [d for d in tren_erp if _cum_so(d)]
	if so_nha and co_so and not any(so_nha <= _cum_so(d) or _cum_so(d) <= so_nha for d in co_so):
		them(
			CAN_XEM,
			"SELLER_ADDRESS",
			_("Seller address on the invoice is “{0}”, but supplier {1} in ERP is at “{2}”.").format(
				hd.dia_chi_ban, ncc.name, co_so[0]
			),
		)


def _cum_so(dia_chi):
	return {c for c in _bo_dau(dia_chi).split() if re.search(r"\d", c)}


def _trung_so(hd, ban_ghi, them):
	"""Cùng mẫu số, ký hiệu, số và cùng người bán (mã số thuế hoặc tên) mà nội dung khác.

	Hai người bán khác nhau có cùng ký hiệu và số là bình thường (mỗi người bán đánh số riêng), nên
	phải khớp thêm tên hoặc mã số thuế. Chỉ so với bản nhận trước.
	"""
	loc = {"invoice_form": hd.mau_so, "invoice_serial": hd.ky_hieu, "invoice_no": hd.so}
	if ban_ghi:
		loc["name"] = ["!=", ban_ghi]
		loc["creation"] = ["<", frappe.db.get_value(DOCTYPE, ban_ghi, "creation")]
	truoc = frappe.get_all(
		DOCTYPE,
		filters=loc,
		fields=["name", "seller_name", "seller_tax_id", "buyer_tax_id", "grand_total"],
		order_by="creation",
	)
	for cu in truoc:
		cung_mst = chuan_mst(cu.seller_tax_id) == chuan_mst(hd.mst_ban)
		if not cung_mst and chuan_ten(cu.seller_name) != chuan_ten(hd.ten_ban):
			continue
		khac = []
		if not cung_mst:
			khac.append(_("seller tax ID {0}").format(cu.seller_tax_id))
		if chuan_mst(cu.buyer_tax_id) != chuan_mst(hd.mst_mua):
			khac.append(_("buyer tax ID {0}").format(cu.buyer_tax_id))
		if abs(flt(cu.grand_total) - flt(hd.tong_tien)) > 0.01:
			khac.append(_("total {0}").format(_tien(cu.grand_total, hd.tien_te)))
		if khac:
			them(
				SAI,
				"DUPLICATE",
				_("Invoice number already received in {0} with different data: {1}.").format(
					cu.name, ", ".join(khac)
				),
			)
			return


def _so_tien(hd, them):
	"""Tính lại từ XML. Các phần mềm hóa đơn ghi chiết khấu, giảm trừ khác nhau, nên chỉ báo khi không
	cách tính nào ra đúng số trên hóa đơn."""
	if hd.tong_tien is None:
		them(CAN_XEM, "TOTAL", _("The invoice has no total amount."))
		return

	# Mỗi dòng làm tròn lệch tối đa nửa đơn vị tiền tệ; ngoại tệ có 2 số lẻ.
	don_vi = Decimal(1) if hd.tien_te == "VND" else Decimal("0.01")
	dung_sai = don_vi * max(1, len(hd.dong))

	def lech(a, b):
		return abs(a - b) > dung_sai

	hang = hd.tien_hang
	thue = hd.tien_thue or Decimal(0)
	if hang is not None:
		truoc_giam = hang + thue + hd.phi
		if all(
			lech(hd.tong_tien, t) for t in (truoc_giam, truoc_giam - hd.giam_tru, truoc_giam - hd.chiet_khau)
		):
			them(
				CAN_XEM,
				"TOTAL",
				_("Total {0} does not equal net amount {1} plus tax {2}.").format(
					*(_tien(x, hd.tien_te) for x in (hd.tong_tien, hang, thue))
				),
			)

		# Tính chất dòng: 1 hàng hóa, 2 khuyến mại, 3 chiết khấu thương mại, 4 ghi chú, 5 hàng đặc trưng.
		cong = sum((d.thanh_tien or 0 for d in hd.dong if d.tinh_chat not in ("2", "3", "4")), Decimal(0))
		cong -= sum((abs(d.thanh_tien or 0) for d in hd.dong if d.tinh_chat == "3"), Decimal(0))
		tru = sum(
			(
				d.thanh_tien or 0
				for d in hd.dong
				if d.tinh_chat not in ("2", "3", "4") and _DONG_TRU.search(_bo_dau(d.ten))
			),
			Decimal(0),
		)
		if hd.dong and all(lech(hang, t) for t in (cong, cong - hd.chiet_khau, cong - 2 * tru)):
			them(
				CAN_XEM,
				"LINES",
				_("Sum of lines {0} does not equal net amount {1}.").format(
					_tien(cong, hd.tien_te), _tien(hang, hd.tien_te)
				),
			)

	if hd.nhom_thue:
		cong_thue = sum((n.tien_thue or 0 for n in hd.nhom_thue), Decimal(0))
		lech_nhom = [
			(n.tien_thue or Decimal(0)) - n.tien_hang * n.thue_suat / 100
			for n in hd.nhom_thue
			if n.thue_suat is not None and n.tien_hang is not None
		]
		# Xét cả từng nhóm lẫn tổng: hai nhóm sai ngược dấu thì tổng vẫn khớp.
		cac_muc_lech = [abs(x) for x in lech_nhom] + [abs(cong_thue - thue)]
		if max(cac_muc_lech) > dung_sai:
			nho = hd.tien_te == "VND" and max(*cac_muc_lech, abs(sum(lech_nhom))) <= LECH_THUE_NHO
			them(
				CAN_XEM,
				"TAX_ROUNDING" if nho else "TAX",
				_("Tax amount {0} does not match the tax rates on the invoice.").format(
					_tien(thue, hd.tien_te)
				),
			)


def _hinh_thuc(hd, them):
	# Ký hiệu bắt đầu bằng "K" là hóa đơn không có mã của cơ quan thuế: thiếu mã là đúng loại.
	# XML dạng cũ không có chỗ ghi mã nên không kết luận được là thiếu.
	if not hd.ma_cqt and not hd.dang_cu and not hd.ky_hieu.upper().startswith("K"):
		them(CAN_XEM, "TAX_AUTHORITY_CODE", _("The invoice has no tax authority code."))
	if not hd.ky_so_nguoi_ban and not tu_may_tinh_tien(hd.ky_hieu):
		them(CAN_XEM, "SIGNATURE", _("The invoice has no seller digital signature."))
	if hd.quan_he:
		them(
			CAN_XEM,
			"RELATED",
			_("{0} invoice for invoice {1}.").format(_(hd.quan_he), hd.hoa_don_goc or "?"),
		)


def _hoa_don_mua(hd, kq, them):
	"""Tìm hóa đơn mua đã nhập. Chưa nhập thì không báo: đó là việc bình thường của hóa đơn mới về."""
	if not kq.nha_cung_cap or hd.tong_tien is None:
		return
	loc = {"supplier": kq.nha_cung_cap, "docstatus": ["<", 2], "is_return": 0}
	if kq.cong_ty:
		loc["company"] = kq.cong_ty
	if hd.ngay:
		loc["posting_date"] = ["between", [add_days(hd.ngay, -60), add_days(hd.ngay, 365)]]
	cac_hdm = frappe.get_all(
		"Purchase Invoice",
		filters=loc,
		fields=["name", "bill_no", "grand_total", "rounded_total"],
		order_by="posting_date, name",
	)
	for h in cac_hdm:
		h.dung_tien = any(
			t and abs(flt(t) - flt(hd.tong_tien)) <= DUNG_SAI_HOA_DON_MUA
			for t in (h.grand_total, h.rounded_total)
		)

	cung_so = [h for h in cac_hdm if h.bill_no and _so_hoa_don(h.bill_no) == _so_hoa_don(hd.so)]
	if cung_so:
		khop = next((h for h in cung_so if h.dung_tien), None)
		kq.hoa_don_mua = (khop or cung_so[0]).name
		if not khop:
			them(
				CAN_XEM,
				"PURCHASE_INVOICE",
				_("Purchase Invoice {0} has the same invoice number but total {1}, not {2}.").format(
					cung_so[0].name,
					_tien(cung_so[0].grand_total, hd.tien_te),
					_tien(hd.tong_tien, hd.tien_te),
				),
			)
		return

	if chua_ghi_so := next((h for h in cac_hdm if not h.bill_no and h.dung_tien), None):
		kq.hoa_don_mua = chua_ghi_so.name
		them(
			CAN_XEM,
			"PURCHASE_INVOICE",
			_("Purchase Invoice {0} has the same supplier and total but no supplier invoice number.").format(
				chua_ghi_so.name
			),
		)


def _bi_thay_the(hd, kq, ban_ghi, them):
	"""Hóa đơn này là bản gốc của một hóa đơn thay thế hoặc điều chỉnh đã nhận.

	Bản gốc nhìn riêng thì vẫn đúng mọi thứ, nên phải tìm từ phía hóa đơn sau. Đúng cả khi bản gốc về sau.
	"""
	loc = {"relation_type": ["in", [THAY_THE, DIEU_CHINH]], "related_invoice": ["is", "set"]}
	if ban_ghi:
		loc["name"] = ["!=", ban_ghi]
	cac_ban_sau = frappe.get_all(
		DOCTYPE,
		filters=loc,
		fields=["name", "seller_tax_id", "invoice_no", "relation_type", "related_invoice"],
		order_by="creation",
	)
	for sau in cac_ban_sau:
		if chuan_mst(sau.seller_tax_id) != chuan_mst(hd.mst_ban) or not la_ban_goc(
			sau.related_invoice, hd.ky_hieu, hd.so
		):
			continue
		if sau.relation_type == THAY_THE:
			ma, cau = "REPLACED", _("Replaced by invoice {0} ({1}). Do not record this invoice.")
		else:
			ma, cau = "ADJUSTED", _("Adjusted by invoice {0} ({1}).")
		cau = cau.format(sau.invoice_no, sau.name)
		if kq.hoa_don_mua:
			cau += " " + _("Purchase Invoice {0} is linked to this invoice.").format(kq.hoa_don_mua)
		them(CAN_XEM, ma, cau)


def la_ban_goc(hoa_don_goc, ky_hieu, so):
	"""Hóa đơn (ký hiệu, số) có phải là hóa đơn ghi ở ô "hóa đơn liên quan" không.

	Ô này ghi "C26TAA 00000101", có khi thiếu số 0 đầu hoặc dính mẫu số ("1C26TAA 101").
	"""
	ky_hieu = (ky_hieu or "").upper()
	cac_cum = re.findall(r"[0-9A-Z]+", (hoa_don_goc or "").upper())
	return bool(ky_hieu and any(c.endswith(ky_hieu) for c in cac_cum)) and (
		_so_hoa_don(hoa_don_goc) == _so_hoa_don(so)
	)


def _so_hoa_don(chu):
	"""Số hóa đơn để so: cụm chữ số cuối, bỏ số 0 đầu ("C26TAA-00000614" → "614")."""
	cum = re.findall(r"\d+", chu or "")
	return cum[-1].lstrip("0") if cum else (chu or "").strip()


def _tien(so, tien_te):
	return fmt_money(flt(so), precision=0 if tien_te == "VND" else 2, currency=tien_te)
