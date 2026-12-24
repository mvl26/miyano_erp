# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Dữ liệu nền của kiểm soát số lưu hành: bản ghi chỉ thêm, người duyệt, trường Item."""

import json
import os

import frappe
from frappe.tests.utils import FrappeTestCase

from miyano_erp.tbyt import cai_dat, constants, setup
from miyano_erp.tbyt.tests.test_item_fields import make_item
from miyano_erp.tbyt.tests.tien_ich import (
	bat_kiem_soat,
	chup_cai_dat,
	dat_nguoi_duyet,
	dat_trang_thai,
	tao_nguoi,
	tat_kiem_soat,
	tra_cai_dat,
)

CHI_THEM = (
	"TBYT Classification",
	"TBYT VIMDA Check",
	"TBYT Manual Flag",
	"TBYT Status Log",
	"TBYT Alert Log",
	"TBYT Receipt Check",
)


def tao_log(item_code):
	return frappe.get_doc(
		{
			"doctype": "TBYT Status Log",
			"mat_hang": item_code,
			"den": constants.TT_CHUA_PHAN_LOAI,
			"ma_chuyen": "T01",
		}
	).insert(ignore_permissions=True)


def tao_ket_qua(item_code):
	return frappe.get_doc(
		{"doctype": "TBYT VIMDA Check", "mat_hang": item_code, "ket_luan": constants.KL_KHOP}
	).insert(ignore_permissions=True)


class TestDuLieuNen(FrappeTestCase):
	def setUp(self):
		self.addCleanup(tra_cai_dat, chup_cai_dat())
		self.suffix = frappe.generate_hash(length=6)
		self.item = make_item(f"_TEST-TBYT-NEN-{self.suffix}").name

	# --- Bản ghi chỉ thêm ---

	def test_ban_ghi_chi_them_khong_sua_khong_xoa_ke_ca_administrator(self):
		log = tao_log(self.item)
		log.ly_do = "khác"
		self.assertRaises(frappe.PermissionError, log.save, ignore_permissions=True)
		self.assertRaises(frappe.PermissionError, frappe.delete_doc, "TBYT Status Log", log.name, force=True)
		self.assertFalse(frappe.db.get_value("TBYT Status Log", log.name, "ly_do"))

	def test_khong_huy_duoc_ban_ghi_da_submit(self):
		"""DocType không cho submit, nhưng Administrator vẫn tạo được bản ghi mang docstatus = 1."""
		log = frappe.get_doc(
			{
				"doctype": "TBYT Status Log",
				"mat_hang": self.item,
				"den": constants.TT_CHUA_PHAN_LOAI,
				"docstatus": 1,
			}
		).insert(ignore_permissions=True)
		self.assertRaises(frappe.PermissionError, log.cancel)
		self.assertEqual(frappe.db.get_value("TBYT Status Log", log.name, "docstatus"), 1)

	def test_cac_doctype_chi_them_dung_lop_goc_va_khong_ai_co_quyen_ghi(self):
		from miyano_erp.tbyt.chi_them import ChiThem

		for doctype in CHI_THEM:
			with self.subTest(doctype=doctype):
				self.assertTrue(issubclass(frappe.get_doc({"doctype": doctype}).__class__, ChiThem))
				quyen = frappe.get_all(
					"DocPerm", {"parent": doctype}, ["role", "read", "write", "create", "delete"]
				)
				self.assertEqual({q.role for q in quyen}, {"Item Manager", "System Manager"})
				for q in quyen:
					self.assertEqual((q.read, q.write, q.create, q["delete"]), (1, 0, 0, 0))

	def test_nguoi_va_thoi_diem_tu_dien(self):
		log = tao_log(self.item)
		self.assertEqual(log.nguoi, frappe.session.user)
		self.assertTrue(log.thoi_diem)

	def test_phan_duyet_ghi_dung_mot_lan(self):
		kq = tao_ket_qua(self.item)
		self.assertFalse(kq.quyet_dinh)
		kq.ghi_quyet_dinh(quyet_dinh="Đồng ý", nguoi_duyet="Administrator")
		self.assertRaises(frappe.PermissionError, kq.ghi_quyet_dinh, quyet_dinh="Không đồng ý")
		self.assertRaises(frappe.PermissionError, kq.ghi_quyet_dinh, ket_luan="Khớp")
		self.assertEqual(
			frappe.db.get_value("TBYT VIMDA Check", kq.name, ["quyet_dinh", "nguoi_duyet"]),
			("Đồng ý", "Administrator"),
		)

	def test_ghi_phan_duyet_phai_co_quyet_dinh_hop_le(self):
		"""Ghi riêng lý do sẽ để ngỏ quyết định, lần sau lại ghi đè được phần duyệt."""
		kq = tao_ket_qua(self.item)
		self.assertRaises(frappe.ValidationError, kq.ghi_quyet_dinh, ly_do_duyet="x")
		self.assertRaises(frappe.ValidationError, kq.ghi_quyet_dinh, quyet_dinh="Tạm được")
		self.assertFalse(frappe.db.get_value("TBYT VIMDA Check", kq.name, "ly_do_duyet"))

	def test_ban_nap_tu_truoc_khong_ghi_de_quyet_dinh(self):
		"""Hai người cùng mở một kết luận: người bấm sau bị từ chối dù bản trên tay còn trống."""
		kq = tao_ket_qua(self.item)
		ban_cu = frappe.get_doc("TBYT VIMDA Check", kq.name)
		kq.ghi_quyet_dinh(quyet_dinh="Đồng ý")
		self.assertRaises(frappe.PermissionError, ban_cu.ghi_quyet_dinh, quyet_dinh="Không đồng ý")

	def test_doctype_khong_co_phan_duyet_thi_khong_ghi_duoc_gi(self):
		self.assertRaises(frappe.PermissionError, tao_log(self.item).ghi_quyet_dinh, ly_do="x")

	def test_mat_hang_co_lich_su_van_xoa_duoc(self):
		tao_log(self.item)
		tao_ket_qua(self.item)
		frappe.delete_doc("Item", self.item)
		self.assertFalse(frappe.db.exists("Item", self.item))

	# --- Cài đặt, người duyệt ---

	def test_nguoi_duyet_can_ca_vai_tro_va_ten(self):
		chi_vai_tro = tao_nguoi(f"tbyt-vt-{self.suffix}@example.com", "Item Manager")
		chi_ten = tao_nguoi(f"tbyt-ten-{self.suffix}@example.com", "Stock User")
		ca_hai = tao_nguoi(f"tbyt-ch-{self.suffix}@example.com", "Item Manager")
		dat_nguoi_duyet(chi_ten, ca_hai)

		self.assertFalse(cai_dat.la_nguoi_duyet(chi_vai_tro))
		self.assertFalse(cai_dat.la_nguoi_duyet(chi_ten))
		self.assertTrue(cai_dat.la_nguoi_duyet(ca_hai))
		self.assertFalse(cai_dat.la_nguoi_duyet("Administrator"))
		self.assertRaises(frappe.PermissionError, cai_dat.kiem_nguoi_duyet)

		dat_nguoi_duyet("Administrator")
		self.assertTrue(cai_dat.la_nguoi_duyet())
		cai_dat.kiem_nguoi_duyet()

	def test_bat_tat_kiem_soat(self):
		bat_kiem_soat()
		self.assertIs(cai_dat.dang_kiem_soat(), True)
		tat_kiem_soat()
		self.assertIs(cai_dat.dang_kiem_soat(), False)

	def test_chi_system_manager_sua_cai_dat(self):
		quyen = frappe.get_all("DocPerm", {"parent": "TBYT Settings", "write": 1}, pluck="role")
		self.assertEqual(quyen, ["System Manager"])
		self.assertEqual(frappe.get_meta("TBYT Settings").track_changes, 1)

	# --- Trường Item ---

	def test_hang_cu_nhan_chua_phan_loai(self):
		self.assertEqual(frappe.get_meta("Item").get_field("tbyt_trang_thai").default, "Chưa phân loại")
		# Hàng có trước khi thêm cột: giá trị mặc định của cột điền thay, không cần patch. Dựng bằng
		# dòng ghi thẳng không nêu cột đó, vì hàng tạo qua Document luôn có trạng thái.
		ma = f"_TEST-TBYT-CU-{self.suffix}"
		frappe.db.sql("insert into `tabItem` (name, item_code) values (%s, %s)", (ma, ma))
		self.assertEqual(frappe.db.get_value("Item", ma, "tbyt_trang_thai"), "Chưa phân loại")

	def test_nhan_ban_khong_mang_trang_thai_theo(self):
		dat_trang_thai(self.item, constants.TT_DU_DIEU_KIEN)
		goc = frappe.get_doc("Item", self.item)
		goc.update({"tbyt_lua_chon": constants.CHON_CO, "tbyt_dung_de_ban": 0, "is_sales_item": 0})
		ban_sao = frappe.copy_doc(goc, ignore_no_copy=False)
		self.assertFalse(ban_sao.tbyt_lua_chon)
		self.assertNotEqual(ban_sao.tbyt_trang_thai, constants.TT_DU_DIEU_KIEN)
		self.assertEqual(ban_sao.tbyt_dung_de_ban, 0)
		for truong in ("la_thiet_bi_y_te", "is_purchase_item", "is_sales_item"):
			self.assertEqual(frappe.get_meta("Item").get_field(truong).no_copy, 1, truong)

	def test_truong_cu_tren_site_theo_dung_item_json(self):
		"""Frappe v16 không cập nhật Custom Field `is_system_generated` đã có: app phải tự làm."""
		la_tbyt = "Item-la_thiet_bi_y_te"
		so = "Item-so_luu_hanh"
		frappe.db.set_value("Custom Field", la_tbyt, {"read_only": 0, "no_copy": 0, "description": "cũ"})
		frappe.db.set_value("Custom Field", so, "mandatory_depends_on", "eval:doc.la_thiet_bi_y_te")

		setup.dong_bo_truong("Item")

		self.assertEqual(
			frappe.db.get_value("Custom Field", la_tbyt, ["read_only", "no_copy", "description"]),
			(1, 1, ""),
		)
		self.assertFalse(frappe.db.get_value("Custom Field", so, "mandatory_depends_on"))
		self.assertEqual(
			frappe.db.get_value("Custom Field", so, "depends_on"), 'eval:doc.tbyt_lua_chon!="Không"'
		)
		self.assertEqual(setup.dong_bo_truong("Item"), [], "Chạy lại phải không còn gì để sửa")

		nhan = "Supplier-tbyt_so_cbmb"
		frappe.db.set_value("Custom Field", nhan, "label", "cũ")
		self.assertEqual(setup.dong_bo_truong("Supplier"), ["tbyt_so_cbmb"])
		self.assertEqual(setup.dong_bo_truong("Company"), [])

	def test_lua_chon_trong_json_khop_hang(self):
		def chon(doctype, truong):
			return tuple((frappe.get_meta(doctype).get_field(truong).options or "").split("\n"))

		self.assertEqual(chon("Item", "tbyt_trang_thai"), constants.CAC_TRANG_THAI)
		self.assertEqual(chon("Item", "tbyt_lua_chon"), ("", *constants.CAC_LUA_CHON))
		self.assertEqual(chon("Item", "tbyt_nhom"), ("", *constants.CAC_NHOM))
		self.assertEqual(chon("TBYT Classification", "ket_luan"), ("", *constants.CAC_KET_LUAN_PHAN_LOAI))
		self.assertEqual(chon("TBYT Classification", "nhom"), ("", *constants.CAC_NHOM))
		self.assertEqual(chon("TBYT VIMDA Check", "ket_luan"), ("", *constants.CAC_KET_LUAN_TRA))
		self.assertEqual(chon("TBYT VIMDA Check", "quyet_dinh"), ("", *constants.CAC_QUYET_DINH))
		self.assertEqual(chon("TBYT Manual Flag", "truong_hop"), ("", *constants.CAC_TRUONG_HOP_CO_TAY))
		for truong in ("tu", "den"):
			self.assertEqual(chon("TBYT Status Log", truong), ("", *constants.CAC_TRANG_THAI))
		self.assertEqual(chon("TBYT Alert Log", "trang_thai"), ("", *constants.CAC_TRANG_THAI))

	def test_property_setter_nam_trong_item_json(self):
		"""Cài mới bằng install-app không chạy patch: Frappe gieo từ chính file này."""
		with open(os.path.join(frappe.get_module_path("TBYT"), "custom", "item.json")) as f:
			du_lieu = json.load(f)
		self.assertEqual(
			{(p["field_name"], p["property"], p["value"]) for p in du_lieu["property_setters"]},
			{("is_purchase_item", "no_copy", "1"), ("is_sales_item", "no_copy", "1")},
		)
