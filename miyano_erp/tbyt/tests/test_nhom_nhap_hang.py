# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Nhóm kiểm tra nhập hàng của mặt hàng, danh sách chứng từ cần có từ PO sang Phiếu nhập (FR-03, FR-16)."""

import re

import frappe
from erpnext.buying.doctype.purchase_order.purchase_order import make_purchase_receipt
from erpnext.stock.doctype.purchase_receipt.purchase_receipt import make_purchase_return
from frappe import _
from frappe.permissions import add_user_permission
from frappe.tests.utils import FrappeTestCase
from frappe.utils import today

from miyano_erp.tbyt import core_patches, nhap_hang
from miyano_erp.tbyt.constants import (
	NHOM_NHAP_THIET_BI,
	NHOM_NHAP_VAT_TU,
	NHOM_THUONG,
	PL_CAN_THEM,
	PL_KHONG_PHAI,
	PL_TBYT,
	TT_CHUA_PHAN_LOAI,
	TT_KHONG_PHAI,
)
from miyano_erp.tbyt.duyet import dat_nhom_nhap_hang, phan_loai
from miyano_erp.tbyt.setup import gieo_danh_muc_lan_dau
from miyano_erp.tbyt.tests.test_item_fields import make_item, make_item_group
from miyano_erp.tbyt.tests.tien_ich import (
	bat_kiem_soat,
	chup_cai_dat,
	dat_nguoi_duyet,
	dat_trang_thai,
	tao_nguoi,
	tat_kiem_soat,
	tra_cai_dat,
)

NHOM_MAY = "_Test Nhom May"
NHOM_KHAC = "_Test Nhom Thuong"
CAU_DOI_NHOM = "The Receipt Check Group can only be changed by a medical device approver, with the button Change Receipt Check Group under Medical Device Approval."
CO, CQ = "co_chung_nhan_xuat_xu", "cq_chung_nhan_chat_luong"


class TestNhomNhapHang(FrappeTestCase):
	def setUp(self):
		self.addCleanup(frappe.set_user, "Administrator")
		self.addCleanup(tra_cai_dat, chup_cai_dat())
		bat_kiem_soat()
		dat_nguoi_duyet("Administrator")
		make_item_group(NHOM_KHAC, la_tbyt=0)
		make_item_group(NHOM_MAY, la_tbyt=0)
		frappe.db.set_value("Item Group", NHOM_MAY, "tbyt_nhom_nhap_hang", NHOM_NHAP_THIET_BI)

	def _tao(self, **truong):
		return frappe.get_doc(
			{
				"doctype": "Item",
				"item_code": f"_TEST-TBYT-NN-{frappe.generate_hash(length=8)}",
				"item_name": "Máy siêu âm",
				"item_group": NHOM_MAY,
				"stock_uom": "Nos",
				"is_stock_item": 1,
				"tbyt_lua_chon": "Chưa rõ",
				**truong,
			}
		).insert()

	def _nhom(self, item):
		return frappe.db.get_value("Item", item.name, "tbyt_nhom_nhap_hang")

	def test_mac_dinh_theo_nhom_hang(self):
		"""TC-50."""
		item = self._tao()
		self.assertEqual(
			frappe.db.get_value(
				"Item", item.name, ["tbyt_nhom_nhap_hang", "is_fixed_asset", "is_stock_item"]
			),
			(NHOM_NHAP_THIET_BI, 0, 1),
		)

	def test_nguoi_tao_chon_thi_giu(self):
		self.assertEqual(self._nhom(self._tao(tbyt_nhom_nhap_hang=NHOM_NHAP_VAT_TU)), NHOM_NHAP_VAT_TU)

	def test_trong_la_vat_tu(self):
		"""Quyết định 27."""
		item = self._tao(item_group=NHOM_KHAC)
		self.assertFalse(self._nhom(item))
		self.assertEqual(nhap_hang.nhom(item), NHOM_NHAP_VAT_TU)
		self.assertEqual(nhap_hang.nhom({"tbyt_nhom_nhap_hang": NHOM_NHAP_THIET_BI}), NHOM_NHAP_THIET_BI)

	def test_chi_nguoi_duyet_sua(self):
		item = self._tao()
		item.tbyt_nhom_nhap_hang = NHOM_NHAP_VAT_TU
		with self.assertRaisesRegex(frappe.ValidationError, re.escape(_(CAU_DOI_NHOM))):
			item.save()

		dat_nhom_nhap_hang(item.name, NHOM_NHAP_VAT_TU)
		self.assertEqual(self._nhom(item), NHOM_NHAP_VAT_TU)
		for sai in ("", "Khác"):
			self.assertRaises(frappe.ValidationError, dat_nhom_nhap_hang, item.name, sai)
		self.assertRaises(
			frappe.DoesNotExistError, dat_nhom_nhap_hang, "_TEST-KHONG-CO-MA-NAY", NHOM_NHAP_VAT_TU
		)

		# Có vai trò nhưng không có tên trong danh sách người duyệt.
		frappe.set_user(tao_nguoi("_test_nn_quan_ly@example.com", "Item Manager"))
		self.assertRaises(frappe.PermissionError, dat_nhom_nhap_hang, item.name, NHOM_NHAP_THIET_BI)
		self.assertEqual(self._nhom(item), NHOM_NHAP_VAT_TU)

	def test_phan_loai_dat_nhom(self):
		a, b = self._tao(), self._tao()
		phan_loai(
			[a.name, b.name], PL_TBYT, "điều 2", nhom=NHOM_THUONG, loai="A", nhom_nhap_hang=NHOM_NHAP_VAT_TU
		)
		self.assertEqual([self._nhom(a), self._nhom(b)], [NHOM_NHAP_VAT_TU] * 2)

	def test_phan_loai_khong_dua_nhom_thi_giu(self):
		item = self._tao()
		phan_loai(item.name, PL_TBYT, "điều 2", nhom=NHOM_THUONG, loai="A")
		self.assertEqual(self._nhom(item), NHOM_NHAP_THIET_BI)

	def test_phan_loai_nhom_sai_hoac_khong_thuoc_ket_luan(self):
		item = self._tao()
		with self.assertRaises(frappe.ValidationError):
			phan_loai(item.name, PL_TBYT, "điều 2", nhom=NHOM_THUONG, loai="A", nhom_nhap_hang="Khác")
		self.assertEqual(
			frappe.db.get_value("Item", item.name, "tbyt_trang_thai"),
			TT_CHUA_PHAN_LOAI,
		)
		# Ô không thuộc kết luận thì bỏ, như các ô khác của hộp phân loại.
		phan_loai(item.name, PL_CAN_THEM, "thiếu", cau_hoi="Mục đích?", nhom_nhap_hang=NHOM_NHAP_VAT_TU)
		phan_loai(item.name, PL_KHONG_PHAI, "dung môi", nhom_nhap_hang=NHOM_NHAP_VAT_TU)
		self.assertEqual(self._nhom(item), NHOM_NHAP_THIET_BI)


class TestChungTuCanCo(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		core_patches.apply()
		gieo_danh_muc_lan_dau()

	def setUp(self):
		self.addCleanup(frappe.set_user, "Administrator")
		self.addCleanup(tra_cai_dat, chup_cai_dat())
		tat_kiem_soat()
		self.suffix = frappe.generate_hash(length=6)
		ncc = frappe.new_doc("Supplier")
		ncc.supplier_name = f"_Test TBYT NCC NN {self.suffix}"
		ncc.supplier_group = frappe.db.get_value("Supplier Group", {"is_group": 0})
		self.ncc = ncc.insert(ignore_permissions=True).name
		self.a, self.b = self._mat_hang("A"), self._mat_hang("B")
		bat_kiem_soat()

	# --- Dựng dữ liệu ---

	def _mat_hang(self, ma):
		item = make_item(f"_TEST-TBYT-NN-{ma}-{self.suffix}").name
		dat_trang_thai(item, TT_KHONG_PHAI)
		return item

	def _phieu(self, doctype, *chung_tu, hang=None):
		doc = frappe.new_doc(doctype)
		doc.update({"company": "Miyano", "supplier": self.ncc, "currency": "VND", "schedule_date": today()})
		for item in hang or (self.a, self.b):
			doc.append("items", {"item_code": item, "qty": 2, "rate": 1000, "schedule_date": today()})
		for dong in chung_tu:
			loai, mat_hang, *tep = dong
			doc.append(
				"tbyt_chung_tu_can",
				{"loai_chung_tu": loai, "mat_hang": mat_hang, "tep": tep[0] if tep else None},
			)
		return doc

	def _po(self, *chung_tu, **khac):
		return self._phieu("Purchase Order", *chung_tu, **khac).insert().submit()

	def _dong(self, phieu):
		return [
			(d.loai_chung_tu, d.mat_hang or None)
			for d in frappe.get_doc("Purchase Receipt", phieu.name).tbyt_chung_tu_can
		]

	def _tep(self, private=1):
		return (
			frappe.get_doc(
				{
					"doctype": "File",
					"file_name": f"co-{frappe.generate_hash(length=8)}.txt",
					"content": frappe.generate_hash(length=20),
					"is_private": private,
				}
			)
			.insert()
			.file_url
		)

	# --- Từ PO sang phiếu nhập ---

	def test_po_sang_pr(self):
		po = self._po((CO, None, self._tep()), (CQ, self.a))
		phieu = make_purchase_receipt(po.name).insert()
		self.assertEqual(self._dong(phieu), [(CO, None), (CQ, self.a)])
		self.assertFalse([d.tep for d in phieu.tbyt_chung_tu_can if d.tep], "tệp của PO không mang sang")

	def test_pr_tu_hai_po_gop_va_bo_trung(self):
		po_1 = self._po((CO, None), (CQ, self.a), (CO, ""))
		po_2 = self._po((CQ, self.b), (CO, None), (CQ, self.a))
		phieu = make_purchase_receipt(po_2.name, make_purchase_receipt(po_1.name)).insert()
		self.assertEqual({d.purchase_order for d in phieu.items}, {po_1.name, po_2.name})
		self.assertEqual(self._dong(phieu), [(CO, None), (CQ, self.a), (CQ, self.b)])

	def test_doc_po_mot_lan(self):
		"""Số câu SQL không theo số dòng, số PO."""
		po_1, po_2 = self._po((CO, None)), self._po((CQ, None))
		mot = make_purchase_receipt(po_1.name)
		hai = make_purchase_receipt(po_2.name, make_purchase_receipt(po_1.name))
		frappe.db.get_table_columns(nhap_hang.DONG_CHUNG_TU)  # lần hỏi cột đầu tiên được nhớ lại
		for phieu, so_dong in ((mot, 1), (hai, 2)):
			with self.assertQueryCount(1):
				nhap_hang.dien_chung_tu_can(phieu)
			self.assertEqual(len(phieu.tbyt_chung_tu_can), so_dong)

	def test_giao_nhan_xoa_bot_khong_bi_dien_lai(self):
		phieu = make_purchase_receipt(self._po((CO, None), (CQ, None)).name).insert()
		phieu.remove(phieu.tbyt_chung_tu_can[0])
		phieu.save()
		self.assertEqual(self._dong(phieu), [(CQ, None)])
		phieu.set("tbyt_chung_tu_can", [])
		phieu.save()
		self.assertEqual(self._dong(phieu), [])

	def test_bang_da_co_dong_thi_khong_dung(self):
		phieu = make_purchase_receipt(self._po((CO, None)).name)
		phieu.append("tbyt_chung_tu_can", {"loai_chung_tu": CQ})
		self.assertEqual(self._dong(phieu.insert()), [(CQ, None)])

	def test_phieu_tay_khong_co_po(self):
		self.assertEqual(self._dong(self._phieu("Purchase Receipt").insert()), [])

	def test_phieu_tra_hang(self):
		phieu = make_purchase_receipt(self._po((CO, None)).name).insert().submit()
		tra = make_purchase_return(phieu.name)
		self.assertTrue(tra.items[0].purchase_order)
		self.assertEqual(self._dong(tra.insert()), [])

	def test_chua_kich_hoat(self):
		tat_kiem_soat()
		phieu = make_purchase_receipt(self._po((CO, None)).name)
		self.assertEqual(self._dong(phieu.insert()), [])

	def _amend(self, phieu):
		"""Như nút Amend: chép cả trường `no_copy`, trỏ về phiếu đã hủy."""
		phieu.cancel()
		moi = frappe.copy_doc(phieu)
		moi.amended_from = phieu.name
		moi.docstatus = 0
		return moi

	def test_amend_da_xoa_thi_khong_dien_lai(self):
		phieu = make_purchase_receipt(self._po((CO, None)).name).insert()
		phieu.set("tbyt_chung_tu_can", [])
		phieu.save()
		moi = self._amend(phieu.submit())
		self.assertTrue(moi.items[0].purchase_order)
		self.assertEqual(self._dong(moi.insert()), [])

	def test_amend_giu_tep_nguoi_amend_khong_doc_duoc(self):
		tep, tep_la = self._tep(), self._tep()
		phieu = self._phieu("Purchase Receipt", (CO, None, tep)).insert().submit()
		moi = self._amend(phieu)
		self.assertEqual([d.tep for d in moi.tbyt_chung_tu_can], [tep])
		frappe.set_user(tao_nguoi("_test_nn_giao_nhan_2@example.com", "Stock User", "Purchase User"))
		moi.append("tbyt_chung_tu_can", {"loai_chung_tu": CQ, "tep": tep_la})
		self.assertRaises(frappe.PermissionError, moi.insert)
		moi.tbyt_chung_tu_can.pop()
		self.assertEqual([d.tep for d in moi.insert().tbyt_chung_tu_can], [tep])

	def test_tao_hang_loat(self):
		"""Tạo hàng loạt từ danh sách PO chèn phiếu với `ignore_validate`."""
		phieu = make_purchase_receipt(self._po((CO, None)).name)
		phieu.flags.ignore_validate = True
		self.assertEqual(self._dong(phieu.insert(ignore_mandatory=True)), [(CO, None)])

	# --- Quyền ---

	def test_nguoi_khong_doc_duoc_po(self):
		phieu = make_purchase_receipt(self._po((CO, None)).name)
		frappe.set_user(tao_nguoi("_test_nn_khong_quyen@example.com"))
		self.assertFalse(frappe.has_permission("Purchase Order", "read"))
		self.assertFalse(frappe.has_permission("TBYT Document Type", "read"))
		nhap_hang.dien_chung_tu_can(phieu)
		self.assertEqual([d.loai_chung_tu for d in phieu.tbyt_chung_tu_can], [CO])

	def test_giao_nhan_bi_gioi_han_loai_chung_tu_van_luu(self):
		po = self._po((CO, None), (CQ, self.a))
		nguoi = tao_nguoi("_test_nn_giao_nhan@example.com", "Stock User", "Purchase User")
		add_user_permission("TBYT Document Type", "cfs_giay_luu_hanh", nguoi, ignore_permissions=True)
		frappe.set_user(nguoi)
		self.assertFalse(frappe.has_permission("TBYT Document Type", "read", doc=CO))
		phieu = make_purchase_receipt(po.name).insert()
		phieu.save()
		self.assertEqual(self._dong(phieu), [(CO, None), (CQ, self.a)])

	def test_giao_nhan_va_mua_hang_chon_duoc_loai_chung_tu(self):
		for vai_tro in ("Stock User", "Purchase User"):
			nguoi = tao_nguoi(f"_test_nn_{frappe.scrub(vai_tro)}@example.com", vai_tro)
			self.assertTrue(frappe.has_permission("TBYT Document Type", "read", user=nguoi), vai_tro)

	# --- Tệp ---

	def test_khong_dinh_duoc_tep_rieng_cua_nguoi_khac(self):
		cua_nguoi_khac = self._tep()
		nguoi = tao_nguoi("_test_nn_giao_nhan_2@example.com", "Stock User", "Purchase User")
		frappe.set_user(nguoi)
		for doctype in ("Purchase Order", "Purchase Receipt"):
			with self.assertRaises(frappe.PermissionError):
				self._phieu(doctype, (CO, None, cua_nguoi_khac)).insert()
			phieu = self._phieu(doctype, (CO, None, self._tep())).insert()
			phieu.tbyt_chung_tu_can[0].tep = cua_nguoi_khac
			self.assertRaises(frappe.PermissionError, phieu.save)

	def test_tep_phai_rieng_tu_va_co_that(self):
		for tep in (self._tep(private=0), "https://example.com/co.pdf", "/private/files/khong-co.pdf"):
			with self.assertRaises(frappe.ValidationError):
				self._phieu("Purchase Receipt", (CO, None, tep)).insert()

	def test_chua_kich_hoat_khong_chan_tep(self):
		"""Phiếu có tệp công khai lưu từ trước vẫn lưu được sau khi kích hoạt; tệp mới thì bị kiểm."""
		for doctype in ("Purchase Order", "Purchase Receipt"):
			tat_kiem_soat()
			phieu = self._phieu(doctype, (CO, None, self._tep(private=0))).insert()
			phieu.save()
			bat_kiem_soat()
			phieu.save()
			phieu.append("tbyt_chung_tu_can", {"loai_chung_tu": CQ, "tep": self._tep(private=0)})
			self.assertRaises(frappe.ValidationError, phieu.save)

	def test_nguoi_khac_luu_phieu_da_co_tep(self):
		"""Tệp đã nằm trên phiếu thì không xét lại: người lưu sau có thể không đọc được tệp."""
		phieu = self._phieu("Purchase Receipt", (CO, None, self._tep())).insert()
		frappe.set_user(tao_nguoi("_test_nn_giao_nhan_2@example.com", "Stock User", "Purchase User"))
		phieu = frappe.get_doc("Purchase Receipt", phieu.name)
		phieu.remarks = "đã nhận"
		phieu.save()
