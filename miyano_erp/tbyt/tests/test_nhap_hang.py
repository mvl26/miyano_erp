# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Kiểm tra chứng từ khi duyệt Phiếu nhập hàng (FR-16, TC-47 đến TC-49)."""

import json

import frappe
from erpnext.stock.doctype.delivery_note.delivery_note import make_inter_company_purchase_receipt
from erpnext.stock.doctype.purchase_receipt.purchase_receipt import make_purchase_return
from frappe.permissions import add_user_permission
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, today

from miyano_erp.tbyt import core_patches, nhap_hang
from miyano_erp.tbyt.constants import (
	KQ_DU,
	KQ_LECH,
	KQ_THIEU,
	NHOM_NHAP_THIET_BI,
	NHOM_NHAP_VAT_TU,
	TT_DU_DIEU_KIEN,
	TT_KHONG_PHAI,
)
from miyano_erp.tbyt.setup import gieo_danh_muc_lan_dau
from miyano_erp.tbyt.tests.test_item_fields import make_item_group
from miyano_erp.tbyt.tests.tien_ich import (
	bat_kiem_soat,
	chup_cai_dat,
	tao_nguoi,
	tat_kiem_soat,
	tra_cai_dat,
)
from miyano_erp.warehouse_operations.tests.kho_thu import dam_bao_kho_khong_vi_tri
from miyano_erp.warehouse_operations.vitri.kho import xoa_cache_kho

CO, CQ = "co_chung_nhan_xuat_xu", "cq_chung_nhan_chat_luong"
NHAT_KY = "TBYT Receipt Check"


class TestNhapHang(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		core_patches.apply()
		gieo_danh_muc_lan_dau()
		cls.kho = dam_bao_kho_khong_vi_tri()
		cls.cong_ty = frappe.db.get_value("Warehouse", cls.kho, "company")

	def setUp(self):
		self.addCleanup(frappe.set_user, "Administrator")
		self.addCleanup(tra_cai_dat, chup_cai_dat())
		tat_kiem_soat()
		self.suffix = frappe.generate_hash(length=6)
		ncc = frappe.new_doc("Supplier")
		ncc.supplier_name = f"_Test TBYT NCC NH {self.suffix}"
		ncc.supplier_group = frappe.db.get_value("Supplier Group", {"is_group": 0})
		self.ncc = ncc.insert(ignore_permissions=True).name
		bat_kiem_soat()

	# --- Dựng dữ liệu ---

	def _item(self, nhom, trang_thai=TT_DU_DIEU_KIEN, **truong):
		"""Mặt hàng TBYT có tồn kho. Các trường kiểm soát ghi thẳng DB như `dat_trang_thai`."""
		doc = frappe.get_doc(
			{
				"doctype": "Item",
				"item_code": f"_TEST-TBYT-NH-{frappe.generate_hash(length=8)}",
				"item_name": "Máy tiệt trùng hơi nước",
				"item_group": make_item_group(),
				"stock_uom": "Nos",
				"is_stock_item": 1,
				"tbyt_lua_chon": "Chưa rõ",
				**truong,
			}
		).insert(ignore_permissions=True)
		frappe.db.set_value(
			"Item",
			doc.name,
			{"tbyt_trang_thai": trang_thai, "tbyt_nhom_nhap_hang": nhom, "is_purchase_item": 1},
		)
		frappe.clear_document_cache("Item", doc.name)
		return doc.name

	def _may(self, **truong):
		return self._item(NHOM_NHAP_THIET_BI, **{"has_serial_no": 1, **truong})

	def _kim(self, **truong):
		return self._item(NHOM_NHAP_VAT_TU, **{"has_batch_no": 1, **truong})

	def _lo(self, item, han=True):
		return (
			frappe.get_doc(
				{
					"doctype": "Batch",
					"batch_id": f"LO-{frappe.generate_hash(length=8)}",
					"item": item,
					"expiry_date": add_days(today(), 365) if han else None,
				}
			)
			.insert(ignore_permissions=True)
			.name
		)

	def _phieu(self, *hang, chung_tu=(), kho=None):
		"""Mỗi phần tử của `hang` là `(mặt hàng, trường của dòng)`."""
		doc = frappe.new_doc("Purchase Receipt")
		doc.update({"company": self.cong_ty, "supplier": self.ncc, "currency": "VND"})
		for item, truong in hang:
			doc.append(
				"items",
				{"item_code": item, "qty": 1, "rate": 1000, "warehouse": kho or self.kho, **truong},
			)
		for loai, mat_hang in chung_tu:
			doc.append("tbyt_chung_tu_can", {"loai_chung_tu": loai, "mat_hang": mat_hang})
		return doc.insert()

	def _serial(self, so=1):
		return "\n".join(f"SN-{frappe.generate_hash(length=8)}" for _i in range(so))

	def _tep(self):
		return (
			frappe.get_doc(
				{
					"doctype": "File",
					"file_name": f"co-{frappe.generate_hash(length=8)}.txt",
					"content": frappe.generate_hash(length=20),
					"is_private": 1,
				}
			)
			.insert()
			.file_url
		)

	def _muc(self, phieu):
		return [(m["dong"], m["mat_hang"], m["muc"]) for m in nhap_hang.kiem_phieu(phieu)]

	def _nhat_ky(self, phieu):
		return frappe.get_all(
			NHAT_KY,
			{"phieu_nhap": phieu.name},
			["name", "ket_qua", "ly_do", "chi_tiet", "nguoi", "thoi_diem"],
		)

	def _khong_duyet(self, phieu, *co_chu):
		"""Không duyệt được, phiếu vẫn là nháp, không có nhật ký."""
		with self.assertRaises(frappe.ValidationError) as loi:
			frappe.get_doc("Purchase Receipt", phieu.name).submit()
		for chu in co_chu:
			self.assertIn(chu, str(loi.exception))
		self.assertEqual(frappe.db.get_value("Purchase Receipt", phieu.name, "docstatus"), 0)
		self.assertEqual(self._nhat_ky(phieu), [])

	# --- Thiết bị ---

	def test_thieu_serial(self):
		"""TC-47. Chấp nhận kèm lý do cũng không qua được."""
		may = self._may()
		phieu = self._phieu((may, {}))
		self.assertEqual(self._muc(phieu), [(1, may, "chan")])
		self._khong_duyet(phieu, may, "0 of 1")
		phieu.update({"tbyt_ket_qua_kiem": KQ_THIEU, "tbyt_ly_do_kiem": "NCC gửi sau"}).save()
		self._khong_duyet(phieu, may)

	def test_thieu_mot_phan_serial(self):
		"""Khai 2 trên 3, kể cả khi mặt hàng tự sinh serial: ERPNext không sinh bù phần thiếu."""
		for truong in ({}, {"serial_no_series": f"T32{self.suffix}.####"}):
			phieu = self._phieu((self._may(**truong), {"qty": 3, "serial_no": self._serial(2)}))
			self.assertEqual([m[2] for m in self._muc(phieu)], ["chan"])

	def test_du_serial_thi_tu_dien_du(self):
		phieu = self._phieu((self._may(), {"qty": 2, "serial_no": self._serial(2)}))
		self.assertEqual(self._muc(phieu), [])
		phieu.submit()
		phieu.reload()
		self.assertEqual(phieu.tbyt_ket_qua_kiem, KQ_DU)
		(nhat_ky,) = self._nhat_ky(phieu)
		self.assertEqual((nhat_ky.ket_qua, json.loads(nhat_ky.chi_tiet)), (KQ_DU, []))

	def test_serial_tu_sinh_khong_bi_chan(self):
		phieu = self._phieu((self._may(serial_no_series=f"T32{self.suffix}.####"), {"qty": 2}))
		self.assertEqual(self._muc(phieu), [])
		phieu.submit()
		phieu.reload()
		self.assertEqual(len(nhap_hang.serial_va_lo(phieu.items[0])[0]), 2)

	def test_lech_model(self):
		"""TC-48."""
		may = self._may(tbyt_model="HS-500 A")
		phieu = self._phieu((may, {"serial_no": self._serial(), "tbyt_model": "HS-600"}))
		self.assertEqual(self._muc(phieu), [(1, may, "lech")])
		self._khong_duyet(phieu, "HS-600", "HS-500 A")
		phieu.tbyt_ket_qua_kiem = KQ_DU
		phieu.save()
		self._khong_duyet(phieu, "HS-600")
		for ly_do in (None, "  "):
			phieu.update({"tbyt_ket_qua_kiem": KQ_LECH, "tbyt_ly_do_kiem": ly_do}).save()
			self._khong_duyet(phieu, "Reason")

		phieu.tbyt_ly_do_kiem = "Bản nâng cấp, NCC có thư xác nhận"
		phieu.save()
		phieu.submit()
		(nhat_ky,) = self._nhat_ky(phieu)
		self.assertEqual((nhat_ky.ket_qua, nhat_ky.ly_do), (KQ_LECH, "Bản nâng cấp, NCC có thư xác nhận"))
		self.assertEqual([m["muc"] for m in json.loads(nhat_ky.chi_tiet)], ["lech"])

	def test_so_ma_bo_qua_hoa_thuong_va_khoang_trang(self):
		may = self._may(tbyt_model="HS-500 A")
		frappe.db.set_value("Item", may, "default_manufacturer_part_no", "AB 12")
		frappe.clear_document_cache("Item", may)
		dong = {"serial_no": self._serial(), "tbyt_model": " hs-500a ", "manufacturer_part_no": "ab12"}
		phieu = self._phieu((may, dong))
		self.assertEqual(self._muc(phieu), [])
		phieu.items[0].tbyt_model = None
		phieu.items[0].manufacturer_part_no = "AB-12"
		self.assertEqual(self._muc(phieu), [(1, may, "thieu"), (1, may, "lech")])
		phieu.items[0].manufacturer_part_no = ""
		self.assertEqual(self._muc(phieu), [(1, may, "thieu"), (1, may, "thieu")])

	def test_mat_hang_chua_bat_serial(self):
		may = self._may(has_serial_no=0)
		phieu = self._phieu((may, {}))
		self.assertEqual(self._muc(phieu), [(1, may, "thieu")])
		self._khong_duyet(phieu, may)
		phieu.update({"tbyt_ket_qua_kiem": KQ_THIEU, "tbyt_ly_do_kiem": "Mã cũ, đã có giao dịch"}).save()
		phieu.submit()
		self.assertEqual(self._nhat_ky(phieu)[0].ket_qua, KQ_THIEU)

	def test_serial_trong_bundle(self):
		may = self._may()
		phieu = self._phieu((may, {"qty": 2}))
		serial = self._serial(2).split("\n")
		for so in serial:
			frappe.get_doc(
				{"doctype": "Serial No", "serial_no": so, "item_code": may, "company": self.cong_ty}
			).insert(ignore_permissions=True)
		goi = frappe.get_doc(
			{
				"doctype": "Serial and Batch Bundle",
				"item_code": may,
				"warehouse": self.kho,
				"company": self.cong_ty,
				"type_of_transaction": "Inward",
				"voucher_type": "Purchase Receipt",
				"voucher_no": phieu.name,
				"voucher_detail_no": phieu.items[0].name,
				"posting_date": today(),
				"posting_time": "00:00:00",
				"entries": [{"serial_no": so, "qty": 1, "warehouse": self.kho} for so in serial],
			}
		)
		goi.insert(ignore_permissions=True)
		phieu.items[0].update({"serial_and_batch_bundle": goi.name, "use_serial_batch_fields": 0})
		phieu.save()
		self.assertEqual(
			[sorted(ds) for ds in nhap_hang.serial_va_lo(phieu.items[0])],
			[sorted(serial), []],
		)
		self.assertEqual(self._muc(phieu), [])
		phieu.submit()
		self.assertEqual(self._nhat_ky(phieu)[0].ket_qua, KQ_DU)

	# --- Kết quả kiểm tra ---

	def test_da_bo_sung_du_thi_ket_qua_la_du(self):
		"""Chọn "chấp nhận" từ lúc nháp, sau đó bổ sung đủ: lần duyệt ghi Đủ, có lý do cũ hay không."""
		for ly_do in ("NCC gửi CO sau", None):
			kim = self._kim()
			phieu = self._phieu((kim, {"batch_no": self._lo(kim)}), chung_tu=[(CO, None)])
			phieu.update({"tbyt_ket_qua_kiem": KQ_THIEU, "tbyt_ly_do_kiem": ly_do}).save()
			phieu.tbyt_chung_tu_can[0].tep = self._tep()
			phieu.save()
			phieu.submit()
			phieu.reload()
			self.assertEqual((phieu.tbyt_ket_qua_kiem, phieu.tbyt_ly_do_kiem or None), (KQ_DU, None))
			(nhat_ky,) = self._nhat_ky(phieu)
			self.assertEqual((nhat_ky.ket_qua, nhat_ky.ly_do or None), (KQ_DU, None))

	def test_con_muc_lech_thi_phai_chon_lech(self):
		may = self._may(tbyt_model="HS-500")
		phieu = self._phieu(
			(may, {"serial_no": self._serial(), "tbyt_model": "HS-600"}), chung_tu=[(CO, None)]
		)
		phieu.update({"tbyt_ket_qua_kiem": KQ_THIEU, "tbyt_ly_do_kiem": "NCC gửi sau"}).save()
		self._khong_duyet(phieu, frappe._(KQ_LECH, context="Purchase Receipt"), "HS-600")
		phieu.tbyt_ket_qua_kiem = KQ_LECH
		phieu.save()
		phieu.submit()
		self.assertEqual(self._nhat_ky(phieu)[0].ket_qua, KQ_LECH)

	# --- Vật tư tiêu hao ---

	def test_thieu_lo_va_thieu_co(self):
		"""TC-49."""
		kim = self._kim()
		phieu = self._phieu((kim, {"qty": 10}), chung_tu=[(CO, None)])
		self.assertEqual(self._muc(phieu), [(1, kim, "chan"), (None, None, "thieu")])
		self._khong_duyet(phieu, kim)

		phieu.items[0].batch_no = self._lo(kim)
		phieu.save()
		self.assertEqual(self._muc(phieu), [(None, None, "thieu")])
		self._khong_duyet(phieu, "CO")
		phieu.update({"tbyt_ket_qua_kiem": KQ_THIEU, "tbyt_ly_do_kiem": "NCC gửi CO sau"}).save()
		phieu.submit()
		(nhat_ky,) = self._nhat_ky(phieu)
		self.assertEqual((nhat_ky.ket_qua, nhat_ky.nguoi), (KQ_THIEU, "Administrator"))

	def test_da_dinh_co(self):
		kim = self._kim()
		phieu = self._phieu((kim, {"batch_no": self._lo(kim)}), chung_tu=[(CO, kim)])
		phieu.tbyt_chung_tu_can[0].tep = self._tep()
		phieu.save()
		self.assertEqual(self._muc(phieu), [])

	def test_lo_chua_co_han_dung(self):
		kim = self._kim()
		lo = self._lo(kim, han=False)
		phieu = self._phieu((kim, {"batch_no": lo}))
		self.assertEqual(self._muc(phieu), [(1, kim, "chan")])
		self._khong_duyet(phieu, lo)

	def test_lo_tu_sinh(self):
		"""Lô ERPNext tự sinh có hạn dùng thì qua; không tính được hạn thì chặn như lô chưa có hạn."""
		tu_sinh = {"create_new_batch": 1, "batch_number_series": f"L32{self.suffix}.####"}
		co_han = self._kim(**tu_sinh, has_expiry_date=1, shelf_life_in_days=365)
		phieu = self._phieu((co_han, {}))
		self.assertEqual(self._muc(phieu), [])
		phieu.submit()
		phieu.reload()
		(lo,) = nhap_hang.serial_va_lo(phieu.items[0])[1]
		self.assertTrue(frappe.db.get_value("Batch", lo, "expiry_date"))

		khong_han = self._kim(**tu_sinh)
		self.assertEqual(self._muc(self._phieu((khong_han, {}))), [(1, khong_han, "chan")])

	def test_kho_co_vi_tri_khong_nhan_lo_tu_sinh(self):
		kim = self._kim(
			create_new_batch=1,
			batch_number_series=f"L32{self.suffix}.####",
			has_expiry_date=1,
			shelf_life_in_days=365,
		)
		phieu = self._phieu((kim, {}))
		frappe.db.set_value("Warehouse", self.kho, "custom_quan_ly_vi_tri", 1)
		xoa_cache_kho(self.kho)
		self.addCleanup(dam_bao_kho_khong_vi_tri)
		self.assertEqual(self._muc(phieu), [(1, kim, "chan")])
		# Phần kiểm TBYT đứng trước phép chặn của kho.
		self._khong_duyet(phieu, "The batch number is missing. Enter it with a Batch Entry.")

		# Có lô gõ tay: phần kiểm TBYT cho qua, phép chặn của kho vẫn chạy sau đó.
		phieu.items[0].batch_no = self._lo(kim)
		phieu.save()
		self.assertEqual(self._muc(phieu), [])
		self._khong_duyet(phieu, "was typed manually, not through a Batch Entry")

	def test_mat_hang_chua_bat_lo(self):
		kim = self._kim(has_batch_no=0)
		self.assertEqual(self._muc(self._phieu((kim, {}))), [(1, kim, "thieu")])

	# --- Phạm vi ---

	def test_chung_tu_cua_mat_hang_khong_co_tren_phieu(self):
		"""Nhận từng phần: danh sách từ PO còn dòng của mặt hàng chưa về."""
		kim, chua_ve = self._kim(), self._kim()
		phieu = self._phieu((kim, {"batch_no": self._lo(kim)}), chung_tu=[(CO, chua_ve), (CQ, kim)])
		self.assertEqual(self._muc(phieu), [(None, kim, "thieu")])

	def test_dong_khong_phai_tbyt_bo_qua(self):
		thuong = self._item(NHOM_NHAP_VAT_TU, TT_KHONG_PHAI)
		phieu = self._phieu((thuong, {}), chung_tu=[(CO, None)])
		self.assertEqual(self._muc(phieu), [])
		phieu.submit()
		phieu.reload()
		self.assertFalse(phieu.tbyt_ket_qua_kiem)
		self.assertEqual(self._nhat_ky(phieu), [])
		self.assertEqual(nhap_hang.thong_tin_kiem(phieu.name), {})

	def test_phieu_tra_hang_bo_qua(self):
		kim = self._kim()
		phieu = self._phieu((kim, {"batch_no": self._lo(kim)}))
		phieu.submit()
		frappe.db.set_value("Item", kim, "tbyt_model", "X1")
		tra = make_purchase_return(phieu.name)
		self.assertFalse(tra.tbyt_ket_qua_kiem)
		tra.insert()
		self.assertEqual(self._muc(tra), [])
		tra.submit()
		self.assertEqual(self._nhat_ky(tra), [])

	def test_chua_kich_hoat_nhu_cu(self):
		tat_kiem_soat()
		may = self._may(has_serial_no=0, tbyt_model="A")
		frappe.clear_messages()
		phieu = self._phieu((may, {"tbyt_model": "B"}), chung_tu=[(CO, None)])
		self.assertFalse([m for m in frappe.get_message_log() if "document check" in str(m)])
		phieu.submit()
		phieu.reload()
		self.assertFalse(phieu.tbyt_ket_qua_kiem)
		self.assertEqual(self._nhat_ky(phieu), [])

	def test_chua_kich_hoat_thi_ban_sua_doi_giu_ket_qua(self):
		cu = self._phieu((self._kim(), {}))
		gia_tri = {"tbyt_ket_qua_kiem": KQ_THIEU, "tbyt_ly_do_kiem": "Mã cũ"}
		frappe.db.set_value("Purchase Receipt", cu.name, dict(gia_tri))
		ban_sua = frappe.new_doc("Purchase Receipt")
		ban_sua.update({"amended_from": cu.name, **gia_tri})
		tat_kiem_soat()
		nhap_hang.bo_ket_qua_phieu_cu(ban_sua)
		self.assertEqual({o: ban_sua.get(o) for o in gia_tri}, gia_tri)
		bat_kiem_soat()
		nhap_hang.bo_ket_qua_phieu_cu(ban_sua)
		self.assertFalse(ban_sua.tbyt_ket_qua_kiem or ban_sua.tbyt_ly_do_kiem)

	def test_luu_nhap_thi_canh_bao_va_escape(self):
		may = self._may(tbyt_model="A")
		frappe.clear_messages()
		self._phieu((may, {"serial_no": self._serial(), "tbyt_model": "<img src=x>"}))
		(tin,) = [str(m) for m in frappe.get_message_log() if "document check" in str(m)]
		self.assertIn("&lt;img", tin)
		self.assertNotIn("<img", tin)

	def test_chi_bao_lai_khi_danh_sach_muc_doi(self):
		def so_hop(phieu):
			frappe.clear_messages()
			phieu.save()
			return len([m for m in frappe.get_message_log() if "document check" in str(m)])

		kim = self._kim()
		phieu = self._phieu((kim, {}), chung_tu=[(CO, None)])
		phieu.remarks = "ghi chú"
		self.assertEqual(so_hop(phieu), 0)
		phieu.items[0].batch_no = self._lo(kim)
		self.assertEqual(so_hop(phieu), 1)
		self.assertEqual(so_hop(phieu), 0)

	def test_don_vi_quy_doi(self):
		"""Một hộp 5 máy cần 5 serial."""
		may = self._may(uoms=[{"uom": "Box", "conversion_factor": 5}])
		dong = {"uom": "Box", "conversion_factor": 5}
		phieu = self._phieu((may, {**dong, "serial_no": self._serial(4)}))
		self.assertEqual(phieu.items[0].stock_qty, 5)
		self._khong_duyet(phieu, "4 of 5")
		self.assertEqual(self._muc(self._phieu((may, {**dong, "serial_no": self._serial(5)}))), [])

	def test_dong_chi_co_hang_loai(self):
		"""Không nhận vào kho cái nào thì không đòi serial, model, chứng từ."""
		kho_loai = frappe.get_doc(
			{"doctype": "Warehouse", "warehouse_name": f"_Test Loai {self.suffix}", "company": self.cong_ty}
		).insert(ignore_permissions=True)
		may = self._may(tbyt_model="HS-500")
		loai = {"qty": 0, "rejected_qty": 1, "rejected_warehouse": kho_loai.name, "tbyt_model": "HS-600"}
		phieu = self._phieu((may, {**loai, "rejected_serial_no": self._serial()}), chung_tu=[(CO, may)])
		self.assertEqual(self._muc(phieu), [])
		phieu.submit()
		self.assertEqual(self._nhat_ky(phieu), [])

	def test_nhap_tu_cong_ty_noi_bo(self):
		"""Phiếu nhập từ phiếu giao của công ty kia: ERPNext chép gói lô lúc lưu, phần kiểm đọc trong đó."""
		ben_giao = frappe.db.get_value("Company", {"name": ("!=", self.cong_ty), "abbr": "M"})
		kho_giao = frappe.get_doc(
			{"doctype": "Warehouse", "warehouse_name": f"_Test Giao {self.suffix}", "company": ben_giao}
		).insert(ignore_permissions=True)
		kim = self._kim()
		lo = self._lo(kim)
		frappe.get_doc(
			{
				"doctype": "Stock Entry",
				"stock_entry_type": "Material Receipt",
				"company": ben_giao,
				"items": [
					{
						"item_code": kim,
						"qty": 5,
						"t_warehouse": kho_giao.name,
						"basic_rate": 1000,
						"batch_no": lo,
						"use_serial_batch_fields": 1,
					}
				],
			}
		).insert().submit()
		khach, ncc = self._doi_tac_noi_bo(ben_giao)
		giao = frappe.get_doc(
			{
				"doctype": "Delivery Note",
				"company": ben_giao,
				"customer": khach,
				"currency": "VND",
				"items": [
					{
						"item_code": kim,
						"qty": 3,
						"rate": 1000,
						"warehouse": kho_giao.name,
						"batch_no": lo,
						"use_serial_batch_fields": 1,
					}
				],
			}
		)
		giao.selling_price_list = (
			frappe.get_doc(
				{
					"doctype": "Price List",
					"price_list_name": f"_Test Noi Bo {self.suffix}",
					"currency": "VND",
					"buying": 1,
					"selling": 1,
				}
			)
			.insert(ignore_permissions=True)
			.name
		)
		giao.insert().submit()

		phieu = make_inter_company_purchase_receipt(giao.name)
		self.assertEqual(phieu.supplier, ncc)
		phieu.items[0].update({"warehouse": self.kho, "batch_no": None})
		phieu.insert()
		self.assertTrue(phieu.items[0].serial_and_batch_bundle)
		self.assertEqual(nhap_hang.serial_va_lo(phieu.items[0]), ([], [lo]))
		self.assertEqual(self._muc(phieu), [])
		phieu.submit()
		self.assertEqual(self._nhat_ky(phieu)[0].ket_qua, KQ_DU)

	def _doi_tac_noi_bo(self, ben_giao):
		"""Khách nội bộ của `ben_giao` đại diện công ty nhập, NCC nội bộ của công ty nhập đại diện `ben_giao`."""
		# Mỗi công ty chỉ có một khách, một NCC nội bộ đại diện: site đã có thì gỡ trong giao dịch này.
		for doctype, truong, cong_ty in (
			("Customer", "is_internal_customer", self.cong_ty),
			("Supplier", "is_internal_supplier", ben_giao),
		):
			for ten in frappe.get_all(doctype, {truong: 1, "represents_company": cong_ty}, pluck="name"):
				frappe.db.set_value(doctype, ten, {truong: 0, "represents_company": None})
		khach = frappe.get_doc(
			{
				"doctype": "Customer",
				"customer_name": f"_Test Khach Noi Bo {self.suffix}",
				"customer_group": frappe.db.get_value("Customer Group", {"is_group": 0}),
				"territory": frappe.db.get_value("Territory", {"is_group": 0}),
				"is_internal_customer": 1,
				"represents_company": self.cong_ty,
				"companies": [{"company": ben_giao}],
			}
		).insert(ignore_permissions=True)
		ncc = frappe.get_doc("Supplier", self.ncc)
		ncc.update({"is_internal_supplier": 1, "represents_company": ben_giao})
		ncc.append("companies", {"company": self.cong_ty})
		ncc.save(ignore_permissions=True)
		return khach.name, ncc.name

	# --- Nhật ký ---

	def test_ket_qua_khong_sua_duoc(self):
		kim = self._kim()
		phieu = self._phieu((kim, {"batch_no": self._lo(kim)}))
		phieu.submit()
		nhat_ky = frappe.get_doc(NHAT_KY, self._nhat_ky(phieu)[0].name)
		nhat_ky.ly_do = "khác"
		self.assertRaises(frappe.PermissionError, nhat_ky.save, ignore_permissions=True)
		self.assertRaises(frappe.PermissionError, frappe.delete_doc, NHAT_KY, nhat_ky.name, force=True)

	def test_huy_roi_sua_doi_moi_lan_mot_ban_ghi(self):
		kim = self._kim()
		phieu = self._phieu((kim, {"batch_no": self._lo(kim)}))
		phieu.submit()
		phieu.reload()
		phieu.cancel()
		ban_sua = frappe.copy_doc(phieu)
		ban_sua.update({"amended_from": phieu.name, "docstatus": 0})
		ban_sua.items[0].batch_no = self._lo(kim)
		ban_sua.insert()
		ban_sua.submit()
		self.assertEqual((len(self._nhat_ky(phieu)), len(self._nhat_ky(ban_sua))), (1, 1))

	def _ban_sua(self, phieu, **truong):
		"""Bản Amend như form tạo ra: chép cả hai ô kết quả, dù trường đặt `no_copy`."""
		ban_sua = frappe.copy_doc(phieu)
		return ban_sua.update(
			{
				"amended_from": phieu.name,
				"docstatus": 0,
				"tbyt_ket_qua_kiem": phieu.tbyt_ket_qua_kiem,
				"tbyt_ly_do_kiem": phieu.tbyt_ly_do_kiem,
				**truong,
			}
		)

	def test_ban_sua_doi_phai_chon_lai_ket_qua(self):
		may = self._may(has_serial_no=0)
		phieu = self._phieu((may, {}))
		phieu.update({"tbyt_ket_qua_kiem": KQ_THIEU, "tbyt_ly_do_kiem": "Mã cũ"}).save()
		phieu.submit()
		phieu.reload()
		phieu.cancel()

		ban_sua = self._ban_sua(phieu).insert()
		self.assertFalse(ban_sua.tbyt_ket_qua_kiem or ban_sua.tbyt_ly_do_kiem)
		self._khong_duyet(ban_sua, may)
		# Chọn lại đúng như cũ ở lần lưu sau thì là quyết định mới, không bị xoá.
		ban_sua.update({"tbyt_ket_qua_kiem": KQ_THIEU, "tbyt_ly_do_kiem": "Mã cũ"}).save()
		ban_sua.submit()
		self.assertEqual(self._nhat_ky(ban_sua)[0].ly_do, "Mã cũ")

	def test_ban_sua_doi_da_chon_khac_thi_giu(self):
		may = self._may(has_serial_no=0)
		phieu = self._phieu((may, {}))
		phieu.update({"tbyt_ket_qua_kiem": KQ_THIEU, "tbyt_ly_do_kiem": "Mã cũ"}).save()
		phieu.submit()
		phieu.reload()
		phieu.cancel()
		ban_sua = self._ban_sua(phieu, tbyt_ly_do_kiem="Xem lại ngày 24/12").insert()
		self.assertEqual(
			(ban_sua.tbyt_ket_qua_kiem, ban_sua.tbyt_ly_do_kiem), (KQ_THIEU, "Xem lại ngày 24/12")
		)

	# --- Người giao nhận ---

	def _giao_nhan(self):
		"""Stock User bị giới hạn loại chứng từ: không đọc được CO."""
		nguoi = tao_nguoi("_test_nh_giao_nhan@example.com", "Stock User")
		add_user_permission("TBYT Document Type", CQ, nguoi, ignore_permissions=True)
		frappe.set_user(nguoi)
		self.assertFalse(frappe.has_permission("TBYT Document Type", "read", doc=CO))
		return nguoi

	def test_giao_nhan_duyet_duoc_phieu(self):
		kim = self._kim()
		phieu = self._phieu((kim, {"batch_no": self._lo(kim)}), chung_tu=[(CO, kim)])
		nguoi = self._giao_nhan()
		phieu = frappe.get_doc("Purchase Receipt", phieu.name)
		phieu.update({"tbyt_ket_qua_kiem": KQ_THIEU, "tbyt_ly_do_kiem": "NCC gửi sau"}).save()
		phieu.submit()
		frappe.set_user("Administrator")
		self.assertEqual(self._nhat_ky(phieu)[0].nguoi, nguoi)

	def test_giao_nhan_khong_doc_duoc_mat_hang_van_xem_phan_kiem(self):
		"""Lưu phiếu thì ERPNext v16 tự đòi quyền đọc mặt hàng; phần kiểm không đòi thêm."""
		kim, khac = self._kim(), self._kim()
		phieu = self._phieu((kim, {"batch_no": self._lo(kim)}), chung_tu=[(CO, kim)])
		nguoi = self._giao_nhan()
		add_user_permission("Item", khac, nguoi, ignore_permissions=True, applicable_for="Item")
		frappe.clear_cache(user=nguoi)
		self.assertFalse(frappe.has_permission("Item", "read", doc=kim))
		thong_tin = nhap_hang.thong_tin_kiem(phieu.name)
		self.assertEqual([(d["ma"], d["da_dinh"]) for d in thong_tin["chung_tu"]], [("CO", False)])
		self.assertEqual([m["muc"] for m in thong_tin["muc"]], ["thieu"])
		# Không có trường nào khác, nhất là giá.
		self.assertEqual(set(thong_tin["chung_tu"][0]), {"ma", "ten", "mat_hang", "da_dinh"})
		self.assertEqual(set(thong_tin["muc"][0]), {"dong", "mat_hang", "muc", "noi_dung"})

	def test_api_can_quyen_doc_phieu(self):
		kim = self._kim()
		phieu = self._phieu((kim, {}))
		frappe.set_user(tao_nguoi("_test_nh_khong_quyen@example.com"))
		self.assertRaises(frappe.PermissionError, nhap_hang.thong_tin_kiem, phieu.name)

	# --- Tốc độ ---

	def test_so_cau_sql_khong_theo_so_dong(self):
		def dem(phieu):
			nhap_hang.kiem_phieu(phieu)  # làm nóng cache cột, cài đặt
			cau = []
			goc = frappe.db.sql
			frappe.db.sql = lambda *a, **k: cau.append(a) or goc(*a, **k)
			try:
				nhap_hang.kiem_phieu(phieu)
			finally:
				del frappe.db.sql
			return len(cau)

		def phieu(so_dong):
			hang = []
			for _i in range(so_dong):
				kim = self._kim()
				hang.append((kim, {"batch_no": self._lo(kim)}))
				hang.append((self._may(), {"qty": 100, "serial_no": self._serial(100)}))
			return self._phieu(*hang, chung_tu=[(CO, None), (CQ, None)])

		self.assertEqual(dem(phieu(1)), dem(phieu(4)))
