# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Trạng thái, cảnh báo và nhật ký trên dòng đơn mua, đơn bán (FR-14); lý do không chọn được (FR-15)."""

import json
from unittest.mock import patch

import frappe
from frappe import _
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, getdate, today

from miyano_erp.tbyt import constants, core_patches, don_hang
from miyano_erp.tbyt.co_mua_ban import ghi_co
from miyano_erp.tbyt.doctype.tbyt_marketing_authorization.test_tbyt_marketing_authorization import (
	make_authorization,
)
from miyano_erp.tbyt.tests.test_item_fields import make_item
from miyano_erp.tbyt.tests.tien_ich import (
	bat_kiem_soat,
	chup_cai_dat,
	dat_so_ngay_tra_lai,
	dat_trang_thai,
	tao_nguoi,
	tat_kiem_soat,
	tra_cai_dat,
	vao_ngay,
)

PO, SO, BAO_GIA = "Purchase Order", "Sales Order", "Quotation"
NHAT_KY = "TBYT Alert Log"
VIMDA = "https://vimda.example/ho-so/1"


class TestCanhBao(FrappeTestCase):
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
		# NCC đủ hồ sơ: bài ở đây chỉ xét cảnh báo về mặt hàng (cảnh báo về NCC: `test_ho_so_ncc`).
		frappe.db.set_value(
			"Supplier",
			self.ncc,
			{"tbyt_cam_ket_tep": "/private/files/cam-ket.pdf", "tbyt_cam_ket_ngay_ky": today()},
		)
		self.khach = self._doi_tac("Customer")
		self.hang = self._mat_hang("A")

	# --- Dựng dữ liệu ---

	def _doi_tac(self, loai):
		doc = frappe.new_doc(loai)
		doc.set(f"{loai.lower()}_name", f"_Test TBYT CB {loai} {self.suffix}")
		doc.set(f"{loai.lower()}_group", frappe.db.get_value(f"{loai} Group", {"is_group": 0}))
		return doc.insert(ignore_permissions=True).name

	def _mat_hang(self, ma, trang_thai=constants.TT_DU_DIEU_KIEN, **truong):
		"""Mặt hàng khai có mua, có bán; mặc định đủ điều kiện, vừa tra hôm nay."""
		item = make_item(f"_TEST-TBYT-CB-{ma}-{self.suffix}").name
		truong = {"tbyt_ngay_tra": today(), "tbyt_dung_de_mua": 1, "tbyt_dung_de_ban": 1, **truong}
		frappe.db.set_value("Item", item, truong)
		self._chuyen(item, trang_thai)
		return item

	def _chuyen(self, item, trang_thai):
		dat_trang_thai(item, trang_thai)
		ghi_co(item)

	def _don(self, doctype, *hang):
		doc = frappe.new_doc(doctype)
		ngay = {"schedule_date": today(), "delivery_date": today()}
		doc.update({"company": "Miyano", "currency": "VND", "transaction_date": today(), **ngay})
		doc.set(*(("supplier", self.ncc) if doctype == PO else ("customer", self.khach)))
		for item in hang:
			doc.append("items", {"item_code": item, "qty": 1, "rate": 1000, **ngay})
		return doc

	def _nhat_ky(self, don):
		return frappe.get_all(
			NHAT_KY,
			{"loai_chung_tu": don.doctype, "so_chung_tu": don.name},
			["dong", "mat_hang", "trang_thai", "ngay_tra", "loai_canh_bao", "su_kien", "nguoi"],
			order_by="su_kien, dong, loai_canh_bao",
		)

	def _canh_bao(self, item, loai_don=PO, ngay=None):
		return don_hang.canh_bao(frappe.get_doc("Item", item).as_dict(), loai_don, ngay)

	def _ket_qua_tra(self, item, so, thoi_diem, url):
		return frappe.get_doc(
			{
				"doctype": "TBYT VIMDA Check",
				"mat_hang": item,
				"so_luu_hanh": so,
				"thoi_diem": thoi_diem,
				"ket_luan": constants.KL_KHOP,
				"url": url,
			}
		).insert(ignore_permissions=True)

	# --- Cảnh báo ---

	def test_30_va_31_ngay(self):
		frappe.db.set_value("Item", self.hang, "tbyt_ngay_tra", "2026-11-01")
		self.assertEqual(self._canh_bao(self.hang, PO, "2026-12-01"), [])
		self.assertEqual(self._canh_bao(self.hang, PO, "2026-12-02"), ["qua_30_ngay"])
		self.assertEqual(self._canh_bao(self.hang, SO, "2026-12-02"), ["qua_30_ngay"])

		bat_kiem_soat("2026-11-01")
		with vao_ngay("2026-12-01"):
			don = self._don(PO, self.hang).insert()
			self.assertEqual(self._nhat_ky(don), [])
		with vao_ngay("2026-12-02"):
			don = self._don(PO, self.hang).insert()
			don.submit()
			self.assertEqual(don.docstatus, 1)
			self.assertEqual([dong.loai_canh_bao for dong in self._nhat_ky(don)], ["qua_30_ngay"] * 2)

	def test_so_ngay_theo_cai_dat(self):
		frappe.db.set_value("Item", self.hang, "tbyt_ngay_tra", "2026-11-01")
		dat_so_ngay_tra_lai(10)
		self.assertEqual(self._canh_bao(self.hang, PO, "2026-11-11"), [])
		self.assertEqual(self._canh_bao(self.hang, PO, "2026-11-12"), ["qua_30_ngay"])

	def test_chua_tra_lan_nao(self):
		frappe.db.set_value("Item", self.hang, "tbyt_ngay_tra", None)
		self.assertEqual(self._canh_bao(self.hang), ["qua_30_ngay"])

	def test_chua_phan_loai(self):
		"""Chưa phân loại thì chưa biết là TBYT, trừ mặt hàng đã được theo dõi như TBYT từ trước."""
		self._chuyen(self.hang, constants.TT_CHUA_PHAN_LOAI)
		frappe.db.set_value("Item", self.hang, {"tbyt_ngay_tra": None, "la_thiet_bi_y_te": 0})
		self.assertEqual(self._canh_bao(self.hang), [])
		frappe.db.set_value("Item", self.hang, "la_thiet_bi_y_te", 1)
		self.assertEqual(self._canh_bao(self.hang), ["qua_30_ngay"])

	def test_ruo_chi_tren_so(self):
		ruo = self._mat_hang("R", constants.TT_KHONG_PHAI, tbyt_ruo=1, tbyt_ngay_tra=None)
		self.assertEqual(self._canh_bao(ruo, SO), ["ruo"])
		self.assertEqual(self._canh_bao(ruo, PO), [])
		self.assertEqual(self._canh_bao(ruo, BAO_GIA), [])
		don = self._don(SO, ruo).insert()
		self.assertEqual([dong.loai_canh_bao for dong in self._nhat_ky(don)], ["ruo"])

	# --- Nhật ký ---

	def test_luu_roi_submit(self):
		frappe.db.set_value("Item", self.hang, "tbyt_can_duyet_lai", 1)
		tot = self._mat_hang("B")
		for doctype in (SO, PO):
			with self.subTest(doctype):
				don = self._don(doctype, tot, self.hang).insert()
				don.submit()
				self.assertEqual(don.docstatus, 1)
				chung = {
					"dong": 2,
					"mat_hang": self.hang,
					"trang_thai": constants.TT_DU_DIEU_KIEN,
					"ngay_tra": getdate(today()),
					"loai_canh_bao": "can_duyet_lai",
					"nguoi": "Administrator",
				}
				self.assertEqual(
					self._nhat_ky(don), [{**chung, "su_kien": "lưu"}, {**chung, "su_kien": "submit"}]
				)

	def test_moi_canh_bao_mot_dong(self):
		frappe.db.set_value(
			"Item", self.hang, {"tbyt_can_duyet_lai": 1, "tbyt_ngay_tra": add_days(today(), -31)}
		)
		don = self._don(PO, self.hang, self.hang).insert()
		self.assertEqual(
			[(dong.dong, dong.loai_canh_bao) for dong in self._nhat_ky(don)],
			[(1, "can_duyet_lai"), (1, "qua_30_ngay"), (2, "can_duyet_lai"), (2, "qua_30_ngay")],
		)

	def test_khong_phai_tbyt(self):
		khac = self._mat_hang("K", constants.TT_KHONG_PHAI, tbyt_ngay_tra=None)
		self.assertEqual(self._canh_bao(khac, SO), [])
		don = self._don(SO, khac).insert()
		don.submit()
		self.assertEqual(self._nhat_ky(don), [])
		self.assertEqual(don_hang.thong_tin_dong(SO, [khac]), {})

	def test_ghi_nhat_ky_hong_khong_hong_don(self):
		frappe.db.set_value("Item", self.hang, "tbyt_can_duyet_lai", 1)
		tieu_de = "TBYT: không ghi được nhật ký cảnh báo"
		truoc = frappe.db.count("Error Log", {"method": tieu_de})
		with patch.object(don_hang, "_ghi_mot_canh_bao", side_effect=frappe.ValidationError("hỏng")):
			don = self._don(SO, self.hang).insert()
		self.assertTrue(frappe.db.exists(SO, don.name))
		self.assertEqual(frappe.db.count("Error Log", {"method": tieu_de}), truoc + 1)

		for loi in (frappe.QueryDeadlockError, frappe.QueryTimeoutError):
			with patch.object(don_hang, "_ghi_mot_canh_bao", side_effect=loi), self.assertRaises(loi):
				self._don(SO, self.hang).insert()

	# --- Dữ liệu cho dòng đơn ---

	def test_thong_tin_dong(self):
		so = make_authorization(so_luu_hanh=f"_TEST-SLH-CB-{self.suffix}").name
		so_cu = make_authorization(so_luu_hanh=f"_TEST-SLH-CU-{self.suffix}").name
		frappe.db.set_value("Item", self.hang, "so_luu_hanh", so)
		self._ket_qua_tra(self.hang, so, add_days(today(), -9), "https://vimda.example/cu")
		moi = self._ket_qua_tra(self.hang, so, today(), VIMDA)
		self._ket_qua_tra(self.hang, so_cu, add_days(today(), 1), "https://vimda.example/so-khac")
		vang = self._mat_hang("V", tbyt_can_duyet_lai=1)
		self._ket_qua_tra(vang, None, today(), "javascript:alert(1)")

		dong = don_hang.thong_tin_dong(PO, json.dumps([self.hang, vang, self.hang, None]))
		self.assertEqual(
			dong[self.hang],
			{
				"trang_thai": constants.TT_DU_DIEU_KIEN,
				"mau": "green",
				"ngay_tra": getdate(today()),
				"url": VIMDA,
				"ket_qua": moi.name,
				"canh_bao": [],
			},
		)
		self.assertEqual((dong[vang]["mau"], dong[vang]["url"]), ("yellow", None))
		self.assertEqual(len(dong[vang]["canh_bao"]), 1)

	def test_thong_tin_bao_gia(self):
		"""Báo giá chỉ có nhãn trạng thái, không cảnh báo."""
		cho = self._mat_hang("C", constants.TT_CHO_NCC, tbyt_ngay_tra=None)
		dong = don_hang.thong_tin_dong(BAO_GIA, [cho])[cho]
		self.assertEqual(
			(dong["trang_thai"], dong["mau"], dong["canh_bao"]), (constants.TT_CHO_NCC, "yellow", [])
		)

	def test_so_truy_van_khong_tang_theo_so_dong(self):
		hang = [self.hang, *(self._mat_hang(f"N{i}", tbyt_can_duyet_lai=1) for i in range(5))]
		don_hang.thong_tin_dong(PO, hang)  # nạp cache

		def dem(ds):
			with patch.object(frappe.db, "sql", wraps=frappe.db.sql) as sql:
				self.assertEqual(len(don_hang.thong_tin_dong(PO, ds)), len(ds))
			return sql.call_count

		self.assertGreater(dem(hang), 0)
		self.assertEqual(dem(hang[:1]), dem(hang))

	# --- Lý do không chọn được ---

	def test_ly_do_khong_chon(self):
		tat = self._mat_hang("TAT", constants.TT_CHO_NCC)
		tu = f"cb-tat-{self.suffix}"
		for doctype, co in ((PO, "mua"), (SO, "ban")):
			self.assertEqual(don_hang.ly_do_khong_chon(doctype, tu), [don_hang.thong_bao(tat, co)])
			self.assertEqual(don_hang.ly_do_khong_chon(doctype, self.hang), [])
		self.assertIn(_(constants.TT_CHO_NCC), don_hang.ly_do_khong_chon(PO, tu)[0])

		frappe.db.set_value("Item", tat, "item_name", f"Kim luồn {self.suffix}")
		self.assertEqual(len(don_hang.ly_do_khong_chon(PO, f"luồn {self.suffix}")), 1)
		self.assertEqual(don_hang.ly_do_khong_chon(BAO_GIA, tu), [])  # báo giá vẫn chọn được
		frappe.db.set_value("Item", tat, "disabled", 1)
		self.assertEqual(don_hang.ly_do_khong_chon(PO, tu), [])

	def test_ly_do_hang_khai_khong_mua(self):
		khong_mua = self._mat_hang("KM", constants.TT_KHONG_PHAI, tbyt_dung_de_mua=0)
		self.assertEqual(don_hang.ly_do_khong_chon(PO, khong_mua), [])

	def test_ly_do_gioi_han_va_ky_tu_dac_biet(self):
		for i in range(6):
			self._mat_hang(f"G{i}", constants.TT_CHO_TRA)
		self.assertEqual(len(don_hang.ly_do_khong_chon(PO, self.suffix)), 5)
		self.assertEqual(don_hang.ly_do_khong_chon(PO, f" {self.suffix[:2]} "), [])
		for tu in ("%%%", "___", self.suffix[:3] + "%", f"G_-{self.suffix}", "\\\\\\", "' or 1=1 -- "):
			self.assertEqual(don_hang.ly_do_khong_chon(PO, tu), [], tu)

	# --- Quyền, chưa kích hoạt ---

	def test_quyen(self):
		tat = self._mat_hang("TAT", constants.TT_CHO_NCC)
		ngoai = tao_nguoi(f"tbyt-ngoai-{self.suffix}@example.com", "Item Manager")
		mua = tao_nguoi(f"tbyt-mua-{self.suffix}@example.com", "Purchase User")
		frappe.set_user(ngoai)
		for goi in (don_hang.thong_tin_dong, don_hang.ly_do_khong_chon):
			with self.assertRaises(frappe.PermissionError):
				goi(PO, json.dumps([tat]))
			with self.assertRaises(frappe.ValidationError):
				goi("Item", json.dumps([tat]))

		frappe.set_user(mua)
		self.assertFalse(frappe.has_permission("TBYT VIMDA Check", "read"))
		self.assertIn(tat, don_hang.thong_tin_dong(PO, [tat]))
		self.assertEqual(len(don_hang.ly_do_khong_chon(PO, tat)), 1)

		# User Permission trên Item: không lộ mặt hàng ngoài phạm vi.
		frappe.set_user("Administrator")
		frappe.get_doc(
			{"doctype": "User Permission", "user": mua, "allow": "Item", "for_value": self.hang}
		).insert(ignore_permissions=True)
		frappe.set_user(mua)
		self.assertEqual(don_hang.ly_do_khong_chon(PO, tat), [])

	def test_thong_tin_dong_theo_quyen_item(self):
		"""Chỉ trả mã người gọi được xem, và mã đã nằm trên đơn mà người đó đọc được."""
		tren_don, ngoai = self._mat_hang("D"), self._mat_hang("N")
		don = self._don(PO, tren_don).insert()
		mua = tao_nguoi(f"tbyt-mua-{self.suffix}@example.com", "Purchase User")
		khac = tao_nguoi(f"tbyt-ban-{self.suffix}@example.com", "Sales User")
		for nguoi in (mua, khac):
			frappe.get_doc(
				{
					"doctype": "User Permission",
					"user": nguoi,
					"allow": "Item",
					"for_value": self.hang,
					"apply_to_all_doctypes": 0,
					"applicable_for": "Item",
				}
			).insert(ignore_permissions=True)
		hoi = [self.hang, tren_don, ngoai]

		frappe.set_user(mua)
		self.assertEqual(set(don_hang.thong_tin_dong(PO, hoi)), {self.hang})
		self.assertEqual(set(don_hang.thong_tin_dong(PO, hoi, don=don.name)), {self.hang, tren_don})
		self.assertEqual(set(don_hang.thong_tin_dong(PO, hoi, don="không có")), {self.hang})

		# Đơn không đọc được, hoặc đơn thuộc DocType khác, thì không mở thêm mã nào.
		frappe.set_user("Administrator")
		frappe.get_doc(
			{
				"doctype": "User Permission",
				"user": mua,
				"allow": "Supplier",
				"for_value": self._doi_tac_khac(),
			}
		).insert(ignore_permissions=True)
		frappe.set_user(mua)
		self.assertFalse(frappe.has_permission(PO, "read", don.name))
		self.assertEqual(set(don_hang.thong_tin_dong(PO, hoi, don=don.name)), {self.hang})
		frappe.set_user(khac)
		self.assertEqual(set(don_hang.thong_tin_dong(SO, hoi, don=don.name)), {self.hang})

	def _doi_tac_khac(self):
		doc = frappe.copy_doc(frappe.get_doc("Supplier", self.ncc))
		doc.supplier_name += " khác"
		return doc.insert(ignore_permissions=True).name

	def test_chua_kich_hoat(self):
		tat = self._mat_hang("TAT", constants.TT_CHO_NCC, tbyt_can_duyet_lai=1)
		self.assertIs(don_hang.kiem_soat_dang_bat(), True)
		tat_kiem_soat()
		self.assertIs(don_hang.kiem_soat_dang_bat(), False)
		self.assertEqual(don_hang.thong_tin_dong(PO, [tat]), {})
		self.assertEqual(don_hang.ly_do_khong_chon(PO, tat), [])
		frappe.db.set_value("Item", self.hang, "tbyt_can_duyet_lai", 1)
		don = self._don(SO, self.hang).insert()
		self.assertEqual(self._nhat_ky(don), [])

	# --- Script của form ---

	def test_js_noi_vao_moi_phieu(self):
		"""Ô chọn hàng của các phiếu ngoài phạm vi lọc theo giá trị đã khai (FR-15 điểm 6)."""
		loc, dong = "public/js/tbyt/loc_mat_hang.js", "public/js/tbyt/don_hang.js"
		js = frappe.get_hooks("doctype_js", app_name="miyano_erp")
		for doctype in (
			BAO_GIA,
			"Supplier Quotation",
			"Purchase Receipt",
			"Purchase Invoice",
			"Delivery Note",
			"Sales Invoice",
		):
			self.assertEqual(js[doctype].count(loc), 1, doctype)
		for doctype in (PO, SO, BAO_GIA):
			self.assertEqual(js[doctype].count(dong), 1, doctype)
		for doctype in (PO, SO):
			self.assertNotIn(loc, js[doctype])
