# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Tác vụ tra VIMDA cho mặt hàng mới (FR-05 đến FR-07). Không gọi mạng: phiên giả trả hồ sơ mẫu thật.

Tác vụ commit theo từng số. Ở đây `commit` và `rollback` cả giao dịch được thay bằng một savepoint
chạy theo, nên bài vẫn thấy đúng phần nào còn, phần nào mất, mà không để lại gì trên site.
"""

import json
from contextlib import contextmanager
from unittest.mock import patch

import frappe
from frappe.utils import getdate, today
from frappe.utils.synchronization import filelock

from miyano_erp.tbyt import tac_vu_vimda
from miyano_erp.tbyt.constants import (
	AUTH_STATUS_REVOKED,
	KET_LUAN_DUYET_DUOC,
	KL_HET_HIEU_LUC,
	KL_KHONG_KHOP,
	KL_KHONG_THAY,
	KL_KHOP,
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
	co_tay,
	item,
	tao_mat_hang,
)
from miyano_erp.tbyt.tests.test_vimda_tra_so import MAU, PhienGia
from miyano_erp.tbyt.tests.tien_ich import CAI_DAT, thu_tu_khoa, vao_ngay
from miyano_erp.tbyt.vimda import ket_noi, phu_luc
from miyano_erp.tbyt.vimda.ket_noi import LoiVimda, TuChoiVimda

CHI, BOM, IVD = "2100277ĐKLH/BYT-TB-CT", "2602598ĐKLH/HTTB-ĐKKD", "2503740ĐKLH/HTTB-ĐKKD"
SO_CU = "12345NK/BYT-TB-CT"
USM = "USM HEALTHCARE"


class PhienNhieuSo:
	"""Đứng thay PhienVimda: mỗi số một `PhienGia`, chuyển theo ô keyword của trang Kết quả."""

	def __init__(self, bai, **theo_so):
		self.bai = bai
		self.theo_so = theo_so
		self.hien_tai = PhienGia()
		self.so_lan_mo = 0
		self.da_hoi = []
		self.loi_tep = {}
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
		if isinstance(self.hien_tai, Exception):
			raise self.hien_tai
		return self.hien_tai.lay_trang(url, tham_so, kiem=kiem)

	def lay_tep(self, url):
		loi = next((e for phan, e in self.loi_tep.items() if phan in url), None)
		if loi:
			raise loi
		self.tep_da_tai.append(url)
		return self.bai.noi_dung_tep(self.hien_tai.thu_muc, url)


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
		self._gia_giao_dich()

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
		self.assertEqual(self._chay(phien), {"da_tra": [BOM], "loi": []})
		(kq,) = self._ket_qua(ma)
		self.assertEqual(
			(kq.ket_luan, kq.quyet_dinh or "", kq.trang_thai_vimda), (KL_KHOP, "", "Còn hiệu lực")
		)
		self.assertEqual((item(ma), item(ma, "tbyt_ngay_tra")), (TT_CHO_TRA, getdate(self.ngay)))
		self.assertEqual(json.loads(kq.dong_phu_luc)["chu_so_huu"], "AMPALL Co., Ltd.")
		self.assertTrue(kq.tep.startswith("/private/files/"))
		# mọi tệp trên trang đều được tải và có mã băm
		tep = json.loads(kq.du_lieu)["tep"]
		self.assertGreater(len(tep), 2)
		self.assertTrue(all(t["sha256"] and t["da_luu"] for t in tep))
		self.assertTrue(
			frappe.db.exists("File", {"attached_to_doctype": SO, "attached_to_name": kq.so_luu_hanh})
		)
		# đã có kết quả chờ duyệt: lượt sau không hỏi lại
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
		self.assertEqual(self._chay(phien)["loi"], [])
		self.assertEqual(phien.da_hoi, [IVD])
		self.assertEqual(
			[[k.ket_luan for k in self._ket_qua(ma)] for ma in (dung, sai)], [[KL_KHOP], [KL_KHONG_KHOP]]
		)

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
		self.assertEqual(self._chay(phien), {"da_tra": [BOM], "loi": ["260002566/PCBB-HN"]})
		self.assertEqual((self._ket_qua(hong), item(hong)), ([], TT_CHO_TRA))
		self.assertIsNone(item(hong, "tbyt_ngay_tra"))
		self.assertEqual(len(self._ket_qua(tot)), 1)
		self.assertEqual(frappe.db.count("Error Log"), so_loi + 1)

	def test_tep_loi(self):
		"""Tệp để so khớp lỗi thì coi như chưa tra được; tệp đi kèm lỗi thì vẫn kết luận."""
		ma = self._bom()
		phien = self._phien_bom()
		phien.loi_tep = {"BIENBAN_CAPSO": LoiVimda("hỏng")}
		self.assertEqual(self._chay(phien)["loi"], [BOM])
		self.assertEqual((self._ket_qua(ma), item(ma, "tbyt_ngay_tra")), ([], None))

		phien.loi_tep = {"fileId=83799195": LoiVimda("hỏng")}
		self.assertEqual(self._chay(phien), {"da_tra": [BOM], "loi": []})
		(kq,) = self._ket_qua(ma)
		thieu = [t["url"] for t in json.loads(kq.du_lieu)["tep"] if not t["sha256"]]
		self.assertEqual((kq.ket_luan, len(thieu)), (KL_KHOP, 1))

	def test_tep_so_khop_bi_tu_choi_thi_can_doc_file_goc(self):
		"""Tệp quá lớn thì thử lại cũng vậy: đưa cho người duyệt, không để mặt hàng kẹt mãi."""
		ma = self._bom()
		phien = self._phien_bom()
		phien.loi_tep = {"BIENBAN_CAPSO": TuChoiVimda("quá lớn")}
		self.assertEqual(self._chay(phien)["loi"], [])
		self.assertEqual(self._ket_qua(ma)[0].can_doc_file_goc, 1)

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
		for loi in (frappe.QueryDeadlockError, PhienKhacVuaDoi):
			with self.subTest(loi.__name__):
				ma = self._bom()
				phien = self._phien_bom()
				that, con_lai = tac_vu_vimda.ghi_ket_qua_tra, [loi, loi]

				def ghi(*args, _that=that, _con_lai=con_lai, **kwargs):
					_that(*args, **kwargs)
					if _con_lai:
						raise _con_lai.pop()

				with patch.object(tac_vu_vimda, "ghi_ket_qua_tra", ghi):
					self.assertEqual(self._chay(phien), {"da_tra": [BOM], "loi": []})
				self.assertEqual((phien.da_hoi, len(self._ket_qua(ma))), ([BOM], 1))

	def test_xung_dot_mai_thi_bo_so_do(self):
		ma = self._bom()
		phien = self._phien_bom()
		with patch.object(tac_vu_vimda, "ghi_ket_qua_tra", side_effect=frappe.QueryDeadlockError) as ghi:
			self.assertEqual(self._chay(phien), {"da_tra": [], "loi": [BOM]})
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
			self.assertEqual(self._chay(self._phien_bom())["loi"], [])
		for bang, lenh in zip((SO, "Manufacturer"), cau, strict=False):
			self.assertIn(f"`tab{bang}`".lower(), lenh)
			self.assertIn("for update", lenh)

	def test_mot_mat_hang_hong_khong_keo_mat_hang_khac(self):
		hong, tot = self._bom(), self._bom()
		that = tac_vu_vimda.ghi_ket_qua_tra

		def ghi(ma, *args, **kwargs):
			that(ma, *args, **kwargs)
			if ma == hong:
				raise ValueError("hỏng")

		with patch.object(tac_vu_vimda, "ghi_ket_qua_tra", ghi):
			self.assertEqual(self._chay(self._phien_bom()), {"da_tra": [BOM], "loi": [hong]})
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
		self.assertEqual(self._chay(self._phien_thu_hoi()), {"da_tra": [BOM], "loi": []})
		self.assertEqual(frappe.db.get_value(SO, so, "trang_thai"), AUTH_STATUS_REVOKED)
		self.assertEqual((item(dang_ban), cac_ma(dang_ban)[-1]), (TT_TAM_NGUNG, "T09"))
		self.assertEqual([d.hanh_dong for d in co_tay(moi)], ["Bật", "Bỏ"])
		(kq,) = self._ket_qua(dang_ban)
		self.assertEqual((kq.ket_luan, kq.quyet_dinh, kq.bi_thu_hoi), (KL_HET_HIEU_LUC, QD_TU_DONG, 1))
		(kq,) = self._ket_qua(moi)
		self.assertEqual((kq.ket_luan, kq.quyet_dinh or "", item(moi)), (KL_HET_HIEU_LUC, "", TT_CHO_TRA))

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

	# --- Khi nào chạy ---

	def _khong_mo_phien(self, **doi_so):
		phien = self._phien_bom()
		self.assertEqual(self._chay(phien, **doi_so), {"da_tra": [], "loi": []})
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
			self.assertEqual(tac_vu_vimda.chay_hang_moi(), {"da_tra": [], "loi": []})
		self.assertEqual((frappe.db.count("Error Log"), self._ket_qua(ma)), (so_loi, []))
