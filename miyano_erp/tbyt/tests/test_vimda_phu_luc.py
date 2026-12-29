# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Đọc phụ lục hồ sơ VIMDA (FR-05, TC-14, TC-61) bằng hồ sơ đã lưu, không gọi mạng."""

import io
import json
import time
from datetime import date
from pathlib import Path
from unittest.mock import patch

from frappe.tests.utils import FrappeTestCase
from pypdf import PdfReader, PdfWriter
from rq.timeouts import JobTimeoutException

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


COT = ["STT", "Tên thiết bị y tế", "Chủng loại", "Mã sản phẩm", "Hãng sản xuất"]
HAI_DONG = [["1", "Bơm", "SP-1", "CT-0001", "Hãng A"], ["2", "Kim", "SP-2", "CT-0002", "Hãng B"]]


def ve_bang(tieu_de, cac_dong):
	"""Bảng dạng chữ giữ cột như pypdf trích."""
	rong = [max(len(d[i]) for d in [tieu_de, *cac_dong]) + 3 for i in range(len(tieu_de))]
	return "\n".join(
		"".join(o.ljust(r) for o, r in zip(d, rong, strict=True)).rstrip() for d in [tieu_de, *cac_dong]
	)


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
		for tu, den in (
			("30-08-2021", "30-08-2026"),
			("ngày 30 tháng 8 năm 2021", "ngày 30 tháng 8 năm 2026"),
		):
			self.assertEqual(
				doc_han_tren_giay(f"Số lưu hành có hiệu lực từ {tu} đến {den}"), date(2026, 8, 30), tu
			)
		uy_quyen = "Giấy ủy quyền có hiệu lực từ 01/01/2020 đến 01/01/2023."
		self.assertEqual(doc_han_tren_giay(f"{uy_quyen} {cau}"), date(2026, 8, 30))
		for khong_phai in (
			uy_quyen,
			"ISO 13485 có hiệu lực từ ngày 01/01/2020 đến ngày 01/01/2023",
			"Số lưu hành có hiệu lực từ ngày ký đến khi thu hồi. 01/02/1980 03/04/2015",
			f"{cau}. Số lưu hành có hiệu lực từ ngày 30/08/2021 đến ngày 30/08/2025",
		):
			self.assertIsNone(doc_han_tren_giay(khong_phai), khong_phai)
		self.assertIsNone(doc_han_tren_giay("Có hiệu lực từ ngày 30/08/2021"))
		self.assertIsNone(doc_han_tren_giay("hiệu lực từ ngày 30/08/2021 đến ngày 31/02/2026"))
		for ten in CO_MONG_DOI:
			if ten != "d_chi_phau_thuat":
				chi_tiet, chu, _mong_doi = ho_so(ten)
				self.assertIsNone(phan_tich(chi_tiet, chu).han_tren_giay, ten)

	def test_ten_goi_khac_cua_cot(self):
		cac_ma = "Mã sản phẩm|Mã hiệu|Mã số|Mã|Code|Part number|Mã hàng hóa|Item No.|Cat. No."
		cac_co_so = (
			"Tên, địa chỉ cơ sở sản xuất|Nhà máy sản xuất|Cơ sở sản xuất/Chủ sở hữu|Nơi sản xuất|Nhà sản xuất"
			"|Tên đơn vị sản xuất|Manufacturer|Tên hãng sản xuất"
		)
		for i, cac_ten in ((3, cac_ma), (4, cac_co_so)):
			for ten in cac_ten.split("|"):
				with self.subTest(ten):
					bang = doc_bang([ve_bang([*COT[:i], ten, *COT[i + 1 :]], HAI_DONG)])
					self.assertEqual(
						[(d.ma, d.co_so_san_xuat) for d in bang.dong],
						[("CT-0001", "Hãng A"), ("CT-0002", "Hãng B")],
					)
					self.assertTrue(bang.chac)

	def test_cot_la_co_chu(self):
		"""Cột không hiểu tiêu đề: không bỏ im lặng, không lấy cơ sở trên trang chi tiết thay vào."""
		bang = ve_bang([*COT[:4], "Đầu mối ABC"], HAI_DONG)
		self.assertFalse(doc_bang([bang]).chac)
		phu_luc = phan_tich(chi_tiet_gia([THEO_PHU_LUC], tep=[(THEO_PHU_LUC, "r")]), {"r": [bang]})
		self.assertTrue(phu_luc.can_doc_file_goc)
		self.assertEqual([d.co_so_san_xuat for d in phu_luc.dong], ["", ""])
		# cột cố ý bỏ thì không phải cột lạ; bảng không có cột cơ sở thì cơ sở theo trang chi tiết
		bang = ve_bang([*COT[:4], "Xuất xứ"], HAI_DONG)
		phu_luc = phan_tich(chi_tiet_gia([THEO_PHU_LUC], tep=[(THEO_PHU_LUC, "r")]), {"r": [bang]})
		self.assertFalse(phu_luc.can_doc_file_goc)
		self.assertEqual([d.co_so_san_xuat for d in phu_luc.dong], ["Hãng A", "Hãng A"])

	def test_cot_gop_chung_loai_ma(self):
		bang = ve_bang([*COT[:2], "Chủng loại/Mã sản phẩm", *COT[4:]], [[*d[:2], *d[3:]] for d in HAI_DONG])
		self.assertFalse(doc_bang([bang]).chac)

	def test_het_bang(self):
		them = [["3", "Husky tennis", "SP-3", "CT-0003", "Hãng C"], ["4", "Kim", "SP-4", "CT-0004", "Hãng C"]]
		for ten in ("Husky tennis", "Kim dùng 30 ngày/1 tháng", "Ký tên điện tử"):
			with self.subTest(ten):
				them[0][1] = ten
				bang = doc_bang([ve_bang(COT, [*HAI_DONG, *them])])
				self.assertEqual([d.ma for d in bang.dong], ["CT-0001", "CT-0002", "CT-0003", "CT-0004"])
				self.assertTrue(bang.chac)

		het = ve_bang(COT, HAI_DONG)
		for chu_ky in ("GIÁM ĐỐC", "(Ký tên, đóng dấu)", "Hà Nội, ngày 5 tháng 3 năm 2024", "Nơi nhận: Lưu"):
			with self.subTest(chu_ky):
				bang = doc_bang([f"{het}\n        {chu_ky}\n        NGUYỄN VĂN A", "Trang 2/2"])
				self.assertEqual(len(bang.dong), 2)
				self.assertTrue(bang.chac)
				# còn dòng của bảng sau chữ ký, cùng trang hay trang sau
				self.assertFalse(doc_bang([f"{het}\n{chu_ky}\n 3   Kim   SP 3"]).chac)
				self.assertFalse(doc_bang([f"{het}\n{chu_ky}", " 3   Kim   SP 3"]).chac)
				self.assertFalse(doc_bang([f"{het}\n{chu_ky}", "      Kim   CT-0003"]).chac)

	def test_so_thu_tu_phu(self):
		for so in ("1.1", "II", "a)"):
			with self.subTest(so):
				bang = doc_bang([ve_bang(COT, [HAI_DONG[0], [so, "Kim", "SP-2", "CT-0002", "Hãng A"]])])
				self.assertFalse(bang.chac)

	def test_dong_thieu_so_thu_tu(self):
		thieu = ["", "Kim", "SP-3", "CT-0003", "Hãng B"]
		self.assertFalse(doc_bang([ve_bang(COT, [*HAI_DONG, thieu])]).chac)
		self.assertFalse(doc_bang([ve_bang(COT, [*HAI_DONG, [""] * 5, thieu])]).chac)

	def test_nhieu_loai_nhieu_ma_lech_hang(self):
		for dong in (
			[["1", "Máy", "Loại nhỏ", "CT-0001", "Hãng A"], ["", "", "Loại lớn", "CT-0002", ""]],
			[
				["", "", "Loại nhỏ", "", ""],
				["1", "Máy", "", "CT-0001", "Hãng A"],
				["", "", "Loại lớn", "CT-0002", ""],
			],
			[["1", "Máy", "ML-0505, CT-1000", "CT-0001, CT-0002", "Hãng A"]],
		):
			with self.subTest(dong):
				self.assertFalse(doc_bang([ve_bang(COT, dong)]).chac)

	def test_het_gio_cua_job_khong_bi_nuot(self):
		with patch("miyano_erp.tbyt.vimda.phu_luc.PdfReader", side_effect=JobTimeoutException("hết giờ")):
			self.assertRaises(JobTimeoutException, trich_chu, b"")

	def test_bang_qua_lon(self):
		dong = [[str(i), "Bơm", "SP-1", f"CT-{i:04d}", "Hãng A"] for i in range(1, 1001)]
		bat_dau = time.monotonic()
		bang = doc_bang([ve_bang(COT, dong)])
		self.assertEqual((len(bang.dong), bang.chac), (1000, True))
		for d in dong[1:]:
			d[0] = ""
		self.assertFalse(doc_bang([ve_bang(COT, dong)]).chac)
		self.assertFalse(doc_bang([ve_bang(COT, HAI_DONG * 5000)]).chac)
		mot_o = [["1", *HAI_DONG[0][1:]], *(["", "", "SP-1", d[3], "Hãng A"] for d in dong[:398])]
		self.assertFalse(doc_bang([ve_bang(COT, [*mot_o, HAI_DONG[1]])]).chac)
		self.assertLess(time.monotonic() - bat_dau, 30)

	def test_tieu_de_nua_dung_nua_bo(self):
		"""Tiêu đề vừa giống cột cố ý bỏ vừa giống cột cần đọc: không bỏ im lặng."""
		for i, cac_ten in (
			(2, "Chủng loại/Phân loại|Model, xuất xứ"),
			(
				3,
				"Mã hàng của chủ sở hữu|Mã sản phẩm (xem ghi chú)|Mã hàng/Số lượng|Mã, đơn vị tính|Mã sản phẩm/ĐVT"
				"|Mã HS/Mã sản phẩm|REF/Mã chủ sở hữu|Mã SP của nhà sản xuất|Tên thiết bị/Mã sản phẩm",
			),
			(4, "Chủ sở hữu và sản xuất|Hãng/Quốc gia|Xuất xứ (hãng)"),
		):
			for ten in cac_ten.split("|"):
				with self.subTest(ten):
					bang = doc_bang([ve_bang([*COT[:i], ten, *COT[i + 1 :]], HAI_DONG)])
					self.assertFalse(bang.chac)
					self.assertTrue(all(d.bang_co_co_so for d in bang.dong))
		for ten in ("Địa chỉ cơ sở sản xuất", "Nước sản xuất", "Hãng, nước chủ sở hữu", "Mã HS", "Phân loại"):
			with self.subTest(ten):
				bang = doc_bang([ve_bang([*COT, ten], [[*d, "9018"] for d in HAI_DONG])])
				self.assertTrue(bang.chac)
				self.assertEqual([d.ma for d in bang.dong], ["CT-0001", "CT-0002"])

	def test_ma_toan_so_khong_phai_so_trang(self):
		def ma(cac_ma, sau=""):
			dong = [["1", "Kim", "SP-1", cac_ma[0], "Hãng A"], *(["", "", "", m, ""] for m in cac_ma[1:])]
			bang = doc_bang([ve_bang(COT, dong) + sau])
			return [d.ma for d in bang.dong], bang.chac

		self.assertEqual(ma(["0825263,", "0825264"]), (["0825263", "0825264"], True))
		self.assertEqual(ma(["0825263", "0825264"]), (["0825263", "0825264"], True))
		for cat_doi in (["0825262", "9190"], ["10/20", "30/40"], ["0825262", "919"], ["0825263,", "264"]):
			with self.subTest(cat_doi):
				cac_ma, chac = ma(cat_doi)
				self.assertEqual(len(cac_ma), 2)
				self.assertFalse(chac)

		# số trang: cách bảng một dòng trống, không nằm dưới cột mã, chủng loại
		for so in ("2", "1/1", "Trang 1/3", "- 2 -"):
			with self.subTest(so):
				self.assertEqual(ma(["CT-0001"], "\n\n" + " " * 70 + so), (["CT-0001"], True))
		for so in ("\n" + " " * 70 + "2", "\n\n" + " " * 70 + "5/9", "\n\n" + " " * 42 + "264"):
			with self.subTest(so):
				self.assertFalse(ma(["CT-0001"], so)[1])

	def test_dong_sau_chu_ky_so_thu_tu_dinh_ten(self):
		het = ve_bang(COT, HAI_DONG) + "\nGIÁM ĐỐC"
		for dong in ("3 Kim   Loại lớn   Hãng C", " 3. Kim tiêm"):
			self.assertFalse(doc_bang([het, dong]).chac)
			self.assertFalse(doc_bang([f"{het}\n{dong}"]).chac)
