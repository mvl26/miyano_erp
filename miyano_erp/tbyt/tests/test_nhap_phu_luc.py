# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Nhập Phụ lục danh mục thiết bị y tế của nhà cung cấp (FR-17 điểm 2, TC-51)."""

from io import BytesIO

import frappe
from frappe.tests.utils import FrappeTestCase
from openpyxl import Workbook

from miyano_erp.miyano_material_code.tests.test_item_code_rule import make_supplier
from miyano_erp.tbyt.constants import (
	AUTH_STATUS_PENDING,
	TT_CHO_NCC,
	TT_CHO_TRA,
	TT_CHUA_PHAN_LOAI,
)
from miyano_erp.tbyt.doctype.tbyt_marketing_authorization.test_tbyt_marketing_authorization import (
	make_authorization,
	make_manufacturer,
)
from miyano_erp.tbyt.nhap_phu_luc import doc_file, ghep
from miyano_erp.tbyt.tests.test_item_fields import make_item_group
from miyano_erp.tbyt.tests.tien_ich import (
	bat_kiem_soat,
	chup_cai_dat,
	dat_nguoi_duyet,
	tao_nguoi,
	tra_cai_dat,
)

SO_LUU_HANH = "TBYT Marketing Authorization"
NHOM = "_Test Nhom Thuong"
DA_GHEP, CAN_XU_LY, DA_XU_LY = "Đã ghép", "Cần xử lý", "Đã xử lý"

TIEU_DE = [
	"STT",
	"Tên thiết bị y tế",
	"Chủng loại / model",
	"Mã sản phẩm (REF)",
	"Quy cách đóng gói",
	"Chủ sở hữu thiết bị y tế",
	"Cơ sở sản xuất, nước sản xuất",
	"Loại (A, B, C, D)",
	"Số lưu hành hoặc số công bố tiêu chuẩn áp dụng",
	"Chủ sở hữu số lưu hành",
]
COT = (
	"stt",
	"ten",
	"model",
	"ma_san_pham",
	"quy_cach",
	"chu_so_huu",
	"co_so_san_xuat",
	"loai",
	"so_luu_hanh",
	"chu_so_huu_so",
)


def tao_xlsx(dong, tieu_de=TIEU_DE, truoc=()) -> bytes:
	wb = Workbook()
	ws = wb.active
	for hang in [*truoc, tieu_de, *dong]:
		ws.append(hang)
	ra = BytesIO()
	wb.save(ra)
	return ra.getvalue()


class TestDocFile(FrappeTestCase):
	def test_tim_tieu_de_va_doc_gia_tri(self):
		dong = [1, "Kim luồn", "22G", 7001.0, "Hộp 50", "Hãng", "Xưởng, Nhật", "b", "12/PCBB-HN", "Cty"]
		ket_qua = doc_file(
			tao_xlsx(
				[dong, [2], ["…"], [None] * 10],
				truoc=[["PHỤ LỤC DANH MỤC THIẾT BỊ Y TẾ CUNG CẤP"], []],
			)
		)
		self.assertEqual(len(ket_qua), 1)
		self.assertEqual(ket_qua[0]["ma_san_pham"], "7001")
		self.assertEqual(ket_qua[0]["stt"], "1")
		self.assertEqual(ket_qua[0]["so_luu_hanh"], "12/PCBB-HN")
		self.assertEqual(tuple(ket_qua[0]), COT)

	def test_cot_xep_khac_thu_tu(self):
		dong = [1, "Tên", "M", "REF-1", "", "", "", "", "", ""]
		ket_qua = doc_file(tao_xlsx([dong[::-1]], tieu_de=TIEU_DE[::-1]))
		self.assertEqual((ket_qua[0]["ma_san_pham"], ket_qua[0]["ten"]), ("REF-1", "Tên"))

	def test_file_thieu_cot(self):
		tieu_de = [cot for cot in TIEU_DE if not cot.startswith("Mã sản phẩm")]
		with self.assertRaises(frappe.ValidationError) as loi:
			doc_file(tao_xlsx([], tieu_de=tieu_de))
		self.assertIn("Mã sản phẩm", str(loi.exception))
		self.assertNotIn("Quy cách", str(loi.exception))

	def test_khong_phai_xlsx(self):
		with self.assertRaises(frappe.ValidationError):
			doc_file(b"STT,Ten\n1,a\n")

	def test_qua_nhieu_dong(self):
		with self.assertRaises(frappe.ValidationError):
			doc_file(tao_xlsx([[i, "a"] for i in range(1, 1002)]))


class TestGhep(FrappeTestCase):
	def setUp(self):
		self.addCleanup(tra_cai_dat, chup_cai_dat())
		self.suffix = frappe.generate_hash(length=6)
		make_item_group(NHOM, la_tbyt=0)
		self.hang = make_manufacturer()
		self.ncc = make_supplier(f"_Test NCC PL {self.suffix}")
		self.so = f"{self.suffix.upper()}1/PCBB-HN"
		dat_nguoi_duyet()
		bat_kiem_soat()

	def _item(self, ma, *, chon="Có", theo_ncc=None, **truong):
		"""Mặt hàng mang mã sản phẩm `ma`, ở mã của hãng hoặc ở dòng NCC `theo_ncc`."""
		doc = frappe.new_doc("Item")
		doc.update(
			{
				"item_code": f"_TEST-TBYT-PL-{frappe.generate_hash(length=8)}",
				"item_name": "Mặt hàng thử",
				"item_group": NHOM,
				"stock_uom": "Nos",
				"is_stock_item": 0,
				"tbyt_lua_chon": chon,
				**truong,
			}
		)
		if theo_ncc:
			doc.append("supplier_items", {"supplier": theo_ncc, "supplier_part_no": self._ma(ma)})
		else:
			doc.default_manufacturer_part_no = self._ma(ma)
		return doc.insert().name

	def _ma(self, ma):
		return f"{ma}-{self.suffix}"

	def _dong(self, ma, so=None, **truong):
		gia_tri = {
			"ten": "Thiết bị",
			"ma_san_pham": self._ma(ma) if ma else "",
			"chu_so_huu": self.hang,
			"loai": "B",
			"so_luu_hanh": self.so if so is None else so,
			"chu_so_huu_so": "Công ty chủ số",
			**truong,
		}
		return [gia_tri.get(cot, "") for cot in COT]

	def _tep(self, dong, private=1):
		tep = frappe.get_doc(
			{
				"doctype": "File",
				"file_name": f"phu-luc-{frappe.generate_hash(length=8)}.xlsx",
				"content": tao_xlsx(dong),
				"is_private": private,
			}
		).insert()
		self.addCleanup(frappe.delete_doc, "File", tep.name, force=True, ignore_missing=True)
		return tep.file_url

	def _phu_luc(self, *dong):
		return frappe.get_doc(
			{"doctype": "TBYT Supplier Catalogue", "supplier": self.ncc, "tep": self._tep(list(dong))}
		).insert()

	def _dong_sau(self, phu_luc):
		return frappe.get_doc("TBYT Supplier Catalogue", phu_luc.name).dong

	def _item_db(self, item, truong="tbyt_trang_thai"):
		return frappe.db.get_value("Item", item, truong)

	def _so_ban_ghi(self, so=None):
		return frappe.db.count(SO_LUU_HANH, {"so_luu_hanh": so or self.so})

	def test_ghep_va_dong_thieu(self):
		a = self._item("A")
		b = self._item("B", theo_ncc=self.ncc)
		phu_luc = self._phu_luc(self._dong("A"), self._dong("B"), self._dong("LA"))

		self.assertEqual(ghep(phu_luc.name), {"da_ghep": 2, "can_xu_ly": 1})

		dong = self._dong_sau(phu_luc)
		self.assertEqual([d.ket_qua for d in dong], [DA_GHEP, DA_GHEP, CAN_XU_LY])
		self.assertEqual([d.mat_hang for d in dong], [a, b, None])
		self.assertTrue(dong[2].ghi_chu)

	def test_gan_so_chuyen_cho_tra(self):
		item = self._item("A")
		self.assertEqual(self._item_db(item), TT_CHO_NCC)

		ghep(self._phu_luc(self._dong("A", so=f" {self.so[:3]} {self.so[3:]} ")).name)

		self.assertEqual(self._item_db(item), TT_CHO_TRA)
		self.assertTrue(frappe.db.exists("TBYT Status Log", {"mat_hang": item, "ma_chuyen": "T08"}))
		so = frappe.get_doc(SO_LUU_HANH, self._item_db(item, "so_luu_hanh"))
		self.assertEqual(
			(so.so_luu_hanh, so.trang_thai, so.phan_loai, so.chu_so_huu, so.ncc_cung_cap, so.owner),
			(self.so, AUTH_STATUS_PENDING, "B", self.hang, self.ncc, "Administrator"),
		)
		self.assertEqual(so.chu_so_huu_so, "Công ty chủ số")

	def test_dung_ban_ghi_so_da_co(self):
		so = make_authorization(so_luu_hanh=self.so, phan_loai="B").name
		item = self._item("A")

		ghep(self._phu_luc(self._dong("A", chu_so_huu="Hãng không có")).name)

		self.assertEqual(self._item_db(item, "so_luu_hanh"), so)

	def test_hai_dong_chung_so(self):
		a, b = self._item("A"), self._item("B")
		phu_luc = self._phu_luc(self._dong("A"), self._dong("B"))

		self.assertEqual(ghep(phu_luc.name), {"da_ghep": 2, "can_xu_ly": 0})

		self.assertEqual(self._so_ban_ghi(), 1)
		self.assertEqual(self._item_db(a, "so_luu_hanh"), self._item_db(b, "so_luu_hanh"))

	def test_khong_thay_so_dang_gan(self):
		cu = make_authorization(so_luu_hanh=f"_TEST-PL-CU-{self.suffix}", phan_loai="B").name
		item = self._item("A", so_luu_hanh=cu)

		ghep_ra = self._phu_luc(self._dong("A"))
		self.assertEqual(ghep(ghep_ra.name), {"da_ghep": 0, "can_xu_ly": 1})

		self.assertEqual(self._item_db(item, "so_luu_hanh"), cu)
		self.assertEqual(self._so_ban_ghi(), 0)
		dong = self._dong_sau(ghep_ra)[0]
		self.assertEqual(dong.mat_hang, item)
		self.assertIn(item, dong.ghi_chu)

	def test_cac_dong_loi_khong_lam_hong_dong_khac(self):
		self._item("TRUNG")
		self._item("TRUNG", theo_ncc=self.ncc)
		self._item("NCCKHAC", theo_ncc=make_supplier(f"_Test NCC Khac {self.suffix}"))
		self._item("SAI")
		self._item("HANG")
		self._item("CHUA", chon="Chưa rõ")
		self._item("LOAI")
		tot = self._item("TOT")
		phu_luc = self._phu_luc(
			self._dong(""),
			self._dong("TRUNG"),
			self._dong("NCCKHAC"),
			self._dong("SAI", so="12/DKLH/BYT"),
			self._dong("HANG", chu_so_huu="Hãng không có"),
			self._dong("CHUA"),
			self._dong("LOAI", so=f"{self.suffix}/ĐKLH", loai=""),
			self._dong("TOT"),
		)
		so_thong_bao = len(frappe.local.message_log)

		self.assertEqual(ghep(phu_luc.name), {"da_ghep": 1, "can_xu_ly": 7})

		dong = self._dong_sau(phu_luc)
		self.assertEqual([d.ket_qua for d in dong], [CAN_XU_LY] * 7 + [DA_GHEP])
		self.assertTrue(all(d.ghi_chu for d in dong[:7]), [d.ghi_chu for d in dong])
		self.assertEqual(len({d.ghi_chu for d in dong[:7]}), 7, [d.ghi_chu for d in dong])
		self.assertEqual(self._item_db(tot), TT_CHO_TRA)
		self.assertEqual(len(frappe.local.message_log), so_thong_bao)

	def test_luu_mat_hang_hong_thi_khong_de_lai_so(self):
		"""Số vừa tạo cho dòng đó cũng bị hoàn lại."""
		item = self._item("A")
		frappe.db.set_value("Item", item, "stock_uom", "_Test UOM khong co")
		phu_luc = self._phu_luc(self._dong("A"))

		self.assertEqual(ghep(phu_luc.name), {"da_ghep": 0, "can_xu_ly": 1})
		self.assertEqual(self._so_ban_ghi(), 0)

	def test_mat_hang_chua_phan_loai(self):
		item = self._item("A", chon="Chưa rõ")
		self.assertEqual(self._item_db(item), TT_CHUA_PHAN_LOAI)

		ghep(self._phu_luc(self._dong("A")).name)

		self.assertFalse(self._item_db(item, "so_luu_hanh"))
		self.assertEqual(self._so_ban_ghi(), 0)

	def test_chay_lai_khong_nhan_doi(self):
		item = self._item("A")
		phu_luc = self._phu_luc(self._dong("A"), self._dong("LA"), self._dong("LA2"))
		ghep(phu_luc.name)
		doc = frappe.get_doc("TBYT Supplier Catalogue", phu_luc.name)
		doc.dong[2].ket_qua = DA_XU_LY
		doc.save()
		moi = self._item("LA")

		self.assertEqual(ghep(phu_luc.name), {"da_ghep": 2, "can_xu_ly": 0})

		dong = self._dong_sau(phu_luc)
		self.assertEqual([d.ket_qua for d in dong], [DA_GHEP, DA_GHEP, DA_XU_LY])
		self.assertEqual([d.mat_hang for d in dong], [item, moi, None])
		self.assertEqual(self._so_ban_ghi(), 1)
		self.assertEqual(frappe.db.count("TBYT Status Log", {"mat_hang": item, "ma_chuyen": "T08"}), 1)

	def test_doi_tep_thi_doc_lai(self):
		self._item("A")
		phu_luc = self._phu_luc(self._dong("LA"))
		ghep(phu_luc.name)
		doc = frappe.get_doc("TBYT Supplier Catalogue", phu_luc.name)
		doc.tep = self._tep([self._dong("A"), self._dong("LA")])
		doc.save()
		self.assertFalse(doc.dong)

		self.assertEqual(ghep(doc.name), {"da_ghep": 1, "can_xu_ly": 1})

	def test_nguoi_khong_co_quyen(self):
		phu_luc = self._phu_luc(self._dong("A"))
		nguoi = tao_nguoi("_test_pl_khong_quyen@example.com", "Stock User")
		self.addCleanup(frappe.set_user, "Administrator")
		frappe.set_user(nguoi)
		with self.assertRaises(frappe.PermissionError):
			ghep(phu_luc.name)

	def test_khong_doc_tep_rieng_cua_nguoi_khac(self):
		url = self._tep([self._dong("A")])
		nguoi = tao_nguoi("_test_pl_quan_ly@example.com", "Item Manager")
		self.addCleanup(frappe.set_user, "Administrator")
		phu_luc = frappe.get_doc(
			{"doctype": "TBYT Supplier Catalogue", "supplier": self.ncc, "tep": self._tep([])}
		).insert()
		# Gõ thẳng URL của tệp người khác vào DB, không qua móc đính kèm của Frappe.
		frappe.db.set_value("TBYT Supplier Catalogue", phu_luc.name, "tep", url)
		frappe.set_user(nguoi)
		with self.assertRaises(frappe.PermissionError):
			ghep(phu_luc.name)
