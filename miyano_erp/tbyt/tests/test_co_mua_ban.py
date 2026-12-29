# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Cờ mua bán theo trạng thái kiểm soát và cờ tay của người duyệt (FR-13)."""

from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, add_months, getdate, today

from miyano_erp.tbyt import co_mua_ban, constants
from miyano_erp.tbyt.co_mua_ban import co_tay_hien_hanh, dat_co_tay, duoc_phep, ghi_co, tinh_co
from miyano_erp.tbyt.doctype.tbyt_marketing_authorization.test_tbyt_marketing_authorization import (
	make_authorization,
)
from miyano_erp.tbyt.tests.test_item_fields import make_item
from miyano_erp.tbyt.tests.tien_ich import (
	bat_kiem_soat,
	chup_cai_dat,
	dat_nguoi_duyet,
	dat_trang_thai,
	tao_nguoi,
	tat_kiem_soat,
	thu_tu_khoa,
	tra_cai_dat,
)
from miyano_erp.tbyt.trang_thai import PhienKhacVuaDoi

SO = "TBYT Marketing Authorization"
TRUONG_HOP_THUONG = constants.CAC_TRUONG_HOP_CO_TAY[0]


class TestCoMuaBan(FrappeTestCase):
	def setUp(self):
		self.addCleanup(tra_cai_dat, chup_cai_dat())
		self.suffix = frappe.generate_hash(length=6)
		self.so = make_authorization(so_luu_hanh=f"_TEST-SLH-CO-{self.suffix}", phan_loai="C").name
		self.item = make_item(f"_TEST-TBYT-CO-{self.suffix}").name
		self.chung_tu = (
			frappe.get_doc(
				{
					"doctype": "File",
					"file_name": f"chung-tu-{self.suffix}.txt",
					"content": f"Chứng từ {self.suffix}",
					"is_private": 1,
				}
			)
			.insert(ignore_permissions=True)
			.file_url
		)
		self.han = add_months(today(), 6)
		dat_nguoi_duyet("Administrator")
		bat_kiem_soat()

	def _dat(self, **gia_tri):
		frappe.db.set_value("Item", self.item, gia_tri)

	def _co_tay(self, co="ban", hanh_dong="Bật", **khac):
		return dat_co_tay(
			self.item,
			co,
			hanh_dong,
			**{
				"ly_do": "Lô tồn đầu kỳ",
				"truong_hop": TRUONG_HOP_THUONG,
				"chung_tu": self.chung_tu,
				"ngay_het_han": self.han,
				**khac,
			},
		)

	def _co_tren_item(self):
		return frappe.db.get_value("Item", self.item, ["is_purchase_item", "is_sales_item"])

	# --- Theo trạng thái ---

	def test_theo_trang_thai(self):
		for trang_thai in constants.CAC_TRANG_THAI:
			dat_trang_thai(self.item, trang_thai)
			duoc = trang_thai in ("Không phải TBYT", "Đủ điều kiện")
			for co in ("mua", "ban"):
				with self.subTest(trang_thai=trang_thai, co=co):
					self.assertIs(duoc_phep(self.item, co), duoc)

	def test_gia_tri_da_khai(self):
		"""TC-69: văn phòng phẩm khai chỉ mua thì không tự bật cờ bán."""
		dat_trang_thai(self.item, constants.TT_KHONG_PHAI)
		self._dat(tbyt_dung_de_mua=1, tbyt_dung_de_ban=0)
		item = frappe.get_doc("Item", self.item)
		self.assertEqual(tinh_co(item), {"is_purchase_item": 1, "is_sales_item": 0})

	def test_co_la_bi_tu_choi(self):
		self.assertRaises(frappe.ValidationError, duoc_phep, self.item, "bán")

	# --- Cờ tay ---

	def test_co_tay_het_han_cuoi_ngay(self):
		"""TC-37."""
		dat_trang_thai(self.item, constants.TT_TAM_NGUNG)
		self._co_tay("ban", "Bật")
		self.assertTrue(duoc_phep(self.item, "ban", self.han))
		self.assertFalse(duoc_phep(self.item, "ban", add_days(self.han, 1)))
		self.assertFalse(duoc_phep(self.item, "mua", self.han))
		self.assertEqual(self._co_tren_item(), (0, 1))

	def test_co_tay_tat_thang_trang_thai_cho_phep(self):
		dat_trang_thai(self.item, constants.TT_DU_DIEU_KIEN)
		self._co_tay("mua", "Tắt")
		self.assertEqual(self._co_tren_item(), (0, 1))
		self.assertTrue(duoc_phep(self.item, "mua", add_days(self.han, 1)))

	def test_co_tay_bat_thang_gia_tri_da_khai(self):
		self._dat(tbyt_dung_de_ban=0)
		self._co_tay("ban", "Bật")
		self.assertTrue(duoc_phep(self.item, "ban"))

	def test_dong_moi_nhat_la_dong_hien_hanh(self):
		"""Dòng mới hết hạn thì trở về theo trạng thái, không quay lại dòng cũ còn hạn."""
		self._co_tay(ngay_het_han=self.han)
		moi = self._co_tay(ngay_het_han=today(), ly_do="Rút ngắn hạn")
		self.assertEqual(co_tay_hien_hanh(self.item, "ban").name, moi)
		self.assertIsNone(co_tay_hien_hanh(self.item, "ban", add_days(today(), 1)))
		self.assertIsNone(co_tay_hien_hanh(self.item, "mua"))

	def test_ghi_du_nhat_ky(self):
		dong = frappe.get_doc("TBYT Manual Flag", self._co_tay("ban", "Bật"))
		self.assertEqual(
			(dong.mat_hang, dong.co, dong.hanh_dong, dong.truong_hop, dong.ly_do, dong.chung_tu),
			(self.item, "bán", "Bật", TRUONG_HOP_THUONG, "Lô tồn đầu kỳ", self.chung_tu),
		)
		self.assertEqual(dong.ngay_het_han, getdate(self.han))
		self.assertEqual(dong.nguoi, frappe.session.user)

	def test_thieu_han_khong_luu(self):
		for thieu in ("truong_hop", "chung_tu", "ngay_het_han", "ly_do"):
			for hanh_dong in ("Bật", "Tắt"):
				with self.subTest(thieu=thieu, hanh_dong=hanh_dong):
					self.assertRaises(
						frappe.ValidationError, self._co_tay, hanh_dong=hanh_dong, **{thieu: ""}
					)
		self.assertFalse(frappe.db.exists("TBYT Manual Flag", {"mat_hang": self.item}))

	def test_gioi_han_ngay_het_han(self):
		toi_da = add_months(today(), 12)
		self.assertRaises(frappe.ValidationError, self._co_tay, ngay_het_han=add_days(today(), -1))
		self.assertRaises(frappe.ValidationError, self._co_tay, ngay_het_han=add_days(toi_da, 1))
		self.assertTrue(self._co_tay(ngay_het_han=today()))
		self.assertTrue(self._co_tay(ngay_het_han=toi_da))
		self.assertTrue(
			self._co_tay(truong_hop=constants.TH_TON_TRUOC_2022, ngay_het_han=add_months(today(), 30))
		)

	def test_gia_tri_la_bi_tu_choi(self):
		self.assertRaises(frappe.ValidationError, self._co_tay, "bán")
		self.assertRaises(frappe.ValidationError, self._co_tay, hanh_dong="Mở")
		self.assertRaises(frappe.ValidationError, self._co_tay, truong_hop="Khác")
		self.assertRaises(
			frappe.DoesNotExistError, dat_co_tay, f"_KHONG-CO-{self.suffix}", "ban", "Bỏ", "Thử"
		)

	def test_thu_hoi_thang_co_tay(self):
		"""TC-38: số bị thu hồi thì cờ tay Bật hết tác dụng, cờ tay Tắt vẫn giữ."""
		self._dat(so_luu_hanh=self.so)
		dat_trang_thai(self.item, constants.TT_TAM_NGUNG)
		self._co_tay("ban", "Bật")
		self.assertTrue(duoc_phep(self.item, "ban"))

		frappe.db.set_value(
			"TBYT Marketing Authorization", self.so, "trang_thai", constants.AUTH_STATUS_REVOKED
		)
		self.assertFalse(duoc_phep(self.item, "ban"))
		ghi_co(self.item)
		self.assertEqual(self._co_tren_item(), (0, 0))

		dat_trang_thai(self.item, constants.TT_DU_DIEU_KIEN)
		self._co_tay("ban", "Tắt")
		self.assertFalse(duoc_phep(self.item, "ban"))

	def test_bo_co_tay_can_ly_do_va_tra_ve_theo_trang_thai(self):
		dat_trang_thai(self.item, constants.TT_DU_DIEU_KIEN)
		self._co_tay("ban", "Tắt")
		self.assertEqual(self._co_tren_item(), (1, 0))

		self.assertRaises(frappe.ValidationError, dat_co_tay, self.item, "ban", "Bỏ", "  ")
		self.assertEqual(self._co_tren_item(), (1, 0))

		dat_co_tay(self.item, "ban", "Bỏ", "Đã xử lý xong lô tồn")
		self.assertIsNone(co_tay_hien_hanh(self.item, "ban"))
		self.assertEqual(self._co_tren_item(), (1, 1))

	def test_khong_phai_nguoi_duyet(self):
		nguoi = tao_nguoi(f"tbyt-co-{self.suffix}@example.com", "Item Manager")
		with self.set_user(nguoi):
			self.assertRaises(frappe.PermissionError, self._co_tay)
			self.assertRaises(frappe.PermissionError, self._co_tay, hanh_dong="Bỏ")
		self.assertFalse(frappe.db.exists("TBYT Manual Flag", {"mat_hang": self.item}))

	def test_nguoi_duyet_khong_phai_administrator_dat_duoc(self):
		nguoi = tao_nguoi(f"tbyt-duyet-{self.suffix}@example.com", "Item Manager")
		dat_nguoi_duyet(nguoi)
		with self.set_user(nguoi):
			dong = self._co_tay()
		self.assertEqual(frappe.db.get_value("TBYT Manual Flag", dong, "nguoi"), nguoi)

	def test_bo_co_bat_khong_quay_lai_dong_cu(self):
		self._co_tay("ban", "Bật", ngay_het_han=self.han)
		self._co_tay("ban", "Bật", ly_do="Gia hạn")
		self.assertEqual(self._co_tren_item(), (0, 1))
		dat_co_tay(self.item, "ban", "Bỏ", "Hết lô tồn")
		self.assertFalse(duoc_phep(self.item, "ban"))
		self.assertEqual(self._co_tren_item(), (0, 0))

	def test_chung_tu_phai_la_tep_co_that(self):
		for chung_tu in (f"/private/files/khong-co-{self.suffix}.pdf", "https://example.com/a.pdf"):
			with self.subTest(chung_tu=chung_tu):
				self.assertRaises(frappe.ValidationError, self._co_tay, chung_tu=chung_tu)
		self.assertFalse(frappe.db.exists("TBYT Manual Flag", {"mat_hang": self.item}))

	def test_chi_nhan_post(self):
		self.assertEqual(list(frappe.allowed_http_methods_for_whitelisted_func[dat_co_tay]), ["POST"])

	# --- Dữ liệu truyền vào thiếu trường ---

	def test_dict_thieu_truong_doc_bu_tu_db(self):
		self._dat(so_luu_hanh=self.so)
		dat_trang_thai(self.item, constants.TT_TAM_NGUNG)
		self._co_tay("ban", "Bật")
		frappe.db.set_value(
			"TBYT Marketing Authorization", self.so, "trang_thai", constants.AUTH_STATUS_REVOKED
		)
		item = {"name": self.item, "tbyt_trang_thai": constants.TT_TAM_NGUNG, "tbyt_dung_de_ban": 1}
		self.assertFalse(duoc_phep(item, "ban"))

		# Giá trị có trong dict thắng giá trị trong DB.
		self.assertTrue(duoc_phep({"name": self.item, "tbyt_trang_thai": constants.TT_DU_DIEU_KIEN}, "mua"))

	def test_dict_thieu_ten_la_loi_lap_trinh(self):
		item = {"tbyt_trang_thai": constants.TT_DU_DIEU_KIEN, "tbyt_dung_de_mua": 1, "so_luu_hanh": None}
		self.assertRaises(ValueError, duoc_phep, item, "mua")

	def test_mat_hang_moi_chua_luu(self):
		item = frappe.new_doc("Item")
		item.name = item.item_code = f"_TEST-TBYT-MOI-{self.suffix}"
		item.tbyt_trang_thai = constants.TT_KHONG_PHAI
		item.tbyt_dung_de_ban = 0
		mong_doi = {"is_purchase_item": 1, "is_sales_item": 0}
		self.assertEqual(tinh_co(item), mong_doi)
		self.assertEqual(tinh_co(item.as_dict()), mong_doi)

		# Chưa có trong DB mà dict lại thiếu trường: không đủ căn cứ, không cho phép.
		thieu = {"name": item.name, "tbyt_trang_thai": constants.TT_KHONG_PHAI, "tbyt_dung_de_mua": 1}
		self.assertFalse(duoc_phep(thieu, "mua"))

	# --- Ghi cờ ---

	def test_chua_kich_hoat_khong_dung_co(self):
		tat_kiem_soat()
		self._dat(is_purchase_item=1, is_sales_item=1)
		ghi_co(self.item)
		self._co_tay("ban", "Tắt")
		self.assertEqual(self._co_tren_item(), (1, 1))

	def test_ghi_co_cap_nhat_ban_nho_tam(self):
		self._dat(is_purchase_item=1, is_sales_item=1)
		self.assertEqual(frappe.get_cached_doc("Item", self.item).is_sales_item, 1)
		ghi_co(self.item)
		self.assertEqual(frappe.get_cached_doc("Item", self.item).is_sales_item, 0)

	def test_ghi_co_chi_ghi_khi_khac(self):
		self._dat(is_purchase_item=1, is_sales_item=1)
		ghi_co(self.item)
		luc_ghi = frappe.db.get_value("Item", self.item, "modified")
		ghi_co(self.item)
		self.assertEqual(frappe.db.get_value("Item", self.item, "modified"), luc_ghi)

	def test_ghi_co_chiu_duoc_mat_hang_thieu_du_lieu(self):
		ghi_co(f"_KHONG-CO-{self.suffix}")
		self._dat(tbyt_trang_thai=None, so_luu_hanh=None, is_purchase_item=1, is_sales_item=1)
		ghi_co(self.item)
		self.assertEqual(self._co_tren_item(), (0, 0))

	def test_xung_dot_khi_ghi_co_bao_tai_lai(self):
		with patch.object(co_mua_ban, "ghi_co", side_effect=frappe.QueryDeadlockError):
			self.assertRaises(PhienKhacVuaDoi, self._co_tay)

	# --- Thứ tự khoá ---

	def test_khoa_so_truoc_mat_hang(self):
		"""Cùng thứ tự với `tam_ngung_theo_so` (lưu số rồi mới tới mặt hàng), nếu không là deadlock."""
		self._dat(so_luu_hanh=self.so)
		for ten, ham in {
			"đặt cờ tay": self._co_tay,
			"tính hàng loạt": lambda: list(co_mua_ban._tinh_nhieu([self.item])),
			"kích hoạt": co_mua_ban.chep_co_vao_da_khai,
		}.items():
			with self.subTest(ten):
				self.assertEqual(thu_tu_khoa(ham, SO, "Item"), [SO, "Item"])


class TestThuHoiOPhienKhac(FrappeTestCase):
	"""Hai phiên thật: số bị thu hồi sau khi phiên này đã đọc, dòng Item không đổi."""

	def setUp(self):
		chup = chup_cai_dat()
		self.so = make_authorization(
			so_luu_hanh=f"_TEST-CO-KHOA-{frappe.generate_hash(length=6)}", phan_loai="C"
		).name
		self.item = make_item(f"_TEST-TBYT-CO-KHOA-{frappe.generate_hash(length=6)}").name
		frappe.db.set_value("Item", self.item, "so_luu_hanh", self.so)
		dat_nguoi_duyet("Administrator")
		chinh = frappe.local.db
		self.addCleanup(self._don, chup)
		self.addCleanup(setattr, frappe.local, "db", chinh)
		frappe.db.commit()  # phiên kia phải thấy

		frappe.db.get_value(SO, self.so, "trang_thai")  # phiên này đã đọc
		with self.secondary_connection():
			frappe.db.set_value(SO, self.so, "trang_thai", constants.AUTH_STATUS_REVOKED)
			frappe.db.commit()
		frappe.local.db = chinh  # `secondary_connection` lần đầu dùng không trả lại kết nối chính

	def _don(self, chup):
		frappe.db.rollback()
		frappe.db.delete("TBYT Manual Flag", {"mat_hang": self.item})
		frappe.delete_doc("Item", self.item, force=True)
		frappe.delete_doc(SO, self.so, force=True)
		tra_cai_dat(chup)
		frappe.db.commit()

	def test_dat_co_tay(self):
		self.assertRaises(PhienKhacVuaDoi, dat_co_tay, self.item, "ban", "Bỏ", "Thử")

	def test_tinh_hang_loat(self):
		with self.assertRaises(frappe.QueryDeadlockError):
			list(co_mua_ban._tinh_nhieu([self.item]))
