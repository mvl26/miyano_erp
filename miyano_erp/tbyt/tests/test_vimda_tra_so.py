# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Đọc trang VIMDA và tra trọn một số, trên hồ sơ mẫu đã lưu. Không gọi mạng."""

import json
from pathlib import Path

import frappe
from bs4 import BeautifulSoup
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
	"""Đứng thay PhienVimda: trả hồ sơ mẫu theo loại trang, ghi lại mọi yêu cầu.

	Ô keyword như cổng thật: khớp chuỗi con, không bỏ khoảng trắng, dấu, hoa thường.
	"""

	def __init__(
		self,
		thu_muc="",
		*,
		danh_sach=None,
		thu_hoi=None,
		so_thu_hoi="",
		goi_y=None,
		chi_tiet=None,
		trang=None,
	):
		self.so_thu_hoi = so_thu_hoi  # số của hồ sơ trong bảng thu hồi: bảng không hiện cột này
		self.thu_muc = thu_muc
		self.danh_sach = danh_sach or (thu_muc and f"{thu_muc}/danh_sach.html") or "khong_co_du_lieu.html"
		self.thu_hoi = thu_hoi or "thu_hoi_khong_co.html"
		self.goi_y = goi_y or "khong_co_du_lieu.html"
		self.chi_tiet = chi_tiet or f"{thu_muc}/chi_tiet.html"
		self.trang = trang or {}  # số trang -> mẫu, cho danh sách nhiều trang
		self.goi = []

	def lay_trang(self, url, tham_so=None, *, kiem=None):
		tham_so = tham_so or {}
		tu_khoa = None
		if "van-ban-thu-hoi" in url:
			tu_khoa = tham_so[TH + "keyword"]
			ten = self.trang_thu_hoi(tham_so[TH + "cur"])
			self.goi.append(("thu_hoi", tu_khoa))
		elif "lichsu.jsp" in url and "xemhoso" not in url:  # link trong popup mang redirect về popup
			loai, ten = "lich_su", f"{self.thu_muc}/lich_su.html"
			self.goi.append((loai, url))
		elif "xemhoso" in url:
			loai, ten = "chi_tiet", self.chi_tiet
			self.goi.append((loai, url))
		elif tham_so.get(KQ + "keyword"):
			tu_khoa = tham_so[KQ + "keyword"]
			cur = tham_so[KQ + "cur"]
			ten = self.trang.get(cur, "khong_co_du_lieu.html") if self.trang else self.danh_sach
			self.goi.append(("danh_sach", tham_so[KQ + "keyword"]))
		else:
			ten = self.goi_y
			self.goi.append(("goi_y", (tham_so.get(KQ + "tenTTBYT"), tham_so.get(KQ + "tenDoanhNghiep"))))
		html = ten if ten.startswith("<") else doc_mau(ten)
		if tu_khoa is not None:
			html = self.loc(html, tu_khoa, self.so_thu_hoi if "van-ban-thu-hoi" in url else "")
		if kiem:
			kiem(html)
		return html

	def trang_thu_hoi(self, cur):
		if isinstance(self.thu_hoi, dict):
			return self.thu_hoi[cur]
		return self.thu_hoi

	@staticmethod
	def loc(html, tu_khoa, so_an):
		"""Bỏ các dòng mà mã hồ sơ, số công bố đều không chứa từ khoá."""
		trang = BeautifulSoup(html, "html.parser")
		dong = [tr for tr in trang.select("table.oep-table tr") if tr.find("td", recursive=False)]
		bo = []
		for tr in dong:
			o = tr.find_all("td", recursive=False)
			cot = o[1:3] if len(o) == 8 else o[1:2]
			if not any(tu_khoa in gia_tri for gia_tri in [so_an, *(td.get_text().strip() for td in cot)]):
				bo.append(tr)
		if not bo:
			return html
		if len(bo) == len(dong):
			return doc_mau("thu_hoi_khong_co.html" if so_an or len(o) == 5 else "khong_co_du_lieu.html")
		for tr in bo:
			tr.decompose()
		return str(trang)

	def loai_da_goi(self):
		return [loai for loai, _gia_tri in self.goi]


def bang_thu_hoi(*ma_ho_so, chu="Đã thu hồi", thanh=""):
	dong = "".join(f"<tr><td>1</td><td>{ma}</td><td>{chu}</td><td></td><td></td></tr>" for ma in ma_ho_so)
	return (
		"<table class='oep-table'><tr><th>STT</th><th>Mã hồ sơ</th><th>Thông tin hồ sơ</th>"
		f"<th>Tên doanh nghiệp</th><th>Văn bản thu hồi</th></tr>{dong}</table>"
		f"<div class='taglib-page-iterator'>{thanh}</div>"
	)


class PhienHaiHoSo(PhienGia):
	"""Một số có hai hồ sơ của hai công ty, như số 2100031ĐKLH/BYT-TB-CT trên cổng thật."""

	def __init__(self, so, thu_muc=("d_chi_phau_thuat", "c_bom_tiem_dien"), **them):
		cac_dong = {}
		cac_trang = []
		for tm in thu_muc:
			(dong,) = doc_trang.doc_danh_sach(doc_mau(f"{tm}/danh_sach.html"))
			cac_dong[dong.url_chi_tiet] = tm
			html = doc_mau(f"{tm}/danh_sach.html").replace(dong.so, so)
			cac_trang.append(BeautifulSoup(html, "html.parser"))
		cac_tr = [
			next(tr for tr in trang.select("table.oep-table tr") if tr.find("td", recursive=False))
			for trang in cac_trang
		]
		for tr in reversed(cac_tr[1:]):
			cac_tr[0].insert_after(tr.extract())
		super().__init__(danh_sach=str(cac_trang[0]), **them)
		self.cac_dong = cac_dong

	def lay_trang(self, url, tham_so=None, *, kiem=None):
		if url in self.cac_dong:
			self.chi_tiet = f"{self.cac_dong[url]}/chi_tiet.html"
		return super().lay_trang(url, tham_so, kiem=kiem)


def doi_cot(html, i, j):
	"""Đổi chỗ hai cột của bảng, cả tiêu đề lẫn dữ liệu."""
	trang = BeautifulSoup(html, "html.parser")
	for tr in trang.select_one("table.oep-table").find_all("tr"):
		o = tr.find_all(["th", "td"], recursive=False)
		moi = list(o)
		moi[i], moi[j] = o[j], o[i]
		for the in o:
			the.extract()
		for the in moi:
			tr.append(the)
	return str(trang)


def co_thanh(html, noi_dung):
	"""Đặt nội dung vào thanh phân trang (mẫu có thanh trống)."""
	moc = 'ocerSearchContainerPageIterator">'
	vi_tri = html.index(moc) + len(moc)
	return html[:vi_tri] + noi_dung + html[vi_tri:]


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

	def test_doi_cho_cot_thi_bao_loi(self):
		for mau, doc, cot in (
			("a_oy_osr/danh_sach.html", doc_trang.doc_danh_sach, (1, 2)),
			("thu_hoi.html", doc_trang.doc_thu_hoi, (1, 3)),
			("d_bung_du/lich_su.html", doc_trang.doc_lich_su, (1, 2)),
		):
			with self.subTest(mau), self.assertRaises(LoiVimda):
				doc(doi_cot(doc_mau(mau), *cot))

	def test_o_so_hoac_ma_ho_so_trong_thi_bao_loi(self):
		danh_sach = doc_mau("a_oy_osr/danh_sach.html")
		for gia_tri in ("240001800/PCBA-HN", "000.00.19.H26-240819-0025"):
			with self.subTest(gia_tri), self.assertRaises(LoiVimda):
				doc_trang.doc_danh_sach(danh_sach.replace(f">{gia_tri}<", "><"))
		with self.assertRaises(LoiVimda):
			doc_trang.doc_thu_hoi(bang_thu_hoi(""))

	def test_o_trang_thai_trong_thi_bao_loi(self):
		"""Trống không phải là hết hiệu lực: coi như trang hỏng, không được tắt mua bán vì nó."""
		trang = BeautifulSoup(doc_mau("a_oy_osr/danh_sach.html"), "html.parser")
		o = next(td for td in trang.select("table.oep-table td") if td.get_text().strip() == "Còn hiệu lực")
		o.clear()
		with self.assertRaises(LoiVimda):
			doc_trang.doc_danh_sach(str(trang))

	def test_lan_dieu_chinh_la_thi_bao_loi(self):
		html = doc_mau("d_bung_du/lich_su.html").replace("Cấp mới\n</label>", "Đính chính\n</label>")
		with self.assertRaises(LoiVimda):
			doc_trang.doc_lich_su(html)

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

	def test_mot_so_hai_ho_so(self):
		"""Hai công ty cùng số: hai hồ sơ riêng, hồ sơ này không phải bản trước của hồ sơ kia."""
		phien = PhienHaiHoSo("2100031ĐKLH/BYT-TB-CT")
		ho_so = tra_so.tra(phien, "2100031ĐKLH/BYT-TB-CT")
		(khac,) = ho_so.ho_so_khac
		self.assertNotEqual(ho_so.ma_ho_so, khac.ma_ho_so)
		self.assertEqual((ho_so.chi_tiet.loai, khac.chi_tiet.loai), ("D", "C"))
		self.assertEqual((ho_so.ban_truoc, khac.ban_truoc), ([], []))

		phien = PhienHaiHoSo("2100031ĐKLH/BYT-TB-CT", thu_hoi=bang_thu_hoi(khac.ma_ho_so))
		ho_so = tra_so.tra(phien, "2100031ĐKLH/BYT-TB-CT")
		self.assertEqual((ho_so.bi_thu_hoi, ho_so.ho_so_khac[0].bi_thu_hoi), (False, True))

	def test_ho_so_da_duyet_bi_thu_hoi_khong_bi_che(self):
		"""Hồ sơ bị thu hồi mất khỏi trang Kết quả, hồ sơ cùng số của công ty khác vẫn còn."""
		so = "240001800/PCBA-HN"
		phien = PhienGia("a_oy_osr", thu_hoi=bang_thu_hoi("ho-so-da-duyet"))
		ho_so = tra_so.tra(phien, so, ma_da_duyet={"ho-so-da-duyet", "000.00.19.H26-240819-0025"})
		(khac,) = ho_so.ho_so_khac
		self.assertEqual((ho_so.bi_thu_hoi, khac.bi_thu_hoi, khac.ma_ho_so), (False, True, "ho-so-da-duyet"))
		self.assertEqual(tra_so.tra(PhienGia("a_oy_osr"), so, ma_da_duyet={"ma-cu"}).ho_so_khac, [])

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

	def test_goi_y_loi_khong_hong_ca_luot(self):
		class HongGoiY(PhienGia):
			def lay_trang(self, url, tham_so=None, *, kiem=None):
				html = super().lay_trang(url, tham_so, kiem=kiem)
				if self.goi[-1][0] == "goi_y":
					raise LoiVimda("hỏng")
				return html

		so_loi = frappe.db.count("Error Log")
		ho_so = tra_so.tra(HongGoiY(), "12345NK/BYT-TB-CT", ten="Bơm tiêm điện")
		self.assertEqual((ho_so.tim_thay, ho_so.goi_y), (False, []))
		self.assertEqual(frappe.db.count("Error Log"), so_loi + 1)

	def test_so_dong_moi_trang_trong_muc_cong_cho_chon(self):
		self.assertLessEqual(tra_so.MOI_TRANG, 75)

	def test_so_dang_cu_khong_ket_luan_thu_hoi(self):
		"""Ô keyword khớp một phần: dòng thu hồi của số cũ chỉ đủ để nghi, không để kết luận."""
		for so in ("12345NK/BYT-TB-CT", "PCBB-HN", "0002566/PCBB-HN", "260002566"):
			phien = PhienGia(thu_hoi="thu_hoi.html", so_thu_hoi=so, goi_y="c_bom_tiem_dien/danh_sach.html")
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
			phien = PhienGia(thu_hoi="thu_hoi.html", so_thu_hoi=so)
			ho_so = tra_so.tra(phien, so, ten="Máy thở")
			self.assertEqual((ho_so.tim_thay, ho_so.bi_thu_hoi), (True, True))
			self.assertEqual(ho_so.ma_ho_so, "000.00.19.H26-241002-0013")
			self.assertIsNone(ho_so.chi_tiet)
			self.assertIn(("thu_hoi", so), phien.goi)
			self.assertNotIn("goi_y", phien.loai_da_goi())

	def test_so_cut_hau_to_la_hoac_nhieu_ho_so_chi_nghi(self):
		"""Chỉ kết luận khi số đủ trọn một hậu tố đã biết và cổng trả đúng một mã hồ sơ."""
		mot = bang_thu_hoi("ho-so-1")
		for so, bang in (
			("240009999/PCBA-H", mot),
			("240009999/PCBA-HNX", mot),
			("240009999/PCBA-DN", mot),
			("2401234ĐKLH/BYT", mot),
			("2401234ĐKLH/BYT-TB", mot),
			("240009999/PCBA-HN", bang_thu_hoi("ho-so-1", "ho-so-2")),
			("240009999/PCBA-HN", bang_thu_hoi("ho-so-1", thanh="1 của 2")),
			("240009999/PCBA-HN", bang_thu_hoi("ho-so-1", chu="Đang xem xét")),
		):
			ho_so = tra_so.tra(PhienGia(thu_hoi=bang, so_thu_hoi=so), so)
			self.assertEqual(
				(ho_so.tim_thay, ho_so.bi_thu_hoi, ho_so.nghi_thu_hoi), (False, False, True), (so, bang)
			)

	def test_hau_to_da_biet_thi_ket_luan(self):
		for so in (
			"240009999/PCBA-HCM",
			"240009999/PCBB-BYT",
			"2401234ĐKLH/BYT-TB-CT",
			"2401234ĐKLH/HTTB-ĐKKD",
		):
			ho_so = tra_so.tra(PhienGia(thu_hoi=bang_thu_hoi("ho-so-1"), so_thu_hoi=so), so)
			self.assertEqual((ho_so.bi_thu_hoi, ho_so.ma_ho_so), (True, "ho-so-1"), so)

	def test_thu_hoi_theo_ma_o_trang_sau(self):
		ma = "000.00.19.H26-240819-0025"
		bang = {1: bang_thu_hoi(ma + "9", thanh="1 của 2"), 2: bang_thu_hoi(ma, thanh="2 của 2")}
		self.assertTrue(tra_so.tra(PhienGia("a_oy_osr", thu_hoi=bang), "240001800/PCBA-HN").bi_thu_hoi)
		vo_tan = {cur: bang_thu_hoi(ma + "9", thanh=f"{cur} của 99") for cur in range(1, 100)}
		with self.assertRaises(LoiVimda):
			tra_so.tra(PhienGia("a_oy_osr", thu_hoi=vo_tan), "240001800/PCBA-HN")

	def test_dong_thu_hoi_khong_ghi_da_thu_hoi_thi_chi_nghi(self):
		bang = bang_thu_hoi("000.00.19.H26-240819-0025", chu="Đang xem xét")
		ho_so = tra_so.tra(PhienGia("a_oy_osr", thu_hoi=bang), "240001800/PCBA-HN")
		self.assertEqual((ho_so.bi_thu_hoi, ho_so.nghi_thu_hoi), (False, True))

	def test_hai_tu_khoa_theo_thu_tu(self):
		go = " 2602598 đklh/httb-đkkd "
		phien = PhienGia("c_bom_tiem_dien")
		ho_so = tra_so.tra(phien, go)
		self.assertEqual((ho_so.tim_thay, ho_so.so), (True, "2602598ĐKLH/HTTB-ĐKKD"))
		self.assertEqual(phien.goi[:2], [("danh_sach", go), ("danh_sach", "2602598ĐKLH/HTTB-ĐKKD")])

	def test_khac_hoa_thuong_van_la_mot_so(self):
		# gõ thường mà cổng vẫn trả dòng thì dòng đó là đúng số
		phien = PhienGia("a_oy_osr")
		phien.loc = lambda html, *_: html
		self.assertTrue(tra_so.tra(phien, "240001800/pcba-hn").tim_thay)

	def test_so_rong(self):
		for so in ("", "  \u200b"):
			phien = PhienGia()
			with self.assertRaises(ValueError):
				tra_so.tra(phien, so)
			self.assertEqual(phien.goi, [])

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
		so_khac = doc_mau("a_oy_osr/danh_sach.html").replace("240001800/PCBA-HN", "1240001800/PCBA-HN")
		trang_1 = co_thanh(so_khac, "Các trang trên cổng 1 của 2")
		phien = PhienGia("a_oy_osr", trang={1: trang_1, 2: "a_oy_osr/danh_sach.html"})
		self.assertTrue(tra_so.tra(phien, "240001800/PCBA-HN").tim_thay)

	def test_mot_trang_thi_khong_doc_tiep(self):
		phien = PhienGia("a_giay_dien_tim")  # mẫu có thanh "1 của 1"
		tra_so.tra(phien, "220000596/PCBA-HCM")
		self.assertEqual(phien.loai_da_goi().count("danh_sach"), 1)

	def test_con_trang_sau(self):
		goc = doc_mau("a_oy_osr/danh_sach.html")
		self.assertFalse(doc_trang.con_trang_sau(goc))
		self.assertFalse(doc_trang.con_trang_sau(doc_mau("a_giay_dien_tim/danh_sach.html")))
		self.assertTrue(doc_trang.con_trang_sau(co_thanh(goc, "Các trang trên cổng 2 của 2.859")))
		for hong in (co_thanh(goc, "<a>Sau</a>"), goc.replace("taglib-page-iterator", "khac")):
			with self.assertRaises(LoiVimda):
				doc_trang.doc_danh_sach(hong)

	def test_qua_nhieu_trang_thi_bao_loi(self):
		class PhienVoTan(PhienGia):
			def lay_trang(self, url, tham_so=None, *, kiem=None):
				return co_thanh(doc_mau("c_myoglobin/danh_sach.html"), "1 của 99")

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
					chung_loai = list(mong["chung_loai"])
					if thu_muc == "a_giay_dien_tim":
						# cổng viết "… VÀ …" trong một mục: giữ nguyên như trên trang
						chung_loai[-2:] = [" VÀ ".join(chung_loai[-2:])]
					self.assertEqual(ct.chung_loai, chung_loai)
					self.assertEqual(ct.ma, mong["ma"])
					self.assertEqual(ct.co_so_san_xuat, mong["co_so_san_xuat"][0])
				self.assertEqual(
					[chuan_hoa_so(t.url) for t in ct.tep if t.nhan.startswith("Thông tin công bố")],
					[t["url"] for t in mong["tep"] if t["nhan"].startswith("Thông tin công bố")],
				)
