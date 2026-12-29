# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Tác vụ tra VIMDA cho mặt hàng mới (FR-05 đến FR-07). Không gọi mạng: phiên giả trả hồ sơ mẫu thật.

Tác vụ commit theo từng số. Ở đây `commit` và `rollback` cả giao dịch được thay bằng một savepoint
chạy theo, nên bài vẫn thấy đúng phần nào còn, phần nào mất, mà không để lại gì trên site.
"""

import hashlib
import json
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

import frappe
import redis
from frappe.utils import getdate, today
from frappe.utils.synchronization import filelock

from miyano_erp.tbyt import luu_ho_so, tac_vu_vimda
from miyano_erp.tbyt.constants import (
	AUTH_STATUS_REVOKED,
	KET_LUAN_DUYET_DUOC,
	KL_HET_HIEU_LUC,
	KL_KHONG_KHOP,
	KL_KHONG_THAY,
	KL_KHOP,
	NHOM_THUONG,
	QD_DONG_Y,
	QD_TU_DONG,
	TT_CHO_NCC,
	TT_CHO_TRA,
	TT_DU_DIEU_KIEN,
	TT_TAM_NGUNG,
)
from miyano_erp.tbyt.doctype.tbyt_marketing_authorization.test_tbyt_marketing_authorization import (
	make_authorization,
	make_manufacturer,
)
from miyano_erp.tbyt.ngay_lam_viec import cong_ngay_lam_viec
from miyano_erp.tbyt.phien import PhienKhacVuaDoi
from miyano_erp.tbyt.tests.pdf_mau import minimal_pdf_bytes
from miyano_erp.tbyt.tests.test_doi_chieu import (
	KET_QUA,
	SO,
	NenDoiChieu,
	bat_co_tay,
	cac_ma,
	co,
	co_tay,
	item,
	tao_mat_hang,
)
from miyano_erp.tbyt.tests.test_vimda_ket_noi import phan_hoi
from miyano_erp.tbyt.tests.test_vimda_tra_so import MAU, PhienGia, PhienHaiHoSo, bang_thu_hoi, doc_mau
from miyano_erp.tbyt.tests.tien_ich import (
	CAI_DAT,
	doc_tep_mau,
	thu_tu_khoa,
	vao_ngay,
)
from miyano_erp.tbyt.vimda import doc_chu, doc_trang, ket_noi, phu_luc
from miyano_erp.tbyt.vimda.ket_noi import LoiVimda, TuChoiVimda
from miyano_erp.tbyt.vimda.loc_trang import DA_BO

CHI, BOM, IVD = "2100277ĐKLH/BYT-TB-CT", "2602598ĐKLH/HTTB-ĐKKD", "2503740ĐKLH/HTTB-ĐKKD"
SO_CU = "12345NK/BYT-TB-CT"
BUNG = "2402699ĐKLH/BYT-HTTB"
USM = "USM HEALTHCARE"
KHONG_LAM = {"da_tra": [], "so_loi": [], "mat_hang_loi": []}
XONG_BOM = {**KHONG_LAM, "da_tra": [BOM]}


class PhienNhieuSo:
	"""Đứng thay PhienVimda: mỗi số một `PhienGia`, chuyển theo ô keyword của trang Kết quả."""

	def __init__(self, bai, **theo_so):
		self.bai = bai
		self.theo_so = theo_so
		self.hien_tai = PhienGia()
		self.so_lan_mo = 0
		self.da_hoi = []
		self.loi_tep = {}
		self.loi_trang = {}
		self.tep_da_tai = []

	def __enter__(self):
		self.so_lan_mo += 1
		return self

	def __exit__(self, *loi):
		pass

	def lay_trang(self, url, tham_so=None, *, kiem=None):
		tu_khoa = next((v for k, v in (tham_so or {}).items() if k.endswith("_keyword")), "")
		if tu_khoa and "van-ban-cong-bo" in url:
			self.da_hoi.append(tu_khoa)
			self.hien_tai = self.theo_so.get(tu_khoa) or PhienGia()
		loi = next((e for phan, e in self.loi_trang.items() if phan in url), None)
		if loi or isinstance(self.hien_tai, Exception):
			raise loi or self.hien_tai
		return self.hien_tai.lay_trang(url, tham_so, kiem=kiem)

	def lay_tep(self, url):
		loi = next((e for phan, e in self.loi_tep.items() if phan in url), None)
		if loi:
			raise loi
		self.tep_da_tai.append(url)
		thu_muc = self.hien_tai.thu_muc
		if isinstance(self.hien_tai, PhienHaiHoSo):
			thu_muc = next(
				tm
				for tm in self.hien_tai.cac_dong.values()
				if any(t.url == url for t in doc_trang.doc_chi_tiet(doc_mau(f"{tm}/chi_tiet.html")).tep)
			)
		return self.bai.noi_dung_tep(thu_muc, url)


class TestTraHangMoi(NenDoiChieu):
	def setUp(self):
		super().setUp()
		# Mặt hàng có sẵn trên site không được lẫn vào lượt tra của bài
		frappe.db.sql("update `tabItem` set disabled = 1 where tbyt_trang_thai = %s", TT_CHO_TRA)
		frappe.db.set_single_value(CAI_DAT, "bat_tra_vimda", 1)
		self.ngay = cong_ngay_lam_viec(today(), 1)
		self.chu = {}
		trich_that = phu_luc.trich_chu
		self._va(phu_luc, "trich_chu", lambda nd, giu_cot=True: self.chu.get(nd) or trich_that(nd, giu_cot))
		self._va(doc_chu, "doc_tep", doc_tep_mau(self.chu))
		self._gia_giao_dich()
		self._quen_loi()
		self.addCleanup(self._quen_loi)

	def _quen_loi(self):
		frappe.cache.delete_keys(tac_vu_vimda.KHOA_LOI)

	def _va(self, doi_tuong, ten, gia):
		va = patch.object(doi_tuong, ten, gia)
		self.addCleanup(va.stop)
		return va.start()

	def _gia_giao_dich(self):
		self.so_commit = 0
		rollback = frappe.db.rollback
		self.addCleanup(rollback)  # các bài dùng chung số thật, mà số là duy nhất

		def commit():
			self.so_commit += 1
			frappe.db.savepoint("tbyt_giao_dich")

		self._va(frappe.db, "commit", commit)
		self._va(
			frappe.db,
			"rollback",
			lambda *, save_point=None: rollback(save_point=save_point or "tbyt_giao_dich"),
		)
		commit()

	def noi_dung_tep(self, thu_muc, url):
		cac_tep = json.loads((MAU / thu_muc / "mong_doi.json").read_text())["tep"]
		file = next((MAU / thu_muc / t["file"] for t in cac_tep if url.endswith(t["url"])), None)
		if file and file.suffix == ".pdf":
			return file.read_bytes()
		noi_dung = minimal_pdf_bytes() + f"% {url}\n".encode()
		if file:
			self.chu[noi_dung] = file.read_text().split("\f")
		return noi_dung

	def _so_that(self, so, chu, loai="C"):
		return make_authorization(so_luu_hanh=so, phan_loai=loai, chu_so_huu=make_manufacturer(chu)).name

	def _chay(self, phien, gio="09:00:00"):
		self._va(tac_vu_vimda, "PhienVimda", lambda: phien)
		with vao_ngay(self.ngay, gio):
			return tac_vu_vimda.chay_hang_moi()

	def _ket_qua(self, ma):
		return frappe.get_all(KET_QUA, {"mat_hang": ma}, ["*"], order_by="creation")

	def _bom(self, **truong):
		so = frappe.db.get_value(SO, {"so_luu_hanh": BOM}) or self._so_that(BOM, "AMPALL")
		return tao_mat_hang(so, **{"tbyt_model": "SP-8800", "item_name": "Bơm tiêm điện", **truong})

	def _phien_bom(self, **them):
		return PhienNhieuSo(self, **{BOM: PhienGia("c_bom_tiem_dien"), **them})

	# --- Kết luận ---

	def test_tra_va_vao_hang_cho(self):
		ma = self._bom()
		phien = self._phien_bom()
		self.assertEqual(self._chay(phien), XONG_BOM)
		(kq,) = self._ket_qua(ma)
		self.assertEqual(
			(kq.ket_luan, kq.quyet_dinh, kq.nguoi_duyet, kq.trang_thai_vimda),
			(KL_KHOP, QD_DONG_Y, None, "Còn hiệu lực"),
		)
		self.assertEqual((item(ma), item(ma, "tbyt_ngay_tra")), (TT_DU_DIEU_KIEN, getdate(self.ngay)))
		self.assertEqual((cac_ma(ma), co(ma)), (["T03", "T06"], (1, 1)))
		self.assertEqual(json.loads(kq.dong_phu_luc)["chu_so_huu"], "AMPALL Co., Ltd.")
		self.assertTrue(kq.tep.startswith("/private/files/"))
		# mọi tệp trên trang đều được tải và có mã băm
		tep = json.loads(kq.du_lieu)["tep"]
		self.assertGreater(len(tep), 2)
		self.assertTrue(all(t["sha256"] and t["da_luu"] for t in tep))
		self.assertTrue(
			frappe.db.exists("File", {"attached_to_doctype": SO, "attached_to_name": kq.so_luu_hanh})
		)
		# đã quyết xong: lượt sau không hỏi lại
		self.assertEqual(self._chay(phien)["da_tra"], [])
		self.assertEqual((phien.so_lan_mo, len(self._ket_qua(ma))), (1, 1))

	def test_hai_mat_hang_mot_so(self):
		so = self._so_that(IVD, "Abbott GmbH")
		dung = tao_mat_hang(so, default_manufacturer_part_no="07P6001")
		sai = tao_mat_hang(so, default_manufacturer_part_no="07P6099")
		for ma, ref in ((dung, "07P6001"), (sai, "07P6099")):
			frappe.db.set_value("Item", ma, "default_manufacturer_part_no", ref)
		mau = next(p.parent.name for p in MAU.glob("*/mong_doi.json") if IVD in p.read_text())
		phien = PhienNhieuSo(self, **{IVD: PhienGia(mau)})
		self.assertEqual(self._chay(phien)["mat_hang_loi"], [])
		self.assertEqual(phien.da_hoi, [IVD])
		self.assertEqual(
			[[k.ket_luan for k in self._ket_qua(ma)] for ma in (dung, sai)], [[KL_KHOP], [KL_KHONG_KHOP]]
		)
		self.assertEqual((item(sai), cac_ma(sai)[-1], co(sai)), (TT_CHO_NCC, "T07", (0, 0)))

	def _hai_ho_so(self):
		"""Số CHI có hồ sơ của USM (chỉ) và của AMPALL (bơm); mỗi công ty một mặt hàng."""
		so = self._so_that(CHI, USM, "D")
		chi = tao_mat_hang(so, tbyt_model="ARES")
		frappe.db.set_value("Item", chi, "default_manufacturer_part_no", "KAA")
		return so, chi, tao_mat_hang(so, tbyt_model="SP-8800", item_name="Bơm tiêm điện")

	def test_mot_so_hai_ho_so(self):
		"""Mỗi mặt hàng so với hồ sơ của mình; người duyệt được báo là số còn hồ sơ khác."""
		so, chi, bom = self._hai_ho_so()
		frappe.db.set_value(SO, so, "chu_so_huu", None)
		for ma, hang in ((chi, USM), (bom, "AMPALL")):
			frappe.db.set_value("Item", ma, "default_item_manufacturer", make_manufacturer(hang))
		self.assertEqual(self._chay(PhienNhieuSo(self, **{CHI: PhienHaiHoSo(CHI)}))["mat_hang_loi"], [])
		((kq_chi,), (kq_bom,)) = self._ket_qua(chi), self._ket_qua(bom)
		self.assertEqual((kq_chi.phan_loai_vimda, kq_bom.phan_loai_vimda), ("D", "C"))
		for kq, khac in ((kq_chi, kq_bom), (kq_bom, kq_chi)):
			self.assertIn(kq.ket_luan, KET_LUAN_DUYET_DUOC, kq.truong_lech)
			self.assertIn("2 hồ sơ trên VIMDA", kq.truong_lech)
			self.assertIn(khac.ma_ho_so, kq.truong_lech)
			self.assertEqual(json.loads(kq.du_lieu)["ban_truoc"], [])

	def test_mot_so_hai_ho_so_khong_luu_chung_tu_cong_ty_khac(self):
		so, chi, bom = self._hai_ho_so()
		frappe.db.set_value("Item", bom, "disabled", 1)
		self._chay(PhienNhieuSo(self, **{CHI: PhienHaiHoSo(CHI)}))
		(kq,) = self._ket_qua(chi)
		trang = frappe.get_all(
			"File",
			{"attached_to_doctype": SO, "attached_to_name": so, "file_name": ["like", "%.html"]},
			pluck="file_url",
		)
		self.assertEqual(trang, [kq.tep])

	def test_mot_so_hai_ho_so_mot_bi_thu_hoi(self):
		"""Mặt hàng của hồ sơ bị thu hồi không được chuyển sang hồ sơ còn lại; số vẫn dùng được."""
		so, chi, bom = self._hai_ho_so()
		(dong,) = doc_trang.doc_danh_sach(doc_mau("d_chi_phau_thuat/danh_sach.html"))
		phien = PhienHaiHoSo(CHI, thu_hoi=bang_thu_hoi(dong.ma_ho_so))
		self._chay(PhienNhieuSo(self, **{CHI: phien}))
		(kq,) = self._ket_qua(chi)
		self.assertEqual((kq.ket_luan, kq.bi_thu_hoi, kq.ma_ho_so), (KL_HET_HIEU_LUC, 1, dong.ma_ho_so))
		self.assertNotEqual(frappe.db.get_value(SO, so, "trang_thai"), AUTH_STATUS_REVOKED)

	def test_khong_thay_ve_cho_ncc(self):  # TC-15, TC-36
		so = self._so_that(SO_CU, "Hãng thử")
		frappe.db.set_value(SO, so, "chu_so_huu_so", "AN SINH")
		ma = tao_mat_hang(so, item_name="Bơm tiêm điện")
		gia = PhienGia(goi_y="c_bom_tiem_dien/danh_sach.html")
		self._chay(PhienNhieuSo(self, **{SO_CU: gia}))
		(kq,) = self._ket_qua(ma)
		self.assertEqual((kq.ket_luan, kq.quyet_dinh, kq.vi_tri_phu_luc), (KL_KHONG_THAY, QD_TU_DONG, None))
		self.assertEqual((item(ma), cac_ma(ma)[-1]), (TT_CHO_NCC, "T07"))
		self.assertIn(("goi_y", ("Bơm tiêm điện", "AN SINH")), gia.goi)
		self.assertEqual([g["so"] for g in json.loads(kq.goi_y)], [BOM])

	def test_so_nghi_dinh_36(self):  # TC-36
		ma = tao_mat_hang(self._so_that(CHI, USM, "D"), tbyt_model="ARES")
		frappe.db.set_value("Item", ma, "default_manufacturer_part_no", "KAA")
		self._chay(PhienNhieuSo(self, **{CHI: PhienGia("d_chi_phau_thuat")}))
		(kq,) = self._ket_qua(ma)
		self.assertIn(kq.ket_luan, KET_LUAN_DUYET_DUOC, kq.truong_lech)
		self.assertIn("Hạn trên giấy", kq.truong_lech)
		self._duyet(kq.name)
		self.assertEqual(item(ma), TT_DU_DIEU_KIEN)

	def test_hang_san_xuat_thay_chu_so_huu(self):
		so = self._so_that(BOM, "AMPALL")
		ma = self._bom(tbyt_co_so_san_xuat="AMPALL, Korea")
		frappe.db.set_value("Item", ma, "default_item_manufacturer", make_manufacturer("Mindray"))
		co_ban = {"model": "SP-8800", "ten": "Bơm tiêm điện", "co_so_san_xuat": "AMPALL, Korea", "loai": "C"}
		mat_hang = tac_vu_vimda.mat_hang_so_khop(ma)
		self.assertEqual({k: mat_hang[k] for k in co_ban}, co_ban)
		self.assertEqual((mat_hang["chu_so_huu"], mat_hang["chu_so_huu_la_hang"]), ("AMPALL", False))
		frappe.db.set_value(SO, so, "chu_so_huu", None)
		mat_hang = tac_vu_vimda.mat_hang_so_khop(ma)
		self.assertEqual((mat_hang["chu_so_huu"], mat_hang["chu_so_huu_la_hang"]), ("Mindray", True))
		frappe.db.set_value("Manufacturer", "Mindray", "full_name", "Shenzhen Mindray")
		self.assertEqual(tac_vu_vimda.mat_hang_so_khop(ma)["chu_so_huu"], "Shenzhen Mindray")

	# --- Cổng lỗi ---

	def test_vimda_loi(self):  # TC-16
		hong = tao_mat_hang(self._so_that("260002566/PCBB-HN", "Hãng thử", "B"))
		phien = self._phien_bom(**{"260002566/PCBB-HN": LoiVimda("trang thiếu bảng")})
		tot = self._bom()
		so_loi = frappe.db.count("Error Log")
		self.assertEqual(self._chay(phien), {**XONG_BOM, "so_loi": ["260002566/PCBB-HN"]})
		self.assertEqual((self._ket_qua(hong), item(hong)), ([], TT_CHO_TRA))
		self.assertIsNone(item(hong, "tbyt_ngay_tra"))
		self.assertEqual(len(self._ket_qua(tot)), 1)
		self.assertEqual(frappe.db.count("Error Log"), so_loi + 1)

	def test_tep_loi(self):
		"""Tệp để so khớp lỗi thì coi như chưa tra được; tệp đi kèm lỗi thì vẫn kết luận."""
		ma = self._bom()
		phien = self._phien_bom()
		phien.loi_tep = {"BIENBAN_CAPSO": LoiVimda("hỏng")}
		self.assertEqual(self._chay(phien)["so_loi"], [BOM])
		self.assertEqual((self._ket_qua(ma), item(ma, "tbyt_ngay_tra")), ([], None))

		self._quen_loi()
		phien.loi_tep = {"fileId=83799195": LoiVimda("hỏng")}
		self.assertEqual(self._chay(phien), XONG_BOM)
		(kq,) = self._ket_qua(ma)
		thieu = [t["url"] for t in json.loads(kq.du_lieu)["tep"] if not t["sha256"]]
		self.assertEqual((kq.ket_luan, len(thieu)), (KL_KHOP, 1))

	def test_tep_so_khop_bi_tu_choi_thi_can_doc_file_goc(self):
		"""Tệp quá lớn thì thử lại cũng vậy: đưa cho người duyệt, không để mặt hàng kẹt mãi."""
		ma = self._bom()
		phien = self._phien_bom()
		phien.loi_tep = {"BIENBAN_CAPSO": TuChoiVimda("quá lớn")}
		self.assertEqual(self._chay(phien)["mat_hang_loi"], [])
		self.assertEqual(self._ket_qua(ma)[0].can_doc_file_goc, 1)

	def test_tep_khong_con_tren_cong(self):
		"""404 thật từ `lay_tep`: tệp phụ lục mất hẳn thì đưa cho người duyệt đọc, không báo lỗi mãi."""
		ma = self._bom()
		phien = self._phien_bom()
		that = phien.lay_tep
		cong = ket_noi.PhienVimda()
		cong._phien = object()

		def lay_tep(url):
			return cong.lay_tep(url) if "BIENBAN_CAPSO" in url else that(url)

		phien.lay_tep = lay_tep
		with patch.object(cong, "_goi", return_value=phan_hoi(ma=404)) as goi, patch.object(cong, "_cho"):
			self.assertEqual(self._chay(phien), XONG_BOM)
		self.assertEqual((goi.call_count, self._ket_qua(ma)[0].can_doc_file_goc), (1, 1))

	def test_so_loi_de_ngay_sau(self):
		"""TC-16: giờ sau không hỏi lại số vừa lỗi, ngày làm việc sau mới hỏi."""
		self._bom()
		phien = PhienNhieuSo(self, **{BOM: LoiVimda("hỏng")})
		self.assertEqual(self._chay(phien)["so_loi"], [BOM])
		frappe.local.cache.clear()  # tiến trình khác không có bản nhớ của tiến trình này
		self.assertEqual(self._chay(phien, "10:00:00"), KHONG_LAM)
		self.assertEqual((len(phien.da_hoi), phien.so_lan_mo), (1, 1))
		self.ngay = cong_ngay_lam_viec(self.ngay, 1)
		self.assertEqual(self._chay(phien)["so_loi"], [BOM])
		self.assertEqual(len(phien.da_hoi), 2)

	def test_mat_hang_ghi_hong_cung_de_ngay_sau(self):
		ma = self._bom()
		phien = self._phien_bom()
		with patch.object(tac_vu_vimda, "ghi_ket_qua_tra", side_effect=ValueError):
			self.assertEqual(self._chay(phien), {**XONG_BOM, "mat_hang_loi": [ma]})
		self.assertEqual(self._chay(phien, "10:00:00"), KHONG_LAM)

	def test_redis_hong_van_tra(self):
		self._bom()
		loi = redis.exceptions.ConnectionError
		with (
			patch.object(frappe.cache, "get", side_effect=loi),
			patch.object(frappe.cache, "set", side_effect=loi),
		):
			self.assertEqual(self._chay(self._phien_bom()), XONG_BOM)

	def _lan_luot(self, *ket_cuc):
		"""Chạy `tra_lan_luot` với kết cục của từng việc: None là xong, còn lại là lỗi để ném."""

		def lam(_phien, _ten, loi):
			if loi:
				raise loi

		self._va(tac_vu_vimda, "PhienVimda", lambda: PhienNhieuSo(self))
		viec = {str(i): loi for i, loi in enumerate(ket_cuc)}
		return tac_vu_vimda.tra_lan_luot(viec, lam, con_chay=lambda: True)

	def test_cong_sap_thi_dung_luot(self):
		cong, khac = LoiVimda("hỏng"), ValueError("lỗi của số")
		kq = self._lan_luot(None, cong, cong, cong, None, cong)
		self.assertEqual(kq, {"da_tra": ["0"], "so_loi": ["1", "2", "3"], "mat_hang_loi": []})
		# không liên tiếp, hoặc không phải do cổng, thì đi tiếp
		for giua in (None, khac, TuChoiVimda("ngoài cổng")):
			with self.subTest(giua):
				kq = self._lan_luot(cong, cong, giua, cong, cong, None)
				self.assertEqual((len(kq["da_tra"]) + len(kq["so_loi"]), kq["da_tra"][-1]), (6, "5"))

	# --- Các bản trước (FR-05 điểm 3, TC-13) ---

	def _bung(self):
		so = frappe.db.get_value(SO, {"so_luu_hanh": BUNG}) or self._so_that(BUNG, "Abbott Medical", "D")
		ma = tao_mat_hang(so)
		frappe.db.set_value("Item", ma, "default_manufacturer_part_no", "ITV05F180")
		gia = PhienGia("d_bung_du")
		return ma, gia, PhienNhieuSo(self, **{BUNG: gia})

	def test_luu_cac_ban_truoc(self):
		ma, gia, phien = self._bung()
		self.assertEqual(self._chay(phien)["da_tra"], [BUNG])
		(kq,) = self._ket_qua(ma)
		ban_truoc = json.loads(kq.du_lieu)["ban_truoc"]
		self.assertEqual([b["lan"] for b in ban_truoc], [1, 0])
		self.assertEqual(gia.loai_da_goi().count("chi_tiet"), 3)
		self.assertNotEqual(ban_truoc[0]["tep"], ban_truoc[1]["tep"])
		for b in ban_truoc:
			self.assertIsNone(b["loi"])
			self.assertNotIn("redirect", b["url"])
			(tep,) = frappe.get_all(
				"File",
				{"file_url": b["tep"], "attached_to_doctype": SO, "attached_to_name": kq.so_luu_hanh},
				["name", "is_private"],
			)
			noi_dung = Path(frappe.get_doc("File", tep.name).get_full_path()).read_bytes()
			self.assertEqual((tep.is_private, hashlib.sha256(noi_dung).hexdigest()), (1, b["sha256"]))
			self.assertIn(DA_BO, noi_dung.decode())  # đã qua bộ lọc dữ liệu cá nhân

		# mặt hàng khác cùng số, lượt khác: bản trước đã lưu thì không tải lại
		khac = tao_mat_hang(kq.so_luu_hanh)
		self._chay(phien)
		self.assertEqual(json.loads(self._ket_qua(khac)[0].du_lieu)["ban_truoc"], ban_truoc)
		self.assertEqual(gia.loai_da_goi().count("chi_tiet"), 4)

	def test_ban_truoc_loi_khong_hong_ket_luan(self):
		ma, _gia, phien = self._bung()
		phien.loi_trang = {"lanCapNhat=0": LoiVimda("hỏng")}  # bản cấp mới
		self.assertEqual(self._chay(phien), {**KHONG_LAM, "da_tra": [BUNG]})
		moi, goc = json.loads(self._ket_qua(ma)[0].du_lieu)["ban_truoc"]
		self.assertTrue(moi["sha256"])
		self.assertEqual((goc["loi"], goc["sha256"], goc["tep"]), ("Không tải được", None, None))

		self._huy_ket_qua(ma)
		phien.loi_trang = {}
		with patch.object(luu_ho_so, "_gan_vao_so", side_effect=ValueError):
			self._chay(phien)
		moi, goc = json.loads(self._ket_qua(ma)[-1].du_lieu)["ban_truoc"]
		self.assertEqual((moi["loi"], goc["loi"]), (None, "Không lưu được"))

	def _huy_ket_qua(self, ma):
		frappe.db.set_value(KET_QUA, {"mat_hang": ma}, "quyet_dinh", "Đã hủy")

	def test_khong_luu_duoc_trang_thi_danh_dau(self):
		ma = self._bom()
		phien = self._phien_bom()
		with patch.object(tac_vu_vimda, "luu_trang", side_effect=LoiVimda("trang lạ")):
			self.assertEqual(self._chay(phien), XONG_BOM)
		(kq,) = self._ket_qua(ma)
		self.assertEqual((kq.tep, json.loads(kq.du_lieu)["khong_luu_duoc_trang"]), (None, True))
		self._huy_ket_qua(ma)
		self._chay(phien)
		self.assertFalse(json.loads(self._ket_qua(ma)[-1].du_lieu)["khong_luu_duoc_trang"])

	def test_loc_trang_tu_choi_thi_danh_dau(self):
		ma = self._bom()
		with patch.object(luu_ho_so, "loc_trang", side_effect=LoiVimda("trang lạ")):
			self.assertEqual(self._chay(self._phien_bom()), XONG_BOM)
		(kq,) = self._ket_qua(ma)
		self.assertEqual((kq.tep, json.loads(kq.du_lieu)["khong_luu_duoc_trang"]), (None, True))

	def test_error_log_khong_co_bien_cuc_bo(self):
		"""Trang của cổng nằm trong biến cục bộ, có họ tên và điện thoại của người đại diện."""

		def doc(_html):
			nguoi = "TRẦN THỊ THỬ NGHIỆM"
			raise LoiVimda(f"thiếu mục, {len(nguoi)} ký tự")

		self._bom()
		cu = set(frappe.get_all("Error Log", {"method": ["like", f"%{BOM}%"]}, pluck="name"))
		with patch.object(tac_vu_vimda.doc_trang, "doc_chi_tiet", doc):
			self.assertEqual(self._chay(self._phien_bom()), {**KHONG_LAM, "so_loi": [BOM]})
		log = frappe.get_all("Error Log", {"method": ["like", f"%{BOM}%"]}, ["name", "error"])
		(moi,) = [d for d in log if d.name not in cu]
		self.assertIn("thiếu mục", moi.error)
		self.assertNotIn("TRẦN THỊ THỬ NGHIỆM", moi.error)

	# --- Dữ liệu đổi trong lúc tra ---

	@contextmanager
	def _doi_luc_tra(self, doi):
		"""Chạy `doi` khi mạng vừa xong, như một phiên khác đã commit."""
		that = tac_vu_vimda.tra_mot_so

		def tra(*args, **kwargs):
			ket_qua = that(*args, **kwargs)
			doi()
			return ket_qua

		with patch.object(tac_vu_vimda, "tra_mot_so", tra):
			yield

	def test_doi_so_giua_chung(self):
		ma, giu = self._bom(), self._bom()
		with self._doi_luc_tra(lambda: frappe.db.set_value("Item", ma, "so_luu_hanh", self.so)):
			self._chay(self._phien_bom(**{f"_TEST-SLH-DC-{self.suffix}-1": LoiVimda("x")}))
		self.assertEqual((len(self._ket_qua(ma)), len(self._ket_qua(giu))), (0, 1))
		self.assertEqual(item(ma), TT_CHO_TRA)

	def test_doi_thong_tin_giua_chung(self):
		for doi_tuong, truong, gia_tri in (
			("Item", "item_name", "Tên khác"),
			("Item", "default_manufacturer_part_no", "X-1"),
			("Item", "tbyt_model", "SP-1"),
			("Item", "tbyt_trang_thai", TT_CHO_NCC),
			(SO, "so_luu_hanh", "1111111ĐKLH/HTTB-ĐKKD"),
		):
			with self.subTest(truong):
				ma = self._bom()
				so = item(ma, "so_luu_hanh")
				ten = ma if doi_tuong == "Item" else so
				cu = frappe.db.get_value(doi_tuong, ten, truong)
				with self._doi_luc_tra(
					lambda dt=doi_tuong, t=ten, tr=truong, g=gia_tri: frappe.db.set_value(dt, t, tr, g)
				):
					self._chay(self._phien_bom())
				self.assertEqual(self._ket_qua(ma), [])
				frappe.db.set_value(doi_tuong, ten, truong, cu)
				frappe.db.set_value("Item", ma, "disabled", 1)

	def test_xung_dot_thi_chi_lam_lai_phan_ghi(self):
		for loi in (frappe.QueryDeadlockError, frappe.QueryTimeoutError, PhienKhacVuaDoi):
			with self.subTest(loi.__name__):
				ma = self._bom()
				phien = self._phien_bom()
				that, con_lai = tac_vu_vimda.ghi_ket_qua_tra, [loi, loi]

				def ghi(*args, _that=that, _con_lai=con_lai, **kwargs):
					ket_qua = _that(*args, **kwargs)
					if _con_lai:
						raise _con_lai.pop()
					return ket_qua

				with patch.object(tac_vu_vimda, "ghi_ket_qua_tra", ghi):
					self.assertEqual(self._chay(phien), XONG_BOM)
				self.assertEqual((phien.da_hoi, len(self._ket_qua(ma))), ([BOM], 1))

	def test_xung_dot_mai_thi_bo_so_do(self):
		ma = self._bom()
		phien = self._phien_bom()
		with patch.object(tac_vu_vimda, "ghi_ket_qua_tra", side_effect=frappe.QueryDeadlockError) as ghi:
			self.assertEqual(self._chay(phien), {**KHONG_LAM, "so_loi": [BOM]})
		self.assertEqual((ghi.call_count, phien.da_hoi, self._ket_qua(ma)), (3, [BOM], []))

	def test_thu_tu_khoa(self):
		self._bom()
		thu_tu = thu_tu_khoa(lambda: self._chay(self._phien_bom()), "Item", SO, "Manufacturer")
		self.assertEqual(thu_tu, [SO, "Manufacturer", "Item"])

	def test_khoa_truoc_moi_phep_doc(self):
		"""Hai câu đầu của giao dịch ghi là khoá số, khoá hãng: ảnh chụp mở sau khoá."""
		self._bom()
		cau, sql = [], frappe.db.sql

		def ghi_lai(query, *args, **kwargs):
			cau.append(str(query).lower())
			return sql(query, *args, **kwargs)

		that, commit = tac_vu_vimda._ghi_so_moi, self.so_commit

		def ghi(*args):
			self.assertGreater(self.so_commit, commit + 1)  # giao dịch đọc trước đó đã đóng
			cau.clear()
			return that(*args)

		with patch.object(tac_vu_vimda, "_ghi_so_moi", ghi), patch.object(frappe.db, "sql", ghi_lai):
			self.assertEqual(self._chay(self._phien_bom())["mat_hang_loi"], [])
		for bang, lenh in zip((SO, "Manufacturer"), cau, strict=False):
			self.assertIn(f"`tab{bang}`".lower(), lenh)
			self.assertIn("for update", lenh)

	def test_mot_mat_hang_hong_khong_keo_mat_hang_khac(self):
		hong, tot = self._bom(), self._bom()
		that = tac_vu_vimda.ghi_ket_qua_tra

		def ghi(ma, *args, **kwargs):
			ket_qua = that(ma, *args, **kwargs)
			if ma == hong:
				raise ValueError("hỏng")
			return ket_qua

		with patch.object(tac_vu_vimda, "ghi_ket_qua_tra", ghi):
			self.assertEqual(self._chay(self._phien_bom()), {**XONG_BOM, "mat_hang_loi": [hong]})
		self.assertEqual((len(self._ket_qua(hong)), len(self._ket_qua(tot))), (0, 1))

	# --- Số mất hiệu lực ---

	def _phien_thu_hoi(self):
		return PhienNhieuSo(self, **{BOM: PhienGia(thu_hoi="thu_hoi.html", so_thu_hoi=BOM)})

	def test_so_bi_thu_hoi_xu_ly_moi_mat_hang(self):
		moi = self._bom()
		dang_ban = self._bom()
		so = item(moi, "so_luu_hanh")
		frappe.db.set_value("Item", dang_ban, "tbyt_trang_thai", TT_DU_DIEU_KIEN)
		bat_co_tay(moi)
		self.assertEqual(self._chay(self._phien_thu_hoi()), XONG_BOM)
		self.assertEqual(frappe.db.get_value(SO, so, "trang_thai"), AUTH_STATUS_REVOKED)
		self.assertEqual((item(dang_ban), cac_ma(dang_ban)[-1]), (TT_TAM_NGUNG, "T09"))
		self.assertEqual([d.hanh_dong for d in co_tay(moi)], ["Bật", "Bỏ"])
		(kq,) = self._ket_qua(dang_ban)
		self.assertEqual((kq.ket_luan, kq.quyet_dinh, kq.bi_thu_hoi), (KL_HET_HIEU_LUC, QD_TU_DONG, 1))
		(kq,) = self._ket_qua(moi)
		self.assertEqual(
			(kq.ket_luan, kq.quyet_dinh or "", item(moi)), (KL_HET_HIEU_LUC, QD_TU_DONG, TT_CHO_NCC)
		)

	def test_luu_ban_truoc_hong_van_tam_ngung(self):
		moi, dang_ban = self._bom(), self._bom()
		frappe.db.set_value("Item", dang_ban, "tbyt_trang_thai", TT_DU_DIEU_KIEN)
		with patch.object(tac_vu_vimda, "luu_ban_truoc", side_effect=OSError("đĩa hỏng")):
			self.assertEqual(self._chay(self._phien_thu_hoi()), XONG_BOM)
		self.assertEqual((item(dang_ban), len(self._ket_qua(moi))), (TT_TAM_NGUNG, 1))

	def test_tep_ban_truoc_hong_khong_hong_ca_so(self):
		ma, gia, phien = self._bung()
		self._chay(phien)
		self._huy_ket_qua(ma)
		doc_that = Path.read_bytes

		def doc(duong_dan):
			if "__ban_" in duong_dan.name:
				raise PermissionError("hỏng")
			return doc_that(duong_dan)

		with patch.object(Path, "read_bytes", doc):
			self.assertEqual(self._chay(phien), {**KHONG_LAM, "da_tra": [BUNG]})
		self.assertEqual(gia.loai_da_goi().count("chi_tiet"), 6)  # coi như chưa lưu nên tải lại
		kq = self._ket_qua(ma)
		self.assertEqual(len(kq), 2)
		self.assertEqual([b["loi"] for b in json.loads(kq[-1].du_lieu)["ban_truoc"]], ["Không lưu được"] * 2)

	def test_so_bi_thu_hoi_khi_mat_hang_moi_vua_doi(self):
		"""Mặt hàng làm phát sinh lượt tra đã đổi, mặt hàng đang bán cùng số vẫn phải ngưng."""
		moi, dang_ban = self._bom(), self._bom()
		frappe.db.set_value("Item", dang_ban, "tbyt_trang_thai", TT_DU_DIEU_KIEN)
		with self._doi_luc_tra(lambda: frappe.db.set_value("Item", moi, "item_name", "Khác")):
			self._chay(self._phien_thu_hoi())
		self.assertEqual((self._ket_qua(moi), item(dang_ban)), ([], TT_TAM_NGUNG))

	def test_so_con_hieu_luc_khong_dung_mat_hang_dang_ban(self):
		self._bom()
		dang_ban = self._bom()
		frappe.db.set_value("Item", dang_ban, "tbyt_trang_thai", TT_DU_DIEU_KIEN)
		self._chay(self._phien_bom())
		self.assertEqual((item(dang_ban), self._ket_qua(dang_ban)), (TT_DU_DIEU_KIEN, []))

	# --- Tra ngay khi lưu, tự quyết ---

	def _tra_ngay(self, so, phien, gio="23:00:00"):
		self._va(tac_vu_vimda, "PhienVimda", lambda: phien)
		self.addCleanup(tac_vu_vimda._quen_loi, BOM, tac_vu_vimda.KHOA_LOI_NGAY)
		with vao_ngay("2026-12-27", gio), patch.object(frappe, "publish_realtime") as bao:
			return tac_vu_vimda.tra_ngay(so), bao

	def test_luu_la_tat_va_xep_tra(self):
		with patch.object(frappe, "enqueue") as enqueue:
			ma = self._bom()
		(goi,) = [g for g in enqueue.call_args_list if g.args[0].endswith("tra_ngay")]
		self.assertIs(frappe.get_attr(goi.args[0]), tac_vu_vimda.tra_ngay)
		self.assertEqual(goi.kwargs["ban_ghi_so"], item(ma, "so_luu_hanh"))
		self.assertTrue(goi.kwargs["enqueue_after_commit"])
		self.assertEqual((item(ma), co(ma)), (TT_CHO_TRA, (0, 0)))

	def test_sua_truong_then_chot_thi_xep_tra_lai(self):
		doc = frappe.get_doc("Item", self._bom())
		for truong, gia_tri, so_lan in (("description", "x", 0), ("tbyt_model", "SP-9", 1)):
			with self.subTest(truong), patch.object(tac_vu_vimda, "xep_tra_ngay") as xep:
				doc.set(truong, gia_tri)
				doc.save()
				self.assertEqual(xep.call_count, so_lan)

	def test_tat_cong_tac_thi_khong_xep_tra_ngay(self):
		frappe.db.set_single_value(CAI_DAT, "bat_tra_vimda", 0)
		with patch.object(frappe, "enqueue") as enqueue:
			ma = self._bom()
		self.assertFalse([g for g in enqueue.call_args_list if g.args[0].endswith("tra_ngay")])
		self.assertEqual(tac_vu_vimda.tinh_trang_tra(ma)["buoc"], "tat")

	def test_tra_ngay_khong_xet_gio(self):
		ma = self._bom()
		ket_qua, bao = self._tra_ngay(item(ma, "so_luu_hanh"), self._phien_bom())
		self.assertEqual((ket_qua, item(ma), co(ma)), (XONG_BOM, TT_DU_DIEU_KIEN, (1, 1)))
		self.assertIn(ma, [g.kwargs.get("docname") for g in bao.call_args_list])

	def test_tra_ngay_loi_thi_luot_gio_van_tra(self):
		ma = self._bom()
		phien = self._phien_bom(**{BOM: LoiVimda("hỏng")})
		self.assertEqual(self._tra_ngay(item(ma, "so_luu_hanh"), phien)[0]["so_loi"], [BOM])
		self.assertEqual((item(ma), co(ma)), (TT_CHO_TRA, (0, 0)))
		with vao_ngay("2026-12-27", "23:30:00"):
			self.assertEqual(tac_vu_vimda.tinh_trang_tra(ma)["buoc"], "loi")
		self.assertEqual(self._chay(self._phien_bom()), XONG_BOM)

	def test_thieu_nhom_thi_cho_nguoi_duyet_dien_xong_thi_tu_duyet(self):
		ma = self._bom(tbyt_nhom=None)
		phien = self._phien_bom()
		self._tra_ngay(item(ma, "so_luu_hanh"), phien)
		self.assertEqual((item(ma), co(ma)), (TT_CHO_TRA, (0, 0)))
		tinh_trang = tac_vu_vimda.tinh_trang_tra(ma)
		self.assertEqual((tinh_trang["buoc"], bool(tinh_trang["ly_do"])), ("cho_duyet", True))
		doc = frappe.get_doc("Item", ma)
		doc.tbyt_nhom = NHOM_THUONG
		with patch.object(tac_vu_vimda, "xep_tra_ngay") as xep:
			doc.save()
		xep.assert_called_once()
		self._tra_ngay(item(ma, "so_luu_hanh"), phien)
		self.assertEqual((item(ma), phien.da_hoi), (TT_DU_DIEU_KIEN, [BOM]))  # không hỏi cổng lần nữa

	def test_gan_sai_so_thi_bao_ro_va_tat(self):
		ma = self._bom(tbyt_model="KHONG-CO-99", item_name="Máy siêu âm")
		self._tra_ngay(item(ma, "so_luu_hanh"), self._phien_bom())
		self.assertEqual((item(ma), co(ma)), (TT_CHO_NCC, (0, 0)))
		bao = tac_vu_vimda.tinh_trang_tra(ma)
		self.assertEqual((bao["buoc"], bao["ket_luan"]), ("sai_so", KL_KHONG_KHOP))
		self.assertIn(("model", "KHONG-CO-99"), [(d["truong"], d["erp"]) for d in bao["lech"]])
		frappe.db.set_value("Item", ma, "so_luu_hanh", None)
		self.assertIsNone(tac_vu_vimda.tinh_trang_tra(ma))

	def test_hang_khac_thi_cho_duyet_sua_hang_thi_tra_lai(self):
		ma = self._bom()
		frappe.db.set_value("Item", ma, "default_item_manufacturer", make_manufacturer("Mindray"))
		self._tra_ngay(item(ma, "so_luu_hanh"), self._phien_bom())
		self.assertEqual((item(ma), co(ma)), (TT_CHO_TRA, (0, 0)))
		bao = tac_vu_vimda.tinh_trang_tra(ma)
		self.assertEqual((bao["buoc"], [d["truong"] for d in bao["lech"]]), ("cho_duyet", ["chu_so_huu"]))
		doc = frappe.get_doc("Item", ma)
		doc.default_item_manufacturer = make_manufacturer("AMPALL")
		doc.save()
		self._tra_ngay(item(ma, "so_luu_hanh"), self._phien_bom())
		self.assertEqual((item(ma), co(ma)), (TT_DU_DIEU_KIEN, (1, 1)))

	def test_sai_chu_so_huu_sua_xong_thi_tra_lai(self):
		ma = self._bom()
		so = frappe.get_doc(SO, item(ma, "so_luu_hanh"))
		so.chu_so_huu = make_manufacturer("Hãng Sai Tên")
		so.save()
		self._tra_ngay(so.name, self._phien_bom())
		self.assertEqual(item(ma), TT_CHO_NCC)
		self.assertIn("T07", cac_ma(ma))  # `_tra_ngay` chạy ở ngày cố định, không so thứ tự với T03
		so.reload()
		so.chu_so_huu = make_manufacturer("AMPALL")
		so.save()
		self.assertEqual((item(ma), cac_ma(ma)[-1]), (TT_CHO_TRA, "T08"))
		self._tra_ngay(so.name, self._phien_bom())
		self.assertEqual(item(ma), TT_DU_DIEU_KIEN)

	# --- Khi nào chạy ---

	def _khong_mo_phien(self, **doi_so):
		phien = self._phien_bom()
		self.assertEqual(self._chay(phien, **doi_so), KHONG_LAM)
		self.assertEqual((phien.so_lan_mo, phien.da_hoi), (0, []))

	def test_tat_cong_tac_thi_khong_goi_mang(self):
		self._bom()
		frappe.db.set_single_value(CAI_DAT, "bat_tra_vimda", 0)
		self._khong_mo_phien()
		with patch.object(frappe, "enqueue") as enqueue, vao_ngay(self.ngay, "09:00:00"):
			tac_vu_vimda.tra_hang_moi()
			enqueue.assert_not_called()

	def test_tat_cong_tac_giua_luot(self):
		self._bom()
		tao_mat_hang(self._so_that(CHI, USM, "D"))
		phien = self._phien_bom(**{CHI: PhienGia("d_chi_phau_thuat")})
		with self._doi_luc_tra(lambda: frappe.db.set_single_value(CAI_DAT, "bat_tra_vimda", 0)):
			self.assertEqual(len(self._chay(phien)["da_tra"]), 1)

	def test_ngoai_gio(self):
		self._bom()
		for gio in ("07:59:00", "17:30:00", "23:00:00"):
			self._khong_mo_phien(gio=gio)
		self.ngay = "2026-12-27"  # Chủ nhật
		self._khong_mo_phien()

	def test_ngay_le(self):
		self._bom()
		cong_ty = frappe.db.get_single_value("Global Defaults", "default_company")
		if not cong_ty:
			cong_ty = frappe.get_all("Company", pluck="name", limit=1)[0]
			frappe.db.set_single_value("Global Defaults", "default_company", cong_ty)
		lich = frappe.get_doc(
			{
				"doctype": "Holiday List",
				"holiday_list_name": f"_Test Le {self.suffix}",
				"from_date": self.ngay,
				"to_date": self.ngay,
				"holidays": [{"holiday_date": self.ngay, "description": "Nghỉ"}],
			}
		).insert()
		frappe.db.set_value("Company", cong_ty, "default_holiday_list", lich.name)
		self._khong_mo_phien()

	def test_khong_co_gi_de_tra(self):
		ma = self._bom()
		frappe.db.set_value("Item", ma, "disabled", 1)
		self._khong_mo_phien()

	def test_xep_hang(self):
		with patch.object(frappe, "enqueue") as enqueue, vao_ngay(self.ngay, "09:00:00"):
			tac_vu_vimda.tra_hang_moi()
		(ham,), doi_so = enqueue.call_args
		self.assertIs(frappe.get_attr(ham), tac_vu_vimda.chay_hang_moi)
		self.assertEqual((doi_so["queue"], doi_so["deduplicate"]), ("long", True))
		self.assertTrue(doi_so["job_id"])
		cron = frappe.get_hooks("scheduler_events", app_name="miyano_erp")["cron"]
		self.assertIn("miyano_erp.tbyt.tac_vu_vimda.tra_hang_moi", cron["0 8-17 * * 1-5"])

	def test_khong_chay_chong(self):
		"""Phiên thật, khoá thật: bỏ lượt, không Error Log (cả của Frappe), không gọi mạng."""
		ma = self._bom()
		so_loi = frappe.db.count("Error Log")
		with (
			patch.object(ket_noi, "CHO_KHOA", 0.1),
			filelock(ket_noi.TEN_KHOA),
			patch.object(ket_noi.PhienVimda, "_goi", side_effect=AssertionError("gọi mạng")),
			vao_ngay(self.ngay, "09:00:00"),
		):
			self.assertEqual(tac_vu_vimda.chay_hang_moi(), KHONG_LAM)
		self.assertEqual((frappe.db.count("Error Log"), self._ket_qua(ma)), (so_loi, []))
