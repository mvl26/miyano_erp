# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Ngày chạy: cài đặt, kích hoạt, tắt kiểm soát số lưu hành.

Kích hoạt đổi cờ của MỌI mặt hàng trên site, nên mỗi bài chạy với `frappe.db.commit` bị cấm và kết
thúc bằng rollback.
"""

from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, getdate, today

from miyano_erp.tbyt import cai_dat, constants
from miyano_erp.tbyt.co_mua_ban import dat_co_tay, tac_vu_hang_dem
from miyano_erp.tbyt.doctype.tbyt_marketing_authorization.test_tbyt_marketing_authorization import (
	make_authorization,
)
from miyano_erp.tbyt.tests.test_item_fields import make_item
from miyano_erp.tbyt.tests.tien_ich import (
	dat_nguoi_duyet,
	dat_trang_thai,
	tao_nguoi,
	tat_kiem_soat,
	vao_ngay,
)

CO = ["is_purchase_item", "is_sales_item"]
DA_KHAI = ["tbyt_dung_de_mua", "tbyt_dung_de_ban"]


class TestNgayChay(FrappeTestCase):
	def setUp(self):
		self.addCleanup(frappe.db.rollback)
		for doi_tuong, thuoc_tinh, thay in (
			(frappe.db, "commit", {"side_effect": AssertionError("test không được commit")}),
			(cai_dat.core_patches, "da_va", {"return_value": True}),
			# Kích hoạt hỏng thì xếp tác vụ báo ngay, không chờ commit: đừng để nó tới worker của site.
			(frappe, "enqueue", {}),
		):
			va = patch.object(doi_tuong, thuoc_tinh, **thay)
			va.start()
			self.addCleanup(va.stop)

		tat_kiem_soat()
		dat_nguoi_duyet("Administrator")
		self.suffix = frappe.generate_hash(length=6)
		self.chua_phan_loai = self._mat_hang("CPL", constants.TT_CHUA_PHAN_LOAI, 1, 1)
		self.chi_mua = self._mat_hang("KPT", constants.TT_KHONG_PHAI, 1, 0)

	def _mat_hang(self, ma, trang_thai, mua, ban, **khac):
		item = make_item(f"_TEST-TBYT-NC-{ma}-{self.suffix}").name
		# Giá trị đã khai để mặc định 1/1, như cột mới trên mặt hàng cũ.
		frappe.db.set_value(
			"Item", item, {"is_purchase_item": mua, "is_sales_item": ban, "tbyt_lua_chon": None, **khac}
		)
		dat_trang_thai(item, trang_thai)
		return item

	def _doc(self, item, truong):
		return frappe.db.get_value("Item", item, truong)

	def _luu(self, ngay, **khac):
		doc = frappe.get_doc(cai_dat.CAI_DAT)
		doc.update({"ngay_chay": ngay, **khac})
		return doc.save()

	def test_so_ngay_tra_lai(self):
		"""Tối thiểu 7; để trống thì thành 30; site chưa có ô vẫn chạy theo 30."""
		self.assertRaisesRegex(frappe.ValidationError, "7", self._luu, None, so_ngay_tra_lai=6)
		self.assertEqual(self._luu(None, so_ngay_tra_lai=7).so_ngay_tra_lai, 7)
		self.assertEqual(cai_dat.so_ngay_tra_lai(), 7)
		self.assertEqual(self._luu(None, so_ngay_tra_lai=0).so_ngay_tra_lai, 30)
		frappe.db.delete("Singles", {"doctype": cai_dat.CAI_DAT, "field": "so_ngay_tra_lai"})
		frappe.clear_document_cache(cai_dat.CAI_DAT, cai_dat.CAI_DAT)
		self.assertEqual(cai_dat.so_ngay_tra_lai(), 30)

	def _da_kich_hoat(self):
		return frappe.db.get_single_value(cai_dat.CAI_DAT, "da_kich_hoat", cache=False)

	def _moi_mat_hang(self):
		return frappe.get_all("Item", fields=["name", *CO], order_by="name", as_list=True)

	def _co_tay(self, item, co, hanh_dong, han):
		tep = frappe.get_doc(
			{
				"doctype": "File",
				"file_name": f"chung-tu-{self.suffix}.txt",
				"content": f"Chứng từ {self.suffix}",
				"is_private": 1,
			}
		).insert()
		return dat_co_tay(
			item, co, hanh_dong, "Lô tồn", constants.CAC_TRUONG_HOP_CO_TAY[0], tep.file_url, han
		)

	# --- Kích hoạt ---

	def test_kich_hoat(self):
		doc = self._luu(today())
		self.assertEqual(doc.da_kich_hoat, 1)
		self.assertTrue(cai_dat.dang_kiem_soat())
		self.assertEqual(self._doc(self.chua_phan_loai, CO), (0, 0))
		self.assertEqual(self._doc(self.chua_phan_loai, DA_KHAI), (1, 1))
		self.assertEqual(self._doc(self.chua_phan_loai, "tbyt_lua_chon"), constants.CHON_CHUA_RO)
		self.assertEqual(self._doc(self.chi_mua, CO), (1, 0))
		self.assertEqual(self._doc(self.chi_mua, DA_KHAI), (1, 0))

	def test_luu_khong_doi_o_nao_van_kich_hoat(self):
		"""Nút "Kích hoạt ngay" lưu form nguyên như cũ khi Ngày chạy đã là hôm nay mà job đêm hỏng."""
		self._luu(add_days(today(), 1))
		frappe.db.set_single_value(cai_dat.CAI_DAT, "ngay_chay", today(), update_modified=False)
		doc = frappe.get_doc(cai_dat.CAI_DAT)
		doc.save()
		self.assertEqual(doc.da_kich_hoat, 1)
		self.assertTrue(self._da_kich_hoat())
		self.assertEqual(self._doc(self.chua_phan_loai, CO), (0, 0))

	def test_kich_hoat_giu_lua_chon_da_co(self):
		frappe.db.set_value("Item", self.chua_phan_loai, "tbyt_lua_chon", constants.CHON_KHONG)
		self._luu(today())
		self.assertEqual(self._doc(self.chua_phan_loai, "tbyt_lua_chon"), constants.CHON_KHONG)

	def test_kich_hoat_xet_co_tay_va_so_thu_hoi(self):
		self._co_tay(self.chua_phan_loai, "ban", "Bật", add_days(today(), 5))
		self._co_tay(self.chi_mua, "mua", "Tắt", add_days(today(), 5))
		self._luu(today())
		self.assertEqual(self._doc(self.chua_phan_loai, CO), (0, 1))
		self.assertEqual(self._doc(self.chi_mua, CO), (0, 0))

	def test_kich_hoat_so_bi_thu_hoi(self):
		"""Số bị thu hồi thì cờ tay Bật không có tác dụng, cờ tay Tắt vẫn có."""
		thu_hoi = make_authorization(so_luu_hanh=f"_TEST-SLH-NC-{self.suffix}").name
		con_hieu_luc = make_authorization(so_luu_hanh=f"_TEST-SLH-NC2-{self.suffix}").name
		frappe.db.set_value(
			"TBYT Marketing Authorization", thu_hoi, "trang_thai", constants.AUTH_STATUS_REVOKED
		)
		bi_thu_hoi = self._mat_hang("TH", constants.TT_TAM_NGUNG, 1, 1, so_luu_hanh=thu_hoi)
		binh_thuong = self._mat_hang("CHL", constants.TT_TAM_NGUNG, 1, 1, so_luu_hanh=con_hieu_luc)
		bi_tat = self._mat_hang("THT", constants.TT_DU_DIEU_KIEN, 1, 1, so_luu_hanh=thu_hoi)
		self._co_tay(bi_thu_hoi, "ban", "Bật", add_days(today(), 5))
		self._co_tay(binh_thuong, "ban", "Bật", add_days(today(), 5))
		self._co_tay(bi_tat, "ban", "Tắt", add_days(today(), 5))
		self._luu(today())
		self.assertEqual(self._doc(bi_thu_hoi, CO), (0, 0))
		self.assertEqual(self._doc(binh_thuong, CO), (0, 1))
		self.assertEqual(self._doc(bi_tat, CO), (1, 0))

	def test_ghi_hang_loat_khop_ghi_tung_cai(self):
		"""Kích hoạt tính cả loạt; `ghi_co` tính từng cái. Hai đường phải ra cùng một kết quả."""
		from miyano_erp.tbyt.co_mua_ban import ghi_co

		for trang_thai in constants.CAC_TRANG_THAI:
			self._mat_hang(f"L{constants.CAC_TRANG_THAI.index(trang_thai)}", trang_thai, 1, 1)
		self._co_tay(self.chua_phan_loai, "ban", "Bật", add_days(today(), 5))
		self._luu(today())
		hang_loat = self._moi_mat_hang()
		for ten, *_co in hang_loat:
			ghi_co(ten)
		self.assertEqual(self._moi_mat_hang(), hang_loat)

	def test_ngay_tuong_lai(self):
		ngay = add_days(today(), 3)
		self._luu(ngay)
		tac_vu_hang_dem()
		self.assertFalse(self._da_kich_hoat())
		self.assertEqual(self._doc(self.chua_phan_loai, CO), (1, 1))

		with vao_ngay(ngay):
			tac_vu_hang_dem()
		self.assertTrue(self._da_kich_hoat())
		self.assertEqual(self._doc(self.chua_phan_loai, CO), (0, 0))
		self.assertEqual(self._doc(self.chua_phan_loai, DA_KHAI), (1, 1))

	def test_kich_hoat_hai_lan_khong_mat_gia_tri_da_khai(self):
		self._luu(today())
		self.assertFalse(cai_dat.kich_hoat())
		tac_vu_hang_dem()
		self._luu(today())
		self.assertEqual(self._doc(self.chua_phan_loai, CO), (0, 0))
		self.assertEqual(self._doc(self.chua_phan_loai, DA_KHAI), (1, 1))

	def test_form_mo_truoc_khi_job_kich_hoat(self):
		"""Form còn `da_kich_hoat = 0` lưu sau khi job đã kích hoạt: không được kích hoạt lần nữa."""
		self._luu(add_days(today(), 1))
		form_cu = frappe.get_doc(cai_dat.CAI_DAT)
		frappe.db.set_single_value(cai_dat.CAI_DAT, "ngay_chay", today(), update_modified=False)
		tac_vu_hang_dem()
		form_cu.ngay_chay = today()
		self.assertRaises(frappe.ValidationError, form_cu.save)
		self.assertEqual(self._doc(self.chua_phan_loai, DA_KHAI), (1, 1))

	def test_hong_giua_chung_khong_de_lai_gi(self):
		truoc = self._moi_mat_hang()
		frappe.db.savepoint("truoc_khi_luu")
		with patch("miyano_erp.tbyt.co_mua_ban._tinh_nhieu", side_effect=RuntimeError("hỏng")):
			self.assertRaises(RuntimeError, self._luu, today())
		frappe.db.rollback(save_point="truoc_khi_luu")
		self.assertFalse(self._da_kich_hoat())
		self.assertFalse(cai_dat.dang_kiem_soat())
		self.assertEqual(self._moi_mat_hang(), truoc)

	# --- Tắt ---

	def test_tat(self):
		self._co_tay(self.chua_phan_loai, "ban", "Tắt", add_days(today(), 5))
		self._co_tay(self.chi_mua, "ban", "Bật", add_days(today(), 5))
		truoc = self._moi_mat_hang()
		self._luu(today())
		self.assertNotEqual(self._moi_mat_hang(), truoc)
		self.assertEqual(self._doc(self.chi_mua, CO), (1, 1))

		doc = self._luu(None)
		self.assertEqual(doc.da_kich_hoat, 0)
		self.assertFalse(cai_dat.dang_kiem_soat())
		self.assertEqual(self._moi_mat_hang(), truoc)

		tac_vu_hang_dem()
		self.assertEqual(self._moi_mat_hang(), truoc)

	def test_tat_khi_khong_con_nguoi_duyet_hay_ban_va(self):
		self._luu(today())
		cai_dat.core_patches.da_va.return_value = False
		self._luu(None, nguoi_duyet=[])
		self.assertEqual(self._doc(self.chua_phan_loai, CO), (1, 1))

	def test_tat_khi_chua_kich_hoat_khong_dung_co(self):
		"""Chưa kích hoạt thì giá trị đã khai chưa chép từ cờ, không được trả ngược lên cờ."""
		self._luu(add_days(today(), 3))
		self._luu(None)
		cai_dat.tat()
		self.assertEqual(self._doc(self.chi_mua, CO), (1, 0))

	def test_goi_thang_tat_thi_job_khong_bat_lai(self):
		self._luu(today())
		cai_dat.tat()
		tac_vu_hang_dem()
		self.assertFalse(self._da_kich_hoat())
		self.assertEqual(self._doc(self.chua_phan_loai, CO), (1, 1))

	def test_bat_lai_sau_khi_tat(self):
		"""Mặt hàng tạo và sửa cờ lúc đang tắt: lần kích hoạt sau lấy cờ hiện có làm giá trị đã khai."""
		self._luu(today())
		self._luu(None)
		moi = self._mat_hang("MOI", constants.TT_CHUA_PHAN_LOAI, 0, 1)
		frappe.db.set_value("Item", self.chi_mua, "is_sales_item", 1)
		self._luu(today())
		self.assertEqual(self._doc(moi, CO), (0, 0))
		self.assertEqual(self._doc(self.chi_mua, CO), (1, 1))
		self._luu(None)
		self.assertEqual(self._doc(moi, CO), (0, 1))
		self.assertEqual(self._doc(self.chi_mua, CO), (1, 1))

	# --- Điều kiện lưu ---

	def test_tu_choi(self):
		self.assertRaises(frappe.ValidationError, self._luu, add_days(today(), -1))
		self.assertRaises(frappe.ValidationError, self._luu, today(), nguoi_duyet=[])

		khong_vai_tro = tao_nguoi(f"tbyt-nc-{self.suffix}@example.com")
		self.assertRaises(frappe.ValidationError, self._luu, today(), nguoi_duyet=[{"user": khong_vai_tro}])

		nghi_viec = tao_nguoi(f"tbyt-nc2-{self.suffix}@example.com", "Item Manager")
		frappe.db.set_value("User", nghi_viec, "enabled", 0)
		self.assertRaises(frappe.ValidationError, self._luu, today(), nguoi_duyet=[{"user": nghi_viec}])

		cai_dat.core_patches.da_va.return_value = False
		import erpnext

		with self.assertRaisesRegex(frappe.ValidationError, erpnext.__version__):
			self._luu(today())
		self.assertFalse(self._da_kich_hoat())
		self.assertEqual(self._doc(self.chua_phan_loai, CO), (1, 1))

	def test_job_khong_kich_hoat_khi_mat_ban_va(self):
		ngay = add_days(today(), 1)
		self._luu(ngay)
		cai_dat.core_patches.da_va.return_value = False
		with vao_ngay(ngay):
			self.assertRaises(frappe.ValidationError, tac_vu_hang_dem)
		self.assertFalse(self._da_kich_hoat())

	def test_da_kich_hoat_thi_khong_doi_ngay(self):
		self._luu(today())
		self.assertRaises(frappe.ValidationError, self._luu, add_days(today(), 1))
		# Sửa mục khác thì ngày chạy đã qua vẫn lưu được.
		frappe.db.set_single_value(cai_dat.CAI_DAT, "ngay_chay", add_days(today(), -30))
		self._luu(add_days(today(), -30), bat_email=1)
		self.assertRaises(frappe.ValidationError, self._luu, add_days(today(), -30), nguoi_duyet=[])

	def test_khong_tu_doi_da_kich_hoat(self):
		dat = lambda gia_tri: frappe.client.set_value(  # noqa: E731
			cai_dat.CAI_DAT, cai_dat.CAI_DAT, {"da_kich_hoat": gia_tri}
		)
		self.assertRaises(frappe.ValidationError, dat, 1)
		self.assertFalse(self._da_kich_hoat())
		self._luu(today())
		self.assertRaises(frappe.ValidationError, dat, 0)
		self.assertRaises(frappe.ValidationError, self._luu, None, da_kich_hoat=0)
		self.assertRaises(
			frappe.ValidationError, frappe.delete_doc, cai_dat.CAI_DAT, cai_dat.CAI_DAT, force=True
		)
		self.assertTrue(self._da_kich_hoat())

	# --- Ảnh hưởng ---

	def _don(self, loai, item, so_dong=1, docstatus=0, status="Draft", da_xong=0):
		mua = loai == "Purchase Order"
		ten = f"_TEST-NC-{frappe.generate_hash(length=8)}"
		frappe.get_doc(
			{
				"doctype": loai,
				"name": ten,
				("supplier_name" if mua else "customer_name"): "Đối tác thử",
				"transaction_date": today(),
				"docstatus": docstatus,
				"status": status,
			}
		).db_insert()
		for idx in range(so_dong):
			frappe.get_doc(
				{
					"doctype": f"{loai} Item",
					"name": f"{ten}-{idx}",
					"parent": ten,
					"parenttype": loai,
					"parentfield": "items",
					"idx": idx + 1,
					"item_code": item,
					"qty": 10,
					("received_qty" if mua else "delivered_qty"): da_xong,
					"docstatus": docstatus,
				}
			).db_insert()
		return ten

	def test_don_dang_mo(self):
		item = self.chua_phan_loai
		nhap = self._don("Purchase Order", item, so_dong=2)
		dang_nhan = self._don("Purchase Order", item, docstatus=1, status="To Receive and Bill", da_xong=4)
		self._don("Purchase Order", item, docstatus=1, status="Closed")
		self._don("Purchase Order", item, docstatus=1, status="To Bill", da_xong=10)
		self._don("Purchase Order", item, docstatus=2, status="Cancelled")
		self._don("Purchase Order", self.chi_mua)
		ban = self._don("Sales Order", item, docstatus=1, status="To Deliver and Bill")

		don = cai_dat.don_dang_mo([item])
		self.assertCountEqual([d.name for d in don["don_mua"]], [nhap, dang_nhan])
		self.assertEqual(
			don["don_ban"],
			[
				{
					"name": ban,
					"doi_tac": "Đối tác thử",
					"ngay": getdate(today()),
					"trang_thai": "To Deliver and Bill",
				}
			],
		)
		self.assertEqual(cai_dat.don_dang_mo([]), {"don_mua": [], "don_ban": []})

	def test_anh_huong(self):
		truoc = cai_dat.anh_huong()
		moi = self._mat_hang("AH", constants.TT_CHO_NCC, 1, 0)
		self._mat_hang("AHN", constants.TT_CHUA_PHAN_LOAI, 1, 1, disabled=1)
		self._mat_hang("AHT", constants.TT_CHUA_PHAN_LOAI, 0, 0)
		nhap = self._don("Purchase Order", moi)
		self._don("Purchase Order", moi, docstatus=1, status="Closed")
		self._don("Purchase Order", self.chi_mua)
		# Mặt hàng này vốn không bán, nên đơn bán không phải bị ảnh hưởng bởi kiểm soát.
		self._don("Sales Order", moi)

		sau = cai_dat.anh_huong()
		self.assertEqual(sau["mat_hang"] - truoc["mat_hang"], 1)
		cu = {d.name for d in truoc["don_mua"]}
		self.assertEqual([d.name for d in sau["don_mua"] if d.name not in cu], [nhap])
		self.assertEqual(sau["don_ban"], truoc["don_ban"])

		self._luu(today())
		self.assertEqual(cai_dat.anh_huong(), sau)

	def test_anh_huong_can_quyen(self):
		with self.set_user(tao_nguoi(f"tbyt-nc3-{self.suffix}@example.com", "Item Manager")):
			self.assertRaises(frappe.PermissionError, cai_dat.anh_huong)

	# --- Job đêm ---

	def test_co_tay_het_han_qua_job(self):
		han = add_days(today(), 5)
		self._luu(today())
		self._co_tay(self.chua_phan_loai, "ban", "Bật", han)
		self.assertEqual(self._doc(self.chua_phan_loai, CO), (0, 1))
		with vao_ngay(han):
			tac_vu_hang_dem()
		self.assertEqual(self._doc(self.chua_phan_loai, CO), (0, 1))
		with vao_ngay(add_days(han, 1)):
			tac_vu_hang_dem()
		self.assertEqual(self._doc(self.chua_phan_loai, CO), (0, 0))

	def test_job_chi_dung_mat_hang_lech(self):
		self._luu(today())
		luc_ghi = self._doc(self.chua_phan_loai, "modified")
		frappe.db.set_value("Item", self.chi_mua, "is_sales_item", 1, update_modified=False)
		frappe.get_cached_doc("Item", self.chi_mua)
		tac_vu_hang_dem()
		self.assertEqual(frappe.get_cached_doc("Item", self.chi_mua).is_sales_item, 0)
		self.assertEqual(self._doc(self.chua_phan_loai, "modified"), luc_ghi)

	def test_job_da_noi_vao_lich(self):
		self.assertIn(
			"miyano_erp.tbyt.co_mua_ban.tac_vu_hang_dem", frappe.get_hooks("scheduler_events")["daily"]
		)
