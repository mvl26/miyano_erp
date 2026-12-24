# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Ba báo cáo kiểm soát số lưu hành (FR-22), chạy qua `query_report.run` như trình duyệt gọi."""

import json
from pathlib import Path
from unittest.mock import patch

import frappe
from frappe import _
from frappe.desk.query_report import run
from frappe.model.db_query import DatabaseQuery
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, formatdate, today

from miyano_erp.access.permissions.ui_roles import _set_custom_role
from miyano_erp.tbyt import constants
from miyano_erp.tbyt.doctype.tbyt_marketing_authorization.test_tbyt_marketing_authorization import (
	make_authorization,
)
from miyano_erp.tbyt.tests.test_item_fields import make_item, make_item_group
from miyano_erp.tbyt.tests.tien_ich import dat_trang_thai, tao_nguoi

MAT_HANG = "Mat Hang Theo Trang Thai TBYT"
YEU_CAU = "Yeu Cau NCC Bo Sung"
HO_SO = "Ho So NCC TBYT"

MA_TRAN = Path(__file__).resolve().parents[2] / "access" / "permissions" / "matrix"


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

	def _gioi_han(self, nguoi, doctype, ten, chi_cho=None):
		self.addCleanup(frappe.cache.hdel, "user_permissions", nguoi)
		quyen = {"doctype": "User Permission", "user": nguoi, "allow": doctype, "for_value": ten}
		if chi_cho:
			quyen.update(apply_to_all_doctypes=0, applicable_for=chi_cho)
		frappe.get_doc(quyen).insert(ignore_permissions=True)

	def _khoa_vai_tro_theo_ma_tran(self):
		"""Đặt Custom Role như sync RBAC; trả `{báo cáo: tên vai trò được cấp}`."""
		ma = json.loads((MA_TRAN / "roles.json").read_text(encoding="utf-8"))["roles"]
		bao_cao = json.loads((MA_TRAN / "reports_ui.json").read_text(encoding="utf-8"))["reports"]
		cap = {}
		for ten in (MAT_HANG, YEU_CAU, HO_SO):
			tat_ca = [vai_tro for m in bao_cao[ten] for vai_tro in ma[m]["names"]]
			for vai_tro in tat_ca:
				if not frappe.db.exists("Role", vai_tro):
					frappe.get_doc({"doctype": "Role", "role_name": vai_tro}).insert(ignore_permissions=True)
			_set_custom_role("report", ten, tat_ca, "Item")
			cap[ten] = [ma[m]["names"][0] for m in bao_cao[ten]]
		return cap

	def _kiem_cot_link(self, ket_qua, nguoi):
		"""Frappe v15 dựng điều kiện quyền cho đích của từng cột Link và ném lỗi nếu không đọc được."""
		for cot in ket_qua["columns"]:
			if cot["fieldtype"] == "Link":
				DatabaseQuery(cot["options"], user=nguoi).build_match_conditions(as_condition=False)

	def _nhom(self, doctype, ten):
		truong = frappe.scrub(doctype)
		return (
			frappe.get_doc({"doctype": doctype, f"{truong}_name": f"_Test TBYT BC {ten} {self.suffix}"})
			.insert(ignore_permissions=True)
			.name
		)

	# --- Mặt hàng theo trạng thái ---

	def test_cot_chung_tu_lay_tu_chi_bao(self):
		du = self._mat_hang("DU", tbyt_chi_bao_chung_tu=constants.CHUNG_TU_DU)
		thieu = self._mat_hang("THIEU", tbyt_chi_bao_chung_tu=constants.CHUNG_TU_THIEU)
		trong = self._mat_hang("TRONG", tbyt_chi_bao_chung_tu=None)

		dong = self._hang()

		self.assertEqual(
			[dong[ma]["chung_tu"] for ma in (du, thieu, trong)],
			[_(constants.CHUNG_TU_DU), _(constants.CHUNG_TU_THIEU), None],
		)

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
		thieu_ngay = self._ncc(
			"THIEU", tbyt_cam_ket_tep="/private/files/ck.pdf", tbyt_so_cbmb="230000001/PCBMB-HN"
		)
		du = self._ncc(
			"DU",
			tbyt_cam_ket_tep="/private/files/ck.pdf",
			tbyt_cam_ket_ngay_ky=today(),
			tbyt_so_cbmb="230000002/PCBMB-HN",
		)
		het = self._ncc("HET", tbyt_so_cbmb="230000003/PCBMB-HN", tbyt_cbmb_trang_thai="Không còn hiệu lực")

		khong_so = self._ncc("KHONGSO", tbyt_cam_ket_tep="/private/files/ck.pdf")
		sai_dang = [
			self._ncc("CHUACO", tbyt_so_cbmb="Chưa có"),
			self._ncc("PCBB", tbyt_so_cbmb="260002566/PCBB-HCM"),
		]

		chua = self._dong(HO_SO, "supplier", chua_cam_ket=1)
		self.assertIn(thieu_ngay, chua)
		self.assertIn(het, chua)
		self.assertNotIn(du, chua)
		self.assertEqual(chua[thieu_ngay]["cam_ket"], 0)

		khong_dat = self._dong(HO_SO, "supplier", cbmb_khong_dat=1)
		self.assertIn(het, khong_dat)
		self.assertIn(khong_so, khong_dat)
		for ncc in sai_dang:
			self.assertIn(ncc, khong_dat)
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
		trong = self._ncc("TRONG", tbyt_so_cbmb="230000001/PCBMB-HN")
		khac = self._nhom("Supplier Group", "khac")
		ngoai = self._ncc("NGOAI", supplier_group=khac, tbyt_so_cbmb="230000002/PCBMB-HN")
		yc_trong = self._yeu_cau(self._mat_hang("1"), trong)
		yc_ngoai = self._yeu_cau(self._mat_hang("2"), ngoai)
		nguoi = self._nguoi("Purchase User")
		self._gioi_han(nguoi, "Supplier", trong)

		frappe.set_user(nguoi)

		yeu_cau = self._dong(YEU_CAU, "yeu_cau")
		self.assertIn(yc_trong, yeu_cau)
		self.assertNotIn(yc_ngoai, yeu_cau)
		self.assertEqual(list(self._dong(HO_SO, "supplier")), [trong])

	def test_tung_vai_tro(self):
		cap = self._khoa_vai_tro_theo_ma_tran()
		so = make_authorization(so_luu_hanh=f"_TEST-SLH-BC-{self.suffix}", phan_loai="B").name
		hang = self._mat_hang("A", so_luu_hanh=so, tbyt_ngay_tra=today())
		ncc = self._ncc("A", tbyt_so_cbmb="230000001/PCBMB-HN")
		ten_ncc = frappe.db.get_value("Supplier", ncc, "supplier_name")
		yc = self._yeu_cau(hang, ncc)
		mong = {
			MAT_HANG: ("mat_hang", hang, {"so_luu_hanh": so, "item_group": "_Test Nhom TBYT"}),
			YEU_CAU: ("yeu_cau", yc, {"supplier": ncc, "supplier_name": ten_ncc, "mat_hang": hang}),
			HO_SO: ("supplier", ncc, {"supplier_name": ten_ncc, "so_cbmb": "230000001/PCBMB-HN"}),
		}
		frappe.db.set_value("Item", hang, "item_group", "_Test Nhom TBYT")
		for bao_cao, vai_tro_duoc_cap in cap.items():
			khoa, ten, gia_tri = mong[bao_cao]
			for vai_tro in vai_tro_duoc_cap:
				with self.subTest(bao_cao=bao_cao, vai_tro=vai_tro):
					nguoi = self._nguoi(vai_tro)
					frappe.set_user(nguoi)
					try:
						ket_qua = run(bao_cao)
						dong = {d[khoa]: d for d in ket_qua["result"]}
						self.assertIn(ten, dong)
						self.assertEqual({k: dong[ten][k] for k in gia_tri}, gia_tri)
						self._kiem_cot_link(ket_qua, nguoi)
					finally:
						frappe.set_user("Administrator")

	def test_loc_ncc_theo_ma_hoac_ten(self):
		"""Người không đọc được Supplier vẫn lọc được: ô lọc là chữ, không phải Link."""
		a, b = self._ncc("LOC-A"), self._ncc("LOC-B")
		yc_a = self._yeu_cau(self._mat_hang("1"), a)
		yc_b = self._yeu_cau(self._mat_hang("2"), b)
		frappe.set_user(self._nguoi("Item Manager"))

		self.assertEqual(list(self._dong(YEU_CAU, "yeu_cau", supplier=f"BC LOC-A {self.suffix}")), [yc_a])
		self.assertEqual(list(self._dong(YEU_CAU, "yeu_cau", supplier=b)), [yc_b])
		self.assertEqual(self._dong(YEU_CAU, "yeu_cau", supplier=f"khong co {self.suffix}"), {})
		js = Path(__file__).resolve().parents[1] / "report" / "yeu_cau_ncc_bo_sung" / "yeu_cau_ncc_bo_sung.js"
		self.assertNotIn('options: "Supplier"', js.read_text(encoding="utf-8"))

	def test_gioi_han_nhom_mat_hang(self):
		trong_nhom = make_item_group(f"_Test TBYT BC trong {self.suffix}")
		trong = self._mat_hang("TRONG", item_group=trong_nhom)
		ngoai = self._mat_hang("NGOAI", item_group=make_item_group(f"_Test TBYT BC ngoai {self.suffix}"))
		ncc = self._ncc("A")
		yc_trong, yc_ngoai = self._yeu_cau(trong, ncc), self._yeu_cau(ngoai, ncc)
		nguoi = self._nguoi("Item Manager")
		self._gioi_han(nguoi, "Item Group", trong_nhom)

		frappe.set_user(nguoi)

		self.assertEqual(list(self._hang()), [trong])
		yeu_cau = self._dong(YEU_CAU, "yeu_cau")
		self.assertIn(yc_trong, yeu_cau)
		self.assertNotIn(yc_ngoai, yeu_cau)

	def test_gioi_han_nhom_ncc_va_ncc_khi_khong_doc_duoc_supplier(self):
		cha = self._nhom("Supplier Group", "cha")
		frappe.db.set_value("Supplier Group", cha, "is_group", 1)
		con = self._nhom("Supplier Group", "con")
		nhom_con = frappe.get_doc("Supplier Group", con)
		nhom_con.parent_supplier_group = cha
		nhom_con.save(ignore_permissions=True)
		trong = self._ncc("TRONG", supplier_group=con, tbyt_so_cbmb="230000001/PCBMB-HN")
		khac = self._nhom("Supplier Group", "khac")
		ngoai = self._ncc("NGOAI", supplier_group=khac, tbyt_so_cbmb="230000002/PCBMB-HN")
		yc_trong = self._yeu_cau(self._mat_hang("1"), trong)
		yc_ngoai = self._yeu_cau(self._mat_hang("2"), ngoai)

		for doctype, ten in (("Supplier Group", cha), ("Supplier", trong)):
			with self.subTest(gioi_han=doctype):
				nguoi = self._nguoi("Item Manager")
				self._gioi_han(nguoi, doctype, ten)
				frappe.set_user(nguoi)
				try:
					yeu_cau = self._dong(YEU_CAU, "yeu_cau")
					self.assertIn(yc_trong, yeu_cau)
					self.assertNotIn(yc_ngoai, yeu_cau)
					self.assertEqual(list(self._dong(HO_SO, "supplier")), [trong])
				finally:
					frappe.set_user("Administrator")

	def test_ho_so_chi_ncc_co_mat_hang_tbyt_hoac_co_du_lieu(self):
		van_phong = self._ncc("VPP")
		cua_hang_tbyt = self._ncc("BANG")
		qua_don = self._ncc("DON")
		co_du_lieu = self._ncc("DULIEU", tbyt_lien_he_email="a@example.com")

		for ma, ncc, trang_thai in (
			("T", cua_hang_tbyt, constants.TT_CHO_NCC),
			("K", van_phong, constants.TT_KHONG_PHAI),
		):
			item = frappe.get_doc("Item", self._mat_hang(ma, trang_thai))
			item.append("supplier_items", {"supplier": ncc})
			item.flags.ignore_validate = True
			item.save(ignore_permissions=True)
			dat_trang_thai(item.name, trang_thai)
		self._dong_po(self._mat_hang("PO"), qua_don)
		self._dong_po(self._mat_hang("VPP", constants.TT_KHONG_PHAI), van_phong)

		dong = self._dong(HO_SO, "supplier")

		self.assertNotIn(van_phong, dong)
		for ncc in (cua_hang_tbyt, qua_don, co_du_lieu):
			self.assertIn(ncc, dong)

	def _dong_po(self, item, ncc):
		"""Một PO nháp ghi thẳng DB: báo cáo chỉ đọc NCC và mã hàng."""
		po = frappe.generate_hash(length=10)
		frappe.db.bulk_insert("Purchase Order", ["name", "supplier", "docstatus"], [(po, ncc, 0)])
		frappe.db.bulk_insert(
			"Purchase Order Item",
			["name", "parent", "parenttype", "item_code"],
			[(f"{po}-1", po, "Purchase Order", item)],
		)

	def test_loc_ncc_co_ky_tu_cua_like(self):
		"""`_`, `%`, `\\` là chữ thường, kể cả trên v15 nơi `get_all` tự nhân đôi `\\` của mẫu LIKE."""
		cac_ncc = {ma: self._ncc(ma) for ma in ("K_1", "KX1", "K%2", "K22", "K\\3")}
		yeu_cau = {
			ma: self._yeu_cau(self._mat_hang(f"L{i}"), ncc) for i, (ma, ncc) in enumerate(cac_ncc.items())
		}
		goc = frappe.get_all

		def get_all_v15(*args, **kwargs):
			for khoa in ("filters", "or_filters"):
				if isinstance(kwargs.get(khoa), dict):
					kwargs[khoa] = {
						truong: [gia_tri[0], gia_tri[1].replace("\\", "\\\\")]
						if isinstance(gia_tri, list | tuple) and gia_tri[0] == "like"
						else gia_tri
						for truong, gia_tri in kwargs[khoa].items()
					}
			return goc(*args, **kwargs)

		for gia_lap in (goc, get_all_v15):
			with patch.object(frappe, "get_all", gia_lap):
				for ma in ("K_1", "K%2", "K\\3"):
					with self.subTest(chu=ma, v15=gia_lap is get_all_v15):
						dong = self._dong(YEU_CAU, "yeu_cau", supplier=f"{ma} {self.suffix}")
						self.assertEqual(list(dong), [yeu_cau[ma]])

	def test_quyen_ap_rieng_cho_yeu_cau(self):
		"""User Permission chỉ áp cho TBYT Supplier Request, người xem không đọc được Supplier."""
		ncc_a, ncc_b = self._ncc("A"), self._ncc("B")
		hang_1, hang_2 = self._mat_hang("1"), self._mat_hang("2")
		yc_a, yc_b = self._yeu_cau(hang_1, ncc_a), self._yeu_cau(hang_2, ncc_b)

		for doctype, ten in (("Supplier", ncc_a), ("Item", hang_1)):
			with self.subTest(gioi_han=doctype):
				nguoi = self._nguoi("Item Manager")
				self._gioi_han(nguoi, doctype, ten, chi_cho="TBYT Supplier Request")
				frappe.set_user(nguoi)
				try:
					dong = self._dong(YEU_CAU, "yeu_cau")
					self.assertIn(yc_a, dong)
					self.assertNotIn(yc_b, dong)
				finally:
					frappe.set_user("Administrator")

	def test_ho_so_gom_ncc_co_yeu_cau(self):
		ncc = self._ncc("YC")
		self._yeu_cau(self._mat_hang("1"), ncc)
		self.assertIn(ncc, self._dong(HO_SO, "supplier"))
