# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""VIMDA: chuẩn hóa số, đọc trang, bộ gọi (nhịp 2 giây, thử lại, bị chặn, SSL). Không gọi VIMDA thật."""

import os
import unittest

import frappe

try:  # Frappe 16: lớp mới, không dựng sẵn bản ghi thử cho toàn app
	from frappe.tests import IntegrationTestCase as FrappeTestCase
except ImportError:  # Frappe 15
	from frappe.tests.utils import FrappeTestCase

from miyano_erp.tbyt.tests import vimda_mau as M
from miyano_erp.tbyt.vimda import client as C
from miyano_erp.tbyt.vimda import pages, phu_luc, so_luu_hanh


class TestSoLuuHanh(unittest.TestCase):
	def test_nhan_loai_theo_hau_to(self):
		cases = {
			"260002566/PCBB-HN": ("B", "260002566"),
			" 220000596/pcba-hcm ": ("A", "220000596"),
			"2402699ĐKLH/BYT-HTTB": ("CD", "2402699"),
			"2602598DKLH/HTTB-ĐKKD": ("CD", "2602598"),
			"260000847/PCBMB-HCM": ("CBMB", "260000847"),
			"12/GPNK-BYT": ("GPNK", ""),
			"190123/2021/NK/BYT-TB-CT": ("CU", "190123"),
		}
		for so, (loai, phan) in cases.items():
			sl = so_luu_hanh.phan_tich(so)
			self.assertEqual((sl.loai, sl.phan_so), (loai, phan), so)

	def test_chuan_hoa_ky_tu_giong_D(self):
		sl = so_luu_hanh.phan_tich("2402699\u00d0KLH / BYT-HTTB")  # Ð (Eth) và khoảng trắng
		self.assertEqual(sl.chuan, "2402699ĐKLH/BYT-HTTB")
		self.assertEqual(
			so_luu_hanh.phan_tich("2602598DKLH/HTTB-ĐKKD", sua_loi_go=True).chuan, "2602598ĐKLH/HTTB-ĐKKD"
		)

	def test_TC12_khop_nguyen_hau_to(self):
		self.assertTrue(so_luu_hanh.cung_so("260002566/PCBB-HN", " 260002566/pcbb-hn"))
		self.assertFalse(so_luu_hanh.cung_so("260002566/PCBB-HN", "260002566/PCBB-HCM"))
		self.assertFalse(so_luu_hanh.cung_so("260002566/PCBB-HN", "260002566/PCBA-HN"))


def _bon_ho_so():
	return [
		{
			"ma_ho_so": "H29.19-A1",
			"so": "260002566/PCBA-HCM",
			"ho_so_id": "1",
			"van_ban_id": "11",
			"tep": M.url_tep("PTN_HOSO_1.pdf", 101),
		},
		{
			"ma_ho_so": "H26.19-A2",
			"so": "260002566/PCBA-HN",
			"ho_so_id": "2",
			"van_ban_id": "12",
			"tep": M.url_tep("PTN_HOSO_2.pdf", 102),
		},
		{
			"ma_ho_so": "H29.19-B1",
			"so": "260002566/PCBB-HCM",
			"ho_so_id": "3",
			"van_ban_id": "13",
			"tep": M.url_tep("PTN_HOSO_3.pdf", 103),
		},
		{
			"ma_ho_so": "H26.19-B2",
			"so": "260002566/PCBB-HN",
			"ho_so_id": "4",
			"van_ban_id": "14",
			"tep": M.url_tep("PTN_HOSO_4.pdf", 104),
			"ten": "Hàm tháo lắp",
			"da_cap_nhat": True,
		},
	]


class TestDocTrang(unittest.TestCase):
	def test_danh_sach_TC12(self):
		ds = pages.doc_danh_sach(M.trang_danh_sach(_bon_ho_so()))
		self.assertEqual(len(ds.dong), 4)
		dung = [d for d in ds.dong if so_luu_hanh.cung_so(d.so, "260002566/PCBB-HN")]
		self.assertEqual([d.ma_ho_so for d in dung], ["H26.19-B2"])
		d = dung[0]
		self.assertEqual(
			(d.ho_so_id, d.van_ban_id, d.trang_thai, d.da_cap_nhat), ("4", "14", "Còn hiệu lực", True)
		)
		self.assertIn("lichsu.jsp", d.url_lich_su)
		self.assertTrue(d.url_tep.startswith("https://vimda.moh.gov.vn/documents/"))

	def test_khong_co_du_lieu(self):
		ds = pages.doc_danh_sach(M.trang_danh_sach([]))
		self.assertTrue(ds.khong_co_du_lieu)
		self.assertEqual(ds.dong, [])

	def test_trang_la_la_du_lieu_thieu(self):
		with self.assertRaises(pages.DuLieuThieu):
			pages.doc_danh_sach(M.TRANG_LA)
		doi_cot = M.trang_danh_sach(_bon_ho_so()).replace("<th>Số công bố</th>", "<th>Số hiệu</th>")
		with self.assertRaises(pages.DuLieuThieu):
			pages.doc_danh_sach(doi_cot)

	def test_lich_su_ban_moi_nhat(self):
		ban = pages.doc_lich_su(
			M.trang_lich_su(
				"2402699ĐKLH/BYT-HTTB",
				"X-1",
				[
					("Cấp mới", "5", "50", 0, M.url_tep("BIENBAN_CAPSO_DKLH_5.pdf", 501)),
					("1", "5", "50", 1, M.url_tep("PTN_HOSO_5a.pdf", 502)),
					("2", "5", "50", 2, M.url_tep("PTN_HOSO_5b.pdf", 503)),
				],
			)
		)
		self.assertEqual([b.lan for b in ban], ["Cấp mới", "1", "2"])
		moi = pages.ban_moi_nhat(ban)
		self.assertEqual(moi.lan, "2")
		self.assertIn("lanCapNhat=2", moi.url_chi_tiet)

	def test_chi_tiet(self):
		ct = pages.doc_chi_tiet(
			M.trang_chi_tiet(
				"D",
				phu_luc_url=M.url_tep("PHU_LUC_9.pdf", 901),
				ket_qua=[("Thông tin công bố", M.url_tep("BIENBAN_CAPSO_DKLH_9.pdf", 902))],
				kem_theo=[
					("Giấy ủy quyền của chủ sở hữu thiết bị y tế", "LoA.pdf", M.url_tep("upload_1.pdf", 903)),
					(
						"Giấy chứng nhận đạt tiêu chuẩn quản lý chất lượng ISO 13485",
						"ISO.pdf",
						M.url_tep("upload_2.pdf", 904),
					),
				],
			)
		)
		self.assertEqual(ct.loai, "D")
		self.assertTrue(ct.theo_phu_luc)
		self.assertEqual(len(ct.tep_phu_luc), 1)
		self.assertEqual([t.nhan for t in ct.tep_ket_qua], ["Thông tin công bố"])
		self.assertEqual(len(ct.ho_so_kem_theo), 2)
		self.assertEqual(ct.chu_so_huu, "Hãng Thử Nghiệm")

	def test_thu_hoi(self):
		ds = pages.doc_thu_hoi(
			M.trang_thu_hoi([("000.00.19.H26-1", "21/12/2026", "CÔNG TY A")], "Hiển thị 1 kết quả.")
		)
		self.assertEqual(ds.tong, 1)
		self.assertEqual((ds.dong[0].ma_ho_so, ds.dong[0].ngay_thu_hoi), ("000.00.19.H26-1", "21/12/2026"))
		self.assertTrue(pages.doc_thu_hoi(M.trang_thu_hoi([])).khong_co_du_lieu)

	def test_nhan_ra_bi_chan(self):
		self.assertTrue(pages.bi_chan(M.TRANG_DANG_NHAP))
		self.assertTrue(pages.bi_chan(M.TRANG_CAPTCHA))
		self.assertFalse(pages.bi_chan(M.trang_danh_sach(_bon_ho_so())))


class TestPhuLuc(unittest.TestCase):
	def test_doc_thang_va_noi_dong_ngat_trang(self):
		k = phu_luc.doc_pdf(
			M.pdf_bang(
				[
					["1", "Bom tiem", "BT-1", "A-100; A-200", "Hop", "Nha may X", "So 1 Duong Y", "JAPAN"],
					["", "dien", "", "", "", "", "Khu Z", ""],
				]
			)
		)
		self.assertFalse(k.la_scan)
		self.assertEqual(len(k.dong), 1)
		self.assertEqual(k.dong[0].ten_tbyt, "Bom tiem dien")
		self.assertEqual(k.dong[0].ma_san_pham, "A-100; A-200")

	def test_tieu_de_TT_va_o_tro_sang_noi_khac(self):
		k = phu_luc.doc_pdf(
			M.pdf_bang(
				[
					[
						"1",
						"Dung cu phau thuat",
						"Nhu o phan phu luc ket qua phan loai",
						"Nhu o phan phu luc",
						"",
						"HUIDA",
						"China",
						"CN",
					]
				],
				dau=[
					"TT",
					"Ten trang thiet bi",
					"Chung loai",
					"Ma san pham",
					"Quy cach",
					"Ten co so san xuat",
					"Dia chi",
					"Nuoc",
				],
			)
		)
		self.assertEqual(len(k.dong), 1)
		self.assertTrue(phu_luc.tro_sang_noi_khac(k.dong[0].dict()))
		# tiêu đề bảng và tiêu đề cột lặp lại giữa bảng không thành dòng hàng
		k = phu_luc.doc_pdf(
			M.pdf_bang(
				[
					["1", "May A", "A-1", "A-1X", "", "NM", "DC", "VN"],
					["BANG KE CHI TIET", "", "", "", "", "", "", ""],
					[
						"STT",
						"Ten thiet bi y te",
						"Chung loai",
						"Ma san pham",
						"Quy cach",
						"Ten co so san xuat",
						"Dia chi",
						"Nuoc",
					],
					["2", "May B", "B-1", "B-1X", "", "NM", "DC", "VN"],
				]
			)
		)
		self.assertEqual([d.ma_san_pham for d in k.dong], ["A-1X", "B-1X"])
		self.assertFalse(
			phu_luc.tro_sang_noi_khac({"chung_loai": "Streamline Blade", "ma_san_pham": "CT-0414"})
		)

	def test_TC14_scan(self):
		k = phu_luc.doc_pdf(M.pdf_scan())
		self.assertTrue(k.la_scan)
		self.assertEqual(k.dong, [])

	def test_claude_duoc_kiem_chung(self):
		chu = "BANG KE CHI TIET\n1 Bom tiem dien  Model SP-8800  Ma: SP-8800-A; SP-8800-B  AMPALL Co., Ltd."

		class KQ:
			def __init__(self, text):
				self.text = text

		def dung(*a, **k):
			return KQ(
				'[{"stt":"1","ten_tbyt":"Bom tiem dien","chung_loai":"SP-8800","ma_san_pham":"SP-8800-A; SP-8800-B"}]'
			)

		def bia(*a, **k):
			return KQ('[{"stt":"1","ten_tbyt":"Bom tiem","chung_loai":"SP-8800","ma_san_pham":"SP-9999"}]')

		dong = phu_luc.boc_bang_claude(chu, goi=dung)
		self.assertEqual(dong[0].cach_doc, "Claude")
		with self.assertRaises(phu_luc.ClaudeLoi):
			phu_luc.boc_bang_claude(chu, goi=bia)
		with self.assertRaises(phu_luc.ClaudeLoi):
			phu_luc.boc_bang_claude(chu, goi=lambda *a, **k: KQ("tôi không biết"))

		def loi(*a, **k):
			raise RuntimeError("hết ngân sách")

		with self.assertRaises(phu_luc.ClaudeLoi):
			phu_luc.boc_bang_claude(chu, goi=loi)


class TestClient(unittest.TestCase):
	def _client(self, dt):
		gio = M.GioGia()
		cl = C.VimdaClient(nhip=C.NhipCucBo(2, ngu=gio.ngu, gio=gio.gio), phien=M.PhienGia(dt), ngu=gio.ngu)
		return cl, gio

	def test_nhip_toi_thieu_2_giay(self):
		cl, gio = self._client(lambda u: (200, M.trang_danh_sach(_bon_ho_so()), "text/html"))
		cl.tim("1")
		cl.tim("2")
		cl.tim("3")
		self.assertEqual(gio.ngu_list, [2.0, 2.0])
		self.assertEqual(cl.so_yeu_cau, 3)
		self.assertEqual(C.NhipCucBo(0.5).khoang, 2.0, "sàn 2 giây")

	def test_thu_lai_3_lan_2_4_8(self):
		cl, gio = self._client(lambda u: (503, "loi", "text/html"))
		with self.assertRaises(C.LoiVIMDA):
			cl.tim("1")
		self.assertEqual(cl.so_yeu_cau, 4)
		cho = [x for x in gio.ngu_list]
		# 2/4/8 giữa các lần thử; nhịp 2 giây đã được thỏa bởi chính khoảng chờ nên không ngủ thêm
		self.assertEqual(cho, [2, 4, 8])

	def test_thu_lai_roi_thanh_cong(self):
		dem = {"n": 0}

		def dt(u):
			dem["n"] += 1
			return (
				(502, "x", "text/html")
				if dem["n"] < 3
				else (200, M.trang_danh_sach(_bon_ho_so()), "text/html")
			)

		cl, _ = self._client(dt)
		ds, ph = cl.tim("1")
		self.assertEqual(len(ds.dong), 4)
		self.assertEqual(ph.so_lan_goi, 3)

	def test_bi_chan_khong_thu_lai(self):
		for dt in (
			lambda u: (403, "cam", "text/html"),
			lambda u: (429, "cham lai", "text/html"),
			lambda u: (200, M.TRANG_CAPTCHA, "text/html"),
			lambda u: (200, M.TRANG_DANG_NHAP, "text/html"),
		):
			cl, _ = self._client(dt)
			with self.assertRaises(C.BiChan):
				cl.tim("1")
			self.assertEqual(cl.so_yeu_cau, 1)

	def test_TC16_trang_thieu_bang_3_lan(self):
		cl, gio = self._client(lambda u: (200, M.TRANG_LA, "text/html"))
		with self.assertRaises(pages.DuLieuThieu):
			cl.tim("1")
		self.assertEqual(cl.so_yeu_cau, 3)

	def test_chi_goi_vimda_https(self):
		cl, _ = self._client(lambda u: (200, "", "text/html"))
		for u in (
			"http://vimda.moh.gov.vn/x",
			"https://example.com/x",
			"https://vimda.moh.gov.vn.evil.com/x",
		):
			with self.assertRaises(C.LoiVIMDA):
				cl._goi(u)
		self.assertEqual(cl.so_yeu_cau, 0)

	def test_tai_tep_nhan_html_la_loi(self):
		cl, _ = self._client(lambda u: (200, "<html>loi</html>", "text/html"))
		with self.assertRaises(C.LoiVIMDA):
			cl.tai_tep("https://vimda.moh.gov.vn/documents/1/a.pdf?fileId=1")

	def test_ca_bundle_co_trung_gian_globalsign(self):
		duong = C.ca_bundle()
		with open(duong) as f:
			nd = f.read()
		with open(C._TEP_TRUNG_GIAN) as f:
			self.assertIn(f.read().strip(), nd)
		import certifi

		self.assertGreater(len(nd), os.path.getsize(certifi.where()))


class TestTrangThat(FrappeTestCase):
	"""Trang thật đã khảo sát (ngoài git). Bỏ qua khi site_config không có `tbyt_vimda_fixture_dir`."""

	def setUp(self):
		self.thu_muc = frappe.conf.get("tbyt_vimda_fixture_dir")
		if not self.thu_muc or not os.path.isdir(self.thu_muc):
			self.skipTest("không có thư mục trang thật")

	def _doc(self, ten):
		p = os.path.join(self.thu_muc, ten)
		if not os.path.exists(p):
			self.skipTest(f"thiếu {ten}")
		with open(p, encoding="utf-8") as f:
			return f.read()

	def test_bon_ho_so_cung_phan_so(self):
		ds = pages.doc_danh_sach(self._doc("p02_get_kw.html"))
		self.assertEqual(
			sorted(d.so for d in ds.dong),
			["260002566/PCBA-HCM", "260002566/PCBA-HN", "260002566/PCBB-HCM", "260002566/PCBB-HN"],
		)

	def test_lich_su_va_chi_tiet_D(self):
		ban = pages.doc_lich_su(self._doc("p05_lichsu_331694.html"))
		self.assertEqual(pages.ban_moi_nhat(ban).lan, "2")
		ct = pages.doc_chi_tiet(self._doc("p06_detail_113747_lan2.html"))
		self.assertEqual(ct.loai, "D")
		self.assertIn("9-ITV05F180/60", ct.ma_san_pham)

	def test_chi_tiet_B_theo_phu_luc(self):
		ct = pages.doc_chi_tiet(self._doc("p03_detail_740401.html"))
		self.assertEqual(ct.loai, "B")
		self.assertTrue(ct.theo_phu_luc)
		self.assertEqual(len(ct.tep_phu_luc), 1)

	def test_thu_hoi_va_bien_mat(self):
		self.assertGreater(len(pages.doc_thu_hoi(self._doc("p13_thuhoi_ngay.html")).dong), 100)
		self.assertTrue(pages.doc_danh_sach(self._doc("p10_kw_mahoso_thuhoi.html")).khong_co_du_lieu)

	def test_phu_luc_that(self):
		p = os.path.join(self.thu_muc, "files", "f01_PHU_LUC_2003201.bin")
		if not os.path.exists(p):
			self.skipTest("thiếu tệp phụ lục")
		with open(p, "rb") as f:
			k = phu_luc.doc_pdf(f.read())
		self.assertEqual(len(k.dong), 17)
		self.assertEqual(k.dong[0].ma_san_pham, "CT-0100")
