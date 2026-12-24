# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Ba báo cáo kiểm soát số lưu hành (FR-22), chạy qua `query_report.run` như trình duyệt gọi."""

import frappe
from frappe import _
from frappe.desk.query_report import run
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, formatdate, today

from miyano_erp.tbyt import constants
from miyano_erp.tbyt.tests.test_item_fields import make_item, make_item_group
from miyano_erp.tbyt.tests.tien_ich import dat_trang_thai, tao_nguoi

MAT_HANG = "Mat Hang Theo Trang Thai TBYT"
YEU_CAU = "Yeu Cau NCC Bo Sung"
HO_SO = "Ho So NCC TBYT"


class TestBaoCaoKiemSoat(FrappeTestCase):
	def setUp(self):
		self.addCleanup(frappe.db.rollback)
		self.addCleanup(frappe.clear_messages)
		self.addCleanup(frappe.set_user, "Administrator")
		self.suffix = frappe.generate_hash(length=6)

	# --- Dựng dữ liệu ---

	def _mat_hang(self, ma, trang_thai=constants.TT_DU_DIEU_KIEN, **truong):
		item = make_item(f"_TEST-TBYT-BC-{ma}-{self.suffix}").name
		if truong:
			frappe.db.set_value("Item", item, truong)
		dat_trang_thai(item, trang_thai)
		return item

	def _ncc(self, ma, **truong):
		doc = frappe.new_doc("Supplier")
		doc.supplier_name = f"_Test TBYT BC {ma} {self.suffix}"
		doc.supplier_group = frappe.db.get_value("Supplier Group", {"is_group": 0})
		ten = doc.insert(ignore_permissions=True).name
		if truong:
			frappe.db.set_value("Supplier", ten, truong)
		return ten

	def _yeu_cau(self, mat_hang, ncc, trang_thai=constants.YC_DA_GUI, han=None):
		ten = (
			frappe.get_doc({"doctype": "TBYT Supplier Request", "mat_hang": mat_hang, "supplier": ncc})
			.insert(ignore_permissions=True)
			.name
		)
		frappe.db.set_value(
			"TBYT Supplier Request",
			ten,
			{"trang_thai": trang_thai, "ngay_gui": add_days(today(), -20), "han_phan_hoi": han},
		)
		return ten

	def _co_tay(self, mat_hang, han, hanh_dong="Bật", co="mua"):
		frappe.get_doc(
			{
				"doctype": "TBYT Manual Flag",
				"mat_hang": mat_hang,
				"co": co,
				"hanh_dong": hanh_dong,
				"ly_do": "test",
				"ngay_het_han": han,
			}
		).insert(ignore_permissions=True, ignore_mandatory=True)

	def _dong(self, bao_cao, khoa, **loc):
		return {dong[khoa]: dong for dong in run(bao_cao, filters=loc)["result"]}

	def _hang(self, **loc):
		return self._dong(MAT_HANG, "mat_hang", **loc)

	def _nguoi(self, *vai_tro):
		return tao_nguoi(f"tbyt-bc-{frappe.generate_hash(length=8)}@example.com", *vai_tro)

	def _gioi_han(self, nguoi, doctype, ten):
		self.addCleanup(frappe.cache.hdel, "user_permissions", nguoi)
		frappe.get_doc(
			{"doctype": "User Permission", "user": nguoi, "allow": doctype, "for_value": ten}
		).insert(ignore_permissions=True)

	# --- Mặt hàng theo trạng thái ---

	def test_qua_30_ngay(self):
		"""TC-58: 31 ngày có, 30 ngày không; TBYT chưa tra lần nào có, như cảnh báo trên đơn."""
		cu = self._mat_hang("31", tbyt_ngay_tra=add_days(today(), -31))
		moi = self._mat_hang("30", tbyt_ngay_tra=add_days(today(), -30))
		chua_tra = self._mat_hang("CT", constants.TT_CHO_TRA)
		khong_phai = self._mat_hang("KP", constants.TT_KHONG_PHAI)

		dong = self._hang(qua_30_ngay=1)

		self.assertIn(cu, dong)
		self.assertIn(chua_tra, dong)
		self.assertNotIn(moi, dong)
		self.assertNotIn(khong_phai, dong)
		self.assertEqual(dong[cu]["so_ngay"], 31)
		self.assertIsNone(dong[chua_tra]["so_ngay"])

	def test_loc_trang_thai_nhom_va_can_duyet_lai(self):
		nhom = make_item_group(f"_Test TBYT BC {self.suffix}")
		a = self._mat_hang("A", constants.TT_TAM_NGUNG, item_group=nhom)
		b = self._mat_hang("B", tbyt_can_duyet_lai=1)
		c = self._mat_hang("C", constants.TT_CHUA_PHAN_LOAI)
		frappe.db.set_value("Item", c, "tbyt_trang_thai", None)

		self.assertEqual(list(self._hang(item_group=nhom)), [a])
		tam_ngung = self._hang(trang_thai=constants.TT_TAM_NGUNG)
		self.assertIn(a, tam_ngung)
		self.assertNotIn(b, tam_ngung)
		can_duyet = self._hang(can_duyet_lai=1)
		self.assertIn(b, can_duyet)
		self.assertNotIn(a, can_duyet)
		chua_phan_loai = self._hang(trang_thai=constants.TT_CHUA_PHAN_LOAI)
		self.assertIn(c, chua_phan_loai)
		self.assertEqual(chua_phan_loai[c]["trang_thai"], _(constants.TT_CHUA_PHAN_LOAI))

	def test_nhom_hang_gom_ca_nhom_con(self):
		cha = make_item_group(f"_Test TBYT BC cha {self.suffix}")
		frappe.db.set_value("Item Group", cha, "is_group", 1)
		con = frappe.get_doc(
			{
				"doctype": "Item Group",
				"item_group_name": f"_Test TBYT BC con {self.suffix}",
				"parent_item_group": cha,
			}
		).insert(ignore_permissions=True)
		a = self._mat_hang("A", item_group=con.name)
		self.assertIn(a, self._hang(item_group=cha))

	def test_co_tay_sap_het_han(self):
		sap = self._mat_hang("SAP")
		self._co_tay(sap, add_days(today(), 30))
		xa = self._mat_hang("XA")
		self._co_tay(xa, add_days(today(), 31), "Tắt", "bán")
		het = self._mat_hang("HET")
		self._co_tay(het, add_days(today(), -1))
		bo = self._mat_hang("BO")
		self._co_tay(bo, add_days(today(), 5))
		self._co_tay(bo, None, "Bỏ")

		dong = self._hang(co_tay_sap_het=1)

		self.assertIn(sap, dong)
		for khac in (xa, het, bo):
			self.assertNotIn(khac, dong)
		tat_ca = self._hang()
		self.assertIn(formatdate(add_days(today(), 30)), dong[sap]["co_tay"])
		self.assertIn(formatdate(add_days(today(), 31)), tat_ca[xa]["co_tay"])
		self.assertFalse(tat_ca[het]["co_tay"])
		self.assertFalse(tat_ca[bo]["co_tay"])

	def test_nhan_theo_ngon_ngu_va_link(self):
		a = self._mat_hang("A", constants.TT_TAM_NGUNG)
		self.addCleanup(setattr, frappe.local, "lang", frappe.local.lang)
		frappe.local.lang = "ja"
		ket_qua = run(MAT_HANG, filters={"trang_thai": constants.TT_TAM_NGUNG})
		dong = next(d for d in ket_qua["result"] if d["mat_hang"] == a)
		self.assertNotEqual(dong["trang_thai"], constants.TT_TAM_NGUNG)
		cot = {c["fieldname"]: c for c in ket_qua["columns"]}
		self.assertEqual((cot["mat_hang"]["fieldtype"], cot["mat_hang"]["options"]), ("Link", "Item"))
		self.assertEqual(cot["so_luu_hanh"]["options"], "TBYT Marketing Authorization")

	# --- Yêu cầu NCC ---

	def test_qua_han_tinh_theo_ngay(self):
		ncc = self._ncc("A")
		qua = self._yeu_cau(self._mat_hang("1"), ncc, han=add_days(today(), -1))
		dung_han = self._yeu_cau(self._mat_hang("2"), ncc, han=today())
		da_dong = self._yeu_cau(self._mat_hang("3"), ncc, constants.YC_DONG, han=add_days(today(), -5))

		tat_ca = self._dong(YEU_CAU, "yeu_cau", supplier=ncc)
		self.assertEqual(set(tat_ca), {qua, dung_han, da_dong})
		self.assertEqual(tat_ca[qua]["so_ngay_qua"], 1)
		self.assertIsNone(tat_ca[dung_han]["so_ngay_qua"])
		self.assertIsNone(tat_ca[da_dong]["so_ngay_qua"])
		self.assertEqual(list(self._dong(YEU_CAU, "yeu_cau", supplier=ncc, qua_han=1)), [qua])
		self.assertEqual(
			list(self._dong(YEU_CAU, "yeu_cau", supplier=ncc, trang_thai=constants.YC_DONG)), [da_dong]
		)

	# --- Hồ sơ NCC ---

	def test_ho_so_ncc(self):
		thieu_ngay = self._ncc("THIEU", tbyt_cam_ket_tep="/private/files/ck.pdf", tbyt_so_cbmb="01/CBMB")
		du = self._ncc(
			"DU",
			tbyt_cam_ket_tep="/private/files/ck.pdf",
			tbyt_cam_ket_ngay_ky=today(),
			tbyt_so_cbmb="02/CBMB",
		)
		het = self._ncc("HET", tbyt_so_cbmb="03/CBMB", tbyt_cbmb_trang_thai="Không còn hiệu lực")

		chua = self._dong(HO_SO, "supplier", chua_cam_ket=1)
		self.assertIn(thieu_ngay, chua)
		self.assertIn(het, chua)
		self.assertNotIn(du, chua)
		self.assertEqual(chua[thieu_ngay]["cam_ket"], 0)

		khong_dat = self._dong(HO_SO, "supplier", cbmb_khong_dat=1)
		self.assertIn(het, khong_dat)
		self.assertNotIn(thieu_ngay, khong_dat)
		self.assertNotIn(du, khong_dat)
		self.assertEqual(self._dong(HO_SO, "supplier")[du]["cam_ket"], 1)

	# --- Quyền ---

	def test_vai_tro(self):
		# Kế toán đọc được Item và Supplier nhưng không có vai trò của báo cáo.
		ke_toan = self._nguoi("Accounts User")
		thu_mua = self._nguoi("Purchase User")
		quan_ly_hang = self._nguoi("Item Manager")

		frappe.set_user(ke_toan)
		for bao_cao in (MAT_HANG, YEU_CAU, HO_SO):
			self.assertRaises(frappe.PermissionError, run, bao_cao)
		frappe.set_user(thu_mua)
		self.assertRaises(frappe.PermissionError, run, MAT_HANG)
		run(YEU_CAU)
		run(HO_SO)
		frappe.set_user(quan_ly_hang)
		for bao_cao in (MAT_HANG, YEU_CAU, HO_SO):
			run(bao_cao)

	def test_gioi_han_mat_hang(self):
		ncc = self._ncc("A")
		trong, ngoai = self._mat_hang("TRONG"), self._mat_hang("NGOAI")
		yc_trong = self._yeu_cau(trong, ncc)
		yc_ngoai = self._yeu_cau(ngoai, ncc)
		nguoi = self._nguoi("Item Manager")
		self._gioi_han(nguoi, "Item", trong)

		frappe.set_user(nguoi)

		self.assertEqual(list(self._hang()), [trong])
		yeu_cau = self._dong(YEU_CAU, "yeu_cau")
		self.assertIn(yc_trong, yeu_cau)
		self.assertNotIn(yc_ngoai, yeu_cau)

	def test_gioi_han_ncc(self):
		trong, ngoai = self._ncc("TRONG"), self._ncc("NGOAI")
		yc_trong = self._yeu_cau(self._mat_hang("1"), trong)
		yc_ngoai = self._yeu_cau(self._mat_hang("2"), ngoai)
		nguoi = self._nguoi("Purchase User")
		self._gioi_han(nguoi, "Supplier", trong)

		frappe.set_user(nguoi)

		yeu_cau = self._dong(YEU_CAU, "yeu_cau")
		self.assertIn(yc_trong, yeu_cau)
		self.assertNotIn(yc_ngoai, yeu_cau)
		self.assertEqual(list(self._dong(HO_SO, "supplier")), [trong])
