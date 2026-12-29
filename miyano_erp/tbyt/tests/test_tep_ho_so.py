# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Danh sách tệp VIMDA của một số: tải tệp của mọi bản cập nhật, gợi ý loại, người dùng xác nhận."""

from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase

from miyano_erp.tbyt import tep_ho_so
from miyano_erp.tbyt.doctype.tbyt_marketing_authorization.test_tbyt_marketing_authorization import (
	make_authorization,
	make_manufacturer,
)
from miyano_erp.tbyt.luu_ho_so import luu_tep
from miyano_erp.tbyt.tep_ho_so import BAN_CU, BO_QUA, CHO_XAC_NHAN, DA_NHAN, KHONG_CAN, TEP_HO_SO
from miyano_erp.tbyt.tests.pdf_mau import minimal_pdf_bytes
from miyano_erp.tbyt.tests.tien_ich import tao_nguoi
from miyano_erp.tbyt.vimda import doc_chu
from miyano_erp.tbyt.vimda.doc_chu import ChuTep
from miyano_erp.tbyt.vimda.doc_tep_rieng import CHI_CHU, PHAN_LOAI
from miyano_erp.tbyt.vimda.doc_trang import THEO_PHU_LUC, ChiTiet, DongHoSo, HoSo, TepVimda
from miyano_erp.tbyt.vimda.ket_noi import CONG, LoiVimda

CHUNG_TU = "TBYT Regulatory Document"
NHOM_DOI = "Giấy tờ chứng minh sự thay đổi thông tin theo quy định tại Khoản 4, Điều 28"
NHOM_LOA = "Giấy ủy quyền của chủ sở hữu thiết bị y tế"
CFS, LOA = "cfs_giay_luu_hanh", "giay_uy_quyen_csh"


def noi_dung(url: str) -> bytes:
	return minimal_pdf_bytes() + f"% {url}\n".encode()


class PhienTep:
	def __init__(self, loi=()):
		self.loi, self.da_tai = loi, []

	def lay_tep(self, url):
		self.da_tai.append(url.removeprefix(CONG))
		if any(url.endswith(u) for u in self.loi):
			raise LoiVimda("hỏng")
		return noi_dung(url.removeprefix(CONG))


class TestTepHoSo(FrappeTestCase):
	def setUp(self):
		self.addCleanup(frappe.db.rollback)
		self.chu = {}
		self.da_doc = []
		self.che_do = {}
		self.noi_dung = {}  # {địa chỉ: nội dung khác với mặc định}

		def doc_tep(nd, so_giay=0, che_do=None):
			url = nd.decode("latin1").rsplit("% ", 1)[1].strip()
			self.da_doc.append(url)
			self.che_do[url] = che_do
			return self.chu.get(url) or ChuTep("không có gì", True)

		for doi_tuong, ten, gia in (
			(doc_chu, "doc_tep", doc_tep),
			(frappe.db, "commit", lambda *a, **k: None),
		):
			va = patch.object(doi_tuong, ten, gia)
			va.start()
			self.addCleanup(va.stop)
		self.so_that = f"_TEST-TEP-{frappe.generate_hash(length=6)}"
		self.so = make_authorization(
			so_luu_hanh=self.so_that, phan_loai="B", chu_so_huu=make_manufacturer("_Test Hang Tep")
		).name

	def _ho_so(self, hien_hanh, **ban_truoc):
		"""`ban_truoc`: {"b0": [tệp]}; tệp là (nhãn, địa chỉ, tên)."""

		def chi_tiet(cac_tep):
			tep = [TepVimda(nhan, f"/documents/{u}", ten) for nhan, u, ten in cac_tep]
			return ChiTiet("Que thử", [], [], "", "", "", "", "B", "02/01/2024", tep)

		ho_so = HoSo(self.so_that, True, "Còn hiệu lực", ma_ho_so="HS", chi_tiet=chi_tiet(hien_hanh))
		self.trang = {}
		for ten, cac_tep in sorted(ban_truoc.items(), reverse=True):
			lan = int(ten[1:])
			ho_so.ban_truoc.append(DongHoSo(self.so_that, "HS", "", "", "", lan, f"/xem?{lan}"))
			ho_so.html_ban_truoc[f"/xem?{lan}"] = ten
			self.trang[ten] = chi_tiet(cac_tep)
		return ho_so

	def _tra(self, ho_so, phien=None):
		phien = phien or PhienTep()
		tep = {t.url: self.noi_dung.get(t.url) or noi_dung(t.url) for t in ho_so.chi_tiet.tep}
		with patch.object(tep_ho_so.doc_trang, "doc_chi_tiet", self.trang.get):
			cac_tep = tep_ho_so.doc_moi_tep(phien, self.so_that, ho_so, tep)
		luu_tep(self.so, ho_so, tep)
		tep_ho_so.ghi(self.so, ho_so, cac_tep)
		return phien

	def _dong(self):
		return {d.url.rsplit("/", 1)[1]: d for d in tep_ho_so.danh_sach(self.so)}

	def _trang_thai(self):
		return {u: d.trang_thai for u, d in self._dong().items()}

	def _chung_tu(self, loai):
		return frappe.get_all(
			CHUNG_TU,
			[
				["document_type", "=", loai],
				["is_active", "=", 1],
				["TBYT Document Scope", "scope_name", "=", self.so],
			],
			["name", "khong_thoi_han", "ngay_het_han", "tu_vimda", "url_nguon"],
		)

	def test_tep_cua_ban_truoc(self):
		"""Loại rõ theo nhóm thì lấy ở bản gần nhất; nhóm chung thì chỉ gợi ý, chờ người xác nhận."""
		self.chu["/documents/cfs"] = ChuTep("CERTIFICATE OF FREE SALE valid until: 2026-03-27", True, True)
		ho_so = self._ho_so(
			[(THEO_PHU_LUC, "pl", ""), (NHOM_DOI, "cfs", "")],
			b0=[(THEO_PHU_LUC, "pl0", ""), (NHOM_LOA, "loa0", ""), (NHOM_DOI, "fsc0", "FSC.pdf")],
			b1=[(NHOM_LOA, "loa1", ""), (NHOM_DOI, "sds1", "7.2 SDS.pdf")],
		)
		phien = self._tra(ho_so)
		self.assertEqual(
			self._trang_thai(),
			{
				"pl": KHONG_CAN,
				"cfs": CHO_XAC_NHAN,
				"loa1": DA_NHAN,
				"sds1": CHO_XAC_NHAN,
				"loa0": BAN_CU,
				"fsc0": BAN_CU,
			},
		)
		self.assertNotIn("/documents/pl0", phien.da_tai)  # phụ lục cũ không phải giấy cần lưu
		dong = self._dong()
		self.assertEqual((dong["cfs"].loai_doan, str(dong["cfs"].ngay_het_han_doan)), (CFS, "2026-03-27"))
		self.assertIsNone(dong["sds1"].loai_doan)
		(loa,) = self._chung_tu(LOA)
		self.assertTrue(loa.url_nguon.endswith("/loa1"))
		self.assertEqual(self._chung_tu(CFS), [])
		self.assertEqual(tep_ho_so.so_tep_cho(self.so), 2)

		# Tra lại: tệp cũ không tải, không đọc lại, không thêm dòng
		self.da_doc.clear()
		phien = self._tra(ho_so)
		self.assertEqual((phien.da_tai, self.da_doc, len(self._dong())), ([], [], 6))

	def test_xac_nhan(self):
		self.chu["/documents/cfs"] = ChuTep("CERTIFICATE OF FREE SALE valid until: 2030-03-27", True, True)
		self._tra(self._ho_so([(NHOM_DOI, "cfs", "")]))
		tep = self._dong()["cfs"].name
		ten = tep_ho_so.xac_nhan(tep, CFS, "2024-03-28", 0, "2030-03-27", "SNY-1")
		(cfs,) = self._chung_tu(CFS)
		self.assertEqual((cfs.name, cfs.khong_thoi_han, str(cfs.ngay_het_han)), (ten, 0, "2030-03-27"))
		dong = self._dong()["cfs"]
		self.assertEqual(
			(dong.trang_thai, dong.chung_tu, dong.nguoi_xu_ly, dong.can_xem),
			(DA_NHAN, ten, "Administrator", False),
		)
		# sửa hạn: vẫn chứng từ đó
		self.assertEqual(tep_ho_so.xac_nhan(tep, CFS, "2024-03-28", 1), ten)
		self.assertEqual(self._chung_tu(CFS)[0].khong_thoi_han, 1)

	def test_giay_moi_thay_giay_cu(self):
		self._tra(self._ho_so([(NHOM_LOA, "loa", "")]))
		(cu,) = self._chung_tu(LOA)
		self.chu["/documents/moi"] = ChuTep("LETTER OF AUTHORIZATION", True)
		self._tra(self._ho_so([(NHOM_DOI, "moi", "")], b0=[(NHOM_LOA, "loa", "")]))
		self.assertEqual(self._trang_thai(), {"moi": CHO_XAC_NHAN, "loa": DA_NHAN})
		ten = tep_ho_so.xac_nhan(self._dong()["moi"].name, LOA, "2026-01-02", 1)
		self.assertEqual([c.name for c in self._chung_tu(LOA)], [ten])
		self.assertEqual(frappe.db.get_value(CHUNG_TU, ten, "thay_the_cho"), cu.name)

	def test_noi_dung_trai_nhom(self):
		"""Nộp CFS vào ô giấy uỷ quyền: báo người dùng, xác nhận xong thì bản ghi sai loại ngừng hiệu lực."""
		self.chu["/documents/loa"] = ChuTep("CERTIFICATE OF FREE SALE", True)
		self._tra(self._ho_so([(NHOM_LOA, "loa", "")]))
		dong = self._dong()["loa"]
		self.assertEqual((dong.trang_thai, dong.trai_nhom, dong.loai_doan), (CHO_XAC_NHAN, 1, LOA))
		tep_ho_so.xac_nhan(dong.name, CFS, "2024-03-28", 1)
		self.assertEqual((len(self._chung_tu(CFS)), self._chung_tu(LOA)), (1, []))

	def test_bo_qua_thi_dua_ban_cu_ra(self):
		self._tra(self._ho_so([(NHOM_DOI, "moi", "FSC.pdf")], b0=[(NHOM_DOI, "cu", "FSC cu.pdf")]))
		self.assertEqual(self._trang_thai(), {"moi": CHO_XAC_NHAN, "cu": BAN_CU})
		tep_ho_so.bo_qua(self._dong()["moi"].name)
		self.assertEqual(self._trang_thai(), {"moi": BO_QUA, "cu": CHO_XAC_NHAN})
		self.assertRaises(frappe.ValidationError, tep_ho_so.bo_qua, self._dong()["moi"].name)

	def test_khong_tai_duoc_va_chua_doc_thi_lan_sau_lam_lai(self):
		self.chu["/documents/scan"] = ChuTep(doc_lai=True)
		ho_so = self._ho_so([(NHOM_DOI, "scan", "")], b0=[(NHOM_DOI, "loi", "a.pdf")])
		self._tra(ho_so, PhienTep(loi=["/loi"]))
		dong = self._dong()
		self.assertIsNone(dong["loi"].tep)
		self.assertRaises(frappe.ValidationError, tep_ho_so.xac_nhan, dong["loi"].name, CFS, "2024-01-01", 1)
		self.assertFalse(dong["scan"].da_doc)

		self.chu["/documents/scan"] = ChuTep("CERTIFICATE OF FREE SALE", True, True)
		self.assertEqual(self._tra(ho_so).da_tai, ["/documents/loi"])
		dong = self._dong()
		self.assertTrue(dong["loi"].tep)
		self.assertEqual((dong["scan"].da_doc, dong["scan"].loai_doan, len(dong)), (1, CFS, 2))

	def test_trung_noi_dung_thi_doc_mot_lan(self):
		"""Cùng nội dung ở địa chỉ khác, của số này hay số khác: dùng lại chữ đã đọc."""
		self.chu["/documents/a"] = ChuTep("CERTIFICATE OF FREE SALE", True, True)
		self.noi_dung["/documents/b"] = noi_dung("/documents/a")
		self._tra(self._ho_so([(NHOM_DOI, "a", ""), (NHOM_DOI, "b", "")]))
		self.assertEqual(self.da_doc, ["/documents/a"])
		dong = self._dong()
		self.assertEqual((dong["b"].da_doc, dong["b"].trang_thai), (1, BAN_CU))

		self.so_that = f"_TEST-TEP-{frappe.generate_hash(length=6)}"
		self.so = make_authorization(
			so_luu_hanh=self.so_that, phan_loai="B", chu_so_huu=make_manufacturer("_Test Hang Tep")
		).name
		self._tra(self._ho_so([(NHOM_DOI, "b", "")]))
		self.assertEqual(self.da_doc, ["/documents/a"])
		self.assertEqual(self._dong()["b"].loai_doan, CFS)

	def test_ban_chua_ocr_khong_thay_duoc_ban_can_phan_loai(self):
		"""Phụ lục chỉ lấy chữ có sẵn; cùng tệp đó nộp ở nhóm chung thì vẫn phải đọc để biết là gì."""
		self.chu["/documents/a"] = ChuTep("\f", so_trang=2, chua_doc=(0, 1))
		self.noi_dung["/documents/b"] = noi_dung("/documents/a")
		self._tra(self._ho_so([(THEO_PHU_LUC, "a", ""), (NHOM_DOI, "b", "")]))
		self.assertEqual(self.da_doc, ["/documents/a"] * 2)
		self.assertEqual(self.che_do, {"/documents/a": PHAN_LOAI})
		self.da_doc.clear()
		self._tra(self._ho_so([(THEO_PHU_LUC, "c", "")]))
		self.assertEqual(self.che_do["/documents/c"], CHI_CHU)

	def test_cong_thay_noi_dung_giu_dia_chi(self):
		self._tra(self._ho_so([(NHOM_DOI, "x", "FSC.pdf")]))
		tep_ho_so.bo_qua(self._dong()["x"].name)
		self.noi_dung["/documents/x"] = noi_dung("/documents/x2")
		self.chu["/documents/x2"] = ChuTep("LETTER OF AUTHORIZATION", True)
		self._tra(self._ho_so([(NHOM_DOI, "x", "FSC.pdf")]))
		dong = self._dong()["x"]
		self.assertEqual((dong.trang_thai, dong.loai_doan, dong.nguoi_xu_ly), (CHO_XAC_NHAN, LOA, None))

	def test_doc_them_de_tim_ma(self):
		"""Chỉ OCR phần còn lại khi phải tìm mã, thấy thì dừng; chữ đọc thêm được lưu cho lần sau."""
		self.chu["/documents/cfs"] = ChuTep(
			"CERTIFICATE OF FREE SALE" + "\f" * 24, so_trang=25, chua_doc=tuple(range(1, 25))
		)
		self.chu["/documents/khac"] = ChuTep("x\f", so_trang=2, chua_doc=(1,))
		ho_so = self._ho_so([(NHOM_DOI, "khac", ""), (NHOM_DOI, "cfs", "")])
		self._tra(ho_so)
		dong = self._dong()["cfs"]
		self.assertEqual((dong.da_doc, dong.so_trang, dong.so_trang_chua_doc), (0, 25, 24))

		luot = []

		def doc_trang_scan(nd, cac_trang, so_giay):
			luot.append((nd.decode("latin1").rsplit("/", 1)[1].strip(), cac_trang[0], len(cac_trang)))
			return {i: "Cat. No. RM301-02" if i == 15 else f"trang {i}" for i in cac_trang}

		tep = {t.url: noi_dung(t.url) for t in ho_so.chi_tiet.tep}
		with patch.object(doc_chu, "doc_trang_scan", doc_trang_scan):
			cac_tep = tep_ho_so.doc_moi_tep(PhienTep(), self.so_that, ho_so, tep)
			tep_ho_so.doc_them([{"ma": "RM301-02"}], cac_tep, tep)
			self.assertEqual(luot, [("cfs", 1, 10), ("cfs", 11, 10)])  # CFS trước, thấy ở trang 15 thì dừng
			tep_ho_so.ghi(self.so, ho_so, cac_tep)
			dong = self._dong()["cfs"]
			self.assertEqual(
				(dong.so_trang_chua_doc, dong.trang_thai, dong.loai_doan), (4, CHO_XAC_NHAN, CFS)
			)

			# mã khác: đọc nốt mọi tệp rồi mới coi là không có
			luot.clear()
			cac_tep = tep_ho_so.doc_moi_tep(PhienTep(), self.so_that, ho_so, tep)
			tep_ho_so.doc_them([{"ma": "RM301-02"}, {"ma": "B-900"}], cac_tep, tep)
			self.assertEqual(luot, [("cfs", 21, 4), ("khac", 1, 1)])
			self.assertTrue(all(t.du for t in cac_tep))

	def test_doc_them_khong_duoc_thi_van_la_chua_doc(self):
		self.chu["/documents/scan"] = ChuTep("\f", so_trang=2, chua_doc=(0, 1))
		ho_so = self._ho_so([(NHOM_DOI, "scan", "")])
		tep = {t.url: noi_dung(t.url) for t in ho_so.chi_tiet.tep}
		cac_tep = tep_ho_so.doc_moi_tep(PhienTep(), self.so_that, ho_so, tep)
		with patch.object(doc_chu, "doc_trang_scan", return_value={}) as doc:
			tep_ho_so.doc_them([{"ma": "A-1"}, {"ma": "B-1"}], cac_tep, tep)
		doc.assert_called_once()
		self.assertFalse(cac_tep[0].du)

	def test_quyen(self):
		self._tra(self._ho_so([(NHOM_DOI, "x", "")]))
		tep = self._dong()["x"].name
		nguoi = tao_nguoi("tbyt-tep-ngoai@example.com", "Sales User")
		self.addCleanup(frappe.set_user, "Administrator")
		frappe.set_user(nguoi)
		self.assertRaises(frappe.PermissionError, tep_ho_so.danh_sach, self.so)
		self.assertRaises(frappe.PermissionError, tep_ho_so.xac_nhan, tep, CFS, "2024-01-01", 1)
		self.assertRaises(frappe.PermissionError, tep_ho_so.bo_qua, tep)
		self.assertEqual(frappe.db.get_value(TEP_HO_SO, tep, "trang_thai"), CHO_XAC_NHAN)
