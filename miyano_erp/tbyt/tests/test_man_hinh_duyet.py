# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Chi tiết ở Hàng chờ duyệt với kết quả tra thật (FR-08, SRS 6.1): hồ sơ mẫu, đi từ lượt tra tới `lay_chi_tiet`."""

import json
from unittest.mock import patch

import frappe

from miyano_erp.tbyt import tac_vu_vimda
from miyano_erp.tbyt.constants import KL_KHONG_THAY, KL_KHOP, KL_MOT_PHAN, QD_TU_DONG, TT_CHO_NCC
from miyano_erp.tbyt.doi_chieu import khac_lan_truoc, noi_khac_lan_truoc
from miyano_erp.tbyt.page.hang_cho_duyet_tbyt import hang_cho_duyet_tbyt as trang
from miyano_erp.tbyt.tests import test_tac_vu_vimda as t20
from miyano_erp.tbyt.tests import test_tra_lai as t21
from miyano_erp.tbyt.tests.test_doi_chieu import KET_QUA, NGUOI_DUYET, SO, NenDoiChieu, item, tao_mat_hang
from miyano_erp.tbyt.tests.test_vimda_tra_so import PhienGia, bang_thu_hoi, doc_mau
from miyano_erp.tbyt.tests.tien_ich import CAI_DAT, gia_giao_dich, tao_nguoi, vao_ngay
from miyano_erp.tbyt.vimda import phu_luc

BOM, BUNG, CHI = t20.BOM, t20.BUNG, t20.CHI
CONG = "https://vimda.moh.gov.vn/"
QUAN_LY = "tbyt-man-hinh-xem@example.com"
BAN_HANG = "tbyt-man-hinh-ban@example.com"


class TestManHinhDuyet(NenDoiChieu):
	noi_dung_tep = t20.TestTraHangMoi.noi_dung_tep
	_so_that = t20.TestTraHangMoi._so_that
	_da_duyet = t21.TestTraLai._da_duyet
	_bom = t21.TestTraLai._bom
	_bung = t21.TestTraLai._bung
	_ket_qua = t21.TestTraLai._ket_qua
	_dem = t21.TestTraLai._dem
	_dem_bom = t21.TestTraLai._dem_bom
	_trang = t21.TestTraLai._trang
	_va = t21.TestTraLai._va

	def setUp(self):
		super().setUp()
		self.addCleanup(frappe.db.rollback)
		gia_giao_dich(self)
		frappe.db.sql("update `tabItem` set disabled = 1 where ifnull(tbyt_trang_thai, '') != ''")
		frappe.db.set_single_value(CAI_DAT, "bat_tra_vimda", 1)
		self.addCleanup(frappe.cache.delete_keys, tac_vu_vimda.KHOA_LOI)
		self.chu = {}
		trich_that = phu_luc.trich_chu
		self._va(phu_luc, "trich_chu", lambda nd, giu_cot=True: self.chu.get(nd) or trich_that(nd, giu_cot))

	def _tra_moi(self, so, gia, *, chu, loai="C", ma=None, **truong):
		"""Mặt hàng mới gắn số `so`, đã tra trên hồ sơ mẫu, chưa ai duyệt."""
		ban_ghi = self._so_that(so, chu, loai)
		ten = tao_mat_hang(ban_ghi, **truong)
		if ma:
			frappe.db.set_value("Item", ten, "default_manufacturer_part_no", ma)
		phien = t20.PhienNhieuSo(self, **{so: gia})
		with patch.object(tac_vu_vimda, "PhienVimda", lambda: phien):
			kq = tac_vu_vimda.tra_lan_luot({so: ban_ghi}, tac_vu_vimda._tra_so_moi, con_chay=lambda: True)
		self.assertEqual((kq["da_tra"], kq["mat_hang_loi"]), ([so], []))
		return ten

	def _bom_moi(self, gia=None, **truong):
		truong = {"tbyt_model": "SP-8800", "item_name": "Bơm tiêm điện", **truong}
		return self._tra_moi(BOM, gia or PhienGia("c_bom_tiem_dien"), chu="AMPALL", **truong)

	def _chi_tiet(self, ma, user=NGUOI_DUYET):
		with self.set_user(user):
			ct = trang.lay_chi_tiet(ma)
		frappe.as_json(ct)  # gửi được qua HTTP
		return ct

	def _canh_bao(self, kq):
		return [d["truong"] for d in kq["canh_bao"]]

	# --- Kết quả đang chờ duyệt ---

	def test_dong_khop_va_bang_chung(self):
		ct = self._chi_tiet(self._bom_moi())
		kq = ct["ket_qua"]
		self.assertEqual((ct["loai_viec"], kq["ket_luan"], kq["dong_y_duoc"]), ("doi_chieu", KL_KHOP, True))
		self.assertEqual((kq["co_dong"], kq["dong_phu_luc"]["chung_loai"]), (True, "SP-8800"))
		self.assertEqual((kq["vi_tri_phu_luc"], kq["can_doc_file_goc"]), ("Văn bản đề nghị", 0))
		self.assertTrue(kq["url"].startswith(CONG))
		self.assertTrue(kq["tep"].startswith("/private/files/"))
		self.assertFalse(kq["khong_luu_duoc_trang"])
		(tep,) = kq["cac_tep"]
		self.assertEqual((tep["nhan"], tep["la_phu_luc"]), ("Thông tin công bố", True))
		self.assertTrue(tep["url"].startswith(CONG))
		self.assertTrue(tep["ban_luu"].startswith("/private/files/VIMDA__"))
		self.assertEqual(
			(kq["goi_y"], kq["ban_truoc"], kq["lan_truoc"], kq["ly_do_duyet_lai"]), ([], [], None, [])
		)

	def test_giay_qua_han_va_file_phu_luc_rieng(self):
		ma = self._tra_moi(CHI, PhienGia("d_chi_phau_thuat"), chu=t20.USM, loai="D", ma="KAA")
		ct = self._chi_tiet(ma)
		kq = ct["ket_qua"]
		self.assertEqual((kq["vi_tri_phu_luc"], kq["dong_phu_luc"]["ma"]), ("File riêng", "KAA"))
		self.assertEqual(
			{t["nhan"]: t["la_phu_luc"] for t in kq["cac_tep"]},
			{"Thông tin công bố": False, "Theo phụ lục": True},
		)
		self.assertTrue(all(t["ban_luu"] for t in kq["cac_tep"]))
		(han,) = (d for d in kq["canh_bao"] if d["truong"] == "Hạn trên giấy")
		self.assertRegex(han["vimda"], r"^\d\d/\d\d/\d{4}$")
		# dòng cảnh báo không phải trường lệch
		self.assertFalse({d["truong"] for d in ct["so_sanh"]} & {"Hạn trên giấy", "Nghi thu hồi", "Ghi chú"})
		self.assertTrue(kq["dong_y_duoc"])

	def test_can_doc_file_goc(self):
		scan = doc_mau("c_bom_tiem_dien/van_ban_scan.txt").split("\f")
		that = self.noi_dung_tep

		def noi_dung_tep(thu_muc, url):
			noi_dung = that(thu_muc, url)
			if "BIENBAN_CAPSO" in url:
				self.chu[noi_dung] = scan
			return noi_dung

		self.noi_dung_tep = noi_dung_tep
		kq = self._chi_tiet(self._bom_moi())["ket_qua"]
		self.assertEqual((kq["can_doc_file_goc"], kq["vi_tri_phu_luc"]), (1, "Ảnh scan"))
		self.assertEqual([t["la_phu_luc"] for t in kq["cac_tep"]], [True])

	def test_khong_luu_duoc_trang(self):
		with patch.object(tac_vu_vimda, "luu_trang", return_value=None):
			kq = self._chi_tiet(self._bom_moi())["ket_qua"]
		self.assertTrue(kq["khong_luu_duoc_trang"])
		self.assertFalse(kq["tep"])
		self.assertTrue(kq["url"].startswith(CONG))

	def test_ban_truoc(self):
		ma = self._tra_moi(BUNG, PhienGia("d_bung_du"), chu="Abbott Medical", loai="D", ma="ITV05F180")
		kq = self._chi_tiet(ma)["ket_qua"]
		self.assertEqual(kq["ket_luan"], KL_MOT_PHAN)
		self.assertCountEqual([b["lan"] for b in kq["ban_truoc"]], [0, 1])
		for ban in kq["ban_truoc"]:
			self.assertTrue(ban["url"].startswith(CONG))
			self.assertTrue(ban["tep"].startswith("/private/files/"))
			self.assertIsNone(ban["loi"])

	def test_hang_san_xuat_thay_chu_so_huu(self):
		ma = self._bom_moi()
		lech = [{"truong": "chu_so_huu", "erp": "Mindray", "vimda": "AMPALL Co., Ltd.", "erp_la_hang": True}]
		frappe.db.set_value(KET_QUA, {"mat_hang": ma}, "truong_lech", json.dumps(lech))
		dong = next(d for d in self._chi_tiet(ma)["so_sanh"] if d["truong"] == "chu_so_huu")
		self.assertEqual((dong["lech"], dong["erp_la_hang"]), (True, True))

	# --- Không tìm thấy ---

	def test_goi_y_khi_khong_tim_thay(self):
		gia = PhienGia(goi_y="c_bom_tiem_dien/danh_sach.html")
		ma = self._tra_moi(t20.SO_CU, gia, chu="Hãng thử", item_name="Bơm tiêm điện")
		self.assertEqual(item(ma), TT_CHO_NCC)
		ct = self._chi_tiet(ma)
		kq = ct["ket_qua"]
		self.assertEqual(
			(ct["loai_viec"], kq["ket_luan"], kq["quyet_dinh"]), (None, KL_KHONG_THAY, QD_TU_DONG)
		)
		(goi_y,) = kq["goi_y"]
		self.assertEqual((goi_y["so"], goi_y["trang_thai"]), (BOM, "Còn hiệu lực"))
		self.assertTrue(goi_y["url"].startswith(CONG))
		self.assertEqual((kq["co_dong"], kq["cac_tep"], kq["dong_y_duoc"]), (False, [], False))

		# đã gắn số khác: kết quả của số cũ không còn nói về mặt hàng này
		frappe.db.set_value("Item", ma, "so_luu_hanh", self.so)
		self.assertIsNone(self._chi_tiet(ma)["ket_qua"])

	# --- Cần duyệt lại ---

	def test_khac_lan_truoc(self):
		ma = self._bom()
		gia = self._trang("c_bom_tiem_dien", "Y TẾ AN SINH", "Y TẾ BÌNH AN")
		self._dem_bom(gia=gia)
		for lan in ("lượt có thay đổi", "lượt sau, không có gì mới mà chưa ai xem"):
			with self.subTest(lan):
				ct = self._chi_tiet(ma)
				kq = ct["ket_qua"]
				self.assertEqual(ct["loai_viec"], "xem_lai")
				(khac,) = kq["lan_truoc"]["khac"]
				self.assertEqual(khac["muc"], "chủ sở hữu số")
				self.assertIn("AN SINH", khac["cu"][0])
				self.assertIn("BÌNH AN", khac["moi"][0])
				self.assertEqual(str(kq["lan_truoc"]["thoi_diem"])[:10], "2026-11-01")
				self.assertTrue(kq["lan_truoc"]["tep"])
				(ly_do,) = kq["ly_do_duyet_lai"]
				self.assertIn("khác lần tra trước: chủ sở hữu số", ly_do["ly_do"])
				self.assertFalse([d for d in kq["canh_bao"] if "lần tra trước" in d["ghi_chu"]])
			self._dem_bom("2026-12-31", gia=gia)
		self.assertEqual(len(self._ket_qua(ma)), 3)

	def test_khac_phu_luc(self):
		ma = self._bung()
		gia = self._trang("d_bung_du", "9-ITV05F180/60; ", "9-ITV05F180/60; 9-ITV05F180/90; ")
		self._dem(**{BUNG: gia})
		(khac,) = self._chi_tiet(ma)["ket_qua"]["lan_truoc"]["khac"]
		self.assertEqual((khac["muc"], khac["cu"], len(khac["moi"])), ("phụ lục", [], 1))
		self.assertIn("9-ITV05F180/90", khac["moi"][0])
		self.assertEqual((khac["so_cu"], khac["so_moi"]), (0, 1))

	def test_hai_lan_khong_thay(self):
		ma = self._bom()
		for ngay in ("2026-12-01", "2026-12-02"):
			self._dem_bom(ngay, gia=PhienGia())
		ct = self._chi_tiet(ma)
		kq = ct["ket_qua"]
		self.assertEqual((ct["loai_viec"], kq["ket_luan"]), ("xem_lai", KL_KHONG_THAY))
		self.assertIn("hai lần liên tiếp", kq["ly_do_duyet_lai"][0]["ly_do"])
		# còn mở được bằng chứng của lần thấy trước
		self.assertEqual((kq["lan_truoc"]["khac"], bool(kq["lan_truoc"]["tep"])), ([], True))

	def test_nghi_thu_hoi(self):
		ma = self._bom()
		self._dem_bom(gia=PhienGia(thu_hoi=bang_thu_hoi("X-1", "X-2"), so_thu_hoi=BOM))
		kq = self._chi_tiet(ma)["ket_qua"]
		self.assertIn("Nghi thu hồi", self._canh_bao(kq))
		self.assertIn("trang Thu hồi", kq["ly_do_duyet_lai"][0]["ly_do"])

	def test_noi_khac_lan_truoc(self):
		cu = {"ten": "Bơm", "co_so_san_xuat": "A; B", "phu_luc": [{"ma": f"M{i}"} for i in range(3)]}
		moi = {"ten": " bơm ", "co_so_san_xuat": "b;C", "phu_luc": [{"ma": "m0"}, {"ma": "M9", "ten": "Kim"}]}
		self.assertEqual(
			noi_khac_lan_truoc(cu, moi),
			{"cơ sở sản xuất": (["A"], ["C"]), "phụ lục": (["M1", "M2"], ["M9 | Kim"])},
		)
		self.assertEqual(khac_lan_truoc(cu, moi), ["cơ sở sản xuất", "phụ lục"])

	# --- Lịch sử tra, quyền ---

	def test_lich_su_tra(self):
		ma = self._bom()
		self._dem_bom(gia=PhienGia(thu_hoi=bang_thu_hoi("X-1", "X-2"), so_thu_hoi=BOM))
		moi, cu = self._chi_tiet(ma)["lich_su_tra"]
		self.assertEqual((moi["ket_luan"], moi["canh_bao"]), (KL_KHONG_THAY, ["Nghi thu hồi"]))
		self.assertEqual((cu["ket_luan"], cu["nguoi_duyet"], cu["canh_bao"]), (KL_KHOP, NGUOI_DUYET, []))
		self.assertTrue(cu["url"].startswith(CONG) and cu["tep"])

	def test_quyen(self):
		ma = self._bom_moi()
		tao_nguoi(QUAN_LY, "Item Manager")
		tao_nguoi(BAN_HANG, "Sales User")
		ct = self._chi_tiet(ma, QUAN_LY)
		self.assertFalse(ct["co_the_duyet"])
		# dữ liệu thô không ra ngoài
		self.assertNotIn("du_lieu", ct["ket_qua"])
		with self.set_user(BAN_HANG):
			self.assertRaises(frappe.PermissionError, trang.lay_chi_tiet, ma)
		# không đọc được bản ghi số, chứng từ thì cũng không thấy đường dẫn tệp của chúng
		that = frappe.has_permission
		cam = (SO, "TBYT Regulatory Document")
		with patch.object(
			frappe,
			"has_permission",
			lambda doctype=None, *a, **kw: doctype not in cam and that(doctype, *a, **kw),
		):
			kq = self._chi_tiet(ma, QUAN_LY)["ket_qua"]
		self.assertEqual([t["ban_luu"] for t in kq["cac_tep"]], [None])

	def test_du_lieu_hong(self):
		ma = self._bom_moi()
		for hong in ("không phải JSON", "[1]", '{"tep": 1, "ban_truoc": [1], "phu_luc": null}'):
			frappe.db.set_value(KET_QUA, {"mat_hang": ma}, {"du_lieu": hong, "goi_y": hong})
			kq = self._chi_tiet(ma)["ket_qua"]
			self.assertEqual((kq["cac_tep"], kq["ban_truoc"], kq["goi_y"]), ([], [], []))
