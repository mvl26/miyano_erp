# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Kết quả đối chiếu, duyệt, và các chuyển khi số lưu hành mất hiệu lực hoặc đổi (FR-08, FR-11)."""

from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, getdate, today

from miyano_erp.tbyt import trang_thai as mod_trang_thai
from miyano_erp.tbyt.co_mua_ban import duoc_phep
from miyano_erp.tbyt.constants import (
	AUTH_STATUS_EXPIRED,
	AUTH_STATUS_PENDING,
	AUTH_STATUS_REVOKED,
	AUTH_STATUS_VALID,
	KL_HET_HIEU_LUC,
	KL_KHONG_KHOP,
	KL_KHONG_THAY,
	KL_KHOP,
	KL_MOT_PHAN,
	NHOM_PHU_KIEN,
	NHOM_RUO,
	NHOM_THUONG,
	QD_DA_HUY,
	QD_DONG_Y,
	QD_KHONG_DONG_Y,
	QD_TU_DONG,
	TH_TON_TRUOC_2022,
	TT_CHO_NCC,
	TT_CHO_TRA,
	TT_DU_DIEU_KIEN,
	TT_KHONG_PHAI,
	TT_TAM_NGUNG,
)
from miyano_erp.tbyt.doctype.tbyt_marketing_authorization.test_tbyt_marketing_authorization import (
	make_authorization,
	make_manufacturer,
)
from miyano_erp.tbyt.doi_chieu import ghi_ket_qua_tra, xu_ly_tra_lai
from miyano_erp.tbyt.duyet import duyet_doi_chieu, xem_lai, yeu_cau_tra_lai
from miyano_erp.tbyt.tests.test_item_fields import make_item_group
from miyano_erp.tbyt.tests.tien_ich import (
	bat_kiem_soat,
	chup_cai_dat,
	dat_nguoi_duyet,
	tao_nguoi,
	thu_tu_khoa,
	tra_cai_dat,
	vao_ngay,
)
from miyano_erp.tbyt.trang_thai import PhienKhacVuaDoi, chuyen

NGUOI_DUYET = "tbyt-duyet-dc@example.com"
SO = "TBYT Marketing Authorization"
KET_QUA = "TBYT VIMDA Check"


def tao_mat_hang(so=None, **truong):
	return (
		frappe.get_doc(
			{
				"doctype": "Item",
				"item_code": f"_TEST-TBYT-DC-{frappe.generate_hash(length=8)}",
				"item_name": "Mặt hàng thử",
				"item_group": make_item_group("_Test Nhom Thuong", la_tbyt=0),
				"stock_uom": "Nos",
				"is_stock_item": 0,
				"tbyt_lua_chon": "Có",
				"tbyt_nhom": NHOM_THUONG,
				"so_luu_hanh": so,
				**truong,
			}
		)
		.insert()
		.name
	)


def item(ma, truong="tbyt_trang_thai"):
	return frappe.db.get_value("Item", ma, truong)


def co(ma):
	return item(ma, ["is_purchase_item", "is_sales_item"])


def cac_ma(ma):
	"""Mã các lần chuyển, từ cũ tới mới."""
	return frappe.get_all("TBYT Status Log", {"mat_hang": ma}, pluck="ma_chuyen", order_by="creation")


def quyet_dinh(ket_qua):
	return frappe.db.get_value(KET_QUA, ket_qua, "quyet_dinh")


def ket_qua_dat(ma, ket_luan=KL_KHOP, **truong):
	mac_dinh = {"trang_thai_vimda": AUTH_STATUS_VALID, "so_luu_hanh": item(ma, "so_luu_hanh")}
	return ghi_ket_qua_tra(ma, ket_luan, **{**mac_dinh, **truong})


def bat_co_tay(ma, hanh_dong="Bật", co_nao="bán", han=None):
	"""Dòng cờ tay của người duyệt, không qua `dat_co_tay` để khỏi phải có tệp thật."""
	frappe.get_doc(
		{
			"doctype": "TBYT Manual Flag",
			"mat_hang": ma,
			"co": co_nao,
			"hanh_dong": hanh_dong,
			"truong_hop": TH_TON_TRUOC_2022,
			"ly_do": "Tồn cũ",
			"ngay_het_han": han or add_days(today(), 30),
		}
	).insert(ignore_permissions=True)
	mod_trang_thai.ghi_co(ma)


def co_tay(ma):
	return frappe.get_all(
		"TBYT Manual Flag", {"mat_hang": ma}, ["co", "hanh_dong", "ly_do"], order_by="creation"
	)


class NenDoiChieu(FrappeTestCase):
	def setUp(self):
		self.addCleanup(tra_cai_dat, chup_cai_dat())
		self.addCleanup(frappe.set_user, "Administrator")
		self.suffix = frappe.generate_hash(length=6)
		tao_nguoi(NGUOI_DUYET, "Item Manager")
		dat_nguoi_duyet(NGUOI_DUYET)
		bat_kiem_soat()
		self.so = self._tao_so("1")

	def _tao_so(self, duoi, **truong):
		return make_authorization(
			so_luu_hanh=f"_TEST-SLH-DC-{self.suffix}-{duoi}", **{"phan_loai": "C", **truong}
		).name

	def _du_dieu_kien(self, so=None, **truong):
		ma = tao_mat_hang(so or self.so, **truong)
		chuyen(ma, "T06", TT_DU_DIEU_KIEN, tu=(TT_CHO_TRA,))
		return ma

	def _duyet(self, ket_qua, dong_y=1, **doi_so):
		with self.set_user(NGUOI_DUYET):
			duyet_doi_chieu(ket_qua, dong_y, **doi_so)

	def _doi_so(self, **truong):
		doc = frappe.get_doc(SO, self.so)
		doc.update(truong)
		doc.save()


class TestGhiKetQua(NenDoiChieu):
	def test_ghi_ket_qua(self):
		ma = tao_mat_hang(self.so)
		cu = ket_qua_dat(ma)
		with vao_ngay(add_days(today(), 1)):
			moi = ket_qua_dat(ma, KL_MOT_PHAN, ma_ho_so="HS-1", dong_phu_luc="[]")
		self.assertEqual((quyet_dinh(cu), quyet_dinh(moi) or ""), (QD_DA_HUY, ""))
		self.assertEqual(
			frappe.db.get_value(KET_QUA, moi, ["mat_hang", "so_luu_hanh", "ket_luan", "ma_ho_so"]),
			(ma, self.so, KL_MOT_PHAN, "HS-1"),
		)
		self.assertEqual(item(ma, "tbyt_ngay_tra"), getdate(add_days(today(), 1)))
		self.assertEqual(item(ma), TT_CHO_TRA)

	def test_khong_tim_thay_tu_dong(self):
		ma = tao_mat_hang(self.so)
		ket_qua = ghi_ket_qua_tra(ma, KL_KHONG_THAY, so_luu_hanh=self.so)
		self.assertEqual((item(ma), cac_ma(ma)[-1], quyet_dinh(ket_qua)), (TT_CHO_NCC, "T07", QD_TU_DONG))

	def test_chi_mat_hang_cho_tra_can_nguoi_duyet(self):
		ma = self._du_dieu_kien()
		ket_qua = ghi_ket_qua_tra(ma, KL_KHONG_THAY, so_luu_hanh=self.so)
		self.assertEqual((item(ma), quyet_dinh(ket_qua)), (TT_DU_DIEU_KIEN, QD_TU_DONG))

	def test_ket_qua_cua_so_khac_bi_tu_choi(self):
		"""Mặt hàng đổi số trong lúc đang tra: kết quả của số cũ không được ghi."""
		ma, chua_co_so = tao_mat_hang(self.so), tao_mat_hang()
		cu = ket_qua_dat(ma)
		for ten, so in ((ma, self._tao_so("2")), (ma, None), (chua_co_so, None)):
			with self.subTest(ten=ten, so=so):
				self.assertRaises(frappe.ValidationError, ghi_ket_qua_tra, ten, KL_KHONG_THAY, so_luu_hanh=so)
		self.assertRaises(TypeError, ghi_ket_qua_tra, ma, KL_KHOP)
		self.assertEqual((item(ma), quyet_dinh(cu) or ""), (TT_CHO_TRA, ""))


class TestDuyetDoiChieu(NenDoiChieu):
	def test_so_da_qua_han(self):
		"""FR-12 điểm 3: đến ngày hết hạn là phải ngưng, nên không được duyệt."""
		for so_ngay, duoc in ((-1, False), (0, False), (1, True)):
			with self.subTest(so_ngay=so_ngay):
				so = self._tao_so(f"HAN{so_ngay}", khong_thoi_han=0, ngay_het_han=add_days(today(), so_ngay))
				ma = tao_mat_hang(so)
				ket_qua = ket_qua_dat(ma)
				if duoc:
					self._duyet(ket_qua)
					self.assertEqual(item(ma), TT_DU_DIEU_KIEN)
				else:
					with self.assertRaisesRegex(frappe.ValidationError, "Expiry Date"):
						self._duyet(ket_qua)
					self.assertEqual((item(ma), quyet_dinh(ket_qua) or ""), (TT_CHO_TRA, ""))

	def test_nguoi_dien_so_khong_tu_duyet(self):
		"""TC-26: A tạo bản ghi chưa có số, B điền số thì B cũng không được duyệt."""
		khac = tao_nguoi("tbyt-duyet-dc-2@example.com", "Item Manager")
		dat_nguoi_duyet(NGUOI_DUYET, khac)
		so = frappe.get_doc(
			{
				"doctype": SO,
				"phan_loai": "C",
				"chu_so_huu": make_manufacturer(),
				"trang_thai": AUTH_STATUS_PENDING,
				"nguoi_nhap_so": khac,
			}
		).insert()
		self.assertFalse(so.nguoi_nhap_so)
		with self.set_user(NGUOI_DUYET):
			doc = frappe.get_doc(SO, so.name)
			doc.update({"so_luu_hanh": f"_TEST-DC-{self.suffix}-8", "nguoi_nhap_so": khac})
			doc.save()
		self.assertEqual(frappe.db.get_value(SO, so.name, "nguoi_nhap_so"), NGUOI_DUYET)

		ma = tao_mat_hang(so.name)
		ket_qua = ket_qua_dat(ma, ngay_cap="2026-01-01")
		self.assertRaises(frappe.PermissionError, self._duyet, ket_qua)
		self.assertRaises(frappe.PermissionError, self._duyet, ket_qua, 0, ly_do="x")
		with self.set_user(khac):
			duyet_doi_chieu(ket_qua, 1)
		self.assertEqual(item(ma), TT_DU_DIEU_KIEN)
		# Đồng ý lưu bản ghi số nhưng không đổi chữ số.
		self.assertEqual(frappe.db.get_value(SO, so.name, "nguoi_nhap_so"), NGUOI_DUYET)

	def test_nguoi_nhap_so_chi_doi_khi_chu_so_doi(self):
		self.assertEqual(frappe.db.get_value(SO, self.so, "nguoi_nhap_so"), "Administrator")
		so = frappe.db.get_value(SO, self.so, "so_luu_hanh")
		with self.set_user(NGUOI_DUYET):
			self._doi_so(so_luu_hanh=f" {so.lower()} ", nguoi_nhap_so=NGUOI_DUYET)
			self.assertEqual(frappe.db.get_value(SO, self.so, "nguoi_nhap_so"), "Administrator")
			self._doi_so(so_luu_hanh=f"{so}-9")
			self.assertEqual(frappe.db.get_value(SO, self.so, "nguoi_nhap_so"), NGUOI_DUYET)
		self.assertFalse(frappe.copy_doc(frappe.get_doc(SO, self.so), ignore_no_copy=False).nguoi_nhap_so)

	def test_ban_ghi_cu_khong_biet_nguoi_nhap_so(self):
		frappe.db.set_value(SO, self.so, "nguoi_nhap_so", None)
		ma = tao_mat_hang(self.so)
		self._duyet(ket_qua_dat(ma))
		self.assertEqual(item(ma), TT_DU_DIEU_KIEN)
		self.assertFalse(frappe.db.get_value(SO, self.so, "nguoi_nhap_so"))

	def test_chu_con_hieu_luc_viet_khac(self):
		ma = tao_mat_hang(self.so)
		self._duyet(ket_qua_dat(ma, trang_thai_vimda=" CÒN  hiệu lực\n"))
		self.assertEqual(item(ma), TT_DU_DIEU_KIEN)
		ket_qua = ket_qua_dat(ma, trang_thai_vimda="còn hiệu lực ")
		self.assertIsNone(xu_ly_tra_lai(ma, ket_qua, thay_doi=False, con_trong_phu_luc=True))

	def test_loi_o_buoc_nao_cung_chua_ghi_quyet_dinh(self):
		"""Không dựa vào rollback của request: gọi trong cùng giao dịch vẫn không được ghi dở."""
		so = self._tao_so("LOI")
		ma = tao_mat_hang(so)
		ket_qua = ket_qua_dat(ma)
		frappe.db.set_value(SO, so, "ngay_cap", None)
		self.assertRaises(frappe.ValidationError, self._duyet, ket_qua)
		self.assertFalse(quyet_dinh(ket_qua))

	def test_dong_y_khop(self):
		"""TC-24."""
		so = frappe.get_doc(
			{
				"doctype": SO,
				"so_luu_hanh": f"_TEST-DC-CHO-{self.suffix}",
				"phan_loai": "C",
				"chu_so_huu": make_manufacturer(),
				"trang_thai": AUTH_STATUS_PENDING,
			}
		).insert()
		ma = tao_mat_hang(so.name)
		ket_qua = ket_qua_dat(ma, ngay_cap="2026-02-03", phan_loai_vimda="D")
		self.assertEqual(co(ma), (0, 0))

		self._duyet(ket_qua, ly_do="Đã xem phụ lục")
		self.assertEqual((item(ma), co(ma), cac_ma(ma)), (TT_DU_DIEU_KIEN, (1, 1), ["T03", "T06"]))
		self.assertEqual(
			frappe.db.get_value(SO, so.name, ["trang_thai", "phan_loai", "ngay_cap", "khong_thoi_han"]),
			(AUTH_STATUS_VALID, "D", getdate("2026-02-03"), 1),
		)
		self.assertEqual(
			frappe.db.get_value(KET_QUA, ket_qua, ["quyet_dinh", "nguoi_duyet", "ly_do_duyet"]),
			(QD_DONG_Y, NGUOI_DUYET, "Đã xem phụ lục"),
		)

	def test_duyet_khong_dong_toi_mat_hang_chung_so(self):
		"""Ghi phân loại, ngày cấp theo VIMDA không phải là đổi số."""
		dang_ban, cho_ncc, cho_tra = (
			self._du_dieu_kien(),
			tao_mat_hang(self.so),
			tao_mat_hang(self.so),
		)
		chuyen(cho_ncc, "T07", TT_CHO_NCC, tu=(TT_CHO_TRA,))
		ket_qua_kia = ket_qua_dat(cho_tra)
		ma = tao_mat_hang(self.so)
		truoc = {x: cac_ma(x) for x in (dang_ban, cho_ncc, cho_tra)}
		self._duyet(ket_qua_dat(ma, phan_loai_vimda="D", ngay_cap="2026-03-01"))
		self.assertEqual({x: cac_ma(x) for x in truoc}, truoc)
		self.assertFalse(quyet_dinh(ket_qua_kia))

	def test_khop_mot_phan(self):
		"""TC-25."""
		dong_y, khong = tao_mat_hang(self.so), tao_mat_hang(self.so)
		self._duyet(ket_qua_dat(dong_y, KL_MOT_PHAN))
		self.assertEqual(item(dong_y), TT_DU_DIEU_KIEN)

		ket_qua = ket_qua_dat(khong, KL_MOT_PHAN)
		self.assertRaises(frappe.ValidationError, self._duyet, ket_qua, 0, ly_do=" ")
		self.assertFalse(quyet_dinh(ket_qua))
		self._duyet(ket_qua, 0, ly_do="Sai mã")
		self.assertEqual((item(khong), cac_ma(khong)[-1], co(khong)), (TT_CHO_NCC, "T07", (0, 0)))
		self.assertEqual(quyet_dinh(ket_qua), QD_KHONG_DONG_Y)

	def test_khong_tu_duyet_so_minh_nhap(self):
		"""TC-26 phần 1."""
		frappe.db.set_value(SO, self.so, "owner", NGUOI_DUYET)
		ma = tao_mat_hang(self.so)
		ket_qua = ket_qua_dat(ma)
		self.assertRaises(frappe.PermissionError, self._duyet, ket_qua)
		self.assertRaises(frappe.PermissionError, self._duyet, ket_qua, 0, ly_do="x")
		self.assertEqual((item(ma), quyet_dinh(ket_qua) or ""), (TT_CHO_TRA, ""))

	def test_chi_nguoi_duyet(self):
		ma = tao_mat_hang(self.so)
		ket_qua = ket_qua_dat(ma)
		# Administrator không có tên trong danh sách.
		self.assertRaises(frappe.PermissionError, duyet_doi_chieu, ket_qua, 1)
		self.assertRaises(frappe.PermissionError, xem_lai, ma, 1, "x")
		self.assertRaises(frappe.PermissionError, yeu_cau_tra_lai, ma, "x")

	def test_bam_sau_bi_tu_choi(self):
		"""TC-26 phần 2."""
		ma = tao_mat_hang(self.so)
		ket_qua = ket_qua_dat(ma)
		self._duyet(ket_qua)
		with self.assertRaisesRegex(frappe.ValidationError, "reload"):
			self._duyet(ket_qua, 0, ly_do="Không đạt")
		self.assertEqual((quyet_dinh(ket_qua), item(ma)), (QD_DONG_Y, TT_DU_DIEU_KIEN))

	def test_khong_dong_y_duoc_so_khong_dat(self):
		for ket_luan, truong in (
			(KL_KHONG_KHOP, {}),
			(KL_HET_HIEU_LUC, {}),
			(KL_KHOP, {"bi_thu_hoi": 1}),
			(KL_KHOP, {"trang_thai_vimda": "Hết hiệu lực"}),
			(KL_KHOP, {"trang_thai_vimda": None}),
		):
			with self.subTest(ket_luan=ket_luan, **truong):
				ma = tao_mat_hang(self.so)
				ket_qua = ket_qua_dat(ma, ket_luan, **truong)
				self.assertRaises(frappe.ValidationError, self._duyet, ket_qua)
				self.assertEqual((item(ma), quyet_dinh(ket_qua) or ""), (TT_CHO_TRA, ""))
				self._duyet(ket_qua, 0, ly_do="Số không đạt")
				self.assertEqual(item(ma), TT_CHO_NCC)

	def test_tu_choi_khi_mat_hang_da_khac(self):
		ma = tao_mat_hang(self.so)
		ket_qua = ket_qua_dat(ma)
		# Ghi thẳng DB: đường thường đã huỷ kết luận, đây là chốt cuối.
		frappe.db.set_value("Item", ma, "so_luu_hanh", self._tao_so("2"))
		self.assertRaises(frappe.ValidationError, self._duyet, ket_qua)
		frappe.db.set_value("Item", ma, {"so_luu_hanh": self.so, "tbyt_trang_thai": TT_CHO_NCC})
		self.assertRaises(frappe.ValidationError, self._duyet, ket_qua)
		self.assertRaises(frappe.DoesNotExistError, self._duyet, "khong-co")

	def test_nguoi_duyet_bo_sung_nhom(self):
		may_chu = tao_mat_hang(self.so)
		ma = tao_mat_hang(self.so, tbyt_nhom=None)
		ket_qua = ket_qua_dat(ma)
		for doi_so in (
			{},
			{"nhom": NHOM_RUO},
			{"nhom": "Lạ"},
			{"nhom": NHOM_PHU_KIEN},
			{"nhom": NHOM_PHU_KIEN, "may_chu": ma},
			{"nhom": NHOM_PHU_KIEN, "may_chu": ma.lower()},
			{"nhom": NHOM_PHU_KIEN, "may_chu": "khong-co"},
		):
			with self.subTest(**doi_so):
				self.assertRaises(frappe.ValidationError, self._duyet, ket_qua, **doi_so)
				self.assertFalse(quyet_dinh(ket_qua))
		self._duyet(ket_qua, nhom=NHOM_PHU_KIEN, may_chu=may_chu, hang_hoa_thong_thuong=1)
		self.assertEqual(
			item(ma, ["tbyt_nhom", "tbyt_may_chu", "tbyt_hang_hoa_thong_thuong"]),
			(NHOM_PHU_KIEN, may_chu, 1),
		)

	def test_nguoi_duyet_dat_nhom_nhap_hang(self):
		"""FR-03 điểm 4: không đưa thì giữ, đưa thì ghi, giá trị sai thì chưa quyết gì."""
		for gui, con_lai in ((None, "Thiết bị"), ("Vật tư tiêu hao", "Vật tư tiêu hao")):
			ma = tao_mat_hang(self._tao_so(f"NN{len(con_lai)}"), tbyt_nhom_nhap_hang="Thiết bị")
			ket_qua = ket_qua_dat(ma)
			with self.assertRaises(frappe.ValidationError):
				self._duyet(ket_qua, nhom_nhap_hang="Khác")
			self.assertFalse(quyet_dinh(ket_qua))
			self._duyet(ket_qua, nhom_nhap_hang=gui)
			self.assertEqual(item(ma, "tbyt_nhom_nhap_hang"), con_lai)

	def test_nhom_ruo_cu_coi_nhu_chua_co(self):
		"""Mặt hàng từng là RUO, mở lại phân loại rồi đổi sang "Có" vẫn mang nhóm RUO."""
		ma = tao_mat_hang(self.so, tbyt_nhom=NHOM_RUO)
		ket_qua = ket_qua_dat(ma)
		self.assertRaises(frappe.ValidationError, self._duyet, ket_qua)
		self._duyet(ket_qua, nhom=NHOM_THUONG)
		self.assertEqual(item(ma, "tbyt_nhom"), NHOM_THUONG)

	def test_hang_hoa_thong_thuong(self):
		giu = tao_mat_hang(self.so)
		frappe.db.set_value("Item", giu, "tbyt_hang_hoa_thong_thuong", 1)
		self._duyet(ket_qua_dat(giu))
		self.assertEqual(item(giu, "tbyt_hang_hoa_thong_thuong"), 1)

		loai_a = tao_mat_hang(self._tao_so("A", phan_loai="A"))
		ket_qua = ket_qua_dat(loai_a)
		self.assertRaises(frappe.ValidationError, self._duyet, ket_qua, hang_hoa_thong_thuong=1)
		self.assertFalse(quyet_dinh(ket_qua))

	def test_loai_vimda_trai_voi_so(self):
		so = make_authorization(so_luu_hanh=f"26{self.suffix}/PCBA-HN", phan_loai="A").name
		ma = tao_mat_hang(so)
		self.assertRaises(frappe.ValidationError, self._duyet, ket_qua_dat(ma, phan_loai_vimda="B"))
		self.assertEqual(frappe.db.get_value(SO, so, "phan_loai"), "A")


class TestTraLai(NenDoiChieu):
	def _tra_lai(self, ma, *, thay_doi=False, con=True, ket_luan=KL_KHOP, **truong):
		ket_qua = ket_qua_dat(ma, ket_luan, **truong)
		return xu_ly_tra_lai(ma, ket_qua, thay_doi=thay_doi, con_trong_phu_luc=con)

	def test_tra_lai(self):
		"""TC-30, 32, 33."""
		nhu_cu, thay_doi, mat_dong = (self._du_dieu_kien() for _ in range(3))
		self.assertIsNone(self._tra_lai(nhu_cu))
		self.assertEqual(item(nhu_cu, ["tbyt_trang_thai", "tbyt_can_duyet_lai"]), (TT_DU_DIEU_KIEN, 0))
		self.assertEqual(item(nhu_cu, "tbyt_ngay_tra"), getdate(today()))
		self.assertEqual(cac_ma(nhu_cu), ["T03", "T06"])

		self.assertEqual(self._tra_lai(thay_doi, thay_doi=True), "T11")
		self.assertEqual(item(thay_doi, ["tbyt_trang_thai", "tbyt_can_duyet_lai"]), (TT_DU_DIEU_KIEN, 1))
		self.assertEqual((co(thay_doi), cac_ma(thay_doi)[-1]), ((1, 1), "T11"))

		self.assertEqual(self._tra_lai(mat_dong, thay_doi=True, con=False), "T12")
		self.assertEqual((item(mat_dong), co(mat_dong)), (TT_CHO_NCC, (0, 0)))

	def test_thu_hoi_thang_moi_thay_doi_khac(self):
		for truong, trang_thai_so in (
			({"bi_thu_hoi": 1}, AUTH_STATUS_REVOKED),
			({"ket_luan": KL_HET_HIEU_LUC}, AUTH_STATUS_EXPIRED),
			({"trang_thai_vimda": "Đã hết hạn"}, AUTH_STATUS_EXPIRED),
		):
			with self.subTest(**truong):
				so = self._tao_so(frappe.generate_hash(length=4))
				ma, chung_so = self._du_dieu_kien(so), self._du_dieu_kien(so)
				self.assertEqual(self._tra_lai(ma, thay_doi=True, con=False, **truong), "T09")
				self.assertEqual((item(ma), item(chung_so)), (TT_TAM_NGUNG, TT_TAM_NGUNG))
				self.assertEqual((cac_ma(ma)[-1], cac_ma(chung_so)[-1]), ("T09", "T09"))
				self.assertEqual(frappe.db.get_value(SO, so, "trang_thai"), trang_thai_so)

	def test_khoa_so_truoc_mat_hang(self):
		"""Tra lại ra T09 thì ghi số: khoá Item trước là deadlock với đặt cờ tay, duyệt, tác vụ đêm."""
		for noi_tiep in (False, True):
			with self.subTest(noi_tiep=noi_tiep):
				ma = self._du_dieu_kien(self._tao_so(frappe.generate_hash(length=4)))
				if noi_tiep:
					thu_tu = thu_tu_khoa(lambda: self._tra_lai(ma, bi_thu_hoi=1), SO, "Item")
				else:
					ket_qua = []
					ghi = thu_tu_khoa(lambda: ket_qua.append(ket_qua_dat(ma, bi_thu_hoi=1)), SO, "Item")
					self.assertEqual(ghi, [SO, "Item"])
					thu_tu = thu_tu_khoa(
						lambda: xu_ly_tra_lai(ma, ket_qua[0], thay_doi=False, con_trong_phu_luc=True),
						SO,
						"Item",
					)
				self.assertEqual(thu_tu, [SO, "Item"])
				self.assertEqual(cac_ma(ma)[-1], "T09")

	def test_ban_ghi_so_cu_khong_luu_duoc_van_tam_ngung(self):
		"""Bản ghi nhập trước khi có kiểm định dạng: việc chặn mua bán không chờ sửa dữ liệu."""
		ma = self._du_dieu_kien()
		frappe.db.set_value(SO, self.so, "so_luu_hanh", f"{self.suffix}DKLH/BYT-HTTB")
		frappe.clear_messages()
		self.assertEqual(self._tra_lai(ma, bi_thu_hoi=1), "T09")
		self.assertFalse(frappe.get_message_log(), "Lỗi đã xử lý xong thì không hiện hộp thoại")
		self.assertEqual((item(ma), co(ma)), (TT_TAM_NGUNG, (0, 0)))
		self.assertEqual(frappe.db.get_value(SO, self.so, "trang_thai"), AUTH_STATUS_REVOKED)

	def test_khong_con_du_dieu_kien_thi_thoi(self):
		ma = tao_mat_hang(self.so)
		self.assertIsNone(self._tra_lai(ma, bi_thu_hoi=1))
		self.assertEqual(item(ma), TT_CHO_TRA)

	def test_ket_qua_cua_mat_hang_khac(self):
		ma, khac = self._du_dieu_kien(), self._du_dieu_kien()
		ket_qua = ket_qua_dat(khac)
		self.assertRaises(ValueError, xu_ly_tra_lai, ma, ket_qua, thay_doi=False, con_trong_phu_luc=False)

	def test_xem_lai_va_tra_lai_so_cu(self):
		"""TC-32 "Vẫn đạt", TC-66."""
		dat, khong_dat = self._du_dieu_kien(), self._du_dieu_kien()
		for ma in (dat, khong_dat):
			self._tra_lai(ma, thay_doi=True)
		with self.set_user(NGUOI_DUYET):
			self.assertRaises(frappe.ValidationError, xem_lai, dat, 1, " ")
			xem_lai(dat, 1, "Chỉ đổi địa chỉ")
			xem_lai(khong_dat, 0, "Đổi nhà máy")
			self.assertRaises(frappe.ValidationError, xem_lai, dat, 0, "Bấm sau")
		self.assertEqual(item(dat, ["tbyt_trang_thai", "tbyt_can_duyet_lai"]), (TT_DU_DIEU_KIEN, 0))
		self.assertEqual(co(dat), (1, 1))
		self.assertTrue(
			frappe.db.exists(
				"TBYT Status Log", {"mat_hang": dat, "nguoi": NGUOI_DUYET, "ly_do": ("like", "Vẫn đạt%")}
			)
		)
		self.assertEqual(item(khong_dat, ["tbyt_trang_thai", "tbyt_can_duyet_lai"]), (TT_CHO_NCC, 0))
		self.assertEqual((co(khong_dat), cac_ma(khong_dat)[-1]), ((0, 0), "T15"))

		tam_ngung = self._du_dieu_kien()
		self._doi_so(trang_thai=AUTH_STATUS_EXPIRED)
		with self.set_user(NGUOI_DUYET):
			self.assertRaises(frappe.ValidationError, yeu_cau_tra_lai, tam_ngung, "")
			yeu_cau_tra_lai(tam_ngung, "VIMDA đã sửa")
			self.assertRaises(frappe.ValidationError, yeu_cau_tra_lai, tam_ngung, "Bấm sau")
		self.assertEqual((item(tam_ngung), cac_ma(tam_ngung)[-1], co(tam_ngung)), (TT_CHO_TRA, "T17", (0, 0)))
		# Tra lại thấy còn hiệu lực, duyệt: bản ghi số trở lại Còn hiệu lực.
		self._duyet(ket_qua_dat(tam_ngung))
		self.assertEqual(frappe.db.get_value(SO, self.so, "trang_thai"), AUTH_STATUS_VALID)


class TestSoLuuHanhDoi(NenDoiChieu):
	def test_thu_hoi_moi_mat_hang_cung_so(self):
		"""TC-38."""
		a, b = self._du_dieu_kien(), self._du_dieu_kien()
		bat_co_tay(a)
		bat_co_tay(b, "Tắt", "mua")
		self._doi_so(trang_thai=AUTH_STATUS_REVOKED)
		for ma in (a, b):
			self.assertEqual((item(ma), co(ma), cac_ma(ma)[-1]), (TT_TAM_NGUNG, (0, 0), "T09"))
		self.assertEqual([(d.co, d.hanh_dong) for d in co_tay(a)], [("bán", "Bật"), ("bán", "Bỏ")])
		self.assertTrue(co_tay(a)[-1].ly_do)
		self.assertEqual([d.hanh_dong for d in co_tay(b)], ["Tắt"])

		# Số rời trạng thái thu hồi: cờ tay cũ không sống lại.
		self._doi_so(trang_thai=AUTH_STATUS_VALID)
		self.assertFalse(duoc_phep(a, "ban"))

	def test_het_hieu_luc_giu_co_tay(self):
		"""FR-13 điểm 3: chỉ thu hồi mới tắt cờ tay."""
		ma = self._du_dieu_kien()
		bat_co_tay(ma)
		self._doi_so(trang_thai=AUTH_STATUS_EXPIRED)
		self.assertEqual((item(ma), co(ma)), (TT_TAM_NGUNG, (0, 1)))

		# Hết hiệu lực rồi mới bị thu hồi: mặt hàng đã Tạm ngưng từ trước vẫn mất cờ tay.
		self._doi_so(trang_thai=AUTH_STATUS_REVOKED)
		self.assertEqual((co(ma), co_tay(ma)[-1].hanh_dong), ((0, 0), "Bỏ"))
		self.assertEqual(cac_ma(ma).count("T09"), 1)

	def test_so_mat_hieu_luc_huy_ket_luan_dat_dang_cho(self):
		dat, khong_dat = tao_mat_hang(self.so), tao_mat_hang(self.so)
		ket_qua_dat_, ket_qua_khong = ket_qua_dat(dat), ket_qua_dat(khong_dat, KL_KHONG_KHOP)
		self._doi_so(trang_thai=AUTH_STATUS_REVOKED)
		self.assertEqual((item(dat), quyet_dinh(ket_qua_dat_)), (TT_CHO_TRA, QD_DA_HUY))
		self.assertFalse(quyet_dinh(ket_qua_khong))

	def test_mot_mat_hang_hong_khong_bo_sot_mat_hang_khac(self):
		cac_ma_hang = sorted(self._du_dieu_kien() for _ in range(3))
		hong = cac_ma_hang[1]
		bat_co_tay(hong)
		goc = mod_trang_thai._ghi_lich_su

		def ghi(item_code, *args):
			if item_code == hong:
				frappe.throw("hỏng")
			goc(item_code, *args)

		frappe.clear_messages()
		with patch.object(mod_trang_thai, "_ghi_lich_su", ghi):
			self._doi_so(trang_thai=AUTH_STATUS_REVOKED)
		for ma in cac_ma_hang:
			self.assertEqual((item(ma), co(ma)), (TT_TAM_NGUNG, (0, 0)))
			self.assertFalse(duoc_phep(ma, "ban"))
		# Việc nào ghi được thì vẫn ghi: chỉ dòng lịch sử hỏng.
		self.assertEqual(co_tay(hong)[-1].hanh_dong, "Bỏ")
		self.assertNotIn("T09", cac_ma(hong))
		self.assertFalse(any("hỏng" in str(m) for m in frappe.get_message_log()))
		self.assertTrue(any(hong in str(m) for m in frappe.get_message_log()))
		self.assertTrue(frappe.db.exists("Error Log", {"method": ("like", f"%{hong}%")}))

	def test_ghi_co_hong_van_du_lich_su_va_bo_co_tay(self):
		"""FR-23 điểm 3; cờ Bật không được sống lại khi số được khôi phục."""
		ma, cho_tra = self._du_dieu_kien(), tao_mat_hang(self.so)
		ket_qua = ket_qua_dat(cho_tra)
		bat_co_tay(ma)
		with patch.object(mod_trang_thai, "ghi_co", side_effect=RuntimeError("hỏng")):
			self._doi_so(trang_thai=AUTH_STATUS_REVOKED)
		self.assertEqual((item(ma), co(ma)), (TT_TAM_NGUNG, (0, 0)))
		self.assertEqual(cac_ma(ma), ["T03", "T06", "T09"])
		self.assertEqual([d.hanh_dong for d in co_tay(ma)], ["Bật", "Bỏ"])
		self.assertEqual(quyet_dinh(ket_qua), QD_DA_HUY)
		self._doi_so(trang_thai=AUTH_STATUS_VALID)
		self.assertFalse(duoc_phep(ma, "ban"))

	def test_xung_dot_khong_bi_nuot(self):
		self._du_dieu_kien()
		with patch.object(mod_trang_thai, "ghi_co", side_effect=frappe.QueryDeadlockError):
			self.assertRaises(frappe.QueryDeadlockError, self._doi_so, trang_thai=AUTH_STATUS_REVOKED)

	def test_doi_chu_so(self):
		du, tam_ngung, cho_tra = self._du_dieu_kien(), self._du_dieu_kien(), tao_mat_hang(self.so)
		chuyen(tam_ngung, "T09", TT_TAM_NGUNG, tu=(TT_DU_DIEU_KIEN,))
		khong_phai = self._du_dieu_kien()
		chuyen(khong_phai, "T02", TT_KHONG_PHAI, tu=(TT_DU_DIEU_KIEN,))
		ket_qua = ket_qua_dat(cho_tra)

		self._doi_so(so_luu_hanh=f"_TEST-SLH-DC-{self.suffix}-99")
		self.assertEqual((item(du), cac_ma(du)[-1], co(du)), (TT_CHO_TRA, "T10", (0, 0)))
		self.assertEqual((item(tam_ngung), cac_ma(tam_ngung)[-1]), (TT_CHO_TRA, "T13"))
		self.assertEqual((item(cho_tra), quyet_dinh(ket_qua)), (TT_CHO_TRA, QD_DA_HUY))
		self.assertEqual(item(khong_phai), TT_KHONG_PHAI)

	def test_luu_lai_khong_doi_so(self):
		ma = self._du_dieu_kien()
		so = frappe.db.get_value(SO, self.so, "so_luu_hanh")
		frappe.db.set_value(SO, self.so, "so_luu_hanh", f" {so} ")
		self._doi_so(hang_nhap_khau=0)
		self.assertEqual(item(ma), TT_DU_DIEU_KIEN)

	def test_ban_ghi_vua_co_so(self):
		so = frappe.get_doc(
			{
				"doctype": SO,
				"phan_loai": "C",
				"chu_so_huu": make_manufacturer(),
				"trang_thai": AUTH_STATUS_PENDING,
			}
		).insert()
		ma = tao_mat_hang(so.name)
		self.assertEqual(item(ma), TT_CHO_NCC)
		so.so_luu_hanh = f"_TEST-DC-{self.suffix}-7"
		so.save()
		self.assertEqual((item(ma), cac_ma(ma)), (TT_CHO_TRA, ["T04", "T08"]))

	def test_dong_y_khoa_so_truoc_mat_hang(self):
		"""Cùng thứ tự với lúc lưu số, nếu không thì duyệt và thu hồi cùng lúc là deadlock."""
		ket_qua = ket_qua_dat(tao_mat_hang(self.so))
		self.assertEqual(thu_tu_khoa(lambda: self._duyet(ket_qua), SO, "Item"), [SO, "Item"])


class TestHaiNguoiDuyet(FrappeTestCase):
	def test_nguoi_sau_nhan_thong_bao_mo_lai(self):
		"""TC-26: hai phiên thật, người sau đã đọc trước khi người trước quyết."""
		chup = chup_cai_dat()
		dat_nguoi_duyet("Administrator")
		so = make_authorization(so_luu_hanh=f"_TEST-DC-KHOA-{frappe.generate_hash(length=6)}", phan_loai="C")
		frappe.db.set_value(SO, so.name, {"owner": "Guest", "nguoi_nhap_so": "Guest"})
		ma = tao_mat_hang(so.name)
		ket_qua = ket_qua_dat(ma)
		chinh = frappe.local.db
		self.addCleanup(self._don, chup, so.name, ma)
		self.addCleanup(setattr, frappe.local, "db", chinh)
		frappe.db.commit()  # phiên kia phải thấy

		self.assertEqual(item(ma), TT_CHO_TRA)
		with self.secondary_connection():
			duyet_doi_chieu(ket_qua, 1)
			frappe.db.commit()
		# `secondary_connection` lần đầu dùng không trả lại kết nối chính khi thoát.
		frappe.local.db = chinh

		with self.assertRaises(PhienKhacVuaDoi):
			duyet_doi_chieu(ket_qua, 0, ly_do="Không đạt")
		frappe.db.rollback()
		self.assertEqual((item(ma), quyet_dinh(ket_qua)), (TT_DU_DIEU_KIEN, QD_DONG_Y))

	def _don(self, chup, so, ma):
		frappe.db.rollback()
		for doctype in ("TBYT Status Log", "TBYT Classification", KET_QUA):
			frappe.db.delete(doctype, {"mat_hang": ma})
		frappe.delete_doc("Item", ma, force=True)
		frappe.delete_doc(SO, so, force=True)
		tra_cai_dat(chup)
		frappe.db.commit()
