# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Người duyệt phân loại mặt hàng và mở lại phân loại (FR-03)."""

import json

import frappe
from frappe.tests.utils import FrappeTestCase

from miyano_erp.tbyt.constants import (
	KL_KHOP,
	NHOM_IVD,
	NHOM_PHU_KIEN,
	NHOM_RUO,
	NHOM_THUONG,
	PL_CAN_THEM,
	PL_KHONG_PHAI,
	PL_TBYT,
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
)
from miyano_erp.tbyt.duyet import mo_lai_phan_loai, phan_loai
from miyano_erp.tbyt.tests.test_item_fields import make_item_group
from miyano_erp.tbyt.tests.tien_ich import (
	bat_kiem_soat,
	chup_cai_dat,
	dat_nguoi_duyet,
	tao_nguoi,
	tra_cai_dat,
)
from miyano_erp.tbyt.trang_thai import PhienKhacVuaDoi, chuyen

NHOM = "_Test Nhom Thuong"
QUAN_LY = "tbyt-quan-ly@example.com"


def tao_mat_hang(**truong):
	return frappe.get_doc(
		{
			"doctype": "Item",
			"item_code": f"_TEST-TBYT-PL-{frappe.generate_hash(length=8)}",
			"item_name": "Mặt hàng thử",
			"item_group": make_item_group(NHOM, la_tbyt=0),
			"stock_uom": "Nos",
			"is_stock_item": 0,
			"tbyt_lua_chon": "Chưa rõ",
			**truong,
		}
	).insert()


def trang_thai(item_code):
	return frappe.db.get_value("Item", item_code, "tbyt_trang_thai")


def co(item_code):
	return frappe.db.get_value("Item", item_code, ["is_purchase_item", "is_sales_item"])


def cac_ket_luan(item_code):
	"""Các bản ghi có kết luận, từ cũ tới mới."""
	return _ban_ghi(item_code, "is", "set")


def cac_lua_chon(item_code):
	"""Các bản ghi chỉ là lựa chọn của người tạo, từ cũ tới mới."""
	return _ban_ghi(item_code, "is", "not set")


def _ban_ghi(item_code, *ket_luan):
	return frappe.get_all(
		"TBYT Classification",
		{"mat_hang": item_code, "ket_luan": ket_luan},
		["lua_chon", "ket_luan", "nhom", "loai", "may_chu", "nguoi", "thoi_diem", "ly_do", "cau_hoi"],
		order_by="creation",
	)


def ma_chuyen(item_code):
	return frappe.get_all("TBYT Status Log", {"mat_hang": item_code}, pluck="ma_chuyen", order_by="creation")


class TestDuyetPhanLoai(FrappeTestCase):
	def setUp(self):
		self.addCleanup(frappe.set_user, "Administrator")
		self.addCleanup(tra_cai_dat, chup_cai_dat())
		bat_kiem_soat()
		dat_nguoi_duyet()
		self.item = tao_mat_hang(tbyt_lua_chon="Không").name
		dat_nguoi_duyet("Administrator")

	# --- Kết luận ---

	def test_khong_phai_tbyt(self):
		"""TC-07, 62."""
		for thieu in ("", "  "):
			self.assertRaises(frappe.ValidationError, phan_loai, self.item, PL_KHONG_PHAI, thieu)
		self.assertEqual((trang_thai(self.item), cac_ket_luan(self.item)), (TT_CHUA_PHAN_LOAI, []))

		self.assertEqual(phan_loai(self.item, PL_KHONG_PHAI, " dung môi "), {"xong": [self.item], "loi": []})
		self.assertEqual((trang_thai(self.item), co(self.item)), (TT_KHONG_PHAI, (1, 1)))
		(ban_ghi,) = cac_ket_luan(self.item)
		self.assertEqual(
			(ban_ghi.ket_luan, ban_ghi.ly_do, ban_ghi.nguoi), (PL_KHONG_PHAI, "dung môi", "Administrator")
		)
		self.assertTrue(ban_ghi.thoi_diem)
		self.assertEqual(ma_chuyen(self.item), ["T01", "T02"])

	def test_tbyt_theo_so(self):
		so = make_authorization(so_luu_hanh=f"_TEST-SLH-PL-{frappe.generate_hash(length=6)}", phan_loai="C")
		co_so = tao_mat_hang(so_luu_hanh=so.name).name
		phan_loai([self.item, co_so], PL_TBYT, "ống nghiệm", nhom=NHOM_IVD, loai="B")
		self.assertEqual((trang_thai(self.item), ma_chuyen(self.item)), (TT_CHO_NCC, ["T01", "T04"]))
		self.assertEqual((trang_thai(co_so), ma_chuyen(co_so)), (TT_CHO_TRA, ["T01", "T03"]))
		self.assertEqual(frappe.db.get_value("Item", co_so, ["tbyt_nhom", "la_thiet_bi_y_te"]), (NHOM_IVD, 1))
		self.assertEqual(co(co_so), (0, 0))
		(ban_ghi,) = cac_ket_luan(co_so)
		self.assertEqual((ban_ghi.nhom, ban_ghi.loai), (NHOM_IVD, "B"))

	def test_ket_luan_khac_nguoi_tao(self):
		"""TC-08."""
		phan_loai(self.item, PL_TBYT, "khẩu trang y tế", nhom=NHOM_THUONG)
		self.assertEqual((trang_thai(self.item), co(self.item)), (TT_CHO_NCC, (0, 0)))
		self.assertEqual([d.lua_chon for d in cac_lua_chon(self.item)], ["Không"])

		chua_ro = tao_mat_hang().name
		self.assertRaises(frappe.ValidationError, phan_loai, chua_ro, PL_CAN_THEM, "chưa đủ")
		phan_loai(chua_ro, PL_CAN_THEM, "chưa đủ", cau_hoi="Có dùng cho mẫu người không?")
		self.assertEqual((trang_thai(chua_ro), ma_chuyen(chua_ro)), (TT_CHUA_PHAN_LOAI, ["T01", "T05"]))
		(ban_ghi,) = cac_ket_luan(chua_ro)
		self.assertEqual(ban_ghi.cau_hoi, "Có dùng cho mẫu người không?")

		phan_loai(chua_ro, PL_KHONG_PHAI, "NCC trả lời: không")
		self.assertEqual(trang_thai(chua_ro), TT_KHONG_PHAI)
		self.assertEqual([d.ket_luan for d in cac_ket_luan(chua_ro)], [PL_CAN_THEM, PL_KHONG_PHAI])

	def test_ruo_va_phu_kien(self):
		"""TC-05."""
		phan_loai(self.item, PL_KHONG_PHAI, "ghi RUO", nhom=NHOM_RUO)
		truong = ["tbyt_trang_thai", "tbyt_ruo", "tbyt_nhom"]
		self.assertEqual(frappe.db.get_value("Item", self.item, truong), (TT_KHONG_PHAI, 1, NHOM_RUO))

		chi_co = tao_mat_hang().name
		phan_loai(chi_co, PL_KHONG_PHAI, "ghi RUO", ruo=1)
		self.assertEqual(frappe.db.get_value("Item", chi_co, truong), (TT_KHONG_PHAI, 1, NHOM_RUO))
		self.assertEqual(cac_ket_luan(chi_co)[0].nhom, NHOM_RUO)

		cam_bien, may = tao_mat_hang().name, tao_mat_hang().name
		self.assertRaises(
			frappe.ValidationError, phan_loai, cam_bien, PL_TBYT, "phụ kiện", nhom=NHOM_PHU_KIEN
		)
		phan_loai(cam_bien, PL_TBYT, "phụ kiện", nhom=NHOM_PHU_KIEN, may_chu=may)
		self.assertEqual(
			frappe.db.get_value("Item", cam_bien, ["tbyt_trang_thai", "tbyt_nhom", "tbyt_may_chu"]),
			(TT_CHO_NCC, NHOM_PHU_KIEN, may),
		)
		self.assertEqual(cac_ket_luan(cam_bien)[0].may_chu, may)

	def test_hang_hoa_thong_thuong(self):
		"""FR-03 điểm 5: chỉ TBYT loại B, C, D."""
		phan_loai(self.item, PL_TBYT, "Điều 42", nhom=NHOM_THUONG, loai="B", hang_hoa_thong_thuong=1)
		self.assertEqual(frappe.db.get_value("Item", self.item, "tbyt_hang_hoa_thong_thuong"), 1)

	def test_du_lieu_khong_hop_le(self):
		for ten, doi_so in {
			"kết luận lạ": {"ket_luan": "Gì đó"},
			"kết luận trống": {"ket_luan": ""},
			"TBYT thiếu nhóm": {"ket_luan": PL_TBYT},
			"nhóm lạ": {"ket_luan": PL_TBYT, "nhom": "Gì đó"},
			"TBYT nhóm RUO": {"ket_luan": PL_TBYT, "nhom": NHOM_RUO},
			"TBYT bật RUO": {"ket_luan": PL_TBYT, "nhom": NHOM_IVD, "ruo": 1},
			"cần thêm, nhóm RUO": {"ket_luan": PL_CAN_THEM, "cau_hoi": "?", "nhom": NHOM_RUO},
			"không phải, nhóm IVD": {"ket_luan": PL_KHONG_PHAI, "nhom": NHOM_IVD},
			"loại lạ": {"ket_luan": PL_TBYT, "nhom": NHOM_IVD, "loai": "E"},
			"máy chủ không có": {"ket_luan": PL_TBYT, "nhom": NHOM_PHU_KIEN, "may_chu": "KHONG-CO"},
			"hàng thông thường loại A": {
				"ket_luan": PL_TBYT,
				"nhom": NHOM_THUONG,
				"loai": "A",
				"hang_hoa_thong_thuong": 1,
			},
			"hàng thông thường không TBYT": {"ket_luan": PL_KHONG_PHAI, "hang_hoa_thong_thuong": 1},
			"không có mặt hàng": {"ket_luan": PL_KHONG_PHAI, "mat_hang": []},
		}.items():
			with self.subTest(ten):
				self.assertRaises(
					frappe.ValidationError, phan_loai, **{"mat_hang": self.item, "ly_do": "x", **doi_so}
				)
		self.assertEqual((trang_thai(self.item), cac_ket_luan(self.item)), (TT_CHUA_PHAN_LOAI, []))

	# --- Nhiều mặt hàng ---

	def test_nhieu_mat_hang(self):
		"""TC-07."""
		da_xong = self.item
		phan_loai(da_xong, PL_KHONG_PHAI, "giấy in")
		con_lai = [tao_mat_hang().name for _i in range(4)]
		so_thong_bao = len(frappe.local.message_log)

		ket_qua = phan_loai(
			json.dumps([con_lai[0], da_xong, "KHONG-CO", *con_lai[1:], con_lai[0]]), PL_KHONG_PHAI, "hoá chất"
		)
		self.assertEqual(ket_qua["xong"], con_lai)
		self.assertEqual([d["mat_hang"] for d in ket_qua["loi"]], [da_xong, "KHONG-CO"])
		self.assertIn(da_xong, ket_qua["loi"][0]["ly_do"])
		# Lỗi đã nằm trong kết quả, không bật thêm hộp thoại.
		self.assertEqual(len(frappe.local.message_log), so_thong_bao)
		for ten in con_lai:
			self.assertEqual((trang_thai(ten), len(cac_ket_luan(ten))), (TT_KHONG_PHAI, 1))
		self.assertEqual(len(cac_ket_luan(da_xong)), 1)

	def test_may_chu_la_chinh_no(self):
		may, phu_kien = tao_mat_hang().name, tao_mat_hang().name
		ket_qua = phan_loai([may, phu_kien], PL_TBYT, "phụ kiện", nhom=NHOM_PHU_KIEN, may_chu=may)
		self.assertEqual((ket_qua["xong"], ket_qua["loi"][0]["mat_hang"]), ([phu_kien], may))
		self.assertEqual((trang_thai(may), cac_ket_luan(may)), (TT_CHUA_PHAN_LOAI, []))

	def test_may_chu_viet_khac_hoa_thuong(self):
		may, phu_kien = tao_mat_hang().name, tao_mat_hang().name
		ket_qua = phan_loai(
			[may, phu_kien], PL_TBYT, "phụ kiện", nhom=NHOM_PHU_KIEN, may_chu=f" {may.lower()} "
		)
		self.assertEqual((ket_qua["xong"], [d["mat_hang"] for d in ket_qua["loi"]]), ([phu_kien], [may]))
		self.assertEqual(frappe.db.get_value("Item", phu_kien, "tbyt_may_chu"), may)
		self.assertEqual(cac_ket_luan(phu_kien)[0].may_chu, may)
		ket_qua = phan_loai(may.lower(), PL_TBYT, "phụ kiện", nhom=NHOM_PHU_KIEN, may_chu=may)
		self.assertEqual(ket_qua["xong"], [])

	def test_may_chu_khong_phai_tbyt(self):
		may = tao_mat_hang().name
		phan_loai(may, PL_KHONG_PHAI, "máy in")
		self.assertRaises(
			frappe.ValidationError,
			phan_loai,
			self.item,
			PL_TBYT,
			"phụ kiện",
			nhom=NHOM_PHU_KIEN,
			may_chu=may,
		)
		self.assertEqual(trang_thai(self.item), TT_CHUA_PHAN_LOAI)

	def test_ly_do_loi_da_escape(self):
		(loi,) = phan_loai("<img src=x>", PL_KHONG_PHAI, "giấy in")["loi"]
		self.assertEqual(loi["mat_hang"], "<img src=x>")
		self.assertIn("&lt;img src=x&gt;", loi["ly_do"])
		self.assertNotIn("<img", loi["ly_do"])

	def test_mat_hang_ngung_dung_van_phan_loai_duoc(self):
		frappe.db.set_value("Item", self.item, "disabled", 1)
		self.assertEqual(phan_loai(self.item, PL_KHONG_PHAI, "giấy in"), {"xong": [self.item], "loi": []})
		self.assertEqual(trang_thai(self.item), TT_KHONG_PHAI)

	# --- Quyền ---

	def test_item_manager_khong_co_ten(self):
		"""TC-62."""
		frappe.set_user(tao_nguoi(QUAN_LY, "Item Manager"))
		self.assertRaises(frappe.PermissionError, phan_loai, self.item, PL_KHONG_PHAI, "giấy in")
		self.assertRaises(frappe.PermissionError, mo_lai_phan_loai, self.item, "nhầm")
		frappe.set_user("Administrator")
		dat_nguoi_duyet(QUAN_LY)
		frappe.set_user(QUAN_LY)
		self.assertEqual(phan_loai(self.item, PL_KHONG_PHAI, "giấy in")["xong"], [self.item])
		self.assertEqual(cac_ket_luan(self.item)[0].nguoi, QUAN_LY)

	# --- Mở lại ---

	def test_mo_lai(self):
		"""TC-64."""
		so = make_authorization(so_luu_hanh=f"_TEST-SLH-PL-{frappe.generate_hash(length=6)}", phan_loai="C")
		item = tao_mat_hang(tbyt_lua_chon="Có", so_luu_hanh=so.name).name
		ket_qua = frappe.get_doc(
			{
				"doctype": "TBYT VIMDA Check",
				"mat_hang": item,
				"so_luu_hanh": so.name,
				"ket_luan": KL_KHOP,
			}
		).insert(ignore_permissions=True)

		self.assertRaises(frappe.ValidationError, mo_lai_phan_loai, item, " ")
		self.assertEqual(trang_thai(item), TT_CHO_TRA)
		mo_lai_phan_loai(item, "chọn nhầm")
		self.assertEqual((trang_thai(item), co(item)), (TT_CHUA_PHAN_LOAI, (0, 0)))
		self.assertEqual(ma_chuyen(item), ["T03", "T16"])
		self.assertEqual(frappe.db.get_value("TBYT VIMDA Check", ket_qua.name, "quyet_dinh"), QD_DA_HUY)

		self.assertRaises(frappe.ValidationError, mo_lai_phan_loai, item, "lần nữa")
		phan_loai(item, PL_KHONG_PHAI, "không phải")
		self.assertEqual((trang_thai(item), co(item)), (TT_KHONG_PHAI, (1, 1)))

	def test_mo_lai_tu_moi_trang_thai(self):
		for tu in (TT_KHONG_PHAI, TT_CHO_TRA, TT_CHO_NCC, TT_DU_DIEU_KIEN, TT_TAM_NGUNG):
			with self.subTest(tu=tu):
				item = tao_mat_hang().name
				chuyen(item, "T00", tu, tu=(TT_CHUA_PHAN_LOAI,))
				mo_lai_phan_loai(item, "duyệt nhầm")
				self.assertEqual((trang_thai(item), co(item)), (TT_CHUA_PHAN_LOAI, (0, 0)))

	def test_mo_lai_go_co_cua_ket_luan_cu(self):
		"""RUO và "mua bán như hàng thông thường" là của kết luận đã bỏ, không theo sang kết luận sau."""
		phan_loai(self.item, PL_KHONG_PHAI, "ghi RUO", nhom=NHOM_RUO)
		thuong = tao_mat_hang().name
		phan_loai(thuong, PL_TBYT, "Điều 42", nhom=NHOM_THUONG, loai="C", hang_hoa_thong_thuong=1)
		for item in (self.item, thuong):
			mo_lai_phan_loai(item, "nhầm")
			self.assertEqual(
				frappe.db.get_value("Item", item, ["tbyt_ruo", "tbyt_hang_hoa_thong_thuong"]), (0, 0)
			)

	def test_form_mo_san_khong_ghi_de(self):
		cu = frappe.get_doc("Item", self.item)
		phan_loai(self.item, PL_KHONG_PHAI, "giấy in")
		cu.description = "x"
		self.assertRaises(frappe.TimestampMismatchError, cu.save)

	# --- Lựa chọn của người tạo ---

	def test_lua_chon_cua_nguoi_tao_la_mot_ban_ghi(self):
		"""FR-03 điểm 6."""
		dat_nguoi_duyet()
		may = tao_mat_hang().name
		item = tao_mat_hang(
			tbyt_lua_chon="Không", tbyt_ly_do="linh kiện", tbyt_nhom=NHOM_PHU_KIEN, tbyt_may_chu=may
		)
		(ban_ghi,) = cac_lua_chon(item.name)
		self.assertEqual(
			(ban_ghi.lua_chon, ban_ghi.ly_do, ban_ghi.nhom, ban_ghi.may_chu, ban_ghi.nguoi),
			("Không", "linh kiện", NHOM_PHU_KIEN, may, "Administrator"),
		)
		# Người duyệt tự tạo và chọn "Không" có lý do: cùng bản ghi đó là kết luận.
		dat_nguoi_duyet("Administrator")
		(ban_ghi,) = cac_ket_luan(tao_mat_hang(tbyt_lua_chon="Không", tbyt_ly_do="giấy in").name)
		self.assertEqual((ban_ghi.lua_chon, ban_ghi.ket_luan), ("Không", PL_KHONG_PHAI))

	def test_doi_lua_chon_them_ban_ghi(self):
		item = frappe.get_doc("Item", self.item)
		item.description = "Mô tả mới"
		item.save()
		self.assertEqual(len(cac_lua_chon(self.item)), 1)
		item.tbyt_lua_chon = "Có"
		item.save()
		self.assertEqual([d.lua_chon for d in cac_lua_chon(self.item)], ["Không", "Có"])
		self.assertEqual(ma_chuyen(self.item), ["T01", "T04"])

	def test_doi_lua_chon_khong_nhan_viec_cua_nguoi_duyet(self):
		"""Nhóm, máy chủ, lý do có sẵn trên Item có thể do người duyệt đặt: chỉ ghi thứ lần lưu này đổi."""
		may, may_khac = tao_mat_hang().name, tao_mat_hang().name
		frappe.db.set_value(
			"Item",
			self.item,
			{"tbyt_nhom": NHOM_PHU_KIEN, "tbyt_may_chu": may, "tbyt_ly_do": "người duyệt ghi"},
		)
		item = frappe.get_doc("Item", self.item)
		item.tbyt_lua_chon = "Chưa rõ"
		item.save()
		cuoi = cac_lua_chon(self.item)[-1]
		self.assertEqual(
			(cuoi.lua_chon, cuoi.nhom or None, cuoi.may_chu, cuoi.ly_do), ("Chưa rõ", None, None, None)
		)

		item.update({"tbyt_lua_chon": "Không", "tbyt_may_chu": may_khac, "tbyt_ly_do": "linh kiện"})
		item.save()
		cuoi = cac_lua_chon(self.item)[-1]
		self.assertEqual(
			(cuoi.lua_chon, cuoi.nhom or None, cuoi.may_chu, cuoi.ly_do),
			("Không", None, may_khac, "linh kiện"),
		)
		self.assertEqual(frappe.db.get_value("Item", self.item, "tbyt_nhom"), NHOM_PHU_KIEN)


class TestHaiNguoiCungPhanLoai(FrappeTestCase):
	def test_phien_khac_vua_doi_thi_ca_lo_hong(self):
		"""MariaDB huỷ cả giao dịch: không được báo "xong" cho mặt hàng đã làm trước đó."""
		dau, sau = tao_mat_hang().name, tao_mat_hang().name
		chinh = frappe.local.db
		self.addCleanup(self._don, dau, sau)
		self.addCleanup(setattr, frappe.local, "db", chinh)
		frappe.db.commit()  # phiên kia phải thấy mặt hàng
		self.assertEqual(trang_thai(sau), TT_CHUA_PHAN_LOAI)
		with self.secondary_connection():
			frappe.db.set_value("Item", sau, "description", "Phiên khác sửa")
			frappe.db.commit()
		# `secondary_connection` lần đầu dùng không trả lại kết nối chính khi thoát.
		frappe.local.db = chinh
		dat_nguoi_duyet("Administrator")

		with self.assertRaisesRegex(PhienKhacVuaDoi, "reload"):
			phan_loai([dau, sau], PL_KHONG_PHAI, "giấy in")
		frappe.db.rollback()
		self.assertEqual((trang_thai(dau), cac_ket_luan(dau)), (TT_CHUA_PHAN_LOAI, []))

	def _don(self, *mat_hang):
		frappe.db.rollback()
		frappe.clear_document_cache("TBYT Settings", "TBYT Settings")
		for item_code in mat_hang:
			frappe.db.delete("TBYT Status Log", {"mat_hang": item_code})
			frappe.db.delete("TBYT Classification", {"mat_hang": item_code})
			frappe.delete_doc("Item", item_code, force=True)
		frappe.db.commit()
