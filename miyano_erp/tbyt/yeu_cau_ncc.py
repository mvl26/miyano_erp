# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Yêu cầu NCC bổ sung: hệ thống soạn nháp khi mặt hàng thiếu số hoặc số không đạt (FR-09).

Mỗi mặt hàng có tối đa một yêu cầu ở Nháp; lần chuyển sau ghi thêm vào nháp đó. Người quản lý sản
phẩm xem rồi bấm Gửi: `gui` không được gọi từ đâu khác.

Lý do của người duyệt là ghi chú nội bộ: chỉ ghi vào phần bình luận của yêu cầu. Thư cho NCC chỉ có
`viec_can_lam`, `cau_hoi` và kết quả đối chiếu.
"""

import json
import re

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, cstr, escape_html, formatdate, split_emails, today, validate_email_address

from miyano_erp.miyano_material_code.default_supplier import get_default_supplier
from miyano_erp.tbyt import cau_ly_do
from miyano_erp.tbyt.constants import (
	AUTH_STATUS_EXPIRED,
	AUTH_STATUS_REVOKED,
	KET_LUAN_DUYET_DUOC,
	KL_HET_HIEU_LUC,
	KL_KHONG_KHOP,
	KL_KHONG_THAY,
	PL_CAN_THEM,
	TT_CHO_NCC,
	TT_CHO_TRA,
	TT_CHUA_PHAN_LOAI,
	TT_TAM_NGUNG,
	YC_DA_GUI,
	YC_DA_PHAN_HOI,
	YC_DONG,
	YC_HUY,
	YC_NHAP,
)
from miyano_erp.tbyt.ho_so_ncc import email_lien_he
from miyano_erp.tbyt.ngay_lam_viec import cong_ngay_lam_viec
from miyano_erp.tbyt.so_khop import CB_GHI_CHU, CB_HAN_TREN_GIAY, CB_NGHI_THU_HOI
from miyano_erp.tbyt.so_luu_hanh import co_so, so_de_so_sanh
from miyano_erp.tbyt.thu import bang_html

YEU_CAU = "TBYT Supplier Request"
KET_QUA_TRA = "TBYT VIMDA Check"
SO_LUU_HANH = "TBYT Marketing Authorization"

HAN_NGAY_LAM_VIEC = 5
# NCC đọc thư bằng tiếng Việt, dù người bấm Gửi dùng giao diện tiếng khác.
NGON_NGU_THU = "vi"

MA_CO_KET_QUA_TRA = ("T07", "T09", "T12", "T15")
MA_TAO_NHAP = ("T04", "T05", *MA_CO_KET_QUA_TRA)
MA_CO_SO_MOI = ("T08", "T13")
# Không phải TBYT, Đủ điều kiện, mở lại phân loại: không còn gì phải hỏi NCC theo nháp cũ.
MA_HUY_NHAP = ("T02", "T06", "T16")
MA_LIEN_QUAN = (*MA_TAO_NHAP, *MA_CO_SO_MOI, *MA_HUY_NHAP)

# Dòng trong `truong_lech` chỉ để người duyệt đọc, không phải thông tin lệch để hỏi NCC.
CANH_BAO_NOI_BO = (CB_HAN_TREN_GIAY, CB_NGHI_THU_HOI, CB_GHI_CHU)

TRANG_THAI_CAN_NCC = (TT_CHUA_PHAN_LOAI, TT_CHO_NCC, TT_TAM_NGUNG)

# Mã chuyển đã nói rõ nguyên nhân, khi kết quả tra không nói được.
VIEC_THEO_MA = {"T09": "het_hieu_luc", "T12": "khong_co_trong_phu_luc"}


# --- Khi mặt hàng chuyển trạng thái ---


def khi_chuyen(item_code: str, ma: str, den: str, ly_do: str | None = None) -> None:
	"""Gọi từ `trang_thai.chuyen`, trong savepoint riêng, khi `ma` thuộc `MA_LIEN_QUAN`."""
	if ma in MA_CO_SO_MOI:
		# Bỏ trống số của mặt hàng Tạm ngưng cũng là T13, nhưng NCC chưa trả lời gì.
		if den == TT_CHO_TRA:
			khi_co_so_moi(item_code)
		return
	if ma in MA_HUY_NHAP:
		for nhap in _khoa_cac_nhap(item_code):
			nhap.chuyen(YC_HUY)
			_ghi_chu(nhap, cau_ly_do.TU_HUY.format(ma, den))
		return
	tao_nhap(
		item_code,
		ma,
		ly_do=ly_do,
		cau_hoi=_cau_hoi_phan_loai(item_code) if ma == "T05" else None,
		ket_qua=_ket_qua_gan_nhat(item_code, ma) if ma in MA_CO_KET_QUA_TRA else None,
	)


def tao_nhap(
	item_code: str,
	ma_chuyen: str,
	*,
	ly_do: str | None = None,
	cau_hoi: str | None = None,
	ket_qua: str | None = None,
) -> str:
	"""Tạo nháp, hoặc ghi thêm vào nháp đang có của mặt hàng; trả tên yêu cầu. Không kiểm quyền.

	Số khai, kết luận, trường lệch và việc gợi ý theo lần chuyển mới nhất. Phần người quản lý sản phẩm
	tự viết, câu hỏi và NCC đã chọn được giữ.
	"""
	from miyano_erp.tbyt.trang_thai import khoa_va_doc_trang_thai

	khoa_va_doc_trang_thai(item_code)  # hai phiên không cùng tạo nháp cho một mặt hàng
	kq = _doc_ket_qua(ket_qua)
	nhap, *thua = _khoa_cac_nhap(item_code) or [frappe.get_doc({"doctype": YEU_CAU, "mat_hang": item_code})]
	for ban in thua:  # người dùng tạo tay đúng lúc phiên khác đang tạo
		_gop_vao(nhap, ban)
	nhap.update(
		{
			"supplier": nhap.supplier or get_default_supplier(item_code),
			"so_khai": _so_dang_gan(item_code).so_luu_hanh,
			"ket_luan": KL_HET_HIEU_LUC if ma_chuyen == "T09" else kq.get("ket_luan"),
			"truong_lech": kq.get("truong_lech"),
			"link_bang_chung": kq.get("url"),
		}
	)
	if ma_chuyen != "T05":  # chưa biết có phải TBYT không: chỉ hỏi, chưa đòi số
		viec = noi_dung_goi_y(item_code, ket_qua) or _cac_viec().get(VIEC_THEO_MA.get(ma_chuyen))
		nhap.viec_can_lam = _tach_goi_y(nhap.viec_can_lam)[0]
		_noi_them(nhap, "viec_can_lam", viec)
	_noi_them(nhap, "cau_hoi", cau_hoi)
	_luu_nhap(nhap)
	if ly_do:
		_ghi_chu(nhap, f"{ma_chuyen}: {ly_do}")
	return nhap.name


def khi_co_so_moi(item_code: str) -> None:
	"""Mặt hàng vừa có số mới: yêu cầu đã gửi thành Đã phản hồi. Nháp chưa gửi thì giữ nguyên."""
	for ten in frappe.get_all(YEU_CAU, {"mat_hang": item_code, "trang_thai": YC_DA_GUI}, pluck="name"):
		doc = _khoa(ten)
		if doc.trang_thai == YC_DA_GUI:
			doc.chuyen(YC_DA_PHAN_HOI)


def gop_nhap(cu: str, dich: str) -> None:
	"""Trước khi gộp mã `cu` vào `dich`: hai nháp thành một. Các yêu cầu khác Frappe tự chuyển sang `dich`."""
	cac_nhap_cu, cac_nhap_dich = _khoa_cac_nhap(cu), _khoa_cac_nhap(dich)
	if not cac_nhap_cu or not cac_nhap_dich:
		return
	nhap_dich, *thua = cac_nhap_dich
	for ban in (*thua, *cac_nhap_cu):
		_gop_vao(nhap_dich, ban)
	_luu_nhap(nhap_dich)


def _gop_vao(giu: Document, thua: Document) -> None:
	"""Chép nội dung nháp `thua` sang nháp `giu` (nơi gọi lưu `giu`), rồi huỷ `thua`."""
	giu.supplier = giu.supplier or thua.supplier
	if giu.supplier == thua.supplier:
		giu.email_nhan = giu.email_nhan or thua.email_nhan
	tu_viet, goi_y = _tach_goi_y(thua.viec_can_lam)
	_noi_them(giu, "viec_can_lam", tu_viet)
	if not _tach_goi_y(giu.viec_can_lam)[1]:  # chỉ giữ một bộ gợi ý, kẻo tự mâu thuẫn
		_noi_them(giu, "viec_can_lam", goi_y)
	_noi_them(giu, "cau_hoi", thua.cau_hoi)
	thua.chuyen(YC_HUY)
	_ghi_chu(thua, cau_ly_do.DA_CHUYEN_SANG.format(giu.name))


def dang_mo(item_code: str) -> dict | None:
	"""Yêu cầu NCC đang phải trả lời: cái đã gửi mới nhất, chưa gửi cái nào thì nháp."""
	return dang_mo_nhieu([item_code]).get(item_code)


def dang_mo_nhieu(cac_ma: list[str], *, chi_xin_so: bool = False) -> dict[str, dict]:
	"""`dang_mo` của nhiều mặt hàng, đọc một lần. `chi_xin_so`: bỏ yêu cầu chỉ hỏi thêm thông tin (T05)."""
	theo_ma = {}
	if not cac_ma:
		return theo_ma
	for dong in frappe.get_all(
		YEU_CAU,
		{"mat_hang": ("in", cac_ma), "trang_thai": ("in", (YC_DA_GUI, YC_NHAP))},
		[
			"name",
			"mat_hang",
			"supplier",
			"trang_thai",
			"ngay_gui",
			"han_phan_hoi",
			"ket_luan",
			"viec_can_lam",
		],
		order_by="creation desc",
	):
		if chi_xin_so and not dong.ket_luan and not cstr(dong.viec_can_lam).strip():
			continue
		da_co = theo_ma.get(dong.mat_hang)
		if not da_co or (da_co.trang_thai == YC_NHAP and dong.trang_thai == YC_DA_GUI):
			theo_ma[dong.mat_hang] = dong
	return theo_ma


# --- Nút trên yêu cầu ---


@frappe.whitelist(methods=["POST"])
def gui(name: str) -> None:
	"""Gửi thư cho NCC, đặt hạn phản hồi. Chỉ chạy khi có người bấm Gửi.

	Không theo công tắc `bat_email`: công tắc đó chỉ dành cho thư nội bộ.
	"""
	from miyano_erp.tbyt.trang_thai import khoa_va_doc_trang_thai

	mat_hang = frappe.db.get_value(YEU_CAU, name, "mat_hang")
	frappe.has_permission(YEU_CAU, "write", name, throw=True)
	# Khoá mặt hàng trước, cùng thứ tự với `tao_nhap`; số vừa nhập ở phiên khác thì thôi không gửi.
	trang_thai = khoa_va_doc_trang_thai(mat_hang) or TT_CHUA_PHAN_LOAI
	doc = _khoa_de_sua(name)
	if doc.trang_thai != YC_NHAP:
		frappe.throw(_("Request {0} has already been sent or closed.").format(escape_html(name)))
	if trang_thai not in TRANG_THAI_CAN_NCC:
		frappe.throw(
			_("Item {0} is now {1}: nothing more is needed from the supplier.").format(
				escape_html(mat_hang), _(trang_thai)
			)
		)
	if not doc.supplier:
		frappe.throw(_("Please select a supplier before sending."))
	if not cstr(doc.viec_can_lam).strip() and not cstr(doc.cau_hoi).strip():
		frappe.throw(_("Please write what the supplier must do, or a question, before sending."))
	dia_chi = _dia_chi_hop_le(doc.email_nhan or email_lien_he(doc.supplier))
	doc.update({"email_nhan": ", ".join(dia_chi), "ngay_gui": today()})
	doc.han_phan_hoi = cong_ngay_lam_viec(doc.ngay_gui, HAN_NGAY_LAM_VIEC)

	tieu_de, noi_dung = _soan_thu(doc)
	thu = frappe.sendmail(
		recipients=dia_chi,
		subject=tieu_de,
		message=noi_dung,
		reference_doctype=YEU_CAU,
		reference_name=doc.name,
		add_unsubscribe_link=0,
	)
	# Trả về thư vừa xếp. Mọi người nhận đã huỷ nhận thư thì trả rỗng, không báo lỗi.
	if not thu:
		frappe.throw(
			_("No email was sent: {0} has unsubscribed from emails.").format(escape_html(doc.email_nhan))
		)
	doc.chuyen(YC_DA_GUI)


@frappe.whitelist(methods=["POST"])
def dong(name: str, ly_do: str) -> None:
	_ket_thuc(name, YC_DONG, ly_do)


@frappe.whitelist(methods=["POST"])
def huy(name: str, ly_do: str) -> None:
	_ket_thuc(name, YC_HUY, ly_do)


def _ket_thuc(name: str, den: str, ly_do: str) -> None:
	doc = _khoa_de_sua(name)
	ly_do = cstr(ly_do).strip()
	if not ly_do:
		frappe.throw(_("Reason is required."))
	doc.chuyen(den)
	_ghi_chu(doc, f"{den}: {ly_do}")


def _khoa_de_sua(name: str) -> Document:
	doc = _khoa(name)
	doc.check_permission("write")
	return doc


def _dia_chi_hop_le(email: str | None) -> list[str]:
	dia_chi = list(dict.fromkeys(split_emails(email)))
	if not dia_chi:
		frappe.throw(_("Please enter the recipient email before sending."))
	for mot in dia_chi:
		if validate_email_address(mot) != mot:
			frappe.throw(_("{0} is not a valid email address.").format(escape_html(mot)))
	return dia_chi


# --- Nội dung gợi ý, theo bảng "Nguyên nhân thường gặp" của tài liệu 04 ---


def noi_dung_goi_y(item_code: str, ket_qua: str | None) -> str:
	"""Việc NCC cần làm theo nguyên nhân đầu tiên đúng; rỗng khi có số mà không rõ vì sao không đạt."""
	so = _so_dang_gan(item_code)
	kq = _doc_ket_qua(ket_qua)
	ly_do = _nguyen_nhan(so, kq)
	return _cac_viec()[ly_do] if ly_do else ""


def _nguyen_nhan(so: dict, kq: dict) -> str | None:
	chu_so = so_de_so_sanh(so.so_luu_hanh)
	ket_luan = kq.get("ket_luan")
	lech = {d.get("truong") for d in _doc_json(kq.get("truong_lech"))}
	if "GPNK" in chu_so or "PCBMB" in chu_so:
		return "nham_loai_giay"
	if "NK/BYT-TB-CT" in chu_so:
		return "so_cu"
	if ket_luan == KL_KHONG_THAY:
		# `goi_y` do bước tra VIMDA ghi; bản chưa có trường này thì coi như không có gợi ý.
		goi_y = _doc_json(kq.get("goi_y"))
		return "sai_hau_to" if _chi_khac_hau_to(chu_so, goi_y) else "khong_thay"
	if (
		ket_luan == KL_HET_HIEU_LUC
		or cint(kq.get("bi_thu_hoi"))
		or so.trang_thai in (AUTH_STATUS_EXPIRED, AUTH_STATUS_REVOKED)
	):
		return "het_hieu_luc"  # số không dùng được nữa thì khớp hay không cũng phải có số mới
	if "co_so_san_xuat" in lech:
		return "sai_co_so"
	if lech & {"ma", "model"} or (ket_luan == KL_KHONG_KHOP and not lech):
		return "khong_co_trong_phu_luc"
	if "chu_so_huu" in lech:
		return "sai_chu_so_huu"
	return None if chu_so else "chua_co_so"


def _cac_viec() -> dict[str, str]:
	lang = NGON_NGU_THU
	return {
		"nham_loai_giay": _(
			"The number provided is an import licence or a trading eligibility declaration, not a marketing authorization number. Please provide the marketing authorization number or the applied standard declaration number.",
			lang=lang,
		),
		"so_cu": _(
			"The number provided is in the old format used before 2022. Please provide the new marketing authorization number.",
			lang=lang,
		),
		"sai_hau_to": _(
			"VIMDA has the same number with a different suffix, which is a different dossier. Please provide the original declaration document so that the suffix can be confirmed.",
			lang=lang,
		),
		"khong_thay": _(
			"The number provided was not found on VIMDA. Please check its format, including the letter Đ and the suffix, and provide the correct number with the original document.",
			lang=lang,
		),
		"sai_co_so": _(
			"The manufacturing site does not match the appendix. Please confirm the manufacturing site of this product according to its row in the appendix.",
			lang=lang,
		),
		"khong_co_trong_phu_luc": _(
			"The product code or model is not in the appendix of the number provided. Please update the dossier or provide another marketing authorization number whose appendix contains this product code.",
			lang=lang,
		),
		"sai_chu_so_huu": _(
			"The product owner does not match the marketing authorization. Please confirm the owner of this product and provide the document that shows it.",
			lang=lang,
		),
		"het_hieu_luc": _(
			"The number provided has expired or been revoked. Please provide a new marketing authorization number that is in effect.",
			lang=lang,
		),
		"chua_co_so": _(
			"Please provide the marketing authorization number whose appendix contains the product code.",
			lang=lang,
		),
	}


def _chi_khac_hau_to(so: str, goi_y: list[dict]) -> bool:
	"""Có số nào cùng phần chữ số ở đầu mà khác hậu tố không."""
	so = so_de_so_sanh(so)
	phan_so = re.match(r"\d+", so)
	if not phan_so:
		return False
	for dong in goi_y:
		khac = so_de_so_sanh(cstr(dong.get("so")))
		cung_phan_so = re.match(r"\d+", khac)
		if khac != so and cung_phan_so and cung_phan_so[0] == phan_so[0]:
			return True
	return False


# --- Thư gửi NCC ---


def _soan_thu(doc: Document) -> tuple[str, str]:
	lang = NGON_NGU_THU
	item = frappe.db.get_value(
		"Item", doc.mat_hang, ["item_name", "default_manufacturer_part_no", "tbyt_model"], as_dict=True
	)
	if not item:
		frappe.throw(_("Item {0} not found").format(escape_html(doc.mat_hang)), frappe.DoesNotExistError)
	ten_hang = " ".join(cstr(item.item_name or doc.mat_hang).split())
	tieu_de = _("Request {0}: marketing authorization of {1}", lang=lang).format(doc.name, ten_hang)

	link = cstr(doc.link_bang_chung)
	thong_tin = (
		(_("Item", lang=lang), f"{doc.mat_hang}: {ten_hang}"),
		(_("Product Code", lang=lang), item.default_manufacturer_part_no),
		(_("Device Model", lang=lang), item.tbyt_model),
		(_("Declared Marketing Authorization Number", lang=lang), doc.so_khai),
		# Người duyệt không đồng ý với một kết luận đạt: ghi "Khớp" vào thư là gây hiểu nhầm.
		(_("Conclusion", lang=lang), None if doc.ket_luan in KET_LUAN_DUYET_DUOC else doc.ket_luan),
		(_("Evidence Link", lang=lang), link if link.startswith(("https://", "http://")) else None),
	)
	phan = [
		_doan(
			_("Dear {0},", lang=lang).format(
				frappe.db.get_value("Supplier", doc.supplier, "supplier_name") or doc.supplier
			)
		),
		_doan(_("We need more information about the medical device below.", lang=lang)),
		"<ul>"
		+ "".join(
			f"<li>{escape_html(nhan)}: {escape_html(gia_tri)}</li>" for nhan, gia_tri in thong_tin if gia_tri
		)
		+ "</ul>",
	]
	lech = [d for d in _doc_json(doc.truong_lech) if d.get("truong") not in CANH_BAO_NOI_BO]
	if lech:
		nhan = _nhan_truong(lang)
		phan.append(_doan(_("Information that does not match:", lang=lang)))
		phan.append(
			bang_html(
				[_("Field", lang=lang), _("Our Records", lang=lang), "VIMDA"],
				[[nhan.get(d.get("truong"), d.get("truong")), d.get("erp"), d.get("vimda")] for d in lech],
			)
		)
	for nhan_phan, noi_dung in (
		(_("What we need from you:", lang=lang), doc.viec_can_lam),
		(_("Question:", lang=lang), doc.cau_hoi),
	):
		if cstr(noi_dung).strip():
			phan.append(f"<p><b>{escape_html(nhan_phan)}</b></p>{_doan(noi_dung)}")
	phan.append(
		_doan(_("Please reply by {0}.", lang=lang).format(formatdate(doc.han_phan_hoi, "dd/MM/yyyy")))
	)
	return tieu_de, "".join(phan)


def _doan(chu: str) -> str:
	return "<p>" + "<br>".join(escape_html(dong) for dong in cstr(chu).strip().splitlines()) + "</p>"


def _nhan_truong(lang: str) -> dict[str, str]:
	return {
		"ma": _("Product Code", lang=lang),
		"ten": _("Item Name", lang=lang),
		"model": _("Device Model", lang=lang),
		"chu_so_huu": _("Product Owner", lang=lang),
		"co_so_san_xuat": _("Manufacturing Site", lang=lang),
		"loai": _("Classification", lang=lang),
	}


# --- Dùng chung ---


def _khoa(name: str) -> Document:
	return frappe.get_doc(YEU_CAU, name, for_update=True)


def _khoa_cac_nhap(item_code: str) -> list[Document]:
	"""Các nháp đang có của mặt hàng, mới nhất trước, đã khoá. Nơi gọi phải khoá mặt hàng trước."""
	# Tìm không khoá rồi khoá theo tên: khoá cả khoảng trống của chỉ mục thì hai mặt hàng khác nhau
	# cũng chờ nhau.
	ten = frappe.get_all(
		YEU_CAU,
		{"mat_hang": item_code, "trang_thai": YC_NHAP},
		pluck="name",
		order_by="creation desc",
	)
	# Có thể vừa có người gửi hoặc huỷ nháp đó.
	return [doc for doc in map(_khoa, ten) if doc.trang_thai == YC_NHAP]


def _luu_nhap(nhap: Document) -> None:
	nhap.flags.tbyt_he_thong = True
	nhap.flags.ignore_links = True  # NCC của nháp cũ có thể đã bị xoá
	nhap.save(ignore_permissions=True)


def _so_dang_gan(item_code: str) -> dict:
	"""`so_luu_hanh` (chữ số, None nếu chưa được cấp) và `trang_thai` của bản ghi số đang gắn."""
	ban_ghi = frappe.db.get_value("Item", item_code, "so_luu_hanh")
	if not co_so({"so_luu_hanh": ban_ghi}):
		return frappe._dict(so_luu_hanh=None, trang_thai=None)
	return frappe.db.get_value(SO_LUU_HANH, ban_ghi, ["so_luu_hanh", "trang_thai"], as_dict=True)


def _cau_hoi_phan_loai(item_code: str) -> str | None:
	"""Câu hỏi của kết luận "Cần thêm thông tin" vừa ghi."""
	cau_hoi = frappe.get_all(
		"TBYT Classification",
		{"mat_hang": item_code, "ket_luan": PL_CAN_THEM},
		pluck="cau_hoi",
		order_by="creation desc",
		limit=1,
	)
	return cau_hoi[0] if cau_hoi else None


def _ket_qua_gan_nhat(item_code: str, ma: str) -> str | None:
	"""Lần tra mới nhất của đúng số đang gắn: nơi gọi `chuyen` luôn ghi kết quả tra trước."""
	so = frappe.db.get_value("Item", item_code, "so_luu_hanh")
	if not so:
		return None
	dong = frappe.get_all(
		KET_QUA_TRA,
		{"mat_hang": item_code, "so_luu_hanh": so},
		["name", "ket_luan", "bi_thu_hoi"],
		order_by="thoi_diem desc, creation desc",
		limit=1,
	)
	# Số bị đổi trạng thái bằng tay: lần tra cũ còn đạt thì không phải bằng chứng.
	if not dong or (ma == "T09" and dong[0].ket_luan in KET_LUAN_DUYET_DUOC and not cint(dong[0].bi_thu_hoi)):
		return None
	return dong[0].name


def _doc_ket_qua(ket_qua: str | None) -> dict:
	return frappe.get_doc(KET_QUA_TRA, ket_qua).as_dict() if ket_qua else {}


def _doc_json(chu: str | None) -> list[dict]:
	try:
		gia_tri = json.loads(chu or "[]")
	except ValueError:
		return []
	return [d for d in gia_tri if isinstance(d, dict)] if isinstance(gia_tri, list) else []


def _tach_goi_y(chu: str | None) -> tuple[str, str]:
	"""(phần người dùng viết, các dòng đúng nguyên văn mẫu của hệ thống)."""
	mau = set(_cac_viec().values())
	cac_dong = cstr(chu).splitlines()
	return (
		"\n".join(dong for dong in cac_dong if dong.strip() not in mau).strip(),
		"\n".join(dong for dong in cac_dong if dong.strip() in mau),
	)


def _noi_them(doc: Document, truong: str, chu: str | None) -> None:
	chu, dang_co = cstr(chu).strip(), cstr(doc.get(truong)).strip()
	if chu and chu not in dang_co:
		doc.set(truong, f"{dang_co}\n{chu}" if dang_co else chu)


def _ghi_chu(doc: Document, chu: str) -> None:
	doc.add_comment("Info", escape_html(chu))
