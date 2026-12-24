# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Chỉ báo đủ, thiếu chứng từ theo ma trận mới (FR-07 điểm 2, 3; QĐ-05)."""

import erpnext
import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, today

from miyano_erp.tbyt import constants
from miyano_erp.tbyt.constants import NHOM_IVD, NHOM_THUONG, TT_DU_DIEU_KIEN
from miyano_erp.tbyt.doctype.tbyt_marketing_authorization.test_tbyt_marketing_authorization import (
	make_authorization,
	make_manufacturer,
)
from miyano_erp.tbyt.patches.sua_ma_tran_chung_tu import execute as sua_ma_tran
from miyano_erp.tbyt.resolver import get_item_documents
from miyano_erp.tbyt.setup import setup_tbyt_masters
from miyano_erp.tbyt.status import chi_bao_chung_tu, get_item_dashboard
from miyano_erp.tbyt.tests.test_doi_chieu import NenDoiChieu, item, ket_qua_dat, tao_mat_hang
from miyano_erp.tbyt.tests.test_expiry import make_regulatory_document
from miyano_erp.tbyt.tests.test_item_fields import make_item
from miyano_erp.tbyt.tests.test_status import upload_everything_required

DOCTYPE = "TBYT Document Type"
LO = ("co_chung_nhan_xuat_xu", "cq_chung_nhan_chat_luong")
DIEU_KIEN_MOI = {
	"giay_phep_nhap_khau": "hang_nhap_khau",
	"uy_quyen_nhap_khau": "hang_nhap_khau",
	"danh_gia_chat_luong_ivd": "la_ivd",
}


def _ma_tran() -> dict:
	return {
		(d.parent, d.device_class): (d.level, d.condition or "")
		for d in frappe.get_all(
			"TBYT Document Rule",
			{"parenttype": DOCTYPE, "parent": ("in", [*LO, *DIEU_KIEN_MOI])},
			["parent", "device_class", "level", "condition"],
		)
	}


def _ve_ma_tran_cu():
	"""Đúng những gì site cài trước thay đổi này đang lưu: CO, CQ là BB; ba loại TH chưa có điều kiện."""
	for (loai, hang), (muc, _dieu_kien) in _ma_tran().items():
		if muc == constants.LEVEL_NA:
			continue
		frappe.db.set_value(
			"TBYT Document Rule",
			{"parenttype": DOCTYPE, "parent": loai, "device_class": hang},
			{"level": constants.LEVEL_BB if loai in LO else constants.LEVEL_TH, "condition": None},
		)


class TestChiBaoChungTu(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		setup_tbyt_masters()

	def setUp(self):
		self.suffix = frappe.generate_hash(length=6)

	def _mat_hang(self, hang="C", nhom=None, **so):
		so.setdefault("chu_so_huu", make_manufacturer(f"_Test TBYT Hang CB-{self.suffix}"))
		auth = make_authorization(
			so_luu_hanh=f"_TEST-SLH-CB-{self.suffix}-{frappe.generate_hash(length=4)}",
			phan_loai=hang,
			**so,
		)
		mat_hang = make_item(
			f"_TEST-TBYT-CB-{self.suffix}-{frappe.generate_hash(length=4)}",
			la_thiet_bi_y_te=1,
			so_luu_hanh=auth.name,
		)
		if nhom:
			frappe.db.set_value("Item", mat_hang.name, "tbyt_nhom", nhom)
		return mat_hang, auth

	def test_co_cq_khong_tinh(self):
		"""TC-22: loại C đủ giấy bắt buộc, chưa có CO, CQ."""
		mat_hang, auth = self._mat_hang()
		self.assertEqual(chi_bao_chung_tu(mat_hang.name), constants.CHUNG_TU_THIEU)

		upload_everything_required(mat_hang, auth)

		self.assertEqual(chi_bao_chung_tu(mat_hang.name), constants.CHUNG_TU_DU)
		self.assertEqual(
			frappe.db.get_value("Item", mat_hang.name, "tbyt_chi_bao_chung_tu"), constants.CHUNG_TU_DU
		)
		self.assertEqual(get_item_dashboard(mat_hang.name)["status"], constants.CHUNG_TU_DU)
		muc = {(t, h): m for (t, h), (m, _dk) in _ma_tran().items() if t in LO}
		self.assertEqual(set(muc.values()), {constants.LEVEL_TH})
		self.assertEqual(len(muc), 8)

	def test_chung_tu_bat_buoc_het_han_la_thieu(self):
		mat_hang, auth = self._mat_hang()
		upload_everything_required(mat_hang, auth)
		ten = frappe.db.get_value(
			"TBYT Document Scope",
			{"scope_doctype": "TBYT Marketing Authorization", "scope_name": auth.name},
			"parent",
		)
		giay = frappe.get_doc("TBYT Regulatory Document", ten)
		giay.khong_thoi_han = 0
		giay.ngay_het_han = add_days(today(), -1)
		giay.ngay_cap = add_days(today(), -30)
		giay.save(ignore_permissions=True)

		self.assertEqual(
			frappe.db.get_value("Item", mat_hang.name, "tbyt_chi_bao_chung_tu"), constants.CHUNG_TU_THIEU
		)

	def test_khong_phai_tbyt_thi_khong_co_chi_bao(self):
		mat_hang = make_item(f"_TEST-TBYT-CB-THUONG-{self.suffix}")
		self.assertIsNone(chi_bao_chung_tu(mat_hang.name))
		self.assertFalse(frappe.db.get_value("Item", mat_hang.name, "tbyt_chi_bao_chung_tu"))

	def test_dieu_kien_hang_nhap_khau_va_ivd(self):
		"""GPNK, UQNK, IVD chỉ hiện khi đúng điều kiện."""
		ca = (
			(1, NHOM_IVD, set(DIEU_KIEN_MOI)),
			(1, NHOM_THUONG, {"giay_phep_nhap_khau", "uy_quyen_nhap_khau"}),
			(0, NHOM_IVD, {"danh_gia_chat_luong_ivd"}),
			(0, None, set()),
		)
		for nhap_khau, nhom, hien in ca:
			with self.subTest(nhap_khau=nhap_khau, nhom=nhom):
				mat_hang, _auth = self._mat_hang(nhom=nhom, hang_nhap_khau=nhap_khau)
				co = {d["document_key"] for d in get_item_documents(mat_hang.name)}
				self.assertEqual(co & set(DIEU_KIEN_MOI), hien)
				# Dòng TH không điều kiện vẫn hiện.
				self.assertIn("ke_khai_gia", co)

	def test_giay_da_nop_van_hien_khi_dieu_kien_sai(self):
		"""Điều kiện đổi thành sai không được làm giấy đã nộp biến khỏi bảng; giấy đó cũng không bị đòi."""
		mat_hang, auth = self._mat_hang(hang_nhap_khau=0)
		upload_everything_required(mat_hang, auth)
		giay = make_regulatory_document(
			"giay_phep_nhap_khau",
			"TBYT Marketing Authorization",
			auth.name,
			khong_thoi_han=0,
			ngay_cap=add_days(today(), -30),
			ngay_het_han=add_days(today(), -1),
		)
		self.assertEqual(giay.trang_thai, constants.DOC_STATUS_EXPIRED)

		dong = {d["document_key"]: d for d in get_item_documents(mat_hang.name)}

		self.assertEqual(dong["giay_phep_nhap_khau"]["document"], giay.name)
		self.assertFalse(dong["giay_phep_nhap_khau"]["is_required"])
		self.assertNotIn("uy_quyen_nhap_khau", dong)  # điều kiện sai, chưa có giấy
		self.assertEqual(chi_bao_chung_tu(mat_hang.name), constants.CHUNG_TU_DU)
		bang = get_item_dashboard(mat_hang.name)
		self.assertIn(giay.name, [d["document"] for d in bang["rows"]])
		self.assertEqual((bang["status"], bang["expired"]), (constants.CHUNG_TU_DU, 0))

	def test_bang_dem_chung_tu_bat_buoc_het_han(self):
		mat_hang, auth = self._mat_hang()
		upload_everything_required(mat_hang, auth)
		ten = frappe.db.get_value(
			"TBYT Document Scope",
			{"scope_doctype": "TBYT Marketing Authorization", "scope_name": auth.name},
			"parent",
		)
		frappe.db.set_value("TBYT Regulatory Document", ten, "trang_thai", constants.DOC_STATUS_EXPIRED)

		bang = get_item_dashboard(mat_hang.name)

		self.assertEqual((bang["status"], bang["missing"], bang["expired"]), (constants.CHUNG_TU_THIEU, 0, 1))

	def test_patch_khong_them_dieu_kien_o_loai_khong_ap_dung(self):
		"""GPNK, IVD không áp dụng ở loại A, B: dòng site tự đổi thành TH ở đó giữ nguyên."""
		frappe.db.savepoint("tbyt_loai_ab")
		self.addCleanup(frappe.db.rollback, save_point="tbyt_loai_ab")
		_ve_ma_tran_cu()
		doi_tay = [(loai, "A") for loai in ("giay_phep_nhap_khau", "danh_gia_chat_luong_ivd")]
		for loai, hang in doi_tay:
			frappe.db.set_value(
				"TBYT Document Rule",
				{"parenttype": DOCTYPE, "parent": loai, "device_class": hang},
				"level",
				constants.LEVEL_TH,
			)

		sua_ma_tran()

		sau = _ma_tran()
		for khoa in doi_tay:
			self.assertEqual(sau[khoa], (constants.LEVEL_TH, ""), khoa)
		self.assertEqual(sau["giay_phep_nhap_khau", "D"], (constants.LEVEL_TH, "hang_nhap_khau"))
		self.assertEqual(sau["uy_quyen_nhap_khau", "A"], (constants.LEVEL_TH, "hang_nhap_khau"))

	def test_cai_moi_va_patch_ra_cung_ma_tran(self):
		"""install-app chỉ chạy `setup.py`, migrate chỉ chạy patch: hai đường phải ra một ma trận."""
		frappe.db.savepoint("tbyt_ma_tran")
		self.addCleanup(frappe.db.rollback, save_point="tbyt_ma_tran")
		cai_moi = _ma_tran()
		self.assertEqual(cai_moi["giay_phep_nhap_khau", "C"], (constants.LEVEL_TH, "hang_nhap_khau"))
		self.assertEqual(cai_moi["danh_gia_chat_luong_ivd", "D"], (constants.LEVEL_TH, "la_ivd"))
		self.assertEqual(cai_moi["danh_gia_chat_luong_ivd", "A"], (constants.LEVEL_NA, ""))

		_ve_ma_tran_cu()
		self.assertNotEqual(_ma_tran(), cai_moi)
		sua_ma_tran()
		self.assertEqual(_ma_tran(), cai_moi)
		# Bản ghi sau patch vẫn lưu được trên form.
		for loai in (*LO, *DIEU_KIEN_MOI):
			frappe.get_doc(DOCTYPE, loai).save(ignore_permissions=True)

	def test_patch_khong_de_chinh_sua_tay(self):
		frappe.db.savepoint("tbyt_sua_tay")
		self.addCleanup(frappe.db.rollback, save_point="tbyt_sua_tay")
		_ve_ma_tran_cu()
		sua_tay = {
			("co_chung_nhan_xuat_xu", "A"): (constants.LEVEL_NC, ""),
			("giay_phep_nhap_khau", "C"): (constants.LEVEL_BB, ""),
			("uy_quyen_nhap_khau", "B"): (constants.LEVEL_TH, "not miyano_la_chu_so_huu"),
		}
		for (loai, hang), (muc, dieu_kien) in sua_tay.items():
			frappe.db.set_value(
				"TBYT Document Rule",
				{"parenttype": DOCTYPE, "parent": loai, "device_class": hang},
				{"level": muc, "condition": dieu_kien},
			)

		sua_ma_tran()

		sau = _ma_tran()
		for khoa, gia_tri in sua_tay.items():
			self.assertEqual(sau[khoa], gia_tri, khoa)
		self.assertEqual(sau["co_chung_nhan_xuat_xu", "B"], (constants.LEVEL_TH, ""))


class TestChiBaoKhongChanKichHoat(NenDoiChieu):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		setup_tbyt_masters()

	def test_thieu_giay_van_kich_hoat_duoc(self):
		"""FR-07 điểm 3: thiếu HDSD vẫn duyệt được thành Đủ điều kiện."""
		ma = tao_mat_hang(self.so)
		self.assertNotIn(
			"hdsd_tieng_viet", [d["document_key"] for d in get_item_documents(ma) if d["document"]]
		)

		self._duyet(ket_qua_dat(ma))

		self.assertEqual(item(ma), TT_DU_DIEU_KIEN)
		self.assertEqual(item(ma, "tbyt_chi_bao_chung_tu"), constants.CHUNG_TU_THIEU)

	def test_duyet_xong_co_chi_bao_ngay(self):
		"""Duyệt ghi thẳng cờ TBYT, không lưu form: chỉ báo vẫn phải được tính lại."""
		ma = tao_mat_hang(self.so)
		frappe.db.set_value("Item", ma, "tbyt_chi_bao_chung_tu", None, update_modified=False)

		self._duyet(ket_qua_dat(ma))

		self.assertEqual(item(ma, "tbyt_chi_bao_chung_tu"), constants.CHUNG_TU_THIEU)
