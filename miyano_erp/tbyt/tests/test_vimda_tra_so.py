# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Đọc trang VIMDA và tra trọn một số, trên hồ sơ mẫu đã lưu. Không gọi mạng."""

import json
from pathlib import Path

from frappe.tests.utils import FrappeTestCase

from miyano_erp.tbyt.so_luu_hanh import chuan_hoa_so
from miyano_erp.tbyt.vimda import doc_trang, tra_so
from miyano_erp.tbyt.vimda.ket_noi import LoiVimda

MAU = Path(__file__).parent / "vimda_mau"
KQ = "_vanbancongbo_WAR_trangthietbiyteportlet_"
TH = "_vanbanthuhoi_WAR_trangthietbiyteportlet_"


def doc_mau(ten: str) -> str:
	return (MAU / ten).read_text(encoding="utf-8")


class PhienGia:
	"""Đứng thay PhienVimda: trả hồ sơ mẫu theo loại trang, ghi lại mọi yêu cầu."""

	def __init__(self, thu_muc="", *, danh_sach=None, thu_hoi=None, goi_y=None, chi_tiet=None, trang=None):
		self.thu_muc = thu_muc
		self.danh_sach = danh_sach or (thu_muc and f"{thu_muc}/danh_sach.html") or "khong_co_du_lieu.html"
		self.thu_hoi = thu_hoi or "thu_hoi_khong_co.html"
		self.goi_y = goi_y or "khong_co_du_lieu.html"
		self.chi_tiet = chi_tiet or f"{thu_muc}/chi_tiet.html"
		self.trang = trang or {}  # số trang -> mẫu, cho danh sách nhiều trang
		self.goi = []

	def lay_trang(self, url, tham_so=None, *, kiem=None):
		tham_so = tham_so or {}
		if "van-ban-thu-hoi" in url:
			loai, ten = "thu_hoi", self.thu_hoi
			self.goi.append((loai, tham_so[TH + "keyword"]))
		elif "lichsu.jsp" in url:
			loai, ten = "lich_su", f"{self.thu_muc}/lich_su.html"
			self.goi.append((loai, url))
		elif "xemhoso" in url:
			loai, ten = "chi_tiet", self.chi_tiet
			self.goi.append((loai, url))
		elif tham_so.get(KQ + "keyword"):
			cur = tham_so[KQ + "cur"]
			ten = self.trang.get(cur, "khong_co_du_lieu.html") if self.trang else self.danh_sach
			self.goi.append(("danh_sach", tham_so[KQ + "keyword"]))
		else:
			ten = self.goi_y
			self.goi.append(("goi_y", (tham_so.get(KQ + "tenTTBYT"), tham_so.get(KQ + "tenDoanhNghiep"))))
		html = ten if ten.startswith("<") else doc_mau(ten)
		if kiem:
			kiem(html)
		return html

	def loai_da_goi(self):
		return [loai for loai, _gia_tri in self.goi]


def bang_thu_hoi(*ma_ho_so):
	dong = "".join(f"<tr><td>1</td><td>{ma}</td><td></td><td></td><td></td></tr>" for ma in ma_ho_so)
	return (
		"<table class='oep-table'><tr><th>STT</th><th>Mã hồ sơ</th><th>Thông tin hồ sơ</th>"
		f"<th>Tên doanh nghiệp</th><th>Văn bản thu hồi</th></tr>{dong}</table>"
	)


class TestDocTrang(FrappeTestCase):
	def test_trang_hong_khong_phai_khong_thay(self):
		dang_nhap = "<html><body><form><input name='_58_login'></form></body></html>"
		chi_co_tieu_de = doc_mau("khong_co_du_lieu.html").replace("Không có dữ liệu", "")
		for html in (doc_mau("thieu_bang.html"), dang_nhap, chi_co_tieu_de):
			for doc in (doc_trang.doc_danh_sach, doc_trang.doc_thu_hoi, doc_trang.doc_lich_su):
				with self.assertRaises(LoiVimda):
					doc(html)
			with self.assertRaises(LoiVimda):
				doc_trang.doc_chi_tiet(html)

	def test_khong_lan_bang_cua_trang_khac(self):
		with self.assertRaises(LoiVimda):
			doc_trang.doc_thu_hoi(doc_mau("d_bung_du/danh_sach.html"))
		with self.assertRaises(LoiVimda):
			doc_trang.doc_danh_sach(doc_mau("thu_hoi.html"))

	def test_khong_co_du_lieu(self):
		html = doc_mau("khong_co_du_lieu.html")
		self.assertEqual(doc_trang.doc_danh_sach(html), [])
		self.assertEqual(doc_trang.doc_thu_hoi(doc_mau("thu_hoi_khong_co.html")), set())

	def test_doc_thu_hoi(self):
		self.assertEqual(doc_trang.doc_thu_hoi(doc_mau("thu_hoi.html")), {"000.00.19.H26-241002-0013"})

	def test_doc_lich_su(self):
		dong = doc_trang.doc_lich_su(doc_mau("d_bung_du/lich_su.html"))
		self.assertEqual([d.lan_cap_nhat for d in dong], [0, 1, 2])
		self.assertEqual({d.so for d in dong}, {"2402699ĐKLH/BYT-HTTB"})
		self.assertTrue(all("xemhoso" in d.url_chi_tiet for d in dong))

	def test_tep_dinh_kem(self):
		tep = doc_trang.doc_chi_tiet(doc_mau("c_bom_tiem_dien/chi_tiet.html")).tep
		nhan = {t.nhan: t.url for t in tep}
		self.assertIn("Thông tin công bố", nhan)
		self.assertIn("fileId=83799195", nhan["Văn bản đề nghị cấp mới số lưu hành"])
		self.assertIn("Giấy chứng nhận đạt tiêu chuẩn quản lý chất lượng ISO 13485", nhan)
		self.assertEqual(len(tep), len({t.url for t in tep}))

	def test_link_phu_luc_theo_o_khong_theo_chu(self):
		tep = doc_trang.doc_chi_tiet(doc_mau("d_chi_phau_thuat/chi_tiet.html")).tep
		phu_luc = [t for t in tep if t.nhan == "Theo phụ lục"]
		self.assertEqual(len(phu_luc), 1)
		# ô chỉ có chữ "ARES" mang link vẫn là phụ lục
		html = doc_mau("d_chi_phau_thuat/chi_tiet.html").replace(">Theo phụ lục</span>", ">ARES</span>")
		self.assertIn(phu_luc[0], doc_trang.doc_chi_tiet(html).tep)


class TestTraSo(FrappeTestCase):
	def test_phan_so(self):
		self.assertEqual(tra_so.phan_so("260002566/PCBB-HN"), "260002566")
		self.assertEqual(tra_so.phan_so("2602598ĐKLH/HTTB-ĐKKD"), "2602598")

	def test_dung_hau_to(self):
		for so, thu_muc, ten in (
			("260002566/PCBB-HN", "b_ham_thao_lap", "HÀM THÁO LẮP KHUNG IN 3D CROMCOBALT"),
			("260002566/PCBB-HCM", "b_banh_vet_mo", "Hệ thống banh vết mổ"),
		):
			ho_so = tra_so.tra(PhienGia(thu_muc), so)
			self.assertEqual((ho_so.so, ho_so.chi_tiet.ten), (so, ten))

	def test_so_go_thua_khoang_trang(self):
		phien = PhienGia("c_bom_tiem_dien")
		ho_so = tra_so.tra(phien, "2602598 ĐKLH/HTTB-ĐKKD ")
		self.assertTrue(ho_so.tim_thay)

	def test_ban_cap_nhat_moi_nhat(self):
		phien = PhienGia("d_bung_du")
		ho_so = tra_so.tra(phien, "2402699ĐKLH/BYT-HTTB")
		self.assertEqual(ho_so.chi_tiet.loai, "D")
		self.assertEqual([d.lan_cap_nhat for d in ho_so.ban_truoc], [1, 0])
		self.assertEqual(phien.loai_da_goi(), ["danh_sach", "chi_tiet", "thu_hoi", "lich_su"])

	def test_nhieu_dong_cung_so_lay_lan_lon_nhat(self):
		goc = doc_mau("d_bung_du/danh_sach.html")
		dong = goc[
			goc.rindex("<tr", 0, goc.index("19010559/")) : goc.index("</tr>", goc.index("19010559/")) + 5
		]
		cu = dong.replace("Đã cập nhật lần 2", "Đã cập nhật lần 1").replace("19010559/", "cu/")
		phien = PhienGia("d_bung_du", danh_sach=goc.replace(dong, cu + dong))
		self.assertEqual(tra_so.tra(phien, "2402699ĐKLH/BYT-HTTB").ma_ho_so, "19010559/ĐKLH-BYT-TB-CT")

	def test_so_yeu_cau_toi_thieu(self):
		phien = PhienGia("a_oy_osr")
		tra_so.tra(phien, "240001800/PCBA-HN", ten="Dung dịch rửa", doanh_nghiep="Thiên An")
		self.assertEqual(phien.loai_da_goi(), ["danh_sach", "chi_tiet", "thu_hoi"])

	def test_so_dang_cu(self):
		phien = PhienGia(goi_y="c_bom_tiem_dien/danh_sach.html")
		ho_so = tra_so.tra(phien, "12345NK/BYT-TB-CT", ten="Bơm tiêm điện", doanh_nghiep="AN SINH")
		self.assertFalse(ho_so.tim_thay)
		self.assertIsNone(ho_so.chi_tiet)
		self.assertEqual(ho_so.so, "12345NK/BYT-TB-CT")
		self.assertEqual(phien.loai_da_goi().count("danh_sach"), 2)
		self.assertIn(("goi_y", ("Bơm tiêm điện", "AN SINH")), phien.goi)
		self.assertEqual([d.so for d in ho_so.goi_y], ["2602598ĐKLH/HTTB-ĐKKD"])
		self.assertEqual((ho_so.ma_ho_so, ho_so.trang_thai, ho_so.url), ("", "", ""))

	def test_so_dang_cu_khong_ket_luan_thu_hoi(self):
		"""Ô keyword khớp một phần: dòng thu hồi của số cũ chỉ đủ để nghi, không để kết luận."""
		for so in ("12345NK/BYT-TB-CT", "PCBB-HN", "0002566/PCBB-HN", "260002566"):
			phien = PhienGia(thu_hoi="thu_hoi.html", goi_y="c_bom_tiem_dien/danh_sach.html")
			ho_so = tra_so.tra(phien, f" {so} ", ten="Bơm tiêm điện")
			self.assertIn(("thu_hoi", so), phien.goi, so)
			self.assertEqual(
				(ho_so.tim_thay, ho_so.bi_thu_hoi, ho_so.nghi_thu_hoi, ho_so.ma_ho_so),
				(False, False, True, ""),
				so,
			)
			self.assertEqual(len(ho_so.goi_y), 1, so)

	def test_so_dang_cu_khong_co_o_trang_thu_hoi(self):
		phien = PhienGia()
		self.assertFalse(tra_so.tra(phien, "12345NK/BYT-TB-CT").nghi_thu_hoi)
		self.assertIn("thu_hoi", phien.loai_da_goi())

	def test_so_dang_cu_thay_o_trang_ket_qua_tra_bang_ma_ho_so(self):
		so = "12345NK/BYT-TB-CT"
		danh_sach = doc_mau("a_oy_osr/danh_sach.html").replace("240001800/PCBA-HN", so)
		phien = PhienGia("a_oy_osr", danh_sach=danh_sach, thu_hoi="thu_hoi_khong_co.html")
		ho_so = tra_so.tra(phien, so)
		self.assertIn(("thu_hoi", "000.00.19.H26-240819-0025"), phien.goi)
		self.assertEqual((ho_so.tim_thay, ho_so.nghi_thu_hoi), (True, False))

	def test_chi_co_o_trang_thu_hoi(self):
		for so in ("2401234ĐKLH/BYT-HTTB", "240009999/PCBA-HN"):
			phien = PhienGia(thu_hoi="thu_hoi.html")
			ho_so = tra_so.tra(phien, so, ten="Máy thở")
			self.assertEqual((ho_so.tim_thay, ho_so.bi_thu_hoi), (True, True))
			self.assertEqual(ho_so.ma_ho_so, "000.00.19.H26-241002-0013")
			self.assertIsNone(ho_so.chi_tiet)
			self.assertIn(("thu_hoi", so), phien.goi)
			self.assertNotIn("goi_y", phien.loai_da_goi())

	def test_thu_hoi(self):
		ma = "000.00.19.H26-240819-0025"
		phien = PhienGia("a_oy_osr", thu_hoi=bang_thu_hoi(ma))
		ho_so = tra_so.tra(phien, "240001800/PCBA-HN")
		self.assertTrue(ho_so.bi_thu_hoi)
		self.assertIn(("thu_hoi", ma), phien.goi)
		self.assertIsNotNone(ho_so.chi_tiet)

		phien = PhienGia("a_oy_osr", thu_hoi=bang_thu_hoi(ma + "9"))
		self.assertFalse(tra_so.tra(phien, "240001800/PCBA-HN").bi_thu_hoi)

	def test_dong_dung_so_o_trang_sau(self):
		"""Danh sách nhiều trang thì phải đọc hết, không kết luận từ trang đầu."""
		trang_1 = co_trang_sau(doc_mau("c_myoglobin/danh_sach.html"))
		phien = PhienGia("a_oy_osr", trang={1: trang_1, 2: "a_oy_osr/danh_sach.html"})
		self.assertTrue(tra_so.tra(phien, "240001800/PCBA-HN").tim_thay)

	def test_qua_nhieu_trang_thi_bao_loi(self):
		class PhienVoTan(PhienGia):
			def lay_trang(self, url, tham_so=None, *, kiem=None):
				cur = tham_so[KQ + "cur"]
				return co_trang_sau(doc_mau("c_myoglobin/danh_sach.html")).replace(
					"000.00.04", f"{cur}.00.04"
				)

		with self.assertRaises(LoiVimda):
			tra_so.tra(PhienVoTan(), "240001800/PCBA-HN")

	def test_phu_luc_o_o_thong_tin(self):
		ct = tra_so.tra(PhienGia("a_oy_osr"), "240001800/PCBA-HN").chi_tiet
		self.assertEqual(ct.chung_loai, ["Theo phụ lục"])
		self.assertIn("fileId=57344854", next(t.url for t in ct.tep if t.nhan == "Theo phụ lục"))

	def test_trang_chi_tiet_hong(self):
		with self.assertRaises(LoiVimda):
			tra_so.tra(PhienGia("a_oy_osr", chi_tiet="thieu_bang.html"), "240001800/PCBA-HN")

	def test_muoi_hai_ho_so(self):
		thu_muc_mau = sorted(p.parent.name for p in MAU.glob("*/mong_doi.json"))
		self.assertGreaterEqual(len(thu_muc_mau), 12)
		for thu_muc in thu_muc_mau:
			with self.subTest(thu_muc):
				mong = json.loads(doc_mau(f"{thu_muc}/mong_doi.json"))
				ho_so = tra_so.tra(PhienGia(thu_muc), mong["so"])
				ct = ho_so.chi_tiet
				for truong in ("so", "ma_ho_so", "trang_thai", "bi_thu_hoi"):
					self.assertEqual(getattr(ho_so, truong), mong[truong], truong)
				for truong in ("loai", "ngay_cap", "ten", "chu_so_huu"):
					self.assertEqual(getattr(ct, truong), mong[truong], truong)
				# ô ghi "Theo phụ lục" thì danh mục nằm ở phụ lục, việc của phu_luc
				if ct.chung_loai != ["Theo phụ lục"] and mong["vi_tri_phu_luc"] == "Văn bản đề nghị":
					# một ô viết "… VÀ …" để nối hai chủng loại, nên so theo chuỗi
					self.assertEqual(
						" ".join(ct.chung_loai).replace(" VÀ ", " "), " ".join(mong["chung_loai"])
					)
					self.assertEqual(ct.co_so_san_xuat, mong["co_so_san_xuat"][0])
				self.assertEqual(
					[chuan_hoa_so(t.url) for t in ct.tep if t.nhan.startswith("Thông tin công bố")],
					[t["url"] for t in mong["tep"] if t["nhan"].startswith("Thông tin công bố")],
				)


def co_trang_sau(html: str) -> str:
	vi_tri = html.index('ocerSearchContainerPageIterator">') + len('ocerSearchContainerPageIterator">')
	return html[:vi_tri] + "<a href='#'>Sau</a>" + html[vi_tri:]
