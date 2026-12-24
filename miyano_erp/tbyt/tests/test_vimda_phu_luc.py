# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Đọc phụ lục hồ sơ VIMDA (FR-05, TC-14, TC-61) bằng hồ sơ đã lưu, không gọi mạng."""

import io
import json
from datetime import date
from pathlib import Path

from frappe.tests.utils import FrappeTestCase
from pypdf import PdfReader, PdfWriter

from miyano_erp.tbyt.tests.pdf_mau import minimal_pdf_bytes
from miyano_erp.tbyt.vimda.doc_bang import doc_bang, tach_ma
from miyano_erp.tbyt.vimda.doc_trang import THEO_PHU_LUC, ChiTiet, TepVimda, doc_chi_tiet
from miyano_erp.tbyt.vimda.phu_luc import (
	ANH_SCAN,
	FILE_KET_QUA,
	FILE_RIENG,
	NHAN_CAP_NHAT,
	NHAN_KET_QUA,
	VAN_BAN_DE_NGHI,
	doc_han_tren_giay,
	doc_phu_luc,
	phan_tich,
	trich_chu,
)

MAU = Path(__file__).parent / "vimda_mau"
CO_MONG_DOI = sorted(p.parent.name for p in MAU.glob("*/mong_doi.json"))

TIEU_DE = "STT   Tên thiết bị y tế   Chủng loại   Mã sản phẩm    Tên cơ sở sản xuất"


def ho_so(ten):
	"""Trang chi tiết, chữ từng trang của các tệp đã lưu và kết quả mong đợi."""
	mong_doi = json.loads((MAU / ten / "mong_doi.json").read_text())
	chu = {}
	for tep in mong_doi["tep"]:
		file = MAU / ten / tep["file"]
		chu[tep["url"]] = (
			trich_chu(file.read_bytes()) if file.suffix == ".pdf" else file.read_text().split("\f")
		)
	chi_tiet = doc_chi_tiet((MAU / ten / "chi_tiet.html").read_text())
	return chi_tiet, {t.url: _theo_url(chu, t.url) for t in chi_tiet.tep if _theo_url(chu, t.url)}, mong_doi


def _theo_url(chu, url):
	return next((v for u, v in chu.items() if url.endswith(u)), None)


def khac_nhau(cac_gia_tri):
	return list(dict.fromkeys(g for g in cac_gia_tri if g))


def chi_tiet_gia(chung_loai=(), ma=(), tep=()):
	return ChiTiet(
		ten="Máy",
		chung_loai=list(chung_loai),
		ma=list(ma),
		quy_cach="",
		co_so_san_xuat="Hãng A",
		chu_so_huu="Hãng A",
		chu_so_huu_so="Công ty B",
		loai="C",
		ngay_cap="",
		tep=[TepVimda(*t) for t in tep],
	)


class TestVimdaPhuLuc(FrappeTestCase):
	def test_vi_tri_muoi_hai_mau(self):
		self.assertEqual(len(CO_MONG_DOI), 13)
		for ten in CO_MONG_DOI:
			with self.subTest(ten):
				chi_tiet, chu, mong_doi = ho_so(ten)
				phu_luc = phan_tich(chi_tiet, chu)
				self.assertEqual(phu_luc.vi_tri, mong_doi["vi_tri_phu_luc"])
				self.assertEqual(phu_luc.can_doc_file_goc, mong_doi["anh_scan"])

	def test_chung_loai_va_ma(self):
		for ten in CO_MONG_DOI:
			with self.subTest(ten):
				chi_tiet, chu, mong_doi = ho_so(ten)
				dong = phan_tich(chi_tiet, chu).dong
				self.assertEqual(khac_nhau(d.ma for d in dong), mong_doi["ma"])
				self.assertEqual([d.thu_tu for d in dong], list(range(1, len(dong) + 1)))
				if ten == "a_giay_dien_tim":
					# trang ghi "… VÀ Giấy monitor…": hai loại cuối nằm chung một dòng
					self.assertIn(mong_doi["chung_loai"][-1], dong[-1].chung_loai)
				else:
					self.assertEqual(khac_nhau(d.chung_loai for d in dong), mong_doi["chung_loai"])

	def test_co_so_san_xuat_theo_dong(self):
		chi_tiet, chu, mong_doi = ho_so("b_banh_vet_mo")
		dong = phan_tich(chi_tiet, chu).dong
		self.assertEqual({d.ma: d.co_so_san_xuat for d in dong}, mong_doi["co_so_san_xuat_theo_ma"])

		for ten in ("a_oy_osr", "a_khung_banh"):
			chi_tiet, chu, mong_doi = ho_so(ten)
			for d in phan_tich(chi_tiet, chu).dong:
				self.assertTrue(d.co_so_san_xuat.startswith(mong_doi["co_so_san_xuat"][0]), d)

	def test_ma_theo_chung_loai_cung_dong(self):
		chi_tiet, chu, _mong_doi = ho_so("a_khung_banh")
		self.assertEqual(
			[(d.chung_loai, d.ma) for d in phan_tich(chi_tiet, chu).dong],
			[
				("HDR-I", "R700"),
				("HDR-I", "R300"),
				("HDR-I", "R400"),
				("HDR-II", "R800"),
				("HDJ-II", "A600"),
				("HDJ-II", "A500"),
				("HDJ-IV", "A800"),
			],
		)

	def test_nhieu_ma_mot_o(self):
		chi_tiet, chu, mong_doi = ho_so("d_bung_du")
		dong = phan_tich(chi_tiet, chu).dong
		self.assertEqual([d.ma for d in dong], mong_doi["ma"])
		self.assertEqual({d.co_so_san_xuat for d in dong}, {"Abbott Medical"})

	def test_anh_scan(self):
		chi_tiet, chu, _mong_doi = ho_so("c_bom_tiem_dien")
		ket_qua = next(t.url for t in chi_tiet.tep if t.nhan == NHAN_KET_QUA)
		chu[ket_qua] = (MAU / "c_bom_tiem_dien" / "van_ban_scan.txt").read_text().split("\f")
		phu_luc = phan_tich(chi_tiet, chu)
		self.assertEqual([d.chung_loai for d in phu_luc.dong], ["SP-8800"])
		self.assertEqual(phu_luc.vi_tri, ANH_SCAN)
		self.assertTrue(phu_luc.can_doc_file_goc)

	def test_pdf_hong(self):
		goc = (MAU / "d_syphilis" / "phu_luc.pdf").read_bytes()
		khoa = PdfWriter(clone_from=PdfReader(io.BytesIO(goc)))
		khoa.encrypt("mat-khau", algorithm="RC4-128")
		ma_hoa = io.BytesIO()
		khoa.write(ma_hoa)
		chi_tiet, _chu, _mong_doi = ho_so("d_syphilis")
		for tep in (b"", b"<html>", goc[:3000], ma_hoa.getvalue(), minimal_pdf_bytes(), None):
			with self.subTest(tep and tep[:20]):
				phu_luc = doc_phu_luc(chi_tiet, {t.url: tep for t in chi_tiet.tep} if tep is not None else {})
				self.assertTrue(phu_luc.can_doc_file_goc)
				self.assertEqual(phu_luc.dong, [])

	def test_doc_tu_pdf(self):
		chi_tiet, _chu, mong_doi = ho_so("d_chi_phau_thuat")
		rieng = next(t.url for t in chi_tiet.tep if t.nhan == THEO_PHU_LUC)
		phu_luc = doc_phu_luc(chi_tiet, {rieng: (MAU / "d_chi_phau_thuat" / "phu_luc.pdf").read_bytes()})
		self.assertEqual(phu_luc.vi_tri, FILE_RIENG)
		self.assertEqual([d.ma for d in phu_luc.dong], mong_doi["ma"])

	def test_bang_trong_file_ket_qua(self):
		"""Không có file riêng thì đọc bảng cuối file kết quả; hồ sơ đã cập nhật thì file đó là bản gốc."""
		_chi_tiet, chu, mong_doi = ho_so("d_syphilis")
		bang = next(v for u, v in chu.items() if "PHU_LUC" in u)
		tep = [(NHAN_KET_QUA, "kq")]
		tham_chieu = {"chung_loai": [THEO_PHU_LUC], "ma": [THEO_PHU_LUC]}
		phu_luc = phan_tich(chi_tiet_gia(**tham_chieu, tep=tep), {"kq": ["Trang bìa", *bang]})
		self.assertEqual((phu_luc.vi_tri, phu_luc.can_doc_file_goc), (FILE_KET_QUA, False))
		self.assertEqual([d.ma for d in phu_luc.dong], mong_doi["ma"])

		tep.append((NHAN_CAP_NHAT, "moi"))
		phu_luc = phan_tich(chi_tiet_gia(**tham_chieu, tep=tep), {"kq": bang})
		self.assertTrue(phu_luc.can_doc_file_goc)

	def test_chi_ghi_theo_phu_luc(self):
		phu_luc = phan_tich(chi_tiet_gia([THEO_PHU_LUC], [THEO_PHU_LUC]), {})
		self.assertEqual((phu_luc.dong, phu_luc.vi_tri), ([], VAN_BAN_DE_NGHI))
		self.assertTrue(phu_luc.can_doc_file_goc)

	def test_nhieu_loai_nhieu_ma_khong_ghep_bua(self):
		phu_luc = phan_tich(chi_tiet_gia(["L1", "L2"], ["M1", "M2"]), {})
		self.assertEqual([(d.chung_loai, d.ma) for d in phu_luc.dong], [("L1; L2", "M1"), ("L1; L2", "M2")])
		self.assertTrue(phu_luc.can_doc_file_goc)

	def test_bang_khong_chac(self):
		dong_1 = " 1    Bơm tiêm            SP-1         CT-0001        Hãng A"
		dong_3 = " 3    Bơm tiêm            SP-3         CT-0003        Hãng A"
		self.assertTrue(doc_bang([f"{TIEU_DE}\n{dong_1}"]).chac)
		self.assertEqual(doc_bang([f"{TIEU_DE}\n{dong_1}"]).dong[0].ma, "CT-0001")
		for ten, trang in {
			"nhảy số thứ tự": [f"{TIEU_DE}\n{dong_1}\n{dong_3}"],
			"trang sau không có tiêu đề": [f"{TIEU_DE}\n{dong_1}", dong_3],
			"không có số thứ tự": [f"{TIEU_DE}\n{dong_1.replace('1 ', '  ', 1)}"],
		}.items():
			with self.subTest(ten):
				self.assertFalse(doc_bang(trang).chac)

	def test_o_lech_so_thu_tu(self):
		"""Ô cao thấp khác nhau, số thứ tự ở giữa: tên hãng lặp lại cho biết ranh giới dòng bảng."""
		trang = "\n".join(
			[
				"STT   Tên thiết bị y tế   Chủng loại         Mã sản phẩm    Tên cơ sở sản xuất",
				"                          Lưỡi dưới          CT-0001        Hãng A",
				" 1    Lưỡi móc            cỡ lớn                            Osaka",
				"                                                           Nhật Bản",
				"                          Lưỡi trên                         Hãng A",
				" 2    Lưỡi móc            cỡ nhỏ             CT-0002        Osaka",
				"                                                           Nhật Bản",
			]
		)
		bang = doc_bang([trang])
		self.assertEqual(
			[(d.chung_loai, d.ma, d.co_so_san_xuat) for d in bang.dong],
			[
				("Lưỡi dưới cỡ lớn", "CT-0001", "Hãng A Osaka Nhật Bản"),
				("Lưỡi trên cỡ nhỏ", "CT-0002", "Hãng A Osaka Nhật Bản"),
			],
		)
		self.assertTrue(bang.chac)

	def test_dong_thieu_ma_thi_khong_chac(self):
		dong = [
			" 1    Bơm tiêm            SP-1         CT-0001        Hãng A",
			" 2    Bơm tiêm            SP-2                        Hãng A",
		]
		self.assertFalse(doc_bang(["\n".join([TIEU_DE, *dong])]).chac)

	def test_tach_ma(self):
		for dong, ma, chac in (
			([["KAA, KAB,"], ["KAC"]], ["KAA", "KAB", "KAC"], True),
			([["9-ITV05F180/60; 9-"], ["ITV06F180/60."]], ["9-ITV05F180/60", "9-ITV06F180/60"], True),
			([["07P6001,07P6010"]], ["07P6001", "07P6010"], True),
			([["CT-0100"], ["CT-0414"]], ["CT-0100", "CT-0414"], True),
			([["R700", "R300"]], ["R700", "R300"], True),
			# mã dài bị ô hẹp cắt đôi, hai mã thiếu dấu cách, khoảng mã
			([["0825262"], ["9190"]], ["0825262", "9190"], False),
			([["KAA, KAB"], ["KAC"]], ["KAA", "KAB KAC"], False),
			([["R700 R300"]], ["R700 R300"], False),
			([["A01 đến A10"]], ["A01 đến A10"], False),
		):
			with self.subTest(dong):
				self.assertEqual(tach_ma(dong), (ma, chac))

	def test_han_tren_giay(self):
		chi_tiet, chu, _mong_doi = ho_so("d_chi_phau_thuat")
		self.assertEqual(phan_tich(chi_tiet, chu).han_tren_giay, date(2026, 8, 30))
		cau = "Số lưu hành có hiệu lực từ ngày: 30/08/2021   đến ngày: 30/08/2026"
		self.assertEqual(doc_han_tren_giay(cau), date(2026, 8, 30))
		self.assertIsNone(doc_han_tren_giay("Có hiệu lực từ ngày 30/08/2021"))
		self.assertIsNone(doc_han_tren_giay("hiệu lực từ ngày 30/08/2021 đến ngày 31/02/2026"))
		for ten in CO_MONG_DOI:
			if ten != "d_chi_phau_thuat":
				chi_tiet, chu, _mong_doi = ho_so(ten)
				self.assertIsNone(phan_tich(chi_tiet, chu).han_tren_giay, ten)
