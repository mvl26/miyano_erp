# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Hàng chờ duyệt TBYT: bốn loại việc, quá hạn theo ngày làm việc, quyền xem (SRS 6.1)."""

import json
from datetime import date

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import getdate

from miyano_erp.tbyt.constants import (
	KL_KHONG_KHOP,
	KL_KHOP,
	KL_MOT_PHAN,
	NHOM_THUONG,
	PL_CAN_THEM,
	PL_KHONG_PHAI,
	TT_CHO_TRA,
	TT_CHUA_PHAN_LOAI,
	TT_DU_DIEU_KIEN,
)
from miyano_erp.tbyt.doctype.tbyt_marketing_authorization.test_tbyt_marketing_authorization import (
	make_authorization,
	make_manufacturer,
)
from miyano_erp.tbyt.doi_chieu import ghi_ket_qua_tra
from miyano_erp.tbyt.duyet import mo_lai_phan_loai, phan_loai
from miyano_erp.tbyt.ngay_lam_viec import cong_ngay_lam_viec, la_ngay_lam_viec, so_ngay_lam_viec
from miyano_erp.tbyt.page.hang_cho_duyet_tbyt.hang_cho_duyet_tbyt import (
	hang_cho,
	lay_chi_tiet,
	lay_danh_sach,
)
from miyano_erp.tbyt.tests.test_item_fields import make_item_group
from miyano_erp.tbyt.tests.tien_ich import (
	chup_cai_dat,
	dat_nguoi_duyet,
	tao_nguoi,
	tat_kiem_soat,
	tra_cai_dat,
	vao_ngay,
)
from miyano_erp.tbyt.trang_thai import chuyen

NGUOI_DUYET = "tbyt-hang-cho-duyet@example.com"
QUAN_LY = "tbyt-hang-cho-xem@example.com"
BAN_HANG = "tbyt-hang-cho-ban@example.com"


class TestNgayLamViec(FrappeTestCase):
	def setUp(self):
		# Lịch nghỉ thật của site không được làm lệch bài test.
		self.cong_ty = frappe.db.get_single_value("Global Defaults", "default_company")
		self._dat_lich(None)

	def _dat_lich(self, ngay_nghi):
		ten = None
		if ngay_nghi:
			ten = (
				frappe.get_doc(
					{
						"doctype": "Holiday List",
						"holiday_list_name": f"_Test TBYT {frappe.generate_hash(length=8)}",
						"from_date": "2026-01-01",
						"to_date": "2027-12-31",
						"holidays": [{"holiday_date": ngay, "description": "Nghỉ"} for ngay in ngay_nghi],
					}
				)
				.insert()
				.name
			)
		frappe.db.set_value("Company", self.cong_ty, "default_holiday_list", ten)

	def test_thu_sau_toi_thu_tu_la_ba_ngay(self):
		self.assertEqual(so_ngay_lam_viec("2026-12-18", "2026-12-23"), 3)

	def test_cung_ngay_va_cuoi_tuan(self):
		self.assertEqual(so_ngay_lam_viec("2026-12-18", "2026-12-18"), 0)
		self.assertEqual(so_ngay_lam_viec("2026-12-18", "2026-12-20"), 0)
		self.assertEqual(so_ngay_lam_viec("2026-12-19", "2026-12-21"), 1)
		self.assertEqual(so_ngay_lam_viec("2026-12-23", "2026-12-18"), 0)

	def test_dem_dai_khop_voi_dem_tung_ngay(self):
		self._dat_lich(["2027-01-01", "2027-02-06", "2027-02-08"])
		for den in ("2027-01-03", "2027-02-10", "2027-03-07"):
			dem, ngay = 0, date(2026, 12, 18)
			while ngay < getdate(den):
				ngay = frappe.utils.add_days(ngay, 1)
				dem += la_ngay_lam_viec(ngay)
			self.assertEqual(so_ngay_lam_viec("2026-12-18", den), dem)

	def test_tru_ngay_le(self):
		self._dat_lich(["2026-12-21"])
		self.assertFalse(la_ngay_lam_viec("2026-12-21"))
		self.assertTrue(la_ngay_lam_viec("2026-12-22"))
		self.assertFalse(la_ngay_lam_viec("2026-12-19"))
		self.assertEqual(so_ngay_lam_viec("2026-12-18", "2026-12-23"), 2)

	def test_cong_ngay(self):
		self.assertEqual(cong_ngay_lam_viec("2026-12-21", 5), date(2026, 12, 28))
		self._dat_lich(["2026-12-24"])
		self.assertEqual(cong_ngay_lam_viec("2026-12-21", 5), date(2026, 12, 29))


class TestHangCho(FrappeTestCase):
	def setUp(self):
		self.addCleanup(tra_cai_dat, chup_cai_dat())
		self.addCleanup(frappe.set_user, "Administrator")
		tat_kiem_soat()
		tao_nguoi(NGUOI_DUYET, "Item Manager")
		tao_nguoi(QUAN_LY, "Item Manager")
		tao_nguoi(BAN_HANG, "Sales User")
		dat_nguoi_duyet(NGUOI_DUYET)
		self.suffix = frappe.generate_hash(length=8)
		self.nhom = make_item_group(f"_Test TBYT HC {self.suffix}", la_tbyt=0)
		self.so = make_authorization(so_luu_hanh=f"_TEST-SLH-HC-{self.suffix}", phan_loai="C").name
		cong_ty = frappe.db.get_single_value("Global Defaults", "default_company")
		frappe.db.set_value("Company", cong_ty, "default_holiday_list", None)

	def _tao(self, lua_chon="Chưa rõ", **truong):
		return (
			frappe.get_doc(
				{
					"doctype": "Item",
					"item_code": f"_TEST-TBYT-HC-{frappe.generate_hash(length=8)}",
					"item_name": "Mặt hàng thử",
					"item_group": self.nhom,
					"stock_uom": "Nos",
					"is_stock_item": 0,
					"tbyt_lua_chon": lua_chon,
					**truong,
				}
			)
			.insert()
			.name
		)

	def _cho_duyet(self, ket_luan=KL_KHOP, **truong):
		"""Mặt hàng có kết quả đối chiếu chưa ai quyết."""
		ma = self._tao("Có", so_luu_hanh=self.so, tbyt_nhom=NHOM_THUONG)
		truong = {"trang_thai_vimda": "Còn hiệu lực", **truong}
		return ma, ghi_ket_qua_tra(ma, ket_luan, so_luu_hanh=self.so, **truong)

	def _can_xem_lai(self):
		ma = self._tao("Có", so_luu_hanh=self.so)
		chuyen(ma, "T06", TT_DU_DIEU_KIEN, tu=(TT_CHO_TRA,))
		chuyen(ma, "T11", TT_DU_DIEU_KIEN, tu=(TT_DU_DIEU_KIEN,), tbyt_can_duyet_lai=1)
		return ma

	def _hang_cho(self):
		"""(mã, loại việc) của nhóm hàng riêng của bài test."""
		return [(d["item_code"], d["loai_viec"]) for d in hang_cho() if d["item_group"] == self.nhom]

	def _danh_sach(self, user=NGUOI_DUYET, **loc):
		with self.set_user(user):
			return lay_danh_sach(item_group=self.nhom, **loc)

	def test_bon_loai_viec_moi_mat_hang_mot_lan(self):
		mong_doi = [
			(self._cho_duyet()[0], "doi_chieu"),
			(self._can_xem_lai(), "xem_lai"),
			(self._tao("Không"), "xac_nhan"),
			(self._tao(), "phan_loai"),
		]
		self._tao("Có")  # chờ NCC, không phải việc của người duyệt
		self.assertCountEqual(self._hang_cho(), mong_doi)

		kq = self._danh_sach()
		self.assertEqual([(d["item_code"], d["loai_viec"]) for d in kq["rows"]], mong_doi)
		self.assertEqual(kq["tong"], 4)
		self.assertEqual(kq["dem"], {"doi_chieu": 1, "xem_lai": 1, "xac_nhan": 1, "phan_loai": 1})

	def test_mat_hang_cu_o_trong(self):
		for trang_thai in (None, "", TT_CHUA_PHAN_LOAI):
			ma = self._tao()
			frappe.db.set_value("Item", ma, {"tbyt_lua_chon": None, "tbyt_trang_thai": trang_thai})
			self.assertIn((ma, "phan_loai"), self._hang_cho())

	def test_mat_hang_cu_chua_co_lich_su_lay_ngay_tao(self):
		ma = self._tao()
		frappe.db.delete("TBYT Status Log", {"mat_hang": ma})
		frappe.db.set_value("Item", ma, "creation", "2026-12-18 09:00:00")
		with vao_ngay("2026-12-23"):
			dong = self._danh_sach()["rows"][0]
		self.assertEqual((str(dong["ngay_vao"]), dong["so_ngay_cho"]), ("2026-12-18", 3))

	def test_mo_lai_phan_loai_con_lua_chon_co(self):
		ma = self._tao("Có")
		with self.set_user(NGUOI_DUYET):
			mo_lai_phan_loai(ma, "Chọn nhầm")
		self.assertEqual(self._hang_cho(), [(ma, "phan_loai")])

	def test_hang_ngung_dung_khong_hien(self):
		for ma in (self._tao(), self._cho_duyet()[0], self._can_xem_lai()):
			frappe.db.set_value("Item", ma, "disabled", 1)
		self.assertEqual(self._hang_cho(), [])

	def test_ket_qua_da_quyet_khong_hien(self):
		_ma, ket_qua = self._cho_duyet()
		frappe.db.set_value("TBYT VIMDA Check", ket_qua, "quyet_dinh", "Đã hủy")
		self.assertEqual(self._hang_cho(), [])

	def test_qua_han_sau_hai_ngay_lam_viec(self):
		ma = self._tao()
		frappe.db.set_value("TBYT Status Log", {"mat_hang": ma}, "thoi_diem", "2026-12-18 09:00:00")
		with vao_ngay("2026-12-22"):
			dong = self._danh_sach()["rows"][0]
			self.assertEqual((dong["so_ngay_cho"], dong["qua_han"]), (2, False))
			self.assertEqual(self._danh_sach(qua_han=1)["rows"], [])
		with vao_ngay("2026-12-23"):
			kq = self._danh_sach(qua_han=1)
		self.assertEqual([d["item_code"] for d in kq["rows"]], [ma])
		self.assertEqual((kq["rows"][0]["so_ngay_cho"], kq["rows"][0]["qua_han"]), (3, True))

	def test_loc_loai_viec_nhom_cha_ncc(self):
		ncc = frappe.get_doc(
			{"doctype": "Supplier", "supplier_name": f"_Test NCC {self.suffix}", "supplier_type": "Company"}
		).insert()
		co_ncc = self._tao("Không", supplier_items=[{"supplier": ncc.name, "is_default": 1}])
		khong_ncc = self._tao()

		self.assertEqual(
			[d["item_code"] for d in self._danh_sach(loai_viec="phan_loai")["rows"]], [khong_ncc]
		)
		self.assertEqual(self._danh_sach(loai_viec="phan_loai")["dem"]["xac_nhan"], 1)
		rows = self._danh_sach(supplier=ncc.name)["rows"]
		self.assertEqual([(d["item_code"], d["ten_ncc"]) for d in rows], [(co_ncc, ncc.supplier_name)])

		cha = frappe.db.get_value("Item Group", self.nhom, "parent_item_group")
		with self.set_user(NGUOI_DUYET):
			self.assertGreaterEqual(lay_danh_sach(item_group=cha)["tong"], 2)
			self.assertRaises(frappe.ValidationError, lay_danh_sach, loai_viec="khac")

	def test_phan_trang(self):
		ma = [self._tao() for _ in range(3)]
		kq = self._danh_sach(start=2)
		self.assertEqual((len(kq["rows"]), kq["tong"], kq["start"]), (1, 3, 2))
		self.assertIn(kq["rows"][0]["item_code"], ma)

	def test_hoi_them_thong_tin_van_con_trong_hang_cho(self):
		ma = self._tao()
		with self.set_user(NGUOI_DUYET):
			phan_loai(ma, PL_CAN_THEM, "Chưa rõ công dụng", cau_hoi="Dùng để làm gì?")
		self.assertTrue(self._danh_sach()["rows"][0]["da_hoi_ncc"])
		with self.set_user(NGUOI_DUYET):
			phan_loai(ma, PL_KHONG_PHAI, "Văn phòng phẩm")
		self.assertEqual(self._danh_sach()["rows"], [])

	def test_quyen(self):
		ma = self._tao()
		self.assertTrue(self._danh_sach()["co_the_duyet"])
		self.assertEqual(len(self._danh_sach(user=QUAN_LY)["rows"]), 1)
		self.assertFalse(self._danh_sach(user=QUAN_LY)["co_the_duyet"])
		with self.set_user(QUAN_LY):
			self.assertFalse(lay_chi_tiet(ma)["co_the_duyet"])
		with self.set_user(BAN_HANG):
			self.assertRaises(frappe.PermissionError, lay_danh_sach)
			self.assertRaises(frappe.PermissionError, lay_chi_tiet, ma)

	def test_chi_tiet_doi_chieu(self):
		lech = [
			{"truong": "ma", "erp": "ITV05F180", "vimda": "9-ITV05F180/60", "ghi_chu": "chứa mã"},
			{"truong": "khac", "erp": "x", "vimda": "y", "ghi_chu": None},
		]
		ma, ket_qua = self._cho_duyet(
			KL_MOT_PHAN,
			truong_lech=json.dumps(lech),
			dong_phu_luc=json.dumps({"ten": "Ống thông", "chung_loai": ["A1", "A2"]}),
			phan_loai_vimda="C",
		)
		with self.set_user(NGUOI_DUYET):
			kq = lay_chi_tiet(ma)
		self.assertEqual((kq["loai_viec"], kq["ket_qua"]["name"]), ("doi_chieu", ket_qua))
		self.assertTrue(kq["ket_qua"]["dong_y_duoc"])
		so_sanh = {d["truong"]: d for d in kq["so_sanh"]}
		self.assertEqual(
			(so_sanh["ma"]["erp"], so_sanh["ma"]["vimda"], so_sanh["ma"]["lech"]),
			("ITV05F180", "9-ITV05F180/60", True),
		)
		self.assertEqual((so_sanh["ten"]["vimda"], so_sanh["ten"]["lech"]), ("Ống thông", False))
		self.assertEqual(so_sanh["model"]["vimda"], "A1, A2")
		self.assertEqual((so_sanh["loai"]["erp"], so_sanh["loai"]["vimda"]), ("C", "C"))
		self.assertTrue(so_sanh["khac"]["lech"])
		self.assertEqual([d["ma_chuyen"] for d in kq["lich_su"]], ["T03"])

	def test_chi_tiet_khong_dong_y_duoc(self):
		for truong in (
			{"ket_luan": KL_KHONG_KHOP},
			{"bi_thu_hoi": 1},
			{"trang_thai_vimda": "Hết hiệu lực"},
		):
			ma, _ket_qua = self._cho_duyet(**truong)
			with self.set_user(NGUOI_DUYET):
				self.assertFalse(lay_chi_tiet(ma)["ket_qua"]["dong_y_duoc"])

	def test_chi_tiet_so_do_minh_nhap(self):
		ma, _ket_qua = self._cho_duyet()
		with self.set_user(NGUOI_DUYET):
			self.assertFalse(lay_chi_tiet(ma)["tu_nhap_so"])
		for truong in ("owner", "nguoi_nhap_so"):
			frappe.db.set_value(
				"TBYT Marketing Authorization",
				self.so,
				{"owner": "Administrator", "nguoi_nhap_so": "Administrator", truong: NGUOI_DUYET},
			)
			with self.set_user(NGUOI_DUYET):
				self.assertTrue(lay_chi_tiet(ma)["tu_nhap_so"], truong)

	def test_chi_tiet_chu_trang_thai_viet_khac_hoa_thuong(self):
		ma, _ket_qua = self._cho_duyet(trang_thai_vimda="CÒN  hiệu lực")
		with self.set_user(NGUOI_DUYET):
			self.assertTrue(lay_chi_tiet(ma)["ket_qua"]["dong_y_duoc"])

	def test_ngay_vao_tinh_tu_lan_vao_gan_nhat(self):
		"""Có cờ duyệt lại: từ T11, không phải T06. Mở lại phân loại: từ T16, không phải ngày tạo."""
		xem_lai = self._can_xem_lai()
		mo_lai = self._tao()
		with self.set_user(NGUOI_DUYET):
			phan_loai(mo_lai, PL_KHONG_PHAI, "Văn phòng phẩm")
			mo_lai_phan_loai(mo_lai, "Duyệt nhầm")
		for ma, ma_chuyen in ((xem_lai, "T11"), (mo_lai, "T16")):
			frappe.db.set_value("Item", ma, "creation", "2026-12-01 09:00:00")
			frappe.db.set_value("TBYT Status Log", {"mat_hang": ma}, "thoi_diem", "2026-12-02 09:00:00")
			frappe.db.set_value(
				"TBYT Status Log",
				{"mat_hang": ma, "ma_chuyen": ma_chuyen},
				"thoi_diem",
				"2026-12-18 09:00:00",
			)
		with vao_ngay("2026-12-23"):
			rows = self._danh_sach()["rows"]
		self.assertEqual(
			[(d["item_code"], str(d["ngay_vao"]), d["so_ngay_cho"]) for d in rows],
			[(xem_lai, "2026-12-18", 3), (mo_lai, "2026-12-18", 3)],
		)

	def test_chi_tiet_chu_so_huu_va_loai(self):
		hang = make_manufacturer(f"_Test Hang {self.suffix}")
		ma, _ket_qua = self._cho_duyet(
			dong_phu_luc=json.dumps({"chu_so_huu": "Abbott Medical"}), phan_loai_vimda=" C "
		)
		frappe.db.set_value("Item", ma, "default_item_manufacturer", hang)

		def doc():
			with self.set_user(NGUOI_DUYET):
				kq = lay_chi_tiet(ma)
			return kq, next(d for d in kq["so_sanh"] if d["truong"] == "chu_so_huu")

		kq, dong = doc()
		self.assertEqual(kq["ket_qua"]["phan_loai_vimda"], "C")
		self.assertEqual((dong["vimda"], dong["erp_la_hang"]), ("Abbott Medical", False))
		self.assertEqual(dong["erp"], kq["so"]["chu_so_huu"])

		frappe.db.set_value("TBYT Marketing Authorization", self.so, "chu_so_huu", None)
		_kq, dong = doc()
		self.assertEqual((dong["erp"], dong["erp_la_hang"]), (hang, True))

	def test_chi_tiet_du_lieu_hong_va_toi_da_20_dong_lich_su(self):
		ma, _ket_qua = self._cho_duyet(truong_lech="không phải JSON", dong_phu_luc="[1]")
		for _ in range(25):
			chuyen(ma, "T10", TT_CHO_TRA, tu=(TT_CHO_TRA,))
		with self.set_user(NGUOI_DUYET):
			kq = lay_chi_tiet(ma)
			self.assertRaises(frappe.DoesNotExistError, lay_chi_tiet, "_TEST-KHONG-CO")
		self.assertEqual(len(kq["lich_su"]), 20)
		self.assertFalse(any(d["lech"] for d in kq["so_sanh"]))

	def test_chi_tiet_khong_con_viec(self):
		ma = self._tao("Có")
		with self.set_user(NGUOI_DUYET):
			kq = lay_chi_tiet(ma)
		self.assertIsNone(kq["loai_viec"])
		self.assertIsNone(kq["ket_qua"])
