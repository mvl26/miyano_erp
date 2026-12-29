# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Trạng thái kiểm soát khi tạo và sửa mặt hàng (FR-01, FR-10)."""

import frappe
from frappe.model.rename_doc import rename_doc
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, getdate, today
from rq.timeouts import JobTimeoutException

from miyano_erp.miyano_material_code.tests.test_item_code_rule import (
	RULE,
	make_brand,
	make_group,
	make_supplier,
	new_item,
	next_group_code,
	use_naming_mode,
)
from miyano_erp.tbyt.cai_dat import tat
from miyano_erp.tbyt.constants import (
	AUTH_STATUS_PENDING,
	KL_KHOP,
	QD_DA_HUY,
	TT_CHO_NCC,
	TT_CHO_TRA,
	TT_CHUA_PHAN_LOAI,
	TT_DU_DIEU_KIEN,
	TT_KHONG_PHAI,
	TT_TAM_NGUNG,
)
from miyano_erp.tbyt.doctype.tbyt_marketing_authorization.test_tbyt_marketing_authorization import (
	make_authorization,
	make_manufacturer,
)
from miyano_erp.tbyt.tests.test_item_fields import make_item_group
from miyano_erp.tbyt.tests.tien_ich import (
	bat_kiem_soat,
	chup_cai_dat,
	dat_nguoi_duyet,
	dat_trang_thai,
	tat_kiem_soat,
	tra_cai_dat,
)
from miyano_erp.tbyt.trang_thai import PhienKhacVuaDoi, chuyen, lam_rieng, lua_chon
from miyano_erp.testing import COMPANY

NHOM = "_Test Nhom Thuong"
NHOM_KHAC = "_Test Nhom Thuong 2"


class KhungTrangThai(FrappeTestCase):
	"""Đang kiểm soát, chưa có người duyệt; các hàm dựng mặt hàng ở từng trạng thái."""

	def setUp(self):
		self.addCleanup(tra_cai_dat, chup_cai_dat())
		self.suffix = frappe.generate_hash(length=6)
		for nhom in (NHOM, NHOM_KHAC):
			make_item_group(nhom, la_tbyt=0)
		self.so = self._tao_so("1")
		dat_nguoi_duyet()
		bat_kiem_soat()

	def _tao_so(self, duoi):
		return make_authorization(so_luu_hanh=f"_TEST-SLH-TT-{self.suffix}-{duoi}", phan_loai="C").name

	def _moi(self, **truong):
		doc = frappe.new_doc("Item")
		doc.update(
			{
				"item_code": f"_TEST-TBYT-TT-{frappe.generate_hash(length=8)}",
				"item_name": "Mặt hàng thử",
				"item_group": NHOM,
				"stock_uom": "Nos",
				"is_stock_item": 0,
				**truong,
			}
		)
		return doc

	def _tao(self, **truong):
		return self._moi(**truong).insert()

	def _o(self, trang_thai, **truong):
		"""Mặt hàng đang ở `trang_thai`, cờ mua bán khớp với trạng thái đó."""
		item = self._tao(**truong)
		if item.tbyt_trang_thai != trang_thai:
			chuyen(item.name, "T00", trang_thai, tu=(item.tbyt_trang_thai,))
		return frappe.get_doc("Item", item.name)

	def _du_dieu_kien(self, **truong):
		return self._o(TT_DU_DIEU_KIEN, tbyt_lua_chon="Có", so_luu_hanh=self.so, **truong)

	def _db(self, item, truong="tbyt_trang_thai"):
		return frappe.db.get_value("Item", item.name, truong)

	def _co(self, item):
		return self._db(item, ["is_purchase_item", "is_sales_item"])

	def _ma(self, item):
		"""Mã các lần chuyển, từ cũ tới mới."""
		return frappe.get_all(
			"TBYT Status Log", {"mat_hang": item.name}, pluck="ma_chuyen", order_by="creation"
		)

	def _ket_qua_cho(self, item):
		return (
			frappe.get_doc(
				{
					"doctype": "TBYT VIMDA Check",
					"mat_hang": item.name,
					"so_luu_hanh": self.so,
					"ket_luan": KL_KHOP,
				}
			)
			.insert(ignore_permissions=True)
			.name
		)

	def _quyet_dinh(self, ket_qua):
		return frappe.db.get_value("TBYT VIMDA Check", ket_qua, "quyet_dinh")


class TestTrangThai(KhungTrangThai):
	# --- Tạo mới ---

	def test_tao_moi(self):
		"""TC-01, 62, 63."""
		for chon, so, trang_thai, ma, la_tbyt in (
			("Có", None, TT_CHO_NCC, "T04", 1),
			("Có", self.so, TT_CHO_TRA, "T03", 1),
			("Không", None, TT_CHUA_PHAN_LOAI, "T01", 0),
			("Chưa rõ", None, TT_CHUA_PHAN_LOAI, "T01", 0),
			(None, None, TT_CHUA_PHAN_LOAI, "T01", 0),
		):
			with self.subTest(chon=chon, so=so):
				item = self._tao(tbyt_lua_chon=chon, so_luu_hanh=so)
				self.assertEqual(self._db(item), trang_thai)
				self.assertEqual(self._db(item, "la_thiet_bi_y_te"), la_tbyt)
				self.assertEqual(self._co(item), (0, 0))
				self.assertEqual(self._ma(item), [ma])
				# Bản trong bộ nhớ là bản client nhận về.
				self.assertEqual(item.tbyt_trang_thai, trang_thai)
				self.assertEqual((item.is_purchase_item, item.is_sales_item), (0, 0))

	def test_so_dang_dang_ky_la_chua_co_so(self):
		so = frappe.get_doc(
			{
				"doctype": "TBYT Marketing Authorization",
				"phan_loai": "C",
				"chu_so_huu": make_manufacturer(),
				"trang_thai": AUTH_STATUS_PENDING,
			}
		).insert(ignore_permissions=True)
		self.assertEqual(self._tao(tbyt_lua_chon="Có", so_luu_hanh=so.name).tbyt_trang_thai, TT_CHO_NCC)

	def test_thieu_lua_chon_la_chua_ro(self):
		"""FR-01 điểm 4."""
		self.assertEqual(self._db(self._tao(), "tbyt_lua_chon"), "Chưa rõ")
		self.assertEqual(lua_chon({}), "Chưa rõ")

	def test_co_y_te_cu_qua_api_la_chon_co(self):
		item = self._tao(la_thiet_bi_y_te=1, so_luu_hanh=self.so)
		self.assertEqual((item.tbyt_lua_chon, item.tbyt_trang_thai), ("Có", TT_CHO_TRA))

	def test_nguoi_duyet_tu_tao_chon_khong(self):
		dat_nguoi_duyet("Administrator")
		thieu = self._tao(tbyt_lua_chon="Không", tbyt_ly_do="  ")
		self.assertEqual((self._db(thieu), self._ma(thieu)), (TT_CHUA_PHAN_LOAI, ["T01"]))

		du = self._tao(tbyt_lua_chon="Không", tbyt_ly_do="Giấy in")
		self.assertEqual((self._db(du), self._ma(du)), (TT_KHONG_PHAI, ["T01", "T02"]))
		self.assertEqual(self._co(du), (1, 1))
		self.assertEqual((du.is_purchase_item, du.is_sales_item), (1, 1))

	def test_khong_phai_nguoi_duyet_co_ly_do_van_cho_duyet(self):
		item = self._tao(tbyt_lua_chon="Không", tbyt_ly_do="Giấy in")
		self.assertEqual(self._db(item), TT_CHUA_PHAN_LOAI)

	def test_ban_moi_bo_gia_tri_he_thong_gui_vao(self):
		item = self._tao(
			tbyt_lua_chon="Không",
			tbyt_trang_thai=TT_DU_DIEU_KIEN,
			la_thiet_bi_y_te=1,
			tbyt_can_duyet_lai=1,
			tbyt_ngay_tra=today(),
			tbyt_ruo=1,
			tbyt_hang_hoa_thong_thuong=1,
		)
		self.assertEqual(
			self._db(
				item,
				[
					"tbyt_trang_thai",
					"la_thiet_bi_y_te",
					"tbyt_can_duyet_lai",
					"tbyt_ngay_tra",
					"tbyt_ruo",
					"tbyt_hang_hoa_thong_thuong",
				],
			),
			(TT_CHUA_PHAN_LOAI, 0, 0, None, 0, 0),
		)

	def test_gia_tri_da_khai_theo_co_gui_vao(self):
		item = self._tao(tbyt_lua_chon="Không", is_sales_item=0)
		self.assertEqual(self._db(item, ["tbyt_dung_de_mua", "tbyt_dung_de_ban"]), (1, 0))

	def test_tao_luc_dang_kiem_soat_roi_tat(self):
		item = self._tao(tbyt_lua_chon="Không", is_purchase_item=1, is_sales_item=0)
		self.assertEqual(self._co(item), (0, 0))
		tat()
		self.assertEqual(self._co(item), (1, 0))

	def test_chon_khong_thi_khong_canh_bao_thieu_chung_tu(self):
		frappe.clear_messages()
		item = self._tao(tbyt_lua_chon="Không", la_thiet_bi_y_te=1, so_luu_hanh=self.so)
		self.assertFalse(item.tbyt_chi_bao_chung_tu)
		self.assertNotIn("Incomplete Medical Device", str(frappe.get_message_log()))

	def test_thanh_khong_phai_tbyt_thi_xoa_chi_bao_chung_tu(self):
		item = self._tao(tbyt_lua_chon="Có", so_luu_hanh=self.so)
		self.assertTrue(self._db(item, "tbyt_chi_bao_chung_tu"))
		chuyen(item.name, "T02", TT_KHONG_PHAI, tu=(TT_CHO_TRA,))
		self.assertFalse(self._db(item, "tbyt_chi_bao_chung_tu"))

	def test_chua_kich_hoat_giu_co(self):
		tat_kiem_soat()
		item = self._tao(tbyt_lua_chon="Chưa rõ")
		self.assertEqual((self._db(item), self._co(item)), (TT_CHUA_PHAN_LOAI, (1, 1)))
		item.is_sales_item = 0
		item.save()
		self.assertEqual(self._co(item), (1, 0))

	def test_nhan_ban_hang_dang_tat(self):
		goc = self._tao(tbyt_lua_chon="Có", so_luu_hanh=self.so)
		self.assertEqual(self._co(goc), (0, 0))

		ban_sao = frappe.copy_doc(goc, ignore_no_copy=False)
		self.assertFalse(ban_sao.tbyt_lua_chon)
		ban_sao.item_code = f"{goc.name}-2"
		ban_sao.insert()
		self.assertEqual(self._db(ban_sao), TT_CHUA_PHAN_LOAI)
		self.assertEqual(self._db(ban_sao, ["tbyt_dung_de_mua", "tbyt_dung_de_ban"]), (1, 1))

	# --- Trường hệ thống ---

	def test_khong_tu_bat_co(self):
		"""TC-02."""
		item = self._tao(tbyt_lua_chon="Chưa rõ")
		item.is_purchase_item = 1
		self.assertRaises(frappe.ValidationError, item.save)
		self.assertEqual(self._co(item), (0, 0))

	def test_khong_tu_doi_truong_he_thong(self):
		item = self._du_dieu_kien()
		for truong, gia_tri in (
			("tbyt_trang_thai", TT_KHONG_PHAI),
			("tbyt_can_duyet_lai", 1),
			("tbyt_ngay_tra", today()),
			("la_thiet_bi_y_te", 0),
			("tbyt_ruo", 1),
			("tbyt_hang_hoa_thong_thuong", 1),
			("tbyt_lua_chon", "Không"),
			("is_sales_item", 0),
		):
			with self.subTest(truong=truong):
				doc = frappe.get_doc("Item", item.name)
				doc.set(truong, gia_tri)
				self.assertRaises(frappe.ValidationError, doc.save)

	def test_gia_tri_nhu_cu_viet_kieu_khac_khong_bi_chan(self):
		"""Form, API gửi số và ngày dạng chuỗi."""
		item = self._du_dieu_kien()
		frappe.db.set_value("Item", item.name, "tbyt_ngay_tra", today())
		doc = frappe.get_doc("Item", item.name)
		doc.update(
			{
				"tbyt_ngay_tra": str(getdate(today())),
				"tbyt_can_duyet_lai": "0",
				"la_thiet_bi_y_te": "1",
				"is_purchase_item": True,
				"tbyt_ruo": None,
				"description": "Mô tả mới",
			}
		)
		doc.save()
		self.assertEqual(self._db(item), TT_DU_DIEU_KIEN)

	# --- Sửa ---

	def test_sua_then_chot(self):
		"""TC-28."""
		item = self._du_dieu_kien()
		self.assertEqual(self._co(item), (1, 1))
		so_lan = len(self._ma(item))
		item.description = "Mô tả mới"
		item.save()
		self.assertEqual((self._db(item), self._co(item)), (TT_DU_DIEU_KIEN, (1, 1)))
		self.assertEqual(len(self._ma(item)), so_lan)

		frappe.db.set_value("Item", item.name, "tbyt_can_duyet_lai", 1)
		item = frappe.get_doc("Item", item.name)
		item.item_name = "Tên mới"
		item.save()
		self.assertEqual((self._db(item), self._co(item)), (TT_CHO_TRA, (0, 0)))
		self.assertEqual(self._db(item, ["tbyt_can_duyet_lai", "item_name"]), (0, "Tên mới"))
		self.assertEqual(self._ma(item)[-1], "T10")

	def test_moi_truong_then_chot(self):
		for truong, gia_tri in (
			("item_name", "Tên mới"),
			("default_manufacturer_part_no", "PN-2"),
			("tbyt_model", "M-2"),
			("item_group", NHOM_KHAC),
			("so_luu_hanh", self._tao_so("2")),
		):
			with self.subTest(truong=truong):
				item = self._du_dieu_kien()
				item.set(truong, gia_tri)
				item.save()
				self.assertEqual((self._db(item), self._ma(item)[-1]), (TT_CHO_TRA, "T10"))

	def test_bo_so_thi_cho_ncc(self):
		item = self._du_dieu_kien()
		item.so_luu_hanh = None
		item.save()
		self.assertEqual((self._db(item), self._co(item)), (TT_CHO_NCC, (0, 0)))

	def test_tam_ngung(self):
		for truong, gia_tri, ma in (("so_luu_hanh", self._tao_so("2"), "T13"), ("tbyt_model", "M-2", "T10")):
			with self.subTest(truong=truong):
				item = self._o(TT_TAM_NGUNG, tbyt_lua_chon="Có", so_luu_hanh=self.so)
				item.set(truong, gia_tri)
				item.save()
				self.assertEqual((self._db(item), self._ma(item)[-1]), (TT_CHO_TRA, ma))

	def test_cho_ncc(self):
		item = self._tao(tbyt_lua_chon="Có")
		item.item_name = "Tên mới"
		item.save()
		self.assertEqual((self._db(item), self._ma(item)), (TT_CHO_NCC, ["T04"]))

		item.so_luu_hanh = self.so
		item.save()
		self.assertEqual((self._db(item), self._ma(item)), (TT_CHO_TRA, ["T04", "T08"]))

		dat_trang_thai(item.name, TT_CHO_NCC)
		item = frappe.get_doc("Item", item.name)
		item.tbyt_model = "M-2"
		item.save()
		self.assertEqual((self._db(item), self._ma(item)[-1]), (TT_CHO_TRA, "T10"))

	def test_sua_khong_phai_tbyt(self):
		"""TC-29."""
		for truong, gia_tri in (
			("item_group", NHOM_KHAC),
			("item_name", "Tên mới"),
			("default_manufacturer_part_no", "PN-2"),
			("tbyt_model", "M-2"),
		):
			with self.subTest(truong=truong):
				item = self._o(TT_KHONG_PHAI, tbyt_lua_chon="Không")
				self.assertEqual(self._co(item), (1, 1))
				item.set(truong, gia_tri)
				item.save()
				self.assertEqual((self._db(item), self._co(item)), (TT_CHUA_PHAN_LOAI, (0, 0)))
				self.assertEqual(self._ma(item)[-1], "T14")

		item = self._o(TT_KHONG_PHAI, tbyt_lua_chon="Không")
		item.append("supplier_items", {"supplier": make_supplier(self.suffix), "is_default": 1})
		item.save()
		self.assertEqual(self._db(item), TT_KHONG_PHAI)

	def test_doi_lua_chon_khi_chua_phan_loai(self):
		item = self._tao(tbyt_lua_chon="Không")
		item.tbyt_lua_chon = "Chưa rõ"
		item.item_name = "Tên mới"
		item.save()
		self.assertEqual(self._ma(item), ["T01"])

		item.tbyt_lua_chon = "Có"
		item.so_luu_hanh = self.so
		item.save()
		self.assertEqual((self._db(item), self._ma(item)), (TT_CHO_TRA, ["T01", "T03"]))
		self.assertEqual((self._db(item, "la_thiet_bi_y_te"), item.la_thiet_bi_y_te), (1, 1))

	def test_mo_lai_phan_loai_khong_tu_quay_ve(self):
		"""Sau T16 ô lựa chọn vẫn là "Có": lưu lại không được tự đưa mặt hàng về chờ tra."""
		item = self._o(TT_CHUA_PHAN_LOAI, tbyt_lua_chon="Có", so_luu_hanh=self.so)
		item.item_name = "Tên mới"
		item.save()
		self.assertEqual(self._db(item), TT_CHUA_PHAN_LOAI)

	def test_huy_ket_luan_cho(self):
		"""TC-65."""
		item = self._tao(tbyt_lua_chon="Có", so_luu_hanh=self.so)
		ket_qua = self._ket_qua_cho(item)
		item.description = "Mô tả mới"
		item.save()
		self.assertFalse(self._quyet_dinh(ket_qua))

		item.item_name = "Tên mới"
		item.save()
		self.assertEqual(self._quyet_dinh(ket_qua), QD_DA_HUY)
		self.assertEqual((self._db(item), self._ma(item)), (TT_CHO_TRA, ["T03"]))

		chua_so = self._tao(tbyt_lua_chon="Có")
		chua_so.item_name = "Tên mới"
		chua_so.save()
		self.assertEqual(self._db(chua_so), TT_CHO_NCC)

	def test_huy_ket_luan_cho_khi_roi_du_dieu_kien(self):
		"""Kết luận của lần tra lại dựa trên thông tin cũ: không được duyệt sau khi đã sửa."""
		item = self._du_dieu_kien()
		ket_qua = self._ket_qua_cho(item)
		item.tbyt_model = "M-2"
		item.save()
		self.assertEqual(self._quyet_dinh(ket_qua), QD_DA_HUY)

	# --- NCC mặc định ---

	def test_them_ncc_phu_khong_tinh(self):
		chinh, phu = make_supplier(f"{self.suffix} 1"), make_supplier(f"{self.suffix} 2")
		item = self._du_dieu_kien(supplier_items=[{"supplier": chinh, "is_default": 1}])
		item.append("supplier_items", {"supplier": phu})
		item.save()
		self.assertEqual(self._db(item), TT_DU_DIEU_KIEN)

		item.supplier_items[0].is_default = 0
		item.supplier_items[1].is_default = 1
		item.save()
		self.assertEqual((self._db(item), self._ma(item)[-1]), (TT_CHO_TRA, "T10"))

	def test_ncc_cu_chuyen_sang_bang_ncc_khong_tinh_la_sua(self):
		"""NCC mặc định còn ở Item Defaults được module mã vật tư chuyển sang Supplier Items khi lưu."""
		ncc = make_supplier(self.suffix)
		item = self._du_dieu_kien(item_defaults=[{"company": COMPANY}])
		frappe.db.set_value("Item Default", item.item_defaults[0].name, "default_supplier", ncc)
		item = frappe.get_doc("Item", item.name)
		item.description = "Mô tả mới"
		item.save()
		self.assertEqual([dong.supplier for dong in item.supplier_items if dong.is_default], [ncc])
		self.assertEqual(self._db(item), TT_DU_DIEU_KIEN)

	def test_ncc_lay_theo_nhom_hang_khong_tinh_la_sua(self):
		"""Mặt hàng chưa có Item Defaults: lần lưu tới ERPNext tự chép NCC mặc định của nhóm sang."""
		item = self._du_dieu_kien()
		frappe.db.delete("Item Default", {"parenttype": "Item", "parent": item.name})
		nhom = frappe.get_doc("Item Group", NHOM)
		nhom.set("item_group_defaults", [])
		ncc = make_supplier(self.suffix)
		nhom.append("item_group_defaults", {"company": COMPANY, "default_supplier": ncc})
		nhom.save()
		self.addCleanup(frappe.clear_document_cache, "Item Group", NHOM)

		item = frappe.get_doc("Item", item.name)
		item.description = "Mô tả mới"
		item.save()
		self.assertEqual([dong.supplier for dong in item.supplier_items if dong.is_default], [ncc])
		self.assertEqual(self._db(item), TT_DU_DIEU_KIEN)

	# --- Ghi, nhật ký ---

	def test_lich_su(self):
		item = self._tao(tbyt_lua_chon="Không", tbyt_ly_do="Giấy in")
		chuyen(item.name, "T04", TT_CHO_NCC, tu=(TT_CHUA_PHAN_LOAI,), ly_do="Là ống nghiệm", tac_vu="Thử")
		dong = frappe.get_all(
			"TBYT Status Log",
			{"mat_hang": item.name},
			["tu", "den", "ma_chuyen", "nguoi", "ly_do", "tac_vu", "thoi_diem"],
			order_by="creation",
		)
		self.assertEqual(
			[(d.tu or "", d.den, d.ma_chuyen, d.nguoi, d.ly_do, d.tac_vu) for d in dong],
			[
				("", TT_CHUA_PHAN_LOAI, "T01", "Administrator", "Giấy in", None),
				(TT_CHUA_PHAN_LOAI, TT_CHO_NCC, "T04", "Administrator", "Là ống nghiệm", "Thử"),
			],
		)
		self.assertTrue(all(d.thoi_diem for d in dong))

	def test_lich_su_khi_nhap_du_lieu(self):
		"""Đang nhập dữ liệu Frappe không điền giá trị mặc định của trường."""
		frappe.flags.in_import = True
		self.addCleanup(frappe.flags.update, {"in_import": False})
		item = self._tao(tbyt_lua_chon="Có")
		nguoi, luc = frappe.db.get_value("TBYT Status Log", {"mat_hang": item.name}, ["nguoi", "thoi_diem"])
		self.assertEqual(nguoi, "Administrator")
		self.assertTrue(luc)

	def test_chuyen_sai_trang_thai_goc(self):
		item = self._tao(tbyt_lua_chon="Có")
		self.assertRaises(frappe.ValidationError, chuyen, item.name, "T06", TT_DU_DIEU_KIEN, tu=(TT_CHO_TRA,))
		self.assertEqual((self._db(item), self._ma(item)), (TT_CHO_NCC, ["T04"]))

	def test_chuyen_ghi_ca_truong_kem_theo(self):
		item = self._du_dieu_kien()
		chuyen(item.name, "T11", TT_DU_DIEU_KIEN, tu=(TT_DU_DIEU_KIEN,), tbyt_can_duyet_lai=1)
		self.assertEqual(self._db(item, ["tbyt_can_duyet_lai", "la_thiet_bi_y_te"]), (1, 1))
		chuyen(item.name, "T02", TT_KHONG_PHAI, tu=(TT_DU_DIEU_KIEN,))
		self.assertEqual(self._db(item, ["tbyt_can_duyet_lai", "la_thiet_bi_y_te"]), (0, 0))

	def test_luu_lien_tiep_tu_cung_mot_form(self):
		item = self._du_dieu_kien()
		item.item_name = "Tên 2"
		item.save()
		self.assertEqual(item.tbyt_trang_thai, TT_CHO_TRA)
		self.assertEqual((item.is_purchase_item, item.is_sales_item), (0, 0))
		item.description = "Mô tả mới"
		item.save()
		self.assertEqual(self._db(item), TT_CHO_TRA)

	def test_form_mo_truoc_khi_chuyen_khong_ghi_de(self):
		tat_kiem_soat()  # cờ mua bán không đổi: riêng việc đổi trạng thái đã phải chặn được form cũ
		item = self._tao(tbyt_lua_chon="Không")
		cu = frappe.get_doc("Item", item.name)
		chuyen(item.name, "T02", TT_KHONG_PHAI, tu=(TT_CHUA_PHAN_LOAI,))
		cu.description = "Mô tả mới"
		self.assertRaises(frappe.TimestampMismatchError, cu.save)

	def test_sua_gia_tri_da_khai_thi_co_doi_theo(self):
		item = self._o(TT_KHONG_PHAI, tbyt_lua_chon="Không")
		item.tbyt_dung_de_ban = 0
		item.save()
		self.assertEqual(self._co(item), (1, 0))
		self.assertEqual((item.is_purchase_item, item.is_sales_item), (1, 0))

	def test_doi_ma_keo_theo_lich_su(self):
		item = self._tao(tbyt_lua_chon="Có")
		moi = f"{item.name}-MOI"
		rename_doc("Item", item.name, moi, force=True, show_alert=False)
		self.assertEqual(frappe.get_all("TBYT Status Log", {"mat_hang": moi}, pluck="ma_chuyen"), ["T04"])
		self.assertFalse(frappe.db.exists("TBYT Status Log", {"mat_hang": item.name}))

	def test_ma_doi_theo_quy_tac_ngay_luc_luu(self):
		"""Quy tắc sinh mã đổi mã ở cùng lần lưu: lịch sử và trạng thái theo mã mới."""
		use_naming_mode(self, RULE)
		ncc = make_supplier(self.suffix)
		item = new_item(
			make_group(next_group_code()),
			make_brand(f"B{self.suffix[:5]}"),
			[(ncc, f"N{self.suffix.upper()}")],
			tbyt_lua_chon="Có",
			so_luu_hanh=self.so,
		).insert()
		chuyen(item.name, "T06", TT_DU_DIEU_KIEN, tu=(TT_CHO_TRA,))
		item = frappe.get_doc("Item", item.name)
		ma_cu = item.name

		item.item_name = "Tên mới"
		item.supplier_items[0].supplier_part_no = f"P{self.suffix.upper()}"
		item.save()
		self.assertNotEqual(item.name, ma_cu)
		self.assertEqual(self._ma(item), ["T03", "T06", "T10"])
		self.assertFalse(frappe.db.exists("TBYT Status Log", {"mat_hang": ma_cu}))
		self.assertEqual((item.tbyt_trang_thai, item.is_sales_item), (TT_CHO_TRA, 0))
		self.assertEqual((self._db(item), self._co(item)), (TT_CHO_TRA, (0, 0)))
		item.description = "Mô tả mới"
		item.save()


class TestMaHang(KhungTrangThai):
	"""Mã hãng mặc định sửa ở Item Manufacturer: ERPNext ghi thẳng DB, không lưu Item."""

	def setUp(self):
		super().setUp()
		self.hang = make_manufacturer(f"_Test Hang {self.suffix}")

	def _ma_hang(self, item, ma="PN-1", is_default=1):
		return frappe.get_doc(
			{
				"doctype": "Item Manufacturer",
				"item_code": item.name,
				"manufacturer": self.hang,
				"manufacturer_part_no": ma,
				"is_default": is_default,
			}
		).insert()

	def _co_ma_hang(self, trang_thai=TT_DU_DIEU_KIEN, **truong):
		"""(mặt hàng ở `trang_thai` đã có mã hãng mặc định PN-1, dòng Item Manufacturer của nó)"""
		item = self._tao(**{"tbyt_lua_chon": "Có", "so_luu_hanh": self.so, **truong})
		dong = self._ma_hang(item)
		chuyen(item.name, "T00", trang_thai, tu=(self._db(item),))
		return item, dong

	def _kiem_t10(self, item):
		self.assertEqual((self._db(item), self._co(item)), (TT_CHO_TRA, (0, 0)))
		self.assertEqual(self._ma(item)[-1], "T10")
		self.assertEqual(self._ma(item).count("T10"), 1)

	def test_sua_ma(self):
		item, dong = self._co_ma_hang()
		ket_qua = self._ket_qua_cho(item)
		dong.manufacturer_part_no = "PN-2"
		dong.save()
		self.assertEqual(self._db(item, "default_manufacturer_part_no"), "PN-2")
		self._kiem_t10(item)
		self.assertEqual(self._quyet_dinh(ket_qua), QD_DA_HUY)

	def test_them_dong_mac_dinh_moi(self):
		item, _dong = self._co_ma_hang()
		self._ma_hang(item, "PN-2")
		self._kiem_t10(item)

	def test_bo_mac_dinh(self):
		item, dong = self._co_ma_hang()
		dong.is_default = 0
		dong.save()
		self.assertFalse(self._db(item, "default_manufacturer_part_no"))
		self._kiem_t10(item)

	def test_chuyen_dong_sang_mat_hang_khac(self):
		item, dong = self._co_ma_hang()
		khac = self._du_dieu_kien()
		dong.item_code = khac.name
		dong.save()
		self._kiem_t10(item)
		self._kiem_t10(khac)

	def test_xoa(self):
		item, dong = self._co_ma_hang()
		dong.delete()
		self._kiem_t10(item)

	def test_khong_phai_tbyt(self):
		item, dong = self._co_ma_hang(TT_KHONG_PHAI, tbyt_lua_chon="Không", so_luu_hanh=None)
		dong.manufacturer_part_no = "PN-2"
		dong.save()
		self.assertEqual((self._db(item), self._ma(item)[-1]), (TT_CHUA_PHAN_LOAI, "T14"))

	def test_ma_khong_doi_thi_khong_chuyen(self):
		item, dong = self._co_ma_hang()
		dong.save()
		dong.manufacturer = make_manufacturer(f"_Test Hang 2 {self.suffix}")
		dong.save()
		phu = self._ma_hang(item, "PN-PHU", is_default=0)
		phu.manufacturer_part_no = "PN-PHU-2"
		phu.save()
		phu.delete()
		self.assertEqual((self._db(item), self._co(item)), (TT_DU_DIEU_KIEN, (1, 1)))


class TestGopMa(KhungTrangThai):
	def setUp(self):
		super().setUp()
		self.cu = self._o(TT_CHUA_PHAN_LOAI, tbyt_lua_chon="Có", so_luu_hanh=self.so)
		self.dich = self._o(TT_CHUA_PHAN_LOAI, tbyt_lua_chon="Có", so_luu_hanh=self.so)

	def _co_tay(self, item, hanh_dong, co="bán", han=None):
		frappe.get_doc(
			{
				"doctype": "TBYT Manual Flag",
				"mat_hang": item.name,
				"co": co,
				"hanh_dong": hanh_dong,
				"ly_do": "Thử",
				"ngay_het_han": han or add_days(today(), 30),
			}
		).insert(ignore_permissions=True)

	def _gop(self):
		rename_doc("Item", self.cu.name, self.dich.name, merge=True, force=True, show_alert=False)

	def test_con_co_tay_thi_khong_gop(self):
		dat_nguoi_duyet("Administrator")  # người duyệt cũng phải bỏ cờ trước
		for ben in ("cu", "dich"):
			for hanh_dong, co in (("Bật", "bán"), ("Tắt", "mua")):
				with self.subTest(ben=ben, hanh_dong=hanh_dong):
					item = getattr(self, ben)
					self._co_tay(item, hanh_dong, co)
					with self.assertRaisesRegex(frappe.ValidationError, item.name):
						self._gop()
					self._co_tay(item, "Bỏ", co)
		self.assertTrue(frappe.db.exists("Item", self.cu.name))

	def test_bo_o_ma_cu_khong_go_duoc_tat_o_ma_dich(self):
		self._co_tay(self.dich, "Tắt")
		self._co_tay(self.cu, "Bỏ")
		self.assertRaises(frappe.ValidationError, self._gop)

	def test_co_tay_het_hieu_luc_thi_gop_duoc(self):
		self._co_tay(self.dich, "Tắt", han=add_days(today(), -1))
		self._co_tay(self.cu, "Bật")
		self._co_tay(self.cu, "Bỏ")
		self._gop()
		self.assertFalse(frappe.db.exists("Item", self.cu.name))
		self.assertEqual(self._co(self.dich), (0, 0))

	def test_gop_theo_trang_thai_cua_ma_dich(self):
		chuyen(self.cu.name, "T00", TT_DU_DIEU_KIEN, tu=(TT_CHUA_PHAN_LOAI,))
		# Cờ của mã đích đang lệch với trạng thái: gộp xong phải đúng.
		frappe.db.set_value("Item", self.dich.name, "is_sales_item", 1)
		self._gop()
		self.assertEqual((self._db(self.dich), self._co(self.dich)), (TT_CHUA_PHAN_LOAI, (0, 0)))

	def test_gop_huy_ket_luan_cho_cua_ma_cu(self):
		cua_cu, cua_dich = self._ket_qua_cho(self.cu), self._ket_qua_cho(self.dich)
		self._gop()
		self.assertEqual(self._quyet_dinh(cua_cu), QD_DA_HUY)
		self.assertFalse(self._quyet_dinh(cua_dich))

	def test_doi_ma_khong_gop_thi_co_tay_di_theo(self):
		self._co_tay(self.cu, "Bật")
		moi = f"{self.cu.name}-MOI"
		rename_doc("Item", self.cu.name, moi, force=True, show_alert=False)
		self.assertTrue(frappe.db.exists("TBYT Manual Flag", {"mat_hang": moi}))


class TestBienThe(FrappeTestCase):
	"""ERPNext chép cờ mua bán của hàng mẫu sang biến thể rồi lưu biến thể."""

	def setUp(self):
		self.addCleanup(tra_cai_dat, chup_cai_dat())
		self.suffix = frappe.generate_hash(length=6)
		make_item_group(NHOM, la_tbyt=0)
		dat_nguoi_duyet()
		bat_kiem_soat()
		co_san = set(frappe.get_all("Variant Field", pluck="field_name"))
		cai_dat = frappe.get_doc("Item Variant Settings")
		for truong in ("is_purchase_item", "is_sales_item"):
			if truong not in co_san:
				cai_dat.append("fields", {"field_name": truong})
		cai_dat.do_not_update_variants = 0
		cai_dat.save()
		self.thuoc_tinh = (
			frappe.get_doc(
				{
					"doctype": "Item Attribute",
					"attribute_name": f"_Test TBYT Co {self.suffix}",
					"item_attribute_values": [{"attribute_value": "Nho", "abbr": "N"}],
				}
			)
			.insert()
			.name
		)
		self.mau = frappe.get_doc(
			{
				"doctype": "Item",
				"item_code": f"_TEST-TBYT-MAU-{self.suffix}",
				"item_group": NHOM,
				"stock_uom": "Nos",
				"is_stock_item": 0,
				"has_variants": 1,
				"tbyt_lua_chon": "Chưa rõ",
				"attributes": [{"attribute": self.thuoc_tinh}],
			}
		).insert()

	def _bien_the(self):
		from erpnext.controllers.item_variant import create_variant

		return create_variant(self.mau.name, {self.thuoc_tinh: "Nho"})

	def test_bien_the_moi_theo_gia_tri_da_khai_cua_mau(self):
		self.assertEqual(self.mau.is_purchase_item, 0)
		item = self._bien_the().insert()
		self.assertEqual((item.tbyt_dung_de_mua, item.tbyt_dung_de_ban), (1, 1))

	def test_luu_mau_khong_vuong_co_cua_bien_the(self):
		item = self._bien_the().insert()
		chuyen(item.name, "T02", TT_KHONG_PHAI, tu=(TT_CHUA_PHAN_LOAI,))
		self.mau.description = "Mô tả mới"
		self.mau.save()
		self.assertEqual(
			frappe.db.get_value("Item", item.name, ["tbyt_trang_thai", "is_purchase_item", "is_sales_item"]),
			(TT_KHONG_PHAI, 1, 1),
		)


class TestLamRieng(FrappeTestCase):
	def test_error_log_khong_co_bien_cuc_bo(self):
		def hong(bi_mat):
			raise ValueError("hỏng")

		tieu_de = f"TBYT: thử {frappe.generate_hash(length=8)}"
		self.assertIs(lam_rieng(tieu_de, hong, "-".join(("so", "bi", "mat"))), False)
		loi = frappe.db.get_value("Error Log", {"method": tieu_de}, "error")
		self.assertIn("ValueError: hỏng", loi)
		self.assertNotIn("so-bi-mat", loi)

	def test_het_gio_tac_vu_thi_nem_tiep(self):
		def het_gio():
			raise JobTimeoutException

		self.assertRaises(JobTimeoutException, lam_rieng, "TBYT: thử hết giờ", het_gio)


class TestHaiNguoiCungLuc(FrappeTestCase):
	def test_nguoi_sau_nhan_thong_bao_ro(self):
		"""Trạng thái đổi ở phiên khác sau khi phiên này đã đọc: báo mở lại, không ghi đè."""
		item = frappe.get_doc(
			{
				"doctype": "Item",
				"item_code": f"_TEST-TBYT-KHOA-{frappe.generate_hash(length=6)}",
				"item_group": make_item_group(NHOM, la_tbyt=0),
				"stock_uom": "Nos",
				"is_stock_item": 0,
				"tbyt_lua_chon": "Chưa rõ",
			}
		).insert()
		chinh = frappe.local.db
		self.addCleanup(self._don, item.name)
		self.addCleanup(setattr, frappe.local, "db", chinh)
		frappe.db.commit()  # phiên kia phải thấy mặt hàng

		self.assertEqual(frappe.db.get_value("Item", item.name, "tbyt_trang_thai"), TT_CHUA_PHAN_LOAI)
		with self.secondary_connection():
			chuyen(item.name, "T02", TT_KHONG_PHAI, tu=(TT_CHUA_PHAN_LOAI,))
			frappe.db.commit()
		# `secondary_connection` lần đầu dùng không trả lại kết nối chính khi thoát.
		frappe.local.db = chinh

		with self.assertRaisesRegex(PhienKhacVuaDoi, "reload"):
			chuyen(item.name, "T04", TT_CHO_NCC, tu=(TT_CHUA_PHAN_LOAI,))
		frappe.db.rollback()
		self.assertEqual(frappe.db.get_value("Item", item.name, "tbyt_trang_thai"), TT_KHONG_PHAI)

	def _don(self, item_code):
		frappe.db.rollback()
		frappe.db.delete("TBYT Status Log", {"mat_hang": item_code})
		frappe.delete_doc("Item", item_code, force=True)
		frappe.db.commit()
