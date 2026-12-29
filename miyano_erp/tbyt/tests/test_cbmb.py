# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Tra số CBMB của nhà cung cấp trên VIMDA (FR-17 điểm 3). Không gọi mạng: phiên giả trả hồ sơ mẫu thật."""

from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import getdate

from miyano_erp.tbyt import ho_so_ncc, tac_vu_vimda
from miyano_erp.tbyt.constants import TT_DU_DIEU_KIEN
from miyano_erp.tbyt.ho_so_ncc import CBMB_HET_HIEU_LUC
from miyano_erp.tbyt.tests import test_tac_vu_vimda as t20
from miyano_erp.tbyt.tests.test_doi_chieu import NenDoiChieu, cac_ma, item, tao_mat_hang
from miyano_erp.tbyt.tests.test_vimda_tra_so import PhienGia, bang_thu_hoi, doc_mau
from miyano_erp.tbyt.tests.tien_ich import CAI_DAT, gia_giao_dich, thu_tu_khoa, vao_ngay
from miyano_erp.tbyt.vimda import tra_so
from miyano_erp.tbyt.vimda.doc_trang import DA_THU_HOI
from miyano_erp.tbyt.vimda.ket_noi import DangTraVimda, LoiVimda

CBMB, MA_HO_SO = "220001975/PCBMB-HN", "000.00.19.H26-220629-0039"
BOM = t20.BOM
CON = "Còn hiệu lực"
SAI_DANG = (
	" ",
	"Chưa có",
	"220001975",
	"20001975/PCBMB-HN",
	"220001975/PCBMB",
	"220001975/PCBMB-1",
	"260002566/PCBB-HCM",
	"2602598ĐKLH/HTTB-ĐKKD",
)
KHONG_LAM = {
	"so_da_tra": [],
	"chuyen": [],
	"so_loi": [],
	"mat_hang_loi": [],
	"cbmb_moi_het": [],
	"cbmb_van_het": [],
	"ncc_loi": [],
}


def het_han():
	return PhienGia("cbmb", danh_sach=doc_mau("cbmb/danh_sach.html").replace(CON, "Hết hiệu lực").lstrip())


class TestTraSoCBMB(FrappeTestCase):
	def test_tim_thay(self):
		phien = PhienGia("cbmb")
		dong = tra_so.tra_cbmb(phien, CBMB)
		self.assertEqual((dong.so, dong.ma_ho_so, dong.trang_thai), (CBMB, MA_HO_SO, CON))
		self.assertEqual(phien.goi, [("danh_sach", CBMB), ("thu_hoi", MA_HO_SO)])

	def test_cach_viet_so(self):
		for so in (
			" 220001975/pcbmb-hn ",
			"220001975 / PCBMB-HN",
			"220001975/PCBMB\u2013HN",
			"220001975/PCBMB\u2011HN",
		):
			with self.subTest(so):
				self.assertEqual(tra_so.tra_cbmb(PhienGia("cbmb"), so).so, CBMB)

	def test_khop_mot_phan_khong_phai_la_thay(self):
		for so in ("220001975/PCBMB-HCM", "220001975/PCBMB-H"):
			with self.subTest(so):
				self.assertIsNone(tra_so.tra_cbmb(PhienGia("cbmb"), so))

	def test_thu_hoi(self):
		"""Còn ở trang Kết quả hay đã biến mất thì cũng thấy ở trang Thu hồi."""
		con_dong = PhienGia("cbmb", thu_hoi=bang_thu_hoi(MA_HO_SO))
		self.assertEqual(tra_so.tra_cbmb(con_dong, CBMB).trang_thai, DA_THU_HOI)
		mat_dong = PhienGia(thu_hoi="thu_hoi.html", so_thu_hoi=CBMB)
		self.assertEqual(tra_so.tra_cbmb(mat_dong, CBMB).trang_thai, DA_THU_HOI)
		self.assertEqual(mat_dong.goi, [("danh_sach", CBMB), ("thu_hoi", CBMB)])

	def test_khong_thay(self):
		phien = PhienGia()
		self.assertIsNone(tra_so.tra_cbmb(phien, CBMB))
		self.assertEqual(phien.loai_da_goi(), ["danh_sach", "thu_hoi"])

	def test_sai_dang_thi_khong_hoi_cong(self):
		phien = PhienGia("cbmb")
		for so in SAI_DANG:
			with self.subTest(so):
				self.assertRaises(ValueError, tra_so.tra_cbmb, phien, so)
		self.assertEqual(phien.goi, [])

	def test_hau_to_bat_ky(self):
		for so in ("220001975/PCBMB-ĐN", "220001975/PCBMB-CT"):
			phien = PhienGia(thu_hoi="thu_hoi.html", so_thu_hoi=so)
			self.assertEqual(tra_so.tra_cbmb(phien, so).trang_thai, DA_THU_HOI)


class TestTraCBMB(NenDoiChieu):
	_so_that = t20.TestTraHangMoi._so_that
	noi_dung_tep = t20.TestTraHangMoi.noi_dung_tep

	def setUp(self):
		super().setUp()
		self.addCleanup(frappe.db.rollback)
		gia_giao_dich(self)
		# NCC, mặt hàng có sẵn trên site không được lẫn vào lượt tra của bài
		frappe.db.sql("update `tabSupplier` set tbyt_so_cbmb = null")
		frappe.db.sql("update `tabItem` set disabled = 1 where tbyt_trang_thai = %s", TT_DU_DIEU_KIEN)
		frappe.db.set_single_value(CAI_DAT, "bat_tra_vimda", 1)
		self.addCleanup(frappe.cache.delete_keys, tac_vu_vimda.KHOA_LOI)
		self.chu = {}
		self.ncc = self._ncc("A", tbyt_so_cbmb=CBMB)

	def _ncc(self, ten, **truong):
		doc = frappe.new_doc("Supplier")
		doc.supplier_name = f"_Test TBYT CBMB {ten} {self.suffix}"
		doc.supplier_group = frappe.db.get_value("Supplier Group", {"is_group": 0})
		ma = doc.insert(ignore_permissions=True).name
		frappe.db.set_value("Supplier", ma, truong)
		return ma

	def _dem(self, ngay="2026-12-01", gio="22:00:00", **theo_so):
		self.phien = t20.PhienNhieuSo(self, **(theo_so or {CBMB: PhienGia("cbmb")}))
		with vao_ngay(ngay, gio), patch.object(tac_vu_vimda, "PhienVimda", lambda: self.phien):
			return tac_vu_vimda.chay_tra_lai()

	def _kq(self, ncc=None):
		trang_thai, ngay = frappe.db.get_value("Supplier", ncc or self.ncc, ho_so_ncc.KET_QUA_CBMB)
		return trang_thai or None, ngay

	def _dat_kq(self, trang_thai=CON, ngay="2026-11-01", ncc=None):
		frappe.db.set_value(
			"Supplier", ncc or self.ncc, {"tbyt_cbmb_trang_thai": trang_thai, "tbyt_cbmb_ngay_tra": ngay}
		)

	def _hang(self, ncc, nhom=None):
		ma = self._du_dieu_kien()
		frappe.db.set_value("Item", ma, "tbyt_ngay_tra", "2026-11-30")  # chưa đến hạn tra lại
		if nhom:
			frappe.db.set_value("Item", ma, "item_group", nhom)
		doc = frappe.get_doc("Item", ma)
		doc.append("supplier_items", {"supplier": ncc, "is_default": 1}).db_insert()
		return ma

	# --- Kết quả ---

	def test_con_hieu_luc(self):
		truoc = frappe.db.get_value("Supplier", self.ncc, "modified")
		self.assertEqual(self._dem(), KHONG_LAM)
		self.assertEqual(self._kq(), (CON, getdate("2026-12-01")))
		self.assertTrue(ho_so_ncc.cbmb_dat(self.ncc))
		self.assertEqual(frappe.db.get_value("Supplier", self.ncc, "modified"), truoc)

	def test_het_hieu_luc(self):  # TC-52
		ma = self._hang(self.ncc)
		nhom = item(ma, "item_group")
		truoc = (frappe.db.get_value("Item", ma, "*"), cac_ma(ma))
		for ten, gia in (
			("trạng thái khác", het_han()),
			("không thấy", PhienGia()),
			("thu hồi, còn dòng", PhienGia("cbmb", thu_hoi=bang_thu_hoi(MA_HO_SO))),
			("thu hồi, mất dòng", PhienGia(thu_hoi="thu_hoi.html", so_thu_hoi=CBMB)),
		):
			with self.subTest(ten):
				self._dat_kq()
				self.assertEqual(self._dem(**{CBMB: gia}), {**KHONG_LAM, "cbmb_moi_het": [self.ncc]})
				self.assertEqual(self._kq(), (CBMB_HET_HIEU_LUC, getdate("2026-12-01")))
				self.assertFalse(ho_so_ncc.cbmb_dat(self.ncc))
		self.assertEqual((frappe.db.get_value("Item", ma, "*"), cac_ma(ma)), truoc)
		(dong,) = ho_so_ncc.cbmb_het_hieu_luc([self.ncc])
		self.assertEqual((dong["supplier"], dong["so_cbmb"], dong["nhom_hang"]), (self.ncc, CBMB, [nhom]))

	def test_loi_cong_giu_nguyen(self):
		self._dat_kq()
		self.assertEqual(self._dem(**{CBMB: LoiVimda("hỏng")}), {**KHONG_LAM, "ncc_loi": [self.ncc]})
		self.assertEqual(self._kq(), (CON, getdate("2026-11-01")))
		self.assertEqual(self._dem("2026-12-02"), KHONG_LAM)
		self.assertEqual(self._kq(), (CON, getdate("2026-12-02")))

	def test_trang_thu_hoi_loi_thi_giu_nguyen(self):
		for gia in (PhienGia("cbmb", thu_hoi="thieu_bang.html"), PhienGia(thu_hoi="thieu_bang.html")):
			self.assertEqual(self._dem(**{CBMB: gia})["ncc_loi"], [self.ncc])
			self.assertEqual(self._kq(), (None, None))

	def test_luot_khac_dang_tra(self):
		self._dat_kq()

		def ban():
			raise DangTraVimda

		with vao_ngay("2026-12-01", "22:00:00"), patch.object(tac_vu_vimda, "PhienVimda", ban):
			self.assertEqual(tac_vu_vimda.chay_tra_lai(), KHONG_LAM)
		self.assertEqual(self._kq(), (CON, getdate("2026-11-01")))

	# --- Đến hạn, thứ tự ---

	def test_den_han_30_ngay(self):
		self.assertEqual(ho_so_ncc.den_han("2026-12-01"), [self.ncc])  # chưa tra lần nào
		self._dat_kq()
		self.assertEqual(ho_so_ncc.den_han("2026-11-30"), [])
		self.assertEqual(ho_so_ncc.den_han("2026-12-01"), [self.ncc])
		cu, moi = (
			self._ncc("B", tbyt_so_cbmb="260000011/PCBMB-HN"),
			self._ncc("C", tbyt_so_cbmb="260000012/PCBMB-HN"),
		)
		self._dat_kq(ngay="2026-10-01", ncc=cu)
		self._ncc("D", tbyt_so_cbmb=" ")
		self._ncc("E")
		self._ncc("F", tbyt_so_cbmb=CBMB, disabled=1)
		self.assertEqual(ho_so_ncc.den_han("2026-12-01"), [moi, cu, self.ncc])

	def test_so_sai_dang_khong_tra(self):
		for so in SAI_DANG:
			with self.subTest(so):
				frappe.db.set_value("Supplier", self.ncc, "tbyt_so_cbmb", so)
				self.assertEqual((self._dem(), self.phien.da_hoi), (KHONG_LAM, []))
				self.assertEqual(self._kq(), (None, None))

	def test_het_hieu_luc_thi_tra_lai_dem_sau(self):
		"""Cổng trả nhầm một lần thì đêm sau tự khỏi; vẫn hết thì không bị coi là mới."""
		self.assertEqual(self._dem(**{CBMB: PhienGia()})["cbmb_moi_het"], [self.ncc])
		self.assertEqual(
			self._dem("2026-12-02", **{CBMB: PhienGia()}), {**KHONG_LAM, "cbmb_van_het": [self.ncc]}
		)
		self.assertEqual(self._dem("2026-12-03"), KHONG_LAM)
		self.assertEqual(self._kq(), (CON, getdate("2026-12-03")))
		self.assertEqual((self._dem("2026-12-04"), self.phien.da_hoi), (KHONG_LAM, []))
		self._dat_kq()
		self.assertEqual(self._dem("2026-12-05", **{CBMB: PhienGia()})["cbmb_moi_het"], [self.ncc])

	def _bom(self):
		ma = tao_mat_hang(self._so_that(BOM, "AMPALL"), tbyt_model="SP-8800")
		frappe.db.set_value("Item", ma, "tbyt_trang_thai", TT_DU_DIEU_KIEN)
		return ma

	def test_phan_ncc_loi_khong_mat_ket_qua_so_luu_hanh(self):
		ma = self._bom()
		thu_hoi = {BOM: PhienGia(thu_hoi="thu_hoi.html", so_thu_hoi=BOM), CBMB: LoiVimda("hỏng")}
		self.assertEqual(
			self._dem(**thu_hoi),
			{**KHONG_LAM, "so_da_tra": [BOM], "chuyen": [(ma, "T09")], "ncc_loi": [self.ncc]},
		)

	def test_tim_ncc_den_han_loi_khong_mat_ket_qua_so_luu_hanh(self):
		ma = self._bom()
		thu_hoi = {BOM: PhienGia(thu_hoi="thu_hoi.html", so_thu_hoi=BOM)}
		with patch.object(ho_so_ncc, "den_han", side_effect=ValueError("hỏng")):
			kq = self._dem(**thu_hoi)
		self.assertEqual(kq, {**KHONG_LAM, "so_da_tra": [BOM], "chuyen": [(ma, "T09")]})
		self.assertTrue(frappe.db.exists("Error Log", {"method": ("like", "%NCC đến hạn%")}))

	def test_sau_cac_so_luu_hanh_cung_mot_phien(self):
		self._bom()
		kq = self._dem(**{BOM: PhienGia("c_bom_tiem_dien"), CBMB: PhienGia("cbmb")})
		self.assertEqual((kq["so_da_tra"], self.phien.da_hoi), ([BOM], [BOM, CBMB]))
		self.assertEqual(self.phien.so_lan_mo, 1)
		self.assertEqual(self._kq()[0], CON)

	def test_so_luu_hanh_hong_mai_khong_chan_cbmb(self):
		hong = [f"260000{i}ĐKLH/HTTB-ĐKKD" for i in range(1, 4)]
		for so in hong:
			self._du_dieu_kien(self._so_that(so, "Hãng thử"))
		kq = self._dem(**{so: LoiVimda("hỏng") for so in hong}, **{CBMB: PhienGia("cbmb")})
		self.assertEqual((sorted(kq["so_loi"]), self._kq()[0]), (hong, CON))

	def test_ncc_vua_loi_xep_sau(self):
		hong = {f"26000000{i}/PCBMB-HN": LoiVimda("hỏng") for i in range(1, 4)}
		cac_ncc = [self._ncc(f"0{i}", tbyt_so_cbmb=so) for i, so in enumerate(hong)]
		theo_so = {**hong, CBMB: PhienGia("cbmb")}
		self.assertEqual(self._dem(**theo_so)["ncc_loi"], cac_ncc)
		self.assertIsNone(self._kq()[0])
		self.assertEqual(self._dem("2026-12-02", **theo_so)["ncc_loi"], cac_ncc)
		self.assertEqual(self._kq()[0], CON)

	def test_06_gio_thi_dung(self):
		self.assertEqual(self._dem("2026-12-02", "06:00:00"), KHONG_LAM)
		self.assertEqual((self.phien.so_lan_mo, self._kq()), (0, (None, None)))

	# --- Sửa NCC ---

	def _sua(self, **truong):
		doc = frappe.get_doc("Supplier", self.ncc)
		doc.update(truong)
		doc.save(ignore_permissions=True)

	def test_ncc_moi_khong_mang_san_ket_qua(self):
		ma = (
			frappe.get_doc(
				{
					"doctype": "Supplier",
					"supplier_name": f"_Test TBYT CBMB MOI {self.suffix}",
					"supplier_group": frappe.db.get_value("Supplier Group", {"is_group": 0}),
					"tbyt_so_cbmb": CBMB,
					"tbyt_cbmb_trang_thai": CON,
					"tbyt_cbmb_ngay_tra": "2026-12-01",
				}
			)
			.insert(ignore_permissions=True)
			.name
		)
		self.assertEqual(self._kq(ma), (None, None))
		self.assertIn(ma, ho_so_ncc.den_han("2026-12-01"))

	def test_bao_so_sai_dang(self):
		def bao(so):
			frappe.clear_messages()
			self._sua(tbyt_so_cbmb=so)
			return len(frappe.get_message_log())

		self.assertEqual(bao("230000001/PCBMB\u2013hn"), 0)
		for so in SAI_DANG[1:]:
			with self.subTest(so):
				self.assertEqual((bao(so), bao(so)), (1, 0))  # chỉ báo khi vừa nhập
				self.assertEqual(frappe.db.get_value("Supplier", self.ncc, "tbyt_so_cbmb"), so)
		self.assertEqual(bao(""), 0)

	def test_doi_so_xoa_ket_qua_cu(self):
		cu = (CBMB_HET_HIEU_LUC, getdate("2026-11-01"))
		self._dat_kq(*cu)
		self._sua(tbyt_so_cbmb=" 220001975/pcbmb-hn", tbyt_ngay_cbmb="2022-07-05")  # vẫn là số đó
		self.assertEqual(self._kq(), cu)
		self._sua(tbyt_so_cbmb="230000001/PCBMB-HN")
		self.assertEqual(self._kq(), (None, None))
		self.assertTrue(ho_so_ncc.cbmb_dat(self.ncc))
		self._dat_kq(*cu)
		self._sua(tbyt_so_cbmb="")
		self.assertEqual(self._kq(), (None, None))

	def test_form_mo_tu_truoc_khong_ghi_de_ket_qua_moi(self):
		form = frappe.get_doc("Supplier", self.ncc)
		self._dem(**{CBMB: PhienGia()})
		form.supplier_details = "Ghi chú"
		form.save(ignore_permissions=True)
		self.assertEqual(self._kq(), (CBMB_HET_HIEU_LUC, getdate("2026-12-01")))

	def _dem_xen(self, **truong):
		"""NCC bị sửa trong lúc chờ cổng."""
		that = tra_so.tra_cbmb

		def tra(*args):
			kq = that(*args)
			frappe.db.set_value("Supplier", self.ncc, truong)
			return kq

		with patch.object(tra_so, "tra_cbmb", tra):
			return self._dem(**{CBMB: PhienGia()})

	def test_vo_hieu_giua_chung(self):
		self.assertEqual(self._dem_xen(disabled=1), KHONG_LAM)
		self.assertEqual(self._kq(), (None, None))

	def test_doi_so_giua_chung(self):
		self.assertEqual(self._dem_xen(tbyt_so_cbmb="230000001/PCBMB-HN"), KHONG_LAM)
		self.assertEqual(self._kq(), (None, None))

	def test_xung_dot_thi_chi_lam_lai_phan_ghi(self):
		that, con_lai = ho_so_ncc._ghi_cbmb, [frappe.QueryDeadlockError, frappe.QueryTimeoutError]

		def ghi(*args):
			ra = that(*args)
			if con_lai:
				raise con_lai.pop()
			return ra

		with patch.object(ho_so_ncc, "_ghi_cbmb", ghi):
			self.assertEqual(self._dem(), KHONG_LAM)
		self.assertEqual((self._kq()[0], self.phien.da_hoi), (CON, [CBMB]))

	def test_chi_khoa_ncc(self):
		self._hang(self.ncc)
		self.assertEqual(thu_tu_khoa(lambda: self._dem(), "Supplier", "Item"), ["Supplier"])

	# --- Danh sách cho email gộp ---

	def test_nhom_hang_cua_ncc(self):
		nhom = [
			frappe.get_doc({"doctype": "Item Group", "item_group_name": f"_Test CBMB {i} {self.suffix}"})
			.insert()
			.name
			for i in range(4)
		]
		self._hang(self.ncc, nhom[1])
		self._hang(self.ncc, nhom[0])
		self._hang(self.ncc, nhom[0])
		frappe.db.set_value("Item", self._hang(self.ncc, nhom[2]), "tbyt_trang_thai", "Không phải TBYT")
		frappe.db.set_value("Item", self._hang(self.ncc, nhom[3]), "disabled", 1)
		khong_hang = self._ncc("B", tbyt_so_cbmb="260000011/PCBMB-HN", tbyt_cbmb_trang_thai=CBMB_HET_HIEU_LUC)
		con = self._ncc("C", tbyt_so_cbmb="260000012/PCBMB-HN", tbyt_cbmb_trang_thai=CON)
		self._dat_kq(CBMB_HET_HIEU_LUC)
		ds = ho_so_ncc.cbmb_het_hieu_luc([self.ncc, khong_hang, con])
		self.assertEqual(
			[(d["supplier"], d["nhom_hang"]) for d in ds], [(self.ncc, nhom[:2]), (khong_hang, [])]
		)
		self.assertEqual(ho_so_ncc.cbmb_het_hieu_luc([]), [])
