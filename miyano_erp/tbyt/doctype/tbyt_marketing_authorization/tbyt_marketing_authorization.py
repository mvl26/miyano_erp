# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Số lưu hành TBYT — thực thể trung tâm của hồ sơ pháp lý.

Ngành TBYT dán hồ sơ vào *số lưu hành*, không dán vào SKU: bơm tiêm
1ml/3ml/5ml/10ml là 4 Item nhưng chung một số công bố, một bản phân loại, một
HDSD. Mô hình hóa số lưu hành là cách duy nhất để một tờ giấy chỉ tồn tại một
lần mà mọi Item dưới nó vẫn tra được.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, cstr, escape_html, getdate

from miyano_erp.tbyt.constants import AUTH_STATUS_PENDING, LOAI_HINH_BY_CLASS, NHOM_IVD
from miyano_erp.tbyt.refresh import refresh_for_authorization
from miyano_erp.tbyt.so_luu_hanh import chuan_hoa_so, kiem_dinh_dang, loai_theo_so, so_de_so_sanh
from miyano_erp.tbyt.trang_thai import khi_so_luu_hanh_doi


class TBYTMarketingAuthorization(Document):
	def validate(self):
		self._kiem_tra_so()
		self._ghi_nguoi_nhap_so()
		self._derive_loai_hinh()
		self._validate_dates_required_unless_pending()
		self._validate_expiry_is_unambiguous()
		self._kiem_loai_co_thoi_han()
		self._validate_date_order()

	def on_update(self):
		khi_so_luu_hanh_doi(self)
		refresh_for_authorization(self)

	def _kiem_tra_so(self):
		"""Chuẩn hoá số, chặn số sai dạng và giữ phân loại khớp với hậu tố của số (FR-04).

		Số loại A, B tự quyết định phân loại. Số ĐKLH có thể là C hoặc D nên người nhập phải chọn đúng.
		Số không nhận ra thì giữ phân loại đã khai.
		"""
		if not self.so_luu_hanh:
			return
		self.so_luu_hanh = chuan_hoa_so(self.so_luu_hanh) or None
		kiem_dinh_dang(self.so_luu_hanh)

		loai = loai_theo_so(self.so_luu_hanh)
		if len(loai) == 1:
			self.phan_loai = loai[0]
		elif loai and self.phan_loai not in loai:
			frappe.throw(
				_("Classification of Marketing Authorization Number {0} must be {1}.").format(
					escape_html(self.so_luu_hanh), " / ".join(loai)
				)
			)

	def _ghi_nguoi_nhap_so(self):
		"""Người nhập chữ số hiện tại, để không tự duyệt số mình nhập. Giá trị client gửi lên bị bỏ."""
		truoc = self.get_doc_before_save()
		if so_de_so_sanh(truoc.so_luu_hanh if truoc else None) == so_de_so_sanh(self.so_luu_hanh):
			self.nguoi_nhap_so = truoc.get("nguoi_nhap_so") if truoc else None
			# Tác vụ VIMDA ghi trường này mà không đổi `modified`: form mở từ trước không được đè giá trị cũ
			self.vimda_khong_thay_tu = truoc.get("vimda_khong_thay_tu") if truoc else None
			self.da_bao_het_han = (
				truoc.get("da_bao_het_han") if truoc else None
			)  # `thu_su_kien` ghi, như trên
		else:
			self.nguoi_nhap_so = frappe.session.user if self.so_luu_hanh else None
			self.vimda_khong_thay_tu = self.da_bao_het_han = None  # của chữ số cũ

	def _derive_loai_hinh(self):
		"""`loai_hinh` không phải lựa chọn độc lập — nó suy trực tiếp từ `phan_loai`
		theo Nghị định 98/2021 (A/B công bố tiêu chuẩn, C/D đăng ký lưu hành).

		`read_only` trong JSON chỉ là trang trí phía trình duyệt — Data Import,
		API hay `bench console` đều với qua được. Ghi đè im lặng ở đây mới là
		ràng buộc thật, và không throw vì giá trị sai chỉ có thể đến từ những
		đường vòng đó, và sửa lại đúng chính là hành vi mong muốn.
		"""
		if self.phan_loai in LOAI_HINH_BY_CLASS:
			self.loai_hinh = LOAI_HINH_BY_CLASS[self.phan_loai]

	def _validate_dates_required_unless_pending(self):
		"""`mandatory_depends_on` trên JSON chỉ có tác dụng ở trình duyệt (JS) —
		Frappe không tự áp nó khi lưu qua API/import, nên phải khóa lại ở server."""
		if self.trang_thai == AUTH_STATUS_PENDING:
			return
		if not self.ngay_cap:
			frappe.throw(
				_("Issue Date is required when Status is not Under Registration."), frappe.MandatoryError
			)
		if not cint(self.khong_thoi_han) and not self.ngay_het_han:
			frappe.throw(
				_(
					"Expiry Date is required when Status is not Under Registration and No Expiry is not checked."
				),
				frappe.MandatoryError,
			)

	def _validate_expiry_is_unambiguous(self):
		"""Vô thời hạn và có ngày hết hạn là hai khẳng định trái nhau."""
		if cint(self.khong_thoi_han) and self.ngay_het_han:
			frappe.throw(
				_("Expiry Date cannot be filled in when No Expiry is checked. Remove one of the two.")
			)

	def _kiem_loai_co_thoi_han(self):
		"""Chỉ ba loại số có thời hạn (FR-12 điểm 1), và số có thời hạn phải ghi rõ ngày.

		Bản ghi nhập trước khi có ô này chỉ bị kiểm khi phần thời hạn đổi, để vẫn sửa được chỗ khác.
		"""
		truoc = self.get_doc_before_save()
		if truoc and _thoi_han(truoc) == _thoi_han(self):
			return
		if cint(self.khong_thoi_han):
			if self.loai_co_thoi_han:
				frappe.throw(
					_("A number of type {0} has an expiry date. Uncheck No Expiry or clear the type.").format(
						_(self.loai_co_thoi_han)
					)
				)
			return
		if not self.loai_co_thoi_han:
			frappe.throw(
				_("Type of Number with Expiry is required when No Expiry is not checked."),
				frappe.MandatoryError,
			)
		if not self.ngay_het_han:
			frappe.throw(_("Expiry Date is required when No Expiry is not checked."), frappe.MandatoryError)

	def _validate_date_order(self):
		if self.ngay_cap and self.ngay_het_han and getdate(self.ngay_het_han) < getdate(self.ngay_cap):
			frappe.throw(_("Expiry Date cannot be before Issue Date."))

	def is_usable(self) -> bool:
		"""Số lưu hành đang cho phép lưu thông hàng hóa hay không."""
		return self.trang_thai not in (AUTH_STATUS_PENDING,) and not self.is_lapsed()

	def is_lapsed(self) -> bool:
		from miyano_erp.tbyt.constants import AUTH_STATUS_EXPIRED, AUTH_STATUS_REVOKED

		return self.trang_thai in (AUTH_STATUS_EXPIRED, AUTH_STATUS_REVOKED)


def _thoi_han(doc) -> tuple:
	ngay = doc.get("ngay_het_han")
	return cint(doc.get("khong_thoi_han")), cstr(doc.get("loai_co_thoi_han")), ngay and getdate(ngay)


def get_condition_context(authorization: str, item: dict | None = None) -> dict:
	"""Bối cảnh để đánh giá điều kiện của nhóm BB* và TH.

	Trả về đúng ba công tắc mà `TBYT Document Rule.condition` được phép đọc —
	giữ hẹp để biểu thức trong dữ liệu không với tới thứ gì khác. `la_ivd` là của
	mặt hàng, không đưa `item` thì bằng 0.
	"""
	row = (
		frappe.db.get_value(
			"TBYT Marketing Authorization",
			authorization,
			["miyano_la_chu_so_huu", "hang_nhap_khau"],
			as_dict=True,
		)
		or {}
	)
	return {
		"miyano_la_chu_so_huu": cint(row.get("miyano_la_chu_so_huu")),
		"hang_nhap_khau": cint(row.get("hang_nhap_khau")),
		"la_ivd": cint(bool(item) and item.get("tbyt_nhom") == NHOM_IVD),
	}


@frappe.whitelist()
def get_authorization_documents(authorization: str) -> list[dict]:
	"""Các chứng từ đang gắn vào số lưu hành này, cho bảng trên form."""
	frappe.has_permission("TBYT Marketing Authorization", doc=authorization, throw=True)
	return frappe.db.sql(
		"""
		select rd.name, rd.document_type, rd.so_hieu, rd.ngay_het_han,
			rd.khong_thoi_han, rd.trang_thai
		from `tabTBYT Regulatory Document` rd
		inner join `tabTBYT Document Scope` sc on sc.parent = rd.name
		where rd.is_active = 1
			and sc.parenttype = 'TBYT Regulatory Document'
			and sc.scope_doctype = 'TBYT Marketing Authorization'
			and sc.scope_name = %(authorization)s
		order by rd.document_type
		""",
		{"authorization": authorization},
		as_dict=True,
	)
