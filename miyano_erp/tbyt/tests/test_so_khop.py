# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Luật so khớp mặt hàng với hồ sơ VIMDA (FR-06), trên dữ liệu dựng tay và hồ sơ mẫu."""

import json
from dataclasses import asdict
from datetime import date
from pathlib import Path

from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, getdate

from miyano_erp.tbyt import cau_ly_do
from miyano_erp.tbyt.constants import (
	KL_HET_HIEU_LUC,
	KL_KHONG_KHOP,
	KL_KHONG_THAY,
	KL_KHOP,
	KL_MOT_PHAN,
	NHOM_PHU_KIEN,
)
from miyano_erp.tbyt.so_khop import GAN, KHAC, KHONG_RO, TRUNG, khoa_dong, so_khop, so_ten_cong_ty
from miyano_erp.tbyt.tep_ho_so import TepDaDoc
from miyano_erp.tbyt.vimda.doc_trang import ChiTiet, HoSo, doc_chi_tiet
from miyano_erp.tbyt.vimda.phu_luc import DongPhuLuc, PhuLuc, phan_tich, trich_chu

MAU = Path(__file__).parent / "vimda_mau"
CHU = "TeDan Surgical Innovations, Inc."
SUNOPTIC = "Sunoptic Technologies, LLC"


def dong(ma="", chung_loai="", co_so=CHU, ten="Banh vết mổ"):
	return DongPhuLuc(1, ten, chung_loai, ma, "", co_so, "")


def phu_luc(*cac_dong, **them):
	return PhuLuc(dong=list(cac_dong), **them)


def ho_so(ten="Banh vết mổ", chu=CHU, loai="B", **them):
	chi_tiet = ChiTiet(ten, [], [], "", CHU, chu, "", loai, "")
	return HoSo(**{"so": "1", "tim_thay": True, "trang_thai": "Còn hiệu lực", "chi_tiet": chi_tiet, **them})


def hang(**them):
	return {"ma": None, "model": None, "ten": "Khác", "chu_so_huu": "TeDan Surgical Innovations", **them}


def theo_truong(kq):
	return {d["truong"]: d for d in kq.truong_lech}


def mau(so):
	"""Hồ sơ mẫu của một số, đọc bằng chính các hàm đọc trang và phụ lục."""
	for tep in MAU.glob("*/mong_doi.json"):
		mong_doi = json.loads(tep.read_text(encoding="utf-8"))
		if mong_doi["so"] == so:
			break
	else:
		raise AssertionError(so)
	chi_tiet = doc_chi_tiet((tep.parent / "chi_tiet.html").read_text(encoding="utf-8"))
	chu = {}
	for t in mong_doi["tep"]:
		noi_dung = tep.parent / t["file"]
		chu[t["url"]] = (
			trich_chu(noi_dung.read_bytes())
			if noi_dung.suffix == ".pdf"
			else noi_dung.read_text(encoding="utf-8").split("\f")
		)
	# trang mẫu có thể ghi địa chỉ đầy đủ
	chu = {t.url: chu[u] for t in chi_tiet.tep for u in chu if t.url.endswith(u)}
	return (
		HoSo(so=so, tim_thay=True, trang_thai=mong_doi["trang_thai"], chi_tiet=chi_tiet),
		phan_tich(chi_tiet, chu),
	)


class TestSoKhopLuat(FrappeTestCase):
	def la(self, ket_luan, mat_hang, hs, pl):
		kq = so_khop(mat_hang, hs, pl)
		self.assertEqual(kq.ket_luan, ket_luan, kq)
		json.dumps(kq.truong_lech)  # ghi được vào trường JSON
		return kq

	def test_khong_thay_va_nghi_thu_hoi(self):
		self.assertEqual(self.la(KL_KHONG_THAY, hang(), HoSo("1", False), PhuLuc()).truong_lech, [])
		kq = self.la(KL_KHONG_THAY, hang(), HoSo("1", False, nghi_thu_hoi=True), PhuLuc())
		self.assertIn("Nghi thu hồi", theo_truong(kq))
		pl = phu_luc(dong("A-1"))
		for ket_luan, mat_hang, them in (
			(KL_KHOP, hang(ma="A-1"), {}),
			(KL_KHONG_KHOP, hang(ma="B-9"), {}),
			(KL_KHONG_KHOP, hang(ma="A-1", chu_so_huu="Mindray"), {}),
			(KL_HET_HIEU_LUC, hang(ma="A-1"), {"trang_thai": "Hết hiệu lực"}),
		):
			kq = self.la(ket_luan, mat_hang, ho_so(nghi_thu_hoi=True, **them), pl)
			self.assertIn("Nghi thu hồi", theo_truong(kq))

	def test_het_hieu_luc(self):
		pl = phu_luc(dong("A-1"))
		self.la(KL_HET_HIEU_LUC, hang(ma="A-1"), HoSo("1", True, bi_thu_hoi=True), PhuLuc())
		for them in ({"bi_thu_hoi": True}, {"trang_thai": "Hết hiệu lực"}, {"trang_thai": ""}):
			self.la(KL_HET_HIEU_LUC, hang(ma="A-1"), ho_so(**them), pl)

	def test_chu_so_huu_khac(self):
		pl = phu_luc(dong("A-1"))
		kq = self.la(KL_KHONG_KHOP, hang(ma="A-1", chu_so_huu="Mindray"), ho_so(), pl)
		lech = theo_truong(kq)["chu_so_huu"]
		self.assertEqual((lech["erp"], lech["vimda"], lech["erp_la_hang"]), ("Mindray", CHU, False))

	def test_hang_san_xuat_thay_chu_so_huu_ma_lech(self):
		mat_hang = hang(ma="A-1", chu_so_huu="Mindray", chu_so_huu_la_hang=True, co_so_san_xuat=CHU)
		kq = self.la(KL_MOT_PHAN, mat_hang, ho_so(), phu_luc(dong("A-1")))
		self.assertTrue(theo_truong(kq)["chu_so_huu"]["erp_la_hang"])
		self.assertEqual(kq.dong.ma, "A-1")
		self.la(KL_KHONG_KHOP, {**mat_hang, "ma": "B-9"}, ho_so(), phu_luc(dong("A-1")))

	def test_hang_cua_mat_hang_khac_thi_nguoi_duyet_xem(self):
		pl = phu_luc(dong("A-1"))
		kq = self.la(KL_MOT_PHAN, hang(ma="A-1", hang="Mindray"), ho_so(), pl)
		lech = theo_truong(kq)["chu_so_huu"]
		self.assertEqual((lech["erp"], lech["vimda"], lech["erp_la_hang"]), ("Mindray", CHU, True))
		self.la(KL_KHONG_KHOP, hang(ma="B-9", hang="Mindray"), ho_so(), pl)
		for ten in (None, "Tedan Surgical", CHU):
			self.la(KL_KHOP, hang(ma="A-1", hang=ten), ho_so(), pl)
		# hãng là cơ sở sản xuất của dòng phụ lục, không phải chủ sở hữu
		self.la(KL_KHOP, hang(ma="A-1", hang=SUNOPTIC), ho_so(), phu_luc(dong("A-1", co_so=SUNOPTIC)))

	def test_chu_so_huu_chi_co_tu_chung(self):
		pl = phu_luc(dong("A-1", co_so=CHU))
		for chu in (
			"Medical Technology Co., Ltd.",
			"Công ty TNHH Thiết bị Y tế",
			"N/A",
			"Theo phụ lục",
			"China",
		):
			kq = self.la(KL_MOT_PHAN, hang(ma="A-1", chu_so_huu=chu, co_so_san_xuat=CHU), ho_so(), pl)
			self.assertIn("chủ sở hữu", theo_truong(kq)["Ghi chú"]["ghi_chu"], chu)
			self.la(KL_MOT_PHAN, hang(ma="A-1", co_so_san_xuat=CHU), ho_so(chu=chu), pl)
		kq = self.la(KL_KHOP, hang(ma="A-1", chu_so_huu="TeDan", co_so_san_xuat=CHU), ho_so(), pl)
		self.assertIn("chủ sở hữu", theo_truong(kq)["Ghi chú"]["ghi_chu"])

	def test_co_so_san_xuat_khac_nuoc(self):
		for erp, vimda, ket_luan in (
			("Nipro (Thailand)", "Nipro Corporation, Japan", KL_MOT_PHAN),
			("Nipro (Thái Lan)", "NIPRO Corporation, Thailand", KL_KHOP),
			("Nipro Việt Nam", "Nipro Vietnam Co., Ltd.", KL_KHOP),
			("China", "Shenzhen Mindray, China", KL_MOT_PHAN),
			("Medical, China", "Mindray Medical, Trung Quốc", KL_MOT_PHAN),
			("Mindray", "Mindray", KL_KHOP),
			("N/A", "Mindray", KL_KHOP),
			("Abbott", "N/A", KL_MOT_PHAN),
			# một bên có nước, bên kia ghi thêm chữ lạ: chưa chắc cùng nơi
			("Abbott (Atlantis)", "Abbott (USA)", KL_MOT_PHAN),
		):
			with self.subTest(erp=erp, vimda=vimda):
				mat_hang = hang(ma="A-1", co_so_san_xuat=erp)
				self.la(ket_luan, mat_hang, ho_so(), phu_luc(dong("A-1", co_so=vimda)))

	def test_thieu_chu_so_huu_thi_khong_khop_han(self):
		pl = phu_luc(dong("A-1"))
		self.la(KL_MOT_PHAN, hang(ma="A-1", chu_so_huu=""), ho_so(), pl)
		self.la(KL_MOT_PHAN, hang(ma="A-1"), ho_so(chu=""), pl)

	def test_trung_ma(self):
		pl = phu_luc(dong("A-1"), dong("ML-0051", co_so=SUNOPTIC))
		kq = self.la(KL_KHOP, hang(ma=" ml-00 51", co_so_san_xuat="SUNOPTIC TECHNOLOGIES"), ho_so(), pl)
		self.assertEqual((kq.dong.ma, kq.truong_lech), ("ML-0051", []))
		# TeDan đúng với hồ sơ nhưng sai với dòng của mã
		kq = self.la(KL_MOT_PHAN, hang(ma="ML-0051", co_so_san_xuat=CHU), ho_so(), pl)
		self.assertEqual(theo_truong(kq)["co_so_san_xuat"]["vimda"], SUNOPTIC)
		self.la(KL_MOT_PHAN, hang(ma="A-1", co_so_san_xuat=CHU), ho_so(), phu_luc(dong("A-1", co_so="")))

	def test_erp_trong_co_so_san_xuat(self):
		kq = self.la(KL_KHOP, hang(ma="A-1"), ho_so(), phu_luc(dong("A-1")))
		self.assertEqual([d["truong"] for d in kq.truong_lech], ["Ghi chú"])
		self.assertIn("cơ sở sản xuất", kq.truong_lech[0]["ghi_chu"])

	def test_nhieu_dong_cung_ma(self):
		pl = phu_luc(dong("A-1", "X"), dong("A-1", "Y", SUNOPTIC))
		kq = self.la(KL_MOT_PHAN, hang(ma="A-1", model="Y", co_so_san_xuat="Sunoptic"), ho_so(), pl)
		self.assertEqual(kq.dong.chung_loai, "Y")
		self.assertIn("2 dòng", theo_truong(kq)["ma"]["ghi_chu"])

	def test_ma_khac_thi_model_khong_cuu(self):
		pl = phu_luc(dong("A-1", "SP-8800"))
		kq = self.la(KL_KHONG_KHOP, hang(ma="B-9", model="SP-8800", ten="Banh vết mổ"), ho_so(), pl)
		self.assertEqual((theo_truong(kq)["ma"]["vimda"], kq.dong), ("A-1", None))

	def test_ho_so_co_ma_ma_erp_khong_co(self):
		pl = phu_luc(dong("A-1", "SP-8800"))
		for model in ("SP-8800", "A-1"):
			kq = self.la(KL_MOT_PHAN, hang(model=model), ho_so(), pl)
			self.assertEqual((kq.dong.ma, theo_truong(kq)["ma"]["erp"]), ("A-1", ""))
		self.la(KL_KHONG_KHOP, hang(model="ZZ"), ho_so(), pl)

	def test_model_khi_ho_so_khong_ghi_ma(self):
		pl = phu_luc(dong(chung_loai="SP-8800; SP-9900"), dong(ma="N/A", chung_loai="T5"))
		self.la(KL_KHOP, hang(model="sp-9900"), ho_so(), pl)
		self.la(KL_KHOP, hang(ma="REF1", model="T5"), ho_so(), pl)
		# mã trỏ một dòng, model trỏ dòng khác
		self.la(KL_MOT_PHAN, hang(ma="T5", model="SP-8800"), ho_so(), pl)
		# trường lệch nêu đúng giá trị đã khớp gần
		kq = self.la(KL_MOT_PHAN, hang(ma="SP8800", model="Bơm"), ho_so(), pl)
		self.assertEqual((theo_truong(kq)["ma"]["erp"], theo_truong(kq)["model"]["erp"]), ("SP8800", "Bơm"))
		kq = self.la(KL_KHOP, hang(ma="T5", model="Khác hẳn"), ho_so(), pl)
		self.assertEqual(theo_truong(kq)["model"]["vimda"], "T5")

	def test_o_ghi_khong_co_la_rong(self):
		pl = phu_luc(dong("N/A", "N/A"), dong("A-1", "-"))
		for rong in ("N/A", "Không có", "-", "n.a."):
			# không mã, không model thì chưa có gì để nói là sai số: người duyệt xem
			for cac_dong in (pl, phu_luc(dong(rong, rong))):
				kq = self.la(KL_MOT_PHAN, hang(ma=rong, model=rong), ho_so(), cac_dong)
				self.assertEqual(theo_truong(kq)["ma"]["ghi_chu"], cau_ly_do.THIEU_MA_MODEL)
			# mã rỗng thì so bằng model
			self.la(KL_KHOP, hang(ma=rong, model="T5"), ho_so(), phu_luc(dong(rong, "T5")))

	def test_tim_trong_tep_truoc_khi_ra_khong_khop(self):
		pl = phu_luc(dong("A-1"))

		def tep(ten, chu, du=True):
			return TepDaDoc("Tài liệu khác", f"/{ten}", ten, "HS", 0, False, chu=chu, du=du)

		def ghi_chu(mat_hang, *cac_tep):
			kq = so_khop(mat_hang, ho_so(), pl, cac_tep)
			self.assertIsNone(kq.dong)
			return kq.ket_luan, theo_truong(kq)["ma"]["ghi_chu"]

		khac = tep("a.pdf", "Cat. No. RM301-021, XRM301-02")
		self.assertEqual(ghi_chu(hang(ma="RM301-02"), khac), (KL_KHONG_KHOP, None))
		# bản scan: số 0 đọc thành chữ O, dấu gạch đọc thành khoảng trắng
		for chu in ("Cat. RM301-02.", "RM3O1 02"):
			self.assertEqual(
				ghi_chu(hang(ma="RM301-02"), khac, tep("FSC.pdf", chu)),
				(KL_MOT_PHAN, cau_ly_do.CO_TRONG_TEP.format("RM301-02", "FSC.pdf")),
			)
		self.assertEqual(
			ghi_chu(hang(ma="B-900"), khac, tep("nhan.zip", "", du=False)),
			(KL_MOT_PHAN, cau_ly_do.TEP_CHUA_DOC.format("nhan.zip")),
		)
		# chỉ ca này mới phải đọc thêm trang scan để tìm mã
		self.assertTrue(so_khop(hang(ma="B-900"), ho_so(), pl).thieu_dong)
		self.assertFalse(so_khop(hang(ma="A-1"), ho_so(), pl).thieu_dong)
		self.assertFalse(so_khop(hang(ma="B-900", chu_so_huu="Mindray"), ho_so(), pl).thieu_dong)
		# chủ sở hữu khác hẳn thì tệp không cứu được
		self.assertEqual(
			so_khop(hang(ma="B-900", chu_so_huu="Mindray"), ho_so(), pl, [tep("a", "B-900")]).ket_luan,
			KL_KHONG_KHOP,
		)

	def test_phu_luc_hon_hop(self):
		"""Dòng không ghi mã trong phụ lục có mã: trùng chủng loại thì để người duyệt xem."""
		pl = phu_luc(dong("A-1", "X1"), dong("", "SP-8800"))
		for mat_hang in (hang(ma="B-9", model="SP-8800"), hang(ma="SP-8800")):
			self.assertEqual(self.la(KL_MOT_PHAN, mat_hang, ho_so(), pl).dong.chung_loai, "SP-8800")
		self.la(KL_KHONG_KHOP, hang(ma="B-9", model="X1"), ho_so(), pl)

	def test_chu_viet_la(self):
		pl = phu_luc(dong("\uff33\uff30-Đ1"))
		self.la(KL_KHOP, hang(ma="SP-\u00d01"), ho_so(), pl)

	def test_lech_cach_viet_ma(self):
		pl = phu_luc(dong("9-ITV05F180/60"), dong("AB-12"))
		for ma, ma_dong in (("ITV05F180", "9-ITV05F180/60"), ("AB12", "AB-12")):
			kq = self.la(KL_MOT_PHAN, hang(ma=ma), ho_so(), pl)
			self.assertEqual((kq.dong.ma, theo_truong(kq)["ma"]["vimda"]), (ma_dong, ma_dong))
		for ma in ("V05F", "B12"):  # phần chung dưới 5 ký tự
			self.la(KL_KHONG_KHOP, hang(ma=ma), ho_so(), pl)

	def test_theo_ten(self):
		hs, pl = ho_so(ten="GIẤY ĐIỆN TIM"), phu_luc(dong(chung_loai="Giấy 3 cần 60mm"))
		kq = self.la(KL_MOT_PHAN, hang(ten="Giấy điện tim khổ 3 cần"), hs, pl)
		self.assertIsNone(kq.dong)
		self.assertEqual(theo_truong(kq)["ten"]["vimda"], "GIẤY ĐIỆN TIM")
		# dòng lệch nêu tên đã trùng, không phải tên hồ sơ
		for ten in ("Kim chọc dò", "Kim chọc dò tuỷ"):
			cac_dong = phu_luc(dong(chung_loai="X", ten="Ống nối"), dong(chung_loai="Y", ten="Kim chọc dò"))
			kq = self.la(KL_MOT_PHAN, hang(ten=ten), ho_so(ten="Bộ dụng cụ"), cac_dong)
			self.assertEqual(theo_truong(kq)["ten"]["vimda"], "Kim chọc dò")
		self.la(KL_KHONG_KHOP, hang(ten="Giấy in nhiệt khổ lớn", model="ZZ-1"), hs, pl)
		self.la(KL_KHONG_KHOP, hang(ten="", model="ZZ-1"), hs, pl)
		for ten in ("Giấy", "Giấy 3", "Giấy cho 60mm"):  # chỉ một từ có nghĩa
			self.la(KL_KHONG_KHOP, hang(ten=ten, model="ZZ-1"), hs, pl)
		# tên trùng hẳn thì không cần hai từ có nghĩa
		for ten in ("Stent", "Bộ khăn", "Dung dịch"):
			self.la(KL_MOT_PHAN, hang(ten=ten.upper()), ho_so(ten=ten), phu_luc(dong(chung_loai="X", ten="")))
			self.la(KL_MOT_PHAN, hang(ten=ten), ho_so(ten="Khác"), phu_luc(dong(chung_loai="X", ten=ten)))
		self.la(
			KL_KHONG_KHOP,
			hang(ten="Stent", model="ZZ-1"),
			ho_so(ten="Stent mạch vành"),
			phu_luc(dong(chung_loai="X")),
		)
		self.la(
			KL_KHONG_KHOP,
			hang(ten="N/A", model="ZZ-1"),
			ho_so(ten="N/A"),
			phu_luc(dong(chung_loai="X", ten="")),
		)
		kq = self.la(KL_MOT_PHAN, hang(ten="Giấy điện tim", model="ZZ-1"), hs, pl)
		self.assertEqual(theo_truong(kq)["model"]["erp"], "ZZ-1")

	def test_phu_kien_ngoai_phu_luc(self):
		kq = self.la(KL_MOT_PHAN, hang(ma="B-9", nhom=NHOM_PHU_KIEN), ho_so(), phu_luc(dong("A-1")))
		self.assertIsNone(kq.dong)
		self.assertIn("ma", theo_truong(kq))

	def test_chua_doc_duoc_phu_luc(self):
		kq = self.la(KL_MOT_PHAN, hang(ma="B-9"), ho_so(), phu_luc(can_doc_file_goc=True))
		self.assertIsNone(kq.dong)
		self.assertEqual(theo_truong(kq)["ma"]["ghi_chu"], "chưa đọc được phụ lục")
		# dòng đọc được có thể ghép sai cột, nên trùng mã cũng không ra Khớp
		kq = self.la(
			KL_MOT_PHAN,
			hang(ma="A-1", co_so_san_xuat=CHU),
			ho_so(),
			phu_luc(dong("A-1"), can_doc_file_goc=True),
		)
		self.assertIn("file gốc", theo_truong(kq)["Ghi chú"]["ghi_chu"])

	def test_lech_loai(self):
		pl = phu_luc(dong("A-1"))
		kq = self.la(KL_KHOP, hang(ma="A-1", loai="C"), ho_so(loai="D"), pl)
		self.assertEqual((theo_truong(kq)["loai"]["erp"], theo_truong(kq)["loai"]["vimda"]), ("C", "D"))
		self.assertNotIn("loai", theo_truong(self.la(KL_KHOP, hang(ma="A-1", loai="D"), ho_so(loai="D"), pl)))

	def test_han_tren_giay(self):
		hom_nay = getdate()
		mat_hang = hang(ma="A-1", co_so_san_xuat=CHU)
		kq = self.la(KL_KHOP, mat_hang, ho_so(), phu_luc(dong("A-1"), han_tren_giay=add_days(hom_nay, -1)))
		self.assertIn("Hạn trên giấy", theo_truong(kq))
		kq = self.la(KL_KHOP, mat_hang, ho_so(), phu_luc(dong("A-1"), han_tren_giay=hom_nay))
		self.assertEqual(kq.truong_lech, [])

	def test_ten_cong_ty(self):
		for a, b, mong_doi in (
			("AMPALL", "AMPALL Co., Ltd.", TRUNG),
			("Astel", "Astel., Inc", TRUNG),
			("Abbott (Ireland)", "ABBOTT GmbH & Co. KG", TRUNG),
			("Abbott (U.S.A.)", "Abbott (P.R. China)", TRUNG),
			("Esaote", "ESAOTE S.p.A.", TRUNG),
			("Cty TNHH TTL Dental", "CÔNG TY TNHH TTL DENTAL", TRUNG),
			("Đại Việt", "Công ty Cổ phần DAI VIET", TRUNG),
			("Ðại Việt", "Đại Việt", TRUNG),
			("Foo GmbH Berlin", "Foo Berlin", TRUNG),
			("Philips S.A., Paris", "Philips, Paris", TRUNG),
			("Nipro Việt Nam", "Nipro Vietnam", TRUNG),
			("Abbott", "Abbott Medical", GAN),
			("Abbott Medical", "Abbott Diagnostics", KHONG_RO),
			("ABC (Shanghai) Medical", "ABC (Beijing) Medical", KHONG_RO),
			("Samsung Medison Korea", "Samsung Medison Seoul", KHONG_RO),
			("Shenzhen Mindray", "Mindray Bio-Medical Electronics", KHONG_RO),
			("Samsung Medison Korea", "Samsung Electronics Korea", KHAC),
			("Shenzhen Mindray", "Shenzhen Comen", KHAC),
			("Công ty Đức Anh", "Công ty Đức Minh", KHAC),
			("Co., Ltd.", "AMPALL Co., Ltd.", KHONG_RO),
			("Công ty TNHH", "CÔNG TY TNHH TTL DENTAL", KHONG_RO),
			("Thiết bị y tế Hà Nội", "Mindray", KHONG_RO),
			("Cơ sở sản xuất thiết bị y tế", "Mindray", KHONG_RO),
			("", "AMPALL", KHONG_RO),
		):
			with self.subTest(a=a, b=b):
				self.assertEqual(so_ten_cong_ty(a, b), mong_doi)
				self.assertEqual(so_ten_cong_ty(b, a), mong_doi)

	def test_ten_chi_khac_tu_chung(self):
		mat_hang = hang(ma="A-1", chu_so_huu="Samsung Medison Korea", co_so_san_xuat=CHU)
		kq = self.la(KL_MOT_PHAN, mat_hang, ho_so(chu="Samsung Medison Seoul"), phu_luc(dong("A-1")))
		self.assertEqual(
			theo_truong(kq)["Ghi chú"]["ghi_chu"], "chủ sở hữu cùng tên riêng, khác phần còn lại"
		)
		# cơ sở sản xuất ở hai thành phố là lệch thật
		mat_hang = hang(ma="A-1", co_so_san_xuat="Nipro Shanghai")
		kq = self.la(KL_MOT_PHAN, mat_hang, ho_so(), phu_luc(dong("A-1", co_so="Nipro Beijing")))
		self.assertIn("co_so_san_xuat", theo_truong(kq))

	def test_khoa_dong(self):
		def khoa(ma="", chung_loai="", ten=""):
			return khoa_dong({"ma": ma, "chung_loai": chung_loai, "ten": ten})

		self.assertEqual(khoa_dong(asdict(dong("9-ITV05F180/60", "X"))), khoa("9 itv05f180 / 60"))
		self.assertEqual(khoa("SP-8800"), khoa("sp\u20138800"))
		self.assertEqual(khoa("SP-8800"), khoa("SP8800"))
		for a, b in (("A-1.5", "A-15"), ("A+", "A-"), ("A-", "A"), ("A1/5", "A15"), ("-5.0", "+5.0")):
			self.assertNotEqual(khoa(a), khoa(b))
		self.assertNotEqual(khoa(chung_loai="Cỡ nhỏ"), khoa(chung_loai="Cỡ nhỡ"))
		self.assertEqual(khoa(chung_loai="A; B-1"), khoa(chung_loai="b1;A"))
		self.assertEqual(khoa("N/A", "SP-8800"), khoa("", "SP-8800"))
		self.assertEqual(khoa("-", "Không có", "Giấy điện"), khoa(ten="GIẤY  ĐIỆN"))
		self.assertTrue(khoa(ten="Giấy"))
		self.assertEqual(khoa_dong({"ma": None}), "")


class TestSoKhopHoSoMau(FrappeTestCase):
	def test_theo_srs(self):
		for ma, model, chu, so, mong_doi in (
			(None, "SP-8800", "AMPALL", "2602598ĐKLH/HTTB-ĐKKD", KL_KHOP),  # TC-17
			("ITV05F180", None, "Abbott Medical", "2402699ĐKLH/BYT-HTTB", KL_MOT_PHAN),  # TC-18
			("07P6001", None, "Abbott GmbH", "2503740ĐKLH/HTTB-ĐKKD", KL_KHOP),  # TC-20
			("07P6099", None, "Abbott GmbH", "2503740ĐKLH/HTTB-ĐKKD", KL_KHONG_KHOP),  # TC-20
		):
			with self.subTest(so=so, ma=ma):
				kq = so_khop(hang(ma=ma, model=model, chu_so_huu=chu), *mau(so))
				self.assertEqual(kq.ket_luan, mong_doi, kq)
				if mong_doi == KL_MOT_PHAN:
					self.assertEqual(theo_truong(kq)["ma"]["vimda"], "9-ITV05F180/60")

	def test_khac_co_so_san_xuat(self):  # TC-19
		mat_hang = hang(ma="ML-0051", chu_so_huu="TeDan", co_so_san_xuat="TeDan")
		kq = so_khop(mat_hang, *mau("260002566/PCBB-HCM"))
		self.assertEqual(kq.ket_luan, KL_MOT_PHAN)
		self.assertIn("Sunoptic", theo_truong(kq)["co_so_san_xuat"]["vimda"])

	def test_khong_ghi_ma(self):  # TC-21
		mat_hang = hang(ten="Giấy điện tim khổ 3 cần", chu_so_huu="Tianjin Grand Paper")
		self.assertEqual(so_khop(mat_hang, *mau("220000596/PCBA-HCM")).ket_luan, KL_MOT_PHAN)

	def test_giay_qua_han_van_theo_vimda(self):
		hs, pl = mau("2100277ĐKLH/BYT-TB-CT")
		pl.han_tren_giay = pl.han_tren_giay or date(2026, 8, 30)
		kq = so_khop(hang(ma="KAA", chu_so_huu=hs.chi_tiet.chu_so_huu), hs, pl)
		self.assertEqual(kq.ket_luan, KL_KHOP, kq)
		self.assertEqual(theo_truong(kq)["Hạn trên giấy"]["vimda"], "30/08/2026")
