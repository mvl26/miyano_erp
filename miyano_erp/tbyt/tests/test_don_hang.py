# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Luật PO, SO với mặt hàng bị kiểm soát tắt cờ, và các phiếu không thuộc phạm vi kiểm soát (FR-15).

`run-tests --lightmode` không chạy `before_tests`, nên lớp này tự áp bản vá lõi.
"""

import json
from unittest.mock import patch

import frappe
from erpnext.accounts.doctype.purchase_invoice.purchase_invoice import make_debit_note
from erpnext.accounts.doctype.sales_invoice.sales_invoice import make_sales_return as tra_hoa_don_ban
from erpnext.buying.doctype.purchase_order.purchase_order import make_purchase_invoice, make_purchase_receipt
from erpnext.controllers import buying_controller
from erpnext.controllers.accounts_controller import update_child_qty_rate
from erpnext.selling.doctype.sales_order.sales_order import make_delivery_note, make_sales_invoice
from erpnext.stock.doctype.delivery_note.delivery_note import make_sales_return
from erpnext.stock.doctype.purchase_receipt.purchase_receipt import make_purchase_return
from erpnext.utilities import bulk_transaction
from frappe import _
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, today

from miyano_erp.tbyt import constants, core_patches, don_hang
from miyano_erp.tbyt.co_mua_ban import dat_co_tay, ghi_co
from miyano_erp.tbyt.doctype.tbyt_marketing_authorization.test_tbyt_marketing_authorization import (
	make_authorization,
)
from miyano_erp.tbyt.tests.test_item_fields import make_item
from miyano_erp.tbyt.tests.tien_ich import (
	bat_kiem_soat,
	dat_nguoi_duyet,
	dat_trang_thai,
	tat_kiem_soat,
	vao_ngay,
)

CONG_TY = "Miyano"


class TestDonHang(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		core_patches.apply()

	def setUp(self):
		self.addCleanup(frappe.db.rollback)
		cam_commit = patch.object(frappe.db, "commit", side_effect=AssertionError("test không được commit"))
		cam_commit.start()
		self.addCleanup(cam_commit.stop)
		self.addCleanup(frappe.clear_messages)

		tat_kiem_soat()
		dat_nguoi_duyet("Administrator")
		self.suffix = frappe.generate_hash(length=6)
		self.ncc = self._doi_tac("Supplier", "supplier_name", "NCC")
		self.khach = self._doi_tac("Customer", "customer_name", "Khach")
		self.hang = self._mat_hang("A", constants.TT_DU_DIEU_KIEN)
		self.hang_tot = self._mat_hang("B", constants.TT_KHONG_PHAI)
		frappe.clear_messages()

	# --- Dựng dữ liệu ---

	def _doi_tac(self, loai, truong_ten, ten):
		doc = frappe.new_doc(loai)
		doc.set(truong_ten, f"_Test TBYT {ten} {self.suffix}")
		nhom = f"{loai} Group"
		doc.set(frappe.scrub(nhom), frappe.db.get_value(nhom, {"is_group": 0}))
		return doc.insert(ignore_permissions=True).name

	def _mat_hang(self, ma, trang_thai, mua=1, ban=1, **khac):
		item = make_item(f"_TEST-TBYT-DH-{ma}-{self.suffix}").name
		frappe.db.set_value(
			"Item",
			item,
			{
				"is_purchase_item": mua,
				"is_sales_item": ban,
				"tbyt_dung_de_mua": mua,
				"tbyt_dung_de_ban": ban,
				**khac,
			},
		)
		dat_trang_thai(item, trang_thai)
		return item

	def _chuyen(self, item, trang_thai):
		dat_trang_thai(item, trang_thai)
		ghi_co(item)

	def _don(self, doctype, *hang):
		ban = doctype in ("Sales Order", "Quotation")
		dong = {"qty": 2, "rate": 1000, "schedule_date": today(), "delivery_date": today()}
		doc = frappe.new_doc(doctype)
		doc.update(
			{
				"company": CONG_TY,
				"currency": "VND",
				"transaction_date": today(),
				"schedule_date": today(),
				"delivery_date": today(),
			}
		)
		if doctype == "Quotation":
			doc.update({"quotation_to": "Customer", "party_name": self.khach})
		else:
			doc.set("customer" if ban else "supplier", self.khach if ban else self.ncc)
		for item in hang:
			doc.append("items", {"item_code": item, **dong})
		return doc

	def _don_cu(self, doctype, *hang):
		"""Đơn nháp tạo hôm qua, khi chưa kiểm soát."""
		doc = self._don(doctype, *hang).insert()
		frappe.db.set_value(
			doctype, doc.name, "creation", f"{add_days(today(), -1)} 23:59:00", update_modified=False
		)
		return frappe.get_doc(doctype, doc.name)

	def _bi_chan(self, ham, *chua):
		frappe.clear_messages()
		with self.assertRaises(frappe.ValidationError) as loi:
			ham()
		for doan in chua:
			self.assertIn(_(doan), str(loi.exception))

	def _canh_bao_cam(self):
		return [dong for dong in frappe.get_message_log() if dong.get("indicator") == "orange"]

	def _so_dong(self, doc):
		return frappe.db.count(f"{doc.doctype} Item", {"parent": doc.name})

	# --- Bản vá ---

	def test_va_khop_ban_dang_chay(self):
		core_patches.apply()
		self.assertFalse(core_patches.FAILED)
		self.assertIs(core_patches.da_va(), True)
		goc = buying_controller.validate_item_type._miyano_original
		self.assertIn(core_patches.source_hash(goc), core_patches.PATCH.sha256)

	def test_hook_ap_ban_va(self):
		for hook in ("before_request", "before_job", "before_tests"):
			self.assertIn("miyano_erp.tbyt.core_patches.apply", frappe.get_hooks(hook), hook)

	def test_da_va_dung_ca_khi_hook_chua_chay(self):
		"""`bench console` không qua `before_request`: hỏi `da_va` là áp bản vá luôn."""
		goc = buying_controller.validate_item_type._miyano_original
		with patch.object(buying_controller, "validate_item_type", goc):
			self.assertIs(core_patches.da_va(), True)
			self.assertIsNot(buying_controller.validate_item_type, goc)

	def test_ma_bam_lech_thi_khong_va(self):
		def ham_la(doc, fieldname, message):
			pass

		with (
			patch.object(buying_controller, "validate_item_type", ham_la),
			patch.dict(core_patches.FAILED, clear=True),
			patch("sys.stderr"),
		):
			self.assertIs(core_patches.da_va(), False)
			self.assertIs(buying_controller.validate_item_type, ham_la)
			self.assertTrue(core_patches.FAILED)

	def test_va_hong_khi_dang_kiem_soat_thi_ghi_error_log(self):
		def ham_la(doc, fieldname, message):
			pass

		def tien_trinh_moi():
			with (
				patch.object(buying_controller, "validate_item_type", ham_la),
				patch.dict(core_patches.FAILED, clear=True),
				patch("sys.stderr"),
				patch.object(frappe, "log_error") as ghi,
			):
				core_patches.apply()
				core_patches.apply()
			return ghi.call_count

		frappe.cache.delete_value(core_patches.KHOA_DA_BAO)
		self.addCleanup(frappe.cache.delete_value, core_patches.KHOA_DA_BAO)
		self.assertEqual(tien_trinh_moi(), 0)  # chưa kiểm soát: không ảnh hưởng gì
		bat_kiem_soat()
		self.assertEqual(tien_trinh_moi(), 1)
		self.assertEqual(tien_trinh_moi(), 0)  # job nền là tiến trình mới: không ghi thêm

	def test_loc_mat_hang_kiem_co(self):
		khong_mua = self._mat_hang("K", constants.TT_KHONG_PHAI, mua=0)
		ca_hai = [self.hang, khong_mua]
		self.assertEqual(don_hang.loc_mat_hang_kiem_co(ca_hai, "is_purchase_item"), ca_hai)
		bat_kiem_soat()
		self.assertEqual(don_hang.loc_mat_hang_kiem_co(ca_hai, "is_purchase_item"), [khong_mua])
		self.assertEqual(don_hang.loc_mat_hang_kiem_co(ca_hai, "is_sales_item"), [])
		self.assertEqual(don_hang.loc_mat_hang_kiem_co(ca_hai, "is_sub_contracted_item"), ca_hai)

	# --- PO, SO ---

	def test_khong_kiem_soat_thi_nhu_cu(self):
		dat_trang_thai(self.hang, constants.TT_CHUA_PHAN_LOAI)
		self._don("Purchase Order", self.hang).insert().submit()
		self._don("Sales Order", self.hang).insert().submit()
		self.assertFalse(self._canh_bao_cam())
		khong_ban = self._mat_hang("KB", constants.TT_KHONG_PHAI, ban=0)
		self._bi_chan(self._don("Sales Order", khong_ban).insert, khong_ban)

	def test_dong_moi_bi_chan(self):
		bat_kiem_soat()
		self._chuyen(self.hang, constants.TT_CHO_NCC)
		for doctype in ("Purchase Order", "Sales Order"):
			with self.subTest(doctype):
				self._bi_chan(
					self._don(doctype, self.hang_tot, self.hang).insert, self.hang, constants.TT_CHO_NCC
				)
				don = self._don(doctype, self.hang_tot).insert()
				don.append("items", {**don.items[0].as_dict(), "name": None, "item_code": self.hang})
				self._bi_chan(don.save, self.hang, constants.TT_CHO_NCC)

	def test_tao_don_bo_qua_validate(self):
		"""Kế hoạch sản xuất và tạo đơn hàng loạt chèn đơn với `ignore_validate`."""
		bat_kiem_soat()
		self._chuyen(self.hang, constants.TT_CHO_NCC)
		for doctype in ("Purchase Order", "Sales Order"):
			with self.subTest(doctype):
				don = self._don(doctype, self.hang_tot, self.hang)
				don.flags.ignore_validate = True
				self._bi_chan(don.insert, self.hang, constants.TT_CHO_NCC)
				don = self._don(doctype, self.hang_tot)
				don.flags.ignore_validate = True
				don.insert(ignore_mandatory=True)

	def test_tao_don_hang_loat_tu_bao_gia(self):
		bat_kiem_soat()
		self._chuyen(self.hang, constants.TT_CHO_NCC)
		self.addCleanup(frappe.flags.pop, "bulk_transaction", None)
		for tu, sang in (("Quotation", "Sales Order"), ("Supplier Quotation", "Purchase Order")):
			with self.subTest(sang):
				bao_gia = self._don(tu, self.hang).insert()
				bao_gia.submit()
				self._bi_chan(
					lambda: bulk_transaction.task(bao_gia.name, tu, sang), self.hang, constants.TT_CHO_NCC
				)
				self.assertFalse(frappe.db.exists(f"{sang} Item", {"item_code": self.hang}))

	def test_don_truoc_ngay_chay(self):
		so = make_authorization(so_luu_hanh=f"_TEST-SLH-DH-{self.suffix}").name
		thu_hoi = self._mat_hang("TH", constants.TT_DU_DIEU_KIEN, so_luu_hanh=so)
		het_han = self._mat_hang("HH", constants.TT_DU_DIEU_KIEN)
		for doctype in ("Purchase Order", "Sales Order"):
			with self.subTest(doctype):
				for item in (self.hang, het_han, thu_hoi):
					self._chuyen(item, constants.TT_DU_DIEU_KIEN)
				tat_kiem_soat()
				don = self._don_cu(doctype, self.hang, het_han)
				don_them = self._don_cu(doctype, self.hang)
				don_thu_hoi = self._don_cu(doctype, thu_hoi)
				bat_kiem_soat()
				self._chuyen(self.hang, constants.TT_CHUA_PHAN_LOAI)
				self._chuyen(het_han, constants.TT_TAM_NGUNG)
				self._chuyen(thu_hoi, constants.TT_TAM_NGUNG)
				frappe.db.set_value(
					"TBYT Marketing Authorization", so, "trang_thai", constants.AUTH_STATUS_REVOKED
				)

				frappe.clear_messages()
				don.save()
				self.assertFalse(self._canh_bao_cam())
				don.submit()
				self.assertEqual(don.docstatus, 1)

				don_them.append(
					"items", {**don_them.items[0].as_dict(), "name": None, "item_code": self.hang}
				)
				self._bi_chan(don_them.save, self.hang, constants.TT_CHUA_PHAN_LOAI)

				don_thu_hoi.save()
				self._bi_chan(don_thu_hoi.submit, thu_hoi, constants.TT_TAM_NGUNG)

	def test_don_tu_ngay_chay(self):
		bat_kiem_soat()
		for doctype in ("Purchase Order", "Sales Order"):
			with self.subTest(doctype):
				self._chuyen(self.hang, constants.TT_DU_DIEU_KIEN)
				don = self._don(doctype, self.hang).insert()
				self._chuyen(self.hang, constants.TT_TAM_NGUNG)
				frappe.clear_messages()
				don.save()
				canh_bao = self._canh_bao_cam()
				self.assertEqual(len(canh_bao), 1)
				self.assertIn(self.hang, canh_bao[0]["message"])
				self._bi_chan(don.submit, self.hang, constants.TT_TAM_NGUNG)

	def test_doi_ma_hang_tren_dong_cu(self):
		don = self._don_cu("Purchase Order", self.hang_tot)
		bat_kiem_soat()
		self._chuyen(self.hang, constants.TT_CHUA_PHAN_LOAI)
		don.items[0].item_code = self.hang
		self._bi_chan(don.save, self.hang)

	def test_sua_doi_don_cu_la_don_moi(self):
		don = self._don_cu("Purchase Order", self.hang)
		don.submit()
		bat_kiem_soat()
		self._chuyen(self.hang, constants.TT_CHUA_PHAN_LOAI)
		don.cancel()
		ban_sua = frappe.copy_doc(don)
		ban_sua.amended_from = don.name
		ban_sua.docstatus = 0
		self._bi_chan(ban_sua.insert, self.hang)

	def test_update_items(self):
		bat_kiem_soat()
		for doctype in ("Purchase Order", "Sales Order"):
			with self.subTest(doctype):
				self._chuyen(self.hang, constants.TT_CHO_TRA)
				don = self._don(doctype, self.hang_tot).insert()
				don.submit()
				dong_cu = don.items[0]
				chung = {"qty": 2, "rate": 1000, "uom": "Nos", "conversion_factor": 1}
				ngay = {"schedule_date": today(), "delivery_date": today()}
				dong = [
					{"docname": dong_cu.name, "item_code": self.hang_tot, **chung, **ngay},
					{"item_code": self.hang, **chung, **ngay},
				]
				self._bi_chan(
					lambda: update_child_qty_rate(doctype, json.dumps(dong), don.name),
					self.hang,
					constants.TT_CHO_TRA,
				)
				self.assertEqual(self._so_dong(don), 1)

				self._chuyen(self.hang, constants.TT_DU_DIEU_KIEN)
				update_child_qty_rate(doctype, json.dumps(dong), don.name)
				self.assertEqual(self._so_dong(don), 2)

	def test_co_tay_mo_duoc_so(self):
		bat_kiem_soat()
		self._chuyen(self.hang, constants.TT_TAM_NGUNG)
		self._bi_chan(self._don("Sales Order", self.hang).insert, self.hang)
		self._co_tay(self.hang, "ban", "Bật")
		self._don("Sales Order", self.hang).insert().submit()
		self._bi_chan(self._don("Purchase Order", self.hang).insert, self.hang)

	def test_co_tay_tat_hang_du_dieu_kien(self):
		bat_kiem_soat()
		self._co_tay(self.hang, "mua", "Tắt")
		self._bi_chan(self._don("Purchase Order", self.hang).insert, self.hang, constants.TT_DU_DIEU_KIEN)
		self._don("Sales Order", self.hang).insert()

	def test_co_tay_vua_het_han(self):
		"""Hàng khai không bán, cờ tay Bật hết hạn mà job đêm chưa tắt cờ: ERPNext cho qua, đơn vẫn chặn."""
		khong_ban = self._mat_hang("KB", constants.TT_KHONG_PHAI, ban=0)
		bat_kiem_soat()
		with vao_ngay(add_days(today(), -10)):
			self._co_tay(khong_ban, "ban", "Bật")  # hết hạn 5 ngày trước
		self.assertEqual(frappe.db.get_value("Item", khong_ban, "is_sales_item"), 1)
		self._bi_chan(self._don("Sales Order", khong_ban).insert, khong_ban, constants.TT_KHONG_PHAI)

	def _co_tay(self, item, co, hanh_dong):
		tep = frappe.get_doc(
			{
				"doctype": "File",
				"file_name": f"chung-tu-{self.suffix}.txt",
				"content": f"Chứng từ {self.suffix}",
				"is_private": 1,
			}
		).insert()
		dat_co_tay(
			item,
			co,
			hanh_dong,
			"Lô tồn",
			constants.CAC_TRUONG_HOP_CO_TAY[0],
			tep.file_url,
			add_days(today(), 5),
		)

	# --- Phiếu ngoài phạm vi ---

	def test_phieu_ngoai_pham_vi(self):
		po = self._don_cu("Purchase Order", self.hang)
		so = self._don_cu("Sales Order", self.hang)
		po.submit()
		so.submit()
		bat_kiem_soat()
		self._chuyen(self.hang, constants.TT_CHUA_PHAN_LOAI)
		self.assertEqual(
			frappe.db.get_value("Item", self.hang, ["is_purchase_item", "is_sales_item"]), (0, 0)
		)

		self._duyet(self._don("Quotation", self.hang))
		self._duyet(self._don("Supplier Quotation", self.hang))
		phieu_nhap = self._duyet(make_purchase_receipt(po.name))
		hoa_don_mua = self._duyet(make_purchase_invoice(po.name), bill_no=self.suffix, bill_date=today())
		phieu_giao = self._duyet(make_delivery_note(so.name))
		hoa_don_ban = self._duyet(make_sales_invoice(so.name))
		self._duyet(make_purchase_return(phieu_nhap.name))
		self._duyet(make_debit_note(hoa_don_mua.name))
		self._duyet(make_sales_return(phieu_giao.name))
		self._duyet(tra_hoa_don_ban(hoa_don_ban.name))

	def _duyet(self, doc, **gia_tri):
		doc.update(gia_tri)
		doc.insert().submit()
		self.assertEqual((doc.docstatus, doc.items[0].item_code), (1, self.hang))
		return doc

	def test_hang_khai_khong_ban_van_bi_chan(self):
		khong_ban = self._mat_hang("KB", constants.TT_KHONG_PHAI, ban=0)
		bat_kiem_soat()
		phieu_giao = frappe.new_doc("Delivery Note")
		phieu_giao.update({"company": CONG_TY, "customer": self.khach, "currency": "VND"})
		phieu_giao.append("items", {"item_code": khong_ban, "qty": 1, "rate": 1000})
		self._bi_chan(phieu_giao.insert, khong_ban)

	# --- Câu thông báo ---

	def test_thong_bao_neu_viec_dang_cho(self):
		def cho(trang_thai, co="mua"):
			dat_trang_thai(self.hang, trang_thai)
			cau = don_hang.thong_bao(self.hang, co)
			self.assertIn(f"{self.hang} is in control status {_(trang_thai)}; waiting for ", cau)
			return cau.split("waiting for ")[1]

		self.assertEqual(cho(constants.TT_CHUA_PHAN_LOAI), "the approver to classify it.")
		self.assertEqual(cho(constants.TT_TAM_NGUNG), "a new marketing authorization number.")
		self.assertEqual(cho(constants.TT_DU_DIEU_KIEN), "the approver to turn purchasing back on.")
		self.assertEqual(cho(constants.TT_DU_DIEU_KIEN, "ban"), "the approver to turn selling back on.")

		self.assertEqual(cho(constants.TT_CHO_TRA), "the system to look it up on VIMDA.")
		so = make_authorization(so_luu_hanh=f"_TEST-SLH-TB-{self.suffix}").name
		tra = frappe.get_doc(
			{
				"doctype": "TBYT VIMDA Check",
				"mat_hang": self.hang,
				"so_luu_hanh": so,
				"ket_luan": constants.KL_KHOP,
			}
		).insert(ignore_permissions=True)
		self.assertEqual(cho(constants.TT_CHO_TRA), "the approver to review the comparison result.")
		frappe.db.set_value(tra.doctype, tra.name, "quyet_dinh", constants.QD_DA_HUY)
		self.assertEqual(cho(constants.TT_CHO_TRA), "the system to look it up on VIMDA.")

		self.assertEqual(
			cho(constants.TT_CHO_NCC), "the supplier to provide the marketing authorization number."
		)
		item = frappe.get_doc("Item", self.hang)
		item.append("supplier_items", {"supplier": self.ncc, "is_default": 1})
		item.supplier_items[-1].db_insert()
		ten = frappe.db.get_value("Supplier", self.ncc, "supplier_name")
		self.assertEqual(
			cho(constants.TT_CHO_NCC),
			f"supplier {ten} to provide the marketing authorization number.",
		)
