# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Hồ sơ TBYT của nhà cung cấp, của Miyano (FR-17) và hai cảnh báo trên đơn mua (FR-14 điểm 2.3, 2.4)."""

from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import today

from miyano_erp.tbyt import constants, core_patches, don_hang, ho_so_ncc
from miyano_erp.tbyt.co_mua_ban import ghi_co
from miyano_erp.tbyt.doctype.tbyt_marketing_authorization.test_tbyt_marketing_authorization import (
	make_authorization,
)
from miyano_erp.tbyt.tests.test_item_fields import make_item
from miyano_erp.tbyt.tests.tien_ich import (
	bat_kiem_soat,
	chup_cai_dat,
	dat_trang_thai,
	tao_nguoi,
	tra_cai_dat,
)

PO, SO = "Purchase Order", "Sales Order"
CAM_KET = {"tbyt_cam_ket_tep": "/private/files/cam-ket.pdf", "tbyt_cam_ket_ngay_ky": "2026-12-01"}
CBMB = {"tbyt_so_cbmb": "230000001/PCBMB-HN"}


class TestHoSoNCC(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		core_patches.apply()

	def setUp(self):
		self.addCleanup(tra_cai_dat, chup_cai_dat())
		self.addCleanup(frappe.db.rollback)
		self.addCleanup(frappe.clear_messages)
		self.addCleanup(frappe.set_user, "Administrator")
		bat_kiem_soat()
		self.suffix = frappe.generate_hash(length=6)
		self.ncc = self._doi_tac("Supplier")
		self.hang = self._mat_hang("C")

	# --- Dựng dữ liệu ---

	def _doi_tac(self, loai, ten="1", **truong):
		doc = frappe.new_doc(loai)
		doc.set(f"{loai.lower()}_name", f"_Test TBYT HS {loai} {ten} {self.suffix}")
		doc.set(f"{loai.lower()}_group", frappe.db.get_value(f"{loai} Group", {"is_group": 0}))
		doc.update(truong)
		return doc.insert(ignore_permissions=True).name

	def _mat_hang(self, loai, trang_thai=constants.TT_DU_DIEU_KIEN, **truong):
		"""Mặt hàng loại `loai`, vừa tra hôm nay nên chỉ còn cảnh báo về NCC. `loai` rỗng: chưa có số."""
		ma = f"{loai or 'KHONG'}-{frappe.generate_hash(length=4)}-{self.suffix}"
		item = make_item(f"_TEST-TBYT-HS-{ma}").name
		if loai:
			truong["so_luu_hanh"] = make_authorization(so_luu_hanh=f"_TEST-HS-{ma}", phan_loai=loai).name
			truong["phan_loai_tbyt"] = loai
		truong = {"tbyt_ngay_tra": today(), "tbyt_dung_de_mua": 1, "tbyt_dung_de_ban": 1, **truong}
		frappe.db.set_value("Item", item, truong)
		dat_trang_thai(item, trang_thai)
		ghi_co(item)
		return item

	def _sua_ncc(self, **truong):
		frappe.db.set_value("Supplier", self.ncc, truong)

	def _don(self, doctype, *hang):
		doc = frappe.new_doc(doctype)
		ngay = {"schedule_date": today(), "delivery_date": today()}
		doc.update({"company": "Miyano", "currency": "VND", "transaction_date": today(), **ngay})
		if doctype == PO:
			doc.supplier = self.ncc
		else:
			doc.customer = self._doi_tac("Customer")
		for item in hang:
			doc.append("items", {"item_code": item, "qty": 1, "rate": 1000, **ngay})
		return doc

	def _canh_bao(self, item, loai_don=PO, ncc=None):
		return don_hang.canh_bao(frappe.get_doc("Item", item).as_dict(), loai_don, ncc=ncc or self.ncc)

	def _nhat_ky(self, don):
		return frappe.get_all(
			"TBYT Alert Log",
			{"loai_chung_tu": don.doctype, "so_chung_tu": don.name},
			["dong", "loai_canh_bao", "su_kien"],
			order_by="su_kien, dong, loai_canh_bao",
			as_list=True,
		)

	# --- Cảnh báo ---

	def test_chua_cam_ket(self):
		"""TC-41: có cảnh báo, submit được, có dòng nhật ký khi lưu và khi submit."""
		self._sua_ncc(**CBMB)
		self.assertEqual(self._canh_bao(self.hang), ["chua_cam_ket"])
		don = self._don(PO, self.hang).insert()
		don.submit()
		self.assertEqual(don.docstatus, 1)
		self.assertEqual(self._nhat_ky(don), ((1, "chua_cam_ket", "lưu"), (1, "chua_cam_ket", "submit")))

		self._sua_ncc(**CAM_KET)
		self.assertTrue(ho_so_ncc.co_cam_ket(self.ncc))
		self.assertEqual(self._canh_bao(self.hang), [])
		self.assertEqual(self._nhat_ky(self._don(PO, self.hang).insert()), ())

	def test_co_tep_thieu_ngay_ky(self):
		for thieu in CAM_KET:
			with self.subTest(thieu):
				self._sua_ncc(**{**CAM_KET, thieu: None})
				self.assertFalse(ho_so_ncc.co_cam_ket(self.ncc))
				self.assertIn("chua_cam_ket", self._canh_bao(self.hang))

	def test_cbmb(self):
		"""TC-42: loại B, C, D cảnh báo; loại A hoặc có cờ hàng hóa thông thường thì không."""
		self._sua_ncc(**CAM_KET, **CBMB, tbyt_cbmb_trang_thai="Không còn hiệu lực")
		b, d = self._mat_hang("B"), self._mat_hang("D")
		b_thuong = self._mat_hang("B", tbyt_hang_hoa_thong_thuong=1)
		a, chua_co_so = self._mat_hang("A"), self._mat_hang(None)
		for item in (self.hang, b, d):
			self.assertEqual(self._canh_bao(item), ["cbmb"])
		for item in (a, b_thuong, chua_co_so):
			self.assertEqual(self._canh_bao(item), [])

		don = self._don(PO, self.hang, b_thuong).insert()
		don.submit()
		self.assertEqual(self._nhat_ky(don), ((1, "cbmb", "lưu"), (1, "cbmb", "submit")))

	def test_cbmb_sai_dang(self):
		"""Chỉ cảnh báo, không chặn đơn mua."""
		for so in ("Chưa có", "260002566/PCBB-HCM"):
			with self.subTest(so):
				self._sua_ncc(**CAM_KET, tbyt_so_cbmb=so)
				self.assertEqual(self._canh_bao(self.hang), ["cbmb"])
				(chu,) = don_hang.thong_tin_dong(PO, [self.hang], self.ncc)[self.hang]["canh_bao"]
				self.assertIn("not in the right format", chu)
				don = self._don(PO, self.hang).insert()
				don.submit()
				self.assertEqual(self._nhat_ky(don), ((1, "cbmb", "lưu"), (1, "cbmb", "submit")))

	def test_cbmb_dat(self):
		for so, trang_thai, dat in (
			(None, None, False),
			("  ", None, False),
			(None, "Còn hiệu lực", False),
			(CBMB["tbyt_so_cbmb"], None, True),  # chưa tra lần nào
			(CBMB["tbyt_so_cbmb"], "Còn hiệu lực", True),
			(CBMB["tbyt_so_cbmb"], "Không còn hiệu lực", False),
			(" 230000001/pcbmb \u2013 hn", None, True),
			# sai dạng thì không tra được trên VIMDA
			("Chưa có", None, False),
			("1/PCBMB-HN", None, False),
			("260002566/PCBB-HCM", None, False),
			("260002566/PCBB-HCM", "Còn hiệu lực", False),
		):
			with self.subTest(so=so, trang_thai=trang_thai):
				self._sua_ncc(tbyt_so_cbmb=so, tbyt_cbmb_trang_thai=trang_thai)
				self.assertIs(ho_so_ncc.cbmb_dat(self.ncc), dat)

	def test_loai_doc_tu_so_luu_hanh(self):
		"""Loại trên mặt hàng chỉ đồng bộ khi lưu mặt hàng; số lưu hành đổi loại thì theo loại mới."""
		self._sua_ncc(**CAM_KET)
		a = self._mat_hang("A")
		so = frappe.db.get_value("Item", a, "so_luu_hanh")
		frappe.db.set_value("TBYT Marketing Authorization", so, "phan_loai", "C")
		self.assertEqual(self._nhat_ky(self._don(PO, a).insert()), ((1, "cbmb", "lưu"),))

	def test_khong_xet_tren_so(self):
		self.assertEqual(self._canh_bao(self.hang, SO), [])
		self.assertEqual(self._canh_bao(self.hang, "Quotation"), [])
		self.assertEqual(self._nhat_ky(self._don(SO, self.hang).insert()), ())
		self.assertEqual(don_hang.thong_tin_dong(SO, [self.hang], self.ncc)[self.hang]["canh_bao"], [])

	def test_khong_phai_tbyt_khong_canh_bao(self):
		khac = self._mat_hang("C", constants.TT_KHONG_PHAI)
		self.assertEqual(self._canh_bao(khac), [])
		self.assertEqual(self._nhat_ky(self._don(PO, khac).insert()), ())

	# --- Dữ liệu cho dòng đơn ---

	def test_thong_tin_dong(self):
		def dong(ncc):
			return don_hang.thong_tin_dong(PO, [self.hang], ncc)[self.hang]

		self.assertEqual((dong(self.ncc)["mau"], len(dong(self.ncc)["canh_bao"])), ("yellow", 2))
		# Chưa chọn NCC thì chưa có gì để cảnh báo; tên không có thật cũng vậy.
		for chua_co in (None, "", "_Test khong co NCC nay"):
			self.assertEqual((dong(chua_co)["mau"], dong(chua_co)["canh_bao"]), ("green", []))
		du = self._doi_tac("Supplier", "2", **CAM_KET, **CBMB)
		self.assertEqual((dong(du)["mau"], dong(du)["canh_bao"]), ("green", []))

	def test_khong_lo_ho_so_ncc(self):
		"""Không đọc được NCC thì không biết NCC thiếu gì, kể cả khi chỉ bị chặn bởi User Permission."""
		mua = tao_nguoi(f"tbyt-hs-{self.suffix}@example.com", "Purchase User")
		khac = self._doi_tac("Supplier", "2", **CAM_KET, **CBMB)
		frappe.set_user(mua)
		self.assertEqual(len(don_hang.thong_tin_dong(PO, [self.hang], self.ncc)[self.hang]["canh_bao"]), 2)

		frappe.set_user("Administrator")
		frappe.get_doc(
			{"doctype": "User Permission", "user": mua, "allow": "Supplier", "for_value": khac}
		).insert(ignore_permissions=True)
		frappe.set_user(mua)
		self.assertEqual(don_hang.thong_tin_dong(PO, [self.hang], self.ncc)[self.hang]["canh_bao"], [])

	def test_doc_ho_so_mot_lan_cho_ca_don(self):
		hang = [self.hang, *(self._mat_hang(loai) for loai in "BCD")]

		def dem(ds):
			frappe.clear_document_cache("Supplier", self.ncc)
			with patch.object(frappe.db, "sql", wraps=frappe.db.sql) as sql:
				don_hang.thong_tin_dong(PO, ds, self.ncc)
			return sql.call_count

		dem(hang)  # nạp meta
		self.assertGreater(dem(hang), 0)
		self.assertEqual(dem(hang[:1]), dem(hang))

	# --- Trường ---

	def test_truong_tren_site(self):
		ncc, cong_ty = frappe.get_meta("Supplier"), frappe.get_meta("Company")
		for truong, loai in {
			"tbyt_cam_ket_tep": "Attach",
			"tbyt_cam_ket_ngay_ky": "Date",
			"tbyt_cam_ket_nguoi_ky": "Data",
			"tbyt_cam_ket_phien_ban": "Data",
			"tbyt_so_cbmb": "Data",
			"tbyt_ngay_cbmb": "Date",
			"tbyt_cbmb_trang_thai": "Select",
			"tbyt_cbmb_ngay_tra": "Date",
			"tbyt_lien_he_ten": "Data",
			"tbyt_lien_he_dien_thoai": "Data",
			"tbyt_lien_he_email": "Data",
			"tbyt_chuoi_phan_phoi": "Attach",
		}.items():
			self.assertEqual(ncc.get_field(truong).fieldtype, loai, truong)
			# Nhân bản NCC không mang theo bản cam kết, số công bố của NCC khác.
			self.assertEqual(ncc.get_field(truong).no_copy, 1, truong)
		for truong in ("tbyt_cbmb_trang_thai", "tbyt_cbmb_ngay_tra"):
			self.assertEqual(ncc.get_field(truong).read_only, 1, truong)
		self.assertIn(ho_so_ncc.CBMB_HET_HIEU_LUC, ncc.get_field("tbyt_cbmb_trang_thai").options.split("\n"))
		for truong, loai in {
			"tbyt_so_cbmb": "Data",
			"tbyt_ngay_cbmb": "Date",
			"tbyt_tep_cbmb": "Attach",
		}.items():
			self.assertEqual(cong_ty.get_field(truong).fieldtype, loai, truong)

	def test_khong_co_o_mat_khau(self):
		"""NFR-09: không lưu mật khẩu NCC."""
		for truong in frappe.get_meta("Supplier").fields:
			if truong.fieldname.startswith("tbyt_"):
				self.assertNotEqual(truong.fieldtype, "Password", truong.fieldname)
