# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Số có thời hạn (FR-12) và tra lại VIMDA 30 ngày (FR-11). Không gọi mạng."""

import json
from unittest.mock import MagicMock, patch

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, get_datetime, getdate

from miyano_erp.tbyt import core_patches, doi_chieu, don_hang, tac_vu_vimda
from miyano_erp.tbyt.constants import (
	AUTH_STATUS_EXPIRED,
	AUTH_STATUS_PENDING,
	AUTH_STATUS_REVOKED,
	AUTH_STATUS_VALID,
	KL_KHONG_THAY,
	KL_KHOP,
	KL_MOT_PHAN,
	QD_TU_DONG,
	TT_CHO_NCC,
	TT_CHO_TRA,
	TT_DU_DIEU_KIEN,
	TT_TAM_NGUNG,
)
from miyano_erp.tbyt.doi_chieu import khac_lan_truoc
from miyano_erp.tbyt.duyet import xem_lai
from miyano_erp.tbyt.expiry import het_han_so_luu_hanh, update_document_status
from miyano_erp.tbyt.so_khop import con_dong_da_duyet
from miyano_erp.tbyt.tests import test_tac_vu_vimda as t20
from miyano_erp.tbyt.tests.test_doi_chieu import (
	KET_QUA,
	NGUOI_DUYET,
	SO,
	NenDoiChieu,
	bat_co_tay,
	cac_ma,
	co,
	co_tay,
	item,
	ket_qua_dat,
	tao_mat_hang,
)
from miyano_erp.tbyt.tests.test_vimda_tra_so import PhienGia, bang_thu_hoi, doc_mau
from miyano_erp.tbyt.tests.tien_ich import (
	CAI_DAT,
	chi_so_cua_bai,
	dat_so_ngay_tra_lai,
	doc_tep_mau,
	gia_giao_dich,
	tat_kiem_soat,
	thu_tu_khoa,
	vao_ngay,
)
from miyano_erp.tbyt.vimda import doc_chu, phu_luc
from miyano_erp.tbyt.vimda.doc_trang import ChiTiet, HoSo
from miyano_erp.tbyt.vimda.ket_noi import DangTraVimda, LoiVimda
from miyano_erp.tbyt.vimda.phu_luc import DongPhuLuc, PhuLuc

BOM, BUNG = t20.BOM, "2402699ĐKLH/BYT-HTTB"
KHONG_LAM = {
	"so_da_tra": [],
	"chuyen": [],
	"so_loi": [],
	"mat_hang_loi": [],
	"cbmb_moi_het": [],
	"cbmb_van_het": [],
	"ncc_loi": [],
}
LOAI_IVD = "Số IVD cấp từ 2020"


class TestSoCoThoiHan(NenDoiChieu):
	def setUp(self):
		co_san = set(frappe.get_all(SO, pluck="name"))
		super().setUp()
		gia_giao_dich(self)
		chi_so_cua_bai(self, co_san)

	def _so_co_han(self, duoi="HAN", han="2027-01-30"):
		return self._tao_so(duoi, khong_thoi_han=0, loai_co_thoi_han=LOAI_IVD, ngay_het_han=han)

	def _so(self, so, truong="trang_thai"):
		return frappe.db.get_value(SO, so, truong)

	def test_so_co_thoi_han(self):  # TC-35 phần 2
		so = self._so_co_han()
		a, b = self._du_dieu_kien(so), self._du_dieu_kien(so)
		vo_han = self._du_dieu_kien()
		with vao_ngay("2027-01-29"):
			self.assertNotIn(so, het_han_so_luu_hanh())
		self.assertEqual((item(a), self._so(so)), (TT_DU_DIEU_KIEN, AUTH_STATUS_VALID))
		with vao_ngay("2027-01-30"):
			update_document_status()
			self.assertNotIn(so, het_han_so_luu_hanh())
		self.assertEqual(self._so(so), AUTH_STATUS_EXPIRED)
		for ma in (a, b):
			self.assertEqual((item(ma), co(ma), cac_ma(ma)[-1]), (TT_TAM_NGUNG, (0, 0), "T09"))
		log = frappe.get_last_doc("TBYT Status Log", {"mat_hang": a})
		self.assertEqual((log.tac_vu, AUTH_STATUS_EXPIRED in log.ly_do), ("Số hết hạn", True))
		self.assertEqual(item(vo_han), TT_DU_DIEU_KIEN)

	def test_ban_ghi_cu_sai_dinh_dang_van_tam_ngung(self):
		so = self._so_co_han()
		ma = self._du_dieu_kien(so)
		frappe.db.set_value(SO, so, {"so_luu_hanh": f"{self.suffix}DKLH/BYT-HTTB", "loai_co_thoi_han": None})
		self.assertIn(so, het_han_so_luu_hanh("2027-01-30"))
		self.assertEqual((item(ma), co(ma), self._so(so)), (TT_TAM_NGUNG, (0, 0), AUTH_STATUS_EXPIRED))

	def test_mot_so_loi_khong_dung_cac_so_khac(self):
		cac_so = [self._so_co_han(f"L{i}") for i in range(3)]
		ma = [self._du_dieu_kien(so) for so in cac_so]
		that = doi_chieu.ghi_so_mat_hieu_luc

		def ghi(so, **kw):
			that(so, **kw)
			if so == cac_so[1]:
				raise ValueError("hỏng")

		with patch.object(doi_chieu, "ghi_so_mat_hieu_luc", ghi):
			da_doi = het_han_so_luu_hanh("2027-01-30")
		self.assertEqual([so for so in da_doi if so in cac_so], [cac_so[0], cac_so[2]])
		self.assertEqual([item(m) for m in ma], [TT_TAM_NGUNG, TT_DU_DIEU_KIEN, TT_TAM_NGUNG])
		self.assertTrue(frappe.db.exists("Error Log", {"method": ("like", f"%{cac_so[1]}%")}))

	def test_chua_kich_hoat_thi_khong_doi_co(self):
		so = self._so_co_han()
		ma = self._du_dieu_kien(so)
		tat_kiem_soat()
		truoc = co(ma)
		self.assertIn(so, het_han_so_luu_hanh("2027-01-30"))
		self.assertEqual((item(ma), self._so(so)), (TT_TAM_NGUNG, AUTH_STATUS_EXPIRED))
		self.assertEqual((truoc, co(ma)), ((1, 1), (1, 1)))

	def test_xung_dot_thi_lam_lai(self):
		so = self._so_co_han()
		ma = self._du_dieu_kien(so)
		that, con_lai = doi_chieu.ghi_so_mat_hieu_luc, [frappe.QueryDeadlockError]

		def ghi(*args, **kw):
			that(*args, **kw)
			if con_lai:
				raise con_lai.pop()

		with patch.object(doi_chieu, "ghi_so_mat_hieu_luc", ghi):
			self.assertIn(so, het_han_so_luu_hanh("2027-01-30"))
		self.assertEqual((item(ma), cac_ma(ma).count("T09")), (TT_TAM_NGUNG, 1))

	def test_khoa_so_truoc_mat_hang(self):
		self._du_dieu_kien(self._so_co_han())
		self.assertEqual(thu_tu_khoa(lambda: het_han_so_luu_hanh("2027-01-30"), SO, "Item"), [SO, "Item"])

	def test_bo_vo_thoi_han_phai_co_loai_va_ngay(self):
		doc = frappe.get_doc(SO, self.so)
		self.assertEqual((frappe.new_doc(SO).khong_thoi_han, doc.loai_co_thoi_han or ""), (1, ""))
		for truong in (
			{"khong_thoi_han": 0},
			{"khong_thoi_han": 0, "loai_co_thoi_han": LOAI_IVD},
			{"khong_thoi_han": 0, "ngay_het_han": "2027-01-30"},
			{"khong_thoi_han": 1, "loai_co_thoi_han": LOAI_IVD},
			# chưa cấp số cũng vậy
			{"khong_thoi_han": 0, "loai_co_thoi_han": LOAI_IVD, "trang_thai": AUTH_STATUS_PENDING},
		):
			with self.subTest(**truong):
				doc = frappe.get_doc(SO, self.so)
				doc.update(truong)
				self.assertRaises(frappe.ValidationError, doc.save)
		self._doi_so(khong_thoi_han=0, loai_co_thoi_han=LOAI_IVD, ngay_het_han="2027-01-30")
		self.assertEqual(self._so(self.so, "ngay_het_han"), getdate("2027-01-30"))

	def test_ban_ghi_cu_chi_bi_kiem_khi_doi_phan_thoi_han(self):
		frappe.db.set_value(SO, self.so, {"khong_thoi_han": 0, "ngay_het_han": "2027-01-30"})
		self._doi_so(hang_nhap_khau=0)
		self.assertRaises(frappe.ValidationError, self._doi_so, ngay_het_han="2027-02-28")
		self._doi_so(ngay_het_han="2027-02-28", loai_co_thoi_han=LOAI_IVD)

	def test_duyet_khong_tu_tich_vo_thoi_han(self):
		so = self._so_co_han()
		ma = tao_mat_hang(so)
		ket_qua = ket_qua_dat(ma)
		frappe.db.set_value(SO, so, "ngay_het_han", None)
		self.assertRaises(frappe.ValidationError, self._duyet, ket_qua)
		self.assertEqual((item(ma), self._so(so, "khong_thoi_han")), (TT_CHO_TRA, 0))


class TestSoVoiLanTruoc(FrappeTestCase):
	"""`khac_lan_truoc`, `con_dong_da_duyet` trên dữ liệu thuần."""

	def _ho_so(self, *dong, **truong):
		return {
			"chu_so_huu_so": "CÔNG TY CỔ PHẦN AN SINH",
			"chu_so_huu": "AMPALL Co., Ltd.",
			"co_so_san_xuat": "Theo phụ lục",
			"ten": "Bơm tiêm điện",
			"phu_luc": list(dong) or [self._dong("SP-8800"), self._dong("SP-9000", co_so_san_xuat="B")],
			**truong,
		}

	def _dong(self, chung_loai="", ma="", **truong):
		trong = dict.fromkeys(("ten", "quy_cach", "co_so_san_xuat", "nguyen_van"), "")
		return {"thu_tu": 1, **trong, "chung_loai": chung_loai, "ma": ma, **truong}

	def test_khac_lan_truoc(self):
		cu = self._ho_so()
		giong = self._ho_so(
			*reversed(cu["phu_luc"]), chu_so_huu="AMPALL CO.,LTD", ten=" bơm  tiêm điện", quy_cach="Hộp"
		)
		self.assertEqual(khac_lan_truoc(cu, giong), [])
		for truong, gia_tri, muc in (
			("chu_so_huu_so", "CÔNG TY KHÁC", "chủ sở hữu số"),
			("chu_so_huu", "Mindray", "chủ sở hữu thiết bị"),
			("co_so_san_xuat", "AMPALL", "cơ sở sản xuất"),
			("ten", "Bơm truyền dịch", "tên thiết bị"),
			("phu_luc", [self._dong("SP-8800", co_so_san_xuat="B")], "phụ lục"),
		):
			self.assertEqual(khac_lan_truoc(cu, {**cu, truong: gia_tri}), [muc])
		doi_nha_may = [{**d, "co_so_san_xuat": "C"} for d in cu["phu_luc"]]
		self.assertEqual(khac_lan_truoc(cu, {**cu, "phu_luc": doi_nha_may}), ["cơ sở sản xuất"])

	def test_con_dong_da_duyet(self):
		ho_so = HoSo(
			so="1",
			tim_thay=True,
			trang_thai="Còn hiệu lực",
			chi_tiet=ChiTiet("Bơm", [], [], "", "", "Chủ mới", "", "C", ""),
		)
		cu_ma, cu_loai = self._dong("ARES", "KAA"), self._dong("SP-8800")
		mat_hang = {"ma": "KAA", "model": "", "ten": "Chỉ", "chu_so_huu": "Chủ cũ"}
		may = {"ma": "", "model": "SP-8800", "ten": "Bơm", "chu_so_huu": "Chủ cũ"}
		for ten, da_duyet, hang, moi, can_doc, con in (
			("như cũ", cu_ma, mat_hang, [self._dong("ARES", "kaa")], False, True),
			("mất mã, chủng loại chung vẫn còn", cu_ma, mat_hang, [self._dong("ARES", "KAB")], False, False),
			("đọc không chắc đủ", cu_ma, mat_hang, [self._dong("ARES", "KAB")], True, True),
			("thêm cột mã", cu_loai, may, [self._dong("SP-8800", "M1")], False, True),
			("bỏ cột mã", cu_ma, mat_hang, [self._dong("ARES")], False, True),
			(
				"cách viết khác",
				cu_ma,
				{**mat_hang, "ma": "KAA-12345"},
				[self._dong("", "KAA 12345")],
				False,
				True,
			),
			("mất chủng loại", cu_loai, may, [self._dong("SP-9000")], False, False),
			("chưa duyệt dòng nào", {"chu_so_huu": "X"}, mat_hang, [self._dong("", "KAB")], False, True),
			("không đọc được dòng nào", cu_ma, mat_hang, [], False, True),
		):
			with self.subTest(ten):
				phu_luc = PhuLuc([DongPhuLuc(**d) for d in moi], can_doc_file_goc=can_doc)
				self.assertEqual(con_dong_da_duyet(da_duyet, hang, ho_so, phu_luc), con)


class TestTraLai(NenDoiChieu):
	"""Hồ sơ mẫu thật, đi từ lượt tra đầu, duyệt, tới lượt đêm; chỉ thay phiên mạng."""

	noi_dung_tep = t20.TestTraHangMoi.noi_dung_tep
	_so_that = t20.TestTraHangMoi._so_that

	def setUp(self):
		super().setUp()
		self.addCleanup(frappe.db.rollback)  # các bài dùng chung số thật, mà số là duy nhất
		gia_giao_dich(self)
		# Mặt hàng, NCC có sẵn trên site không được lẫn vào lượt tra của bài
		frappe.db.sql("update `tabSupplier` set tbyt_so_cbmb = null")
		frappe.db.sql("update `tabItem` set disabled = 1 where tbyt_trang_thai = %s", TT_DU_DIEU_KIEN)
		frappe.db.set_single_value(CAI_DAT, "bat_tra_vimda", 1)
		self.addCleanup(frappe.cache.delete_keys, tac_vu_vimda.KHOA_LOI)
		self.chu = {}
		trich_that = phu_luc.trich_chu
		self._va(phu_luc, "trich_chu", lambda nd, giu_cot=True: self.chu.get(nd) or trich_that(nd, giu_cot))
		self._va(doc_chu, "doc_tep", doc_tep_mau(self.chu))

	def _va(self, doi_tuong, ten, gia):
		va = patch.object(doi_tuong, ten, gia)
		self.addCleanup(va.stop)
		return va.start()

	def _da_duyet(self, so, mau, ngay="2026-11-01", *, chu="AMPALL", loai="C", ma=None, **truong):
		"""Mặt hàng đã tra ngày `ngay` trên hồ sơ mẫu rồi được người duyệt đồng ý."""
		with vao_ngay(ngay, "08:00:00"):
			ban_ghi = frappe.db.get_value(SO, {"so_luu_hanh": so}) or self._so_that(so, chu, loai)
			ten = tao_mat_hang(ban_ghi, **truong)
		if ma:
			frappe.db.set_value("Item", ten, "default_manufacturer_part_no", ma)
		phien = t20.PhienNhieuSo(self, **{so: PhienGia(mau)})
		with vao_ngay(ngay, "09:00:00"), patch.object(tac_vu_vimda, "PhienVimda", lambda: phien):
			kq = tac_vu_vimda.tra_lan_luot({so: ban_ghi}, tac_vu_vimda._tra_so_moi, con_chay=lambda: True)
			self.assertEqual(kq["da_tra"], [so])
			kq = self._ket_qua(ten)[-1]
			if not kq.quyet_dinh:  # khớp đủ thì tác vụ tra đã tự duyệt
				self._duyet(kq.name)
		self.assertEqual(item(ten, ["tbyt_trang_thai", "tbyt_ngay_tra"]), (TT_DU_DIEU_KIEN, getdate(ngay)))
		return ten

	def _bom(self, **truong):
		return self._da_duyet(
			BOM, "c_bom_tiem_dien", tbyt_model="SP-8800", item_name="Bơm tiêm điện", **truong
		)

	def _bung(self, ma="ITV05F180"):
		return self._da_duyet(BUNG, "d_bung_du", chu="Abbott Medical", loai="D", ma=ma)

	def _ket_qua(self, ma):
		return frappe.get_all(KET_QUA, {"mat_hang": ma}, ["*"], order_by="creation")

	def _dem(self, ngay="2026-12-01", gio="22:00:00", phien=None, **theo_so):
		self.phien = phien or t20.PhienNhieuSo(self, **theo_so)
		with vao_ngay(ngay, gio), patch.object(tac_vu_vimda, "PhienVimda", lambda: self.phien):
			return tac_vu_vimda.chay_tra_lai()

	def _dem_bom(self, *args, gia=None, **kwargs):
		return self._dem(*args, **{BOM: gia or PhienGia("c_bom_tiem_dien")}, **kwargs)

	def _trang(self, mau, cu, moi):
		html = doc_mau(f"{mau}/chi_tiet.html")
		self.assertIn(cu, html)
		return PhienGia(mau, chi_tiet=html.replace(cu, moi))

	def _co(self, ma):
		return item(ma, ["tbyt_trang_thai", "is_purchase_item", "is_sales_item", "tbyt_can_duyet_lai"])

	# --- Kết quả ---

	def test_dung_30_ngay(self):  # TC-30
		ma = self._bom()
		self.assertEqual(self._dem_bom("2026-11-30"), KHONG_LAM)
		self.assertEqual(self._dem_bom("2026-12-01"), {**KHONG_LAM, "so_da_tra": [BOM]})
		self.assertEqual(item(ma, "tbyt_ngay_tra"), getdate("2026-12-01"))
		self.assertEqual(self._co(ma), (TT_DU_DIEU_KIEN, 1, 1, 0))
		moi = self._ket_qua(ma)[-1]
		self.assertEqual((moi.ket_luan, moi.quyet_dinh), (KL_KHOP, QD_TU_DONG))
		self.assertTrue(moi.tep)
		self.assertEqual(cac_ma(ma)[-1], "T06")
		self.assertEqual(self._dem_bom("2026-12-02"), KHONG_LAM)

	def test_so_ngay_theo_cai_dat(self):
		self._bom()  # tra ngày 2026-11-01
		dat_so_ngay_tra_lai(10)
		self.assertEqual(self._dem_bom("2026-11-10"), KHONG_LAM)
		self.assertEqual(self._dem_bom("2026-11-11"), {**KHONG_LAM, "so_da_tra": [BOM]})

	def test_chua_tra_lan_nao_cung_den_han(self):
		so = self._so_that(BOM, "AMPALL")
		ma = self._du_dieu_kien(so, tbyt_model="SP-8800", item_name="Bơm tiêm điện")
		self.assertEqual(self._dem_bom()["chuyen"], [])
		self.assertEqual(item(ma, "tbyt_ngay_tra"), getdate("2026-12-01"))

	def test_so_hai_ho_so_chi_tam_ngung_hang_cua_ho_so_bi_thu_hoi(self):
		"""Hồ sơ đã duyệt bị thu hồi, hồ sơ cùng số của công ty khác còn: chỉ mặt hàng của hồ sơ đó dừng."""
		ma = self._bom()
		con = self._du_dieu_kien(item(ma, "so_luu_hanh"))
		cu = self._ket_qua(ma)[-1]
		frappe.get_doc({**cu, "doctype": KET_QUA, "name": None, "mat_hang": con, "ma_ho_so": "khac"}).insert(
			ignore_permissions=True
		)
		html = doc_mau("c_bom_tiem_dien/danh_sach.html").replace(cu.ma_ho_so, "khac")
		gia = PhienGia("c_bom_tiem_dien", danh_sach=html.lstrip(), thu_hoi=bang_thu_hoi(cu.ma_ho_so))
		self.assertIn((ma, "T09"), self._dem_bom(gia=gia)["chuyen"])
		self.assertEqual((item(ma), item(con)), (TT_TAM_NGUNG, TT_DU_DIEU_KIEN))
		self.assertNotEqual(
			frappe.db.get_value(SO, item(ma, "so_luu_hanh"), "trang_thai"), AUTH_STATUS_REVOKED
		)

	def test_thu_hoi(self):  # TC-31
		ma = self._bom()
		chung_so = self._du_dieu_kien(item(ma, "so_luu_hanh"))
		frappe.db.set_value("Item", chung_so, "tbyt_ngay_tra", "2026-11-25")  # chưa đến hạn
		with vao_ngay("2026-11-30"):
			bat_co_tay(ma)
		gia = PhienGia(thu_hoi="thu_hoi.html", so_thu_hoi=BOM)
		kq = self._dem_bom(gia=gia)
		self.assertCountEqual(kq["chuyen"], [(ma, "T09"), (chung_so, "T09")])
		for x in (ma, chung_so):
			self.assertEqual(self._co(x), (TT_TAM_NGUNG, 0, 0, 0))
			self.assertEqual(self._ket_qua(x)[-1].bi_thu_hoi, 1)
		self.assertEqual([d.hanh_dong for d in co_tay(ma)], ["Bật", "Bỏ"])
		self.assertEqual(self._so(ma, "trang_thai"), AUTH_STATUS_REVOKED)

	def _so(self, ma, truong):
		return frappe.db.get_value(SO, item(ma, "so_luu_hanh"), truong)

	def test_het_hieu_luc(self):
		ma = self._bom()
		html = doc_mau("c_bom_tiem_dien/danh_sach.html").replace("Còn hiệu lực", "Hết hiệu lực")
		self.assertEqual(
			self._dem_bom(gia=PhienGia("c_bom_tiem_dien", danh_sach=html.lstrip()))["chuyen"], [(ma, "T09")]
		)
		self.assertEqual(self._so(ma, "trang_thai"), AUTH_STATUS_EXPIRED)

	def _don(self, doctype, ma):
		ncc = doctype == "Purchase Order"
		loai = "Supplier" if ncc else "Customer"
		doi_tac = frappe.new_doc(loai)
		doi_tac.set(f"{loai.lower()}_name", f"_Test TBYT TL {loai} {self.suffix}")
		doi_tac.set(f"{loai.lower()}_group", frappe.db.get_value(f"{loai} Group", {"is_group": 0}))
		doi_tac.insert(ignore_permissions=True)
		ngay = {
			"transaction_date": "2026-11-20",
			"schedule_date": "2026-12-20",
			"delivery_date": "2026-12-20",
		}
		doc = frappe.new_doc(doctype)
		doc.update({"company": "Miyano", "currency": "VND", loai.lower(): doi_tac.name, **ngay})
		doc.append("items", {"item_code": ma, "qty": 1, "rate": 1000, **ngay})
		return doc.insert(ignore_permissions=True)

	def test_don_hang_khong_doi_khi_tam_ngung(self):
		"""TC-31: PO nháp, SO đã duyệt không bị sửa, không bị huỷ."""
		core_patches.apply()
		ma = self._bom()
		with vao_ngay("2026-11-20"):
			po, so = self._don("Purchase Order", ma), self._don("Sales Order", ma)
			so.submit()

		def hien_tai():
			return [frappe.get_doc(d.doctype, d.name).as_dict() for d in (po, so)]

		truoc = hien_tai()
		self.assertEqual([(d.docstatus, d["items"][0].item_code) for d in truoc], [(0, ma), (1, ma)])
		kq = self._dem_bom(gia=PhienGia(thu_hoi="thu_hoi.html", so_thu_hoi=BOM))
		self.assertEqual(kq["chuyen"], [(ma, "T09")])
		self.assertEqual(hien_tai(), truoc)

	def test_chua_kich_hoat_thi_khong_doi_co(self):
		"""Trước Ngày chạy: trạng thái vẫn theo VIMDA, cờ mua bán giữ nguyên."""
		ma = self._bom()
		tat_kiem_soat()
		self.assertEqual(self._dem_bom()["so_da_tra"], [BOM])
		gia = PhienGia(thu_hoi="thu_hoi.html", so_thu_hoi=BOM)
		self.assertEqual(self._dem_bom("2026-12-31", gia=gia)["chuyen"], [(ma, "T09")])
		self.assertEqual(self._co(ma), (TT_TAM_NGUNG, 1, 1, 0))
		self.assertEqual(self._so(ma, "trang_thai"), AUTH_STATUS_REVOKED)

	def test_doi_chu_so_huu(self):  # TC-32
		ma = self._bom()
		gia = self._trang("c_bom_tiem_dien", "Y TẾ AN SINH", "Y TẾ BÌNH AN")
		self.assertEqual(self._dem_bom(gia=gia)["chuyen"], [(ma, "T11")])
		self.assertEqual(self._co(ma), (TT_DU_DIEU_KIEN, 1, 1, 1))
		log = frappe.get_last_doc("TBYT Status Log", {"mat_hang": ma})
		self.assertIn("chủ sở hữu số", log.ly_do)
		kq = self._ket_qua(ma)[-1]
		self.assertEqual(kq.quyet_dinh, QD_TU_DONG)
		self.assertIn("khác lần tra trước: chủ sở hữu số", kq.truong_lech)
		# lần sau so với lần vừa rồi, không báo lại cùng một thay đổi
		with vao_ngay("2026-12-02"), self.set_user(NGUOI_DUYET):
			xem_lai(ma, 1, "Đã xem")
		self.assertEqual(self._dem_bom("2026-12-31", gia=gia)["chuyen"], [])

	def test_mat_khoi_phu_luc(self):  # TC-33
		ma = self._bung()
		gia = self._trang("d_bung_du", "9-ITV05F180/60; ", "")
		self.assertEqual(self._dem(**{BUNG: gia})["chuyen"], [(ma, "T12")])
		self.assertEqual(self._co(ma), (TT_CHO_NCC, 0, 0, 0))

	def test_chung_so_chi_mot_mat_hang_mat_dong(self):
		mat, con = self._bung(), self._bung("ITV06F180")
		gia = self._trang("d_bung_du", "9-ITV05F180/60; ", "")
		self.assertCountEqual(self._dem(**{BUNG: gia})["chuyen"], [(mat, "T12"), (con, "T11")])
		self.assertEqual(self._co(mat), (TT_CHO_NCC, 0, 0, 0))
		self.assertEqual(self._co(con), (TT_DU_DIEU_KIEN, 1, 1, 1))

	def test_them_ma_khac_thi_chi_duyet_lai(self):
		ma = self._bung()
		gia = self._trang("d_bung_du", "9-ITV05F180/60; ", "9-ITV05F180/60; 9-ITV05F180/90; ")
		self.assertEqual(self._dem(**{BUNG: gia})["chuyen"], [(ma, "T11")])

	def test_khop_mot_phan_khong_bi_tat_lai(self):
		ma = self._bung()
		self.assertEqual(self._ket_qua(ma)[0].ket_luan, KL_MOT_PHAN)
		self.assertEqual(self._dem(**{BUNG: PhienGia("d_bung_du")}), {**KHONG_LAM, "so_da_tra": [BUNG]})
		self.assertEqual(self._co(ma), (TT_DU_DIEU_KIEN, 1, 1, 0))

	def test_scan_khong_lam_mat_dong(self):
		ma = self._bom()
		scan = doc_mau("c_bom_tiem_dien/van_ban_scan.txt").split("\f")
		phien = t20.PhienNhieuSo(self, **{BOM: self._trang("c_bom_tiem_dien", "SP-8800", "Theo phụ lục")})
		that = phien.lay_tep

		def lay_tep(url):
			noi_dung = that(url)
			if "BIENBAN_CAPSO" in url:
				self.chu[noi_dung] = scan
			return noi_dung

		phien.lay_tep = lay_tep
		kq = self._dem(phien=phien)
		self.assertEqual(self._ket_qua(ma)[-1].can_doc_file_goc, 1)
		self.assertEqual((kq["chuyen"], item(ma)), ([(ma, "T11")], TT_DU_DIEU_KIEN))

	# --- Không tìm thấy ---

	def test_khong_thay_hai_lan(self):
		ma = self._bom()
		khong = PhienGia()
		self.assertEqual(self._dem_bom(gia=khong), {**KHONG_LAM, "so_da_tra": [BOM]})
		self.assertEqual((len(self._ket_qua(ma)), item(ma, "tbyt_ngay_tra")), (1, getdate("2026-11-01")))
		self.assertEqual(self._co(ma), (TT_DU_DIEU_KIEN, 1, 1, 0))
		# chạy lại ngay trong đêm đó không phải là lần thứ hai
		self.assertEqual(self._dem_bom("2026-12-02", "03:00:00", gia=khong), KHONG_LAM)

		self.assertEqual(self._dem_bom("2026-12-02", gia=khong)["chuyen"], [(ma, "T11")])
		self.assertEqual(self._co(ma), (TT_DU_DIEU_KIEN, 1, 1, 1))
		kq = self._ket_qua(ma)[-1]
		self.assertEqual((kq.ket_luan, kq.quyet_dinh), (KL_KHONG_THAY, QD_TU_DONG))
		self.assertIn("hai lần liên tiếp", kq.truong_lech)
		self.assertEqual(item(ma, "tbyt_ngay_tra"), getdate("2026-12-02"))
		self.assertIn("hai lần liên tiếp", frappe.get_last_doc("TBYT Status Log", {"mat_hang": ma}).ly_do)

		# thấy lại: xoá dấu, so với lần thấy trước chứ không so với lần không thấy
		self.assertEqual(self._dem_bom("2027-01-01")["chuyen"], [])
		self.assertIsNone(self._so(ma, "vimda_khong_thay_tu"))

	def test_thay_lai_giua_hai_lan(self):
		"""Lượt hàng giờ thấy số cho mặt hàng khác: hai lần không thấy không còn liên tiếp."""
		ma = self._bom()
		self._dem_bom(gia=PhienGia())
		self._da_duyet(BOM, "c_bom_tiem_dien", "2026-12-02", tbyt_model="SP-8800")
		self.assertEqual(self._dem_bom("2026-12-02", gia=PhienGia())["chuyen"], [])
		self.assertEqual(self._dem_bom("2026-12-03", gia=PhienGia())["chuyen"][0][1], "T11")
		self.assertEqual(item(ma, "tbyt_can_duyet_lai"), 1)

	def test_loi_khong_tinh_la_khong_thay(self):
		ma = self._bom()
		self._dem_bom(gia=PhienGia())
		tu = self._so(ma, "vimda_khong_thay_tu")
		self.assertEqual(self._dem_bom("2026-12-02", gia=LoiVimda("hỏng"))["so_loi"], [BOM])
		self.assertEqual((self._so(ma, "vimda_khong_thay_tu"), len(self._ket_qua(ma))), (tu, 1))

	def test_doi_chu_so_thi_dem_lai(self):
		self._bom()
		self._dem_bom(gia=PhienGia())
		so = frappe.get_doc(SO, {"so_luu_hanh": BOM})
		self.assertTrue(so.vimda_khong_thay_tu)
		so.so_luu_hanh = "2602599ĐKLH/HTTB-ĐKKD"
		so.save()
		self.assertFalse(so.vimda_khong_thay_tu)

	def test_form_mo_tu_truoc_khong_de_lan_khong_thay(self):
		"""Tác vụ ghi không đổi `modified`, nên form mở từ trước vẫn lưu được."""
		ma = self._bom()
		form = frappe.get_doc(SO, {"so_luu_hanh": BOM})
		self._dem_bom(gia=PhienGia())
		tu = self._so(ma, "vimda_khong_thay_tu")
		form.hang_nhap_khau = 0
		form.save()
		self.assertEqual((form.vimda_khong_thay_tu, self._so(ma, "vimda_khong_thay_tu")), (tu, tu))
		form = frappe.get_doc(SO, form.name)
		self._dem_bom("2026-12-02")
		form.save()
		self.assertIsNone(self._so(ma, "vimda_khong_thay_tu"))

	def test_giay_phep_cu_khong_thay_thi_tam_ngung(self):
		for so in (t20.SO_CU, "123GPNK-BYT"):
			with self.subTest(so):
				ma = self._du_dieu_kien(self._so_that(so, "Hãng thử"))
				self.assertEqual(self._dem()["chuyen"], [(ma, "T09")])
				self.assertEqual(self._co(ma), (TT_TAM_NGUNG, 0, 0, 0))
				self.assertEqual(self._so(ma, "trang_thai"), AUTH_STATUS_EXPIRED)
				self.assertEqual(self._ket_qua(ma)[-1].ket_luan, KL_KHONG_THAY)

	def test_giay_phep_cu_khong_thay_va_nghi_thu_hoi(self):
		"""Không thấy giấy phép dạng cũ đã đủ để tạm ngưng, nghi thu hồi không làm nhẹ đi."""
		ma = self._du_dieu_kien(self._so_that(t20.SO_CU, "Hãng thử"))
		gia = PhienGia(thu_hoi=bang_thu_hoi("X-1", "X-2"), so_thu_hoi=t20.SO_CU)
		self.assertEqual(self._dem(**{t20.SO_CU: gia})["chuyen"], [(ma, "T09")])
		self.assertEqual(self._co(ma), (TT_TAM_NGUNG, 0, 0, 0))
		kq = self._ket_qua(ma)[-1]
		self.assertEqual((kq.ket_luan, kq.bi_thu_hoi), (KL_KHONG_THAY, 0))
		self.assertIn("Nghi thu hồi", kq.truong_lech)

	def test_nghi_thu_hoi(self):
		"""Có dòng ở trang Thu hồi nhưng chưa chắc: người duyệt xem ngay, chưa tắt mua bán."""
		ma = self._bom()
		ma_ho_so = json.loads(doc_mau("c_bom_tiem_dien/mong_doi.json"))["ma_ho_so"]
		thay = PhienGia("c_bom_tiem_dien", thu_hoi=bang_thu_hoi(ma_ho_so, chu="Đang xử lý"))
		khong_thay = PhienGia(thu_hoi=bang_thu_hoi("X-1", "X-2"), so_thu_hoi=BOM)
		for ngay, gia, ket_luan in (("2026-12-01", thay, KL_KHOP), ("2026-12-31", khong_thay, KL_KHONG_THAY)):
			with self.subTest(ket_luan):
				frappe.db.set_value("Item", ma, "tbyt_can_duyet_lai", 0)
				self.assertEqual(self._dem_bom(ngay, gia=gia)["chuyen"], [(ma, "T11")])
				self.assertEqual(self._co(ma), (TT_DU_DIEU_KIEN, 1, 1, 1))
				kq = self._ket_qua(ma)[-1]
				self.assertEqual(kq.ket_luan, ket_luan)
				self.assertIn("Nghi thu hồi", kq.truong_lech)
				self.assertIn("trang Thu hồi", frappe.get_last_doc("TBYT Status Log", {"mat_hang": ma}).ly_do)

	# --- Cổng lỗi ---

	def test_vimda_loi_31_ngay(self):  # TC-34
		ma = self._bom(ngay="2026-12-01")
		for i in range(3):
			kq = self._dem_bom(add_days("2026-12-31", i), gia=LoiVimda("hỏng"))
			self.assertEqual(kq, {**KHONG_LAM, "so_loi": [BOM]})
		self.assertEqual(self._co(ma), (TT_DU_DIEU_KIEN, 1, 1, 0))
		self.assertEqual((item(ma, "tbyt_ngay_tra"), len(self._ket_qua(ma))), (getdate("2026-12-01"), 1))
		dong = frappe.get_doc("Item", ma).as_dict()
		self.assertEqual(don_hang.canh_bao(dong, "Purchase Order", "2026-12-31"), [])
		self.assertEqual(don_hang.canh_bao(dong, "Purchase Order", "2027-01-01"), ["qua_30_ngay"])

	def test_so_vua_loi_xep_sau(self):
		"""Ba số hỏng mãi ở đầu hàng sẽ dừng mọi lượt đêm, không số nào phía sau được tra."""
		self._bom()
		hong = [f"260000{i}ĐKLH/HTTB-ĐKKD" for i in range(1, 4)]
		for so in hong:
			ma = self._du_dieu_kien(self._so_that(so, "Hãng thử"))
			frappe.db.set_value("Item", ma, "tbyt_ngay_tra", "2026-10-01")
		theo_so = {**{so: LoiVimda("hỏng") for so in hong}, BOM: PhienGia("c_bom_tiem_dien")}
		self.assertEqual(self._dem(**theo_so), {**KHONG_LAM, "so_loi": hong})
		self.assertEqual(
			self._dem("2026-12-02", **theo_so), {**KHONG_LAM, "so_da_tra": [BOM], "so_loi": hong}
		)

	def test_loi_ban_dem_va_hang_gio_nho_rieng(self):
		self._bom()
		moi = tao_mat_hang(frappe.db.get_value(SO, {"so_luu_hanh": BOM}))
		self._dem_bom(gia=LoiVimda("hỏng"))
		with vao_ngay("2026-12-01", "23:00:00"):
			self.assertTrue(tac_vu_vimda._loi_gan_day(BOM))
			self.assertFalse(tac_vu_vimda._da_loi_hom_nay(BOM))
			self.assertIn(BOM, tac_vu_vimda._cac_so_cho_tra())
		frappe.cache.delete_keys(tac_vu_vimda.KHOA_LOI)
		with vao_ngay("2026-12-02", "09:00:00"):
			tac_vu_vimda._nho_loi(BOM)
			self.assertTrue(tac_vu_vimda._da_loi_hom_nay(BOM))
			self.assertFalse(tac_vu_vimda._loi_gan_day(BOM))
		self.assertEqual(item(moi), TT_CHO_TRA)

	def test_luot_khac_dang_tra(self):
		ma = self._bom()

		def ban():
			raise DangTraVimda

		with vao_ngay("2026-12-01", "22:00:00"), patch.object(tac_vu_vimda, "PhienVimda", ban):
			self.assertEqual(tac_vu_vimda.chay_tra_lai(), KHONG_LAM)
		self.assertEqual(
			(item(ma, "tbyt_ngay_tra"), self._so(ma, "vimda_khong_thay_tu")), (getdate("2026-11-01"), None)
		)

	# --- Ghi ---

	def test_mot_mat_hang_hong_khong_keo_mat_hang_khac(self):
		hong, tot = self._bom(), self._bom()
		that = tac_vu_vimda.xu_ly_tra_lai

		def xu_ly(ma, *args, **kwargs):
			if ma == hong:
				raise ValueError("hỏng")
			return that(ma, *args, **kwargs)

		gia = self._trang("c_bom_tiem_dien", "Y TẾ AN SINH", "Y TẾ BÌNH AN")
		with patch.object(tac_vu_vimda, "xu_ly_tra_lai", xu_ly):
			kq = self._dem_bom(gia=gia)
		self.assertEqual((kq["chuyen"], kq["mat_hang_loi"]), ([(tot, "T11")], [hong]))
		self.assertEqual((len(self._ket_qua(hong)), item(hong, "tbyt_ngay_tra")), (1, getdate("2026-11-01")))

	def test_ghi_hong_van_tam_ngung(self):
		ma = self._bom()
		with patch.object(tac_vu_vimda, "ghi_ket_qua_tra", side_effect=ValueError):
			kq = self._dem_bom(gia=PhienGia(thu_hoi="thu_hoi.html", so_thu_hoi=BOM))
		self.assertEqual((kq["chuyen"], kq["mat_hang_loi"], item(ma)), ([(ma, "T09")], [ma], TT_TAM_NGUNG))

	def test_xung_dot_thi_chi_lam_lai_phan_ghi(self):
		ma = self._bom()
		that, con_lai = tac_vu_vimda.xu_ly_tra_lai, [frappe.QueryDeadlockError]

		def xu_ly(*args, **kwargs):
			ra = that(*args, **kwargs)
			if con_lai:
				raise con_lai.pop()
			return ra

		gia = self._trang("c_bom_tiem_dien", "Y TẾ AN SINH", "Y TẾ BÌNH AN")
		with patch.object(tac_vu_vimda, "xu_ly_tra_lai", xu_ly):
			self.assertEqual(self._dem_bom(gia=gia)["chuyen"], [(ma, "T11")])
		self.assertEqual((self.phien.da_hoi, len(self._ket_qua(ma)), cac_ma(ma).count("T11")), ([BOM], 2, 1))

	def test_doi_so_giua_chung(self):
		ma = self._bom()
		that = tac_vu_vimda.tra_mot_so

		def tra(*args, **kwargs):
			kq = that(*args, **kwargs)
			frappe.db.set_value(SO, item(ma, "so_luu_hanh"), "so_luu_hanh", "2602599ĐKLH/HTTB-ĐKKD")
			return kq

		with patch.object(tac_vu_vimda, "tra_mot_so", tra):
			self._dem_bom(gia=PhienGia(thu_hoi="thu_hoi.html", so_thu_hoi=BOM))
		self.assertEqual((item(ma), len(self._ket_qua(ma))), (TT_DU_DIEU_KIEN, 1))

	def test_thu_tu_khoa(self):
		self._bom()
		for gia in (
			self._trang("c_bom_tiem_dien", "Y TẾ AN SINH", "Y TẾ BÌNH AN"),
			PhienGia(thu_hoi="thu_hoi.html", so_thu_hoi=BOM),
		):
			ngay = "2026-12-01" if gia.thu_muc else "2026-12-31"
			thu_tu = thu_tu_khoa(lambda g=gia, n=ngay: self._dem_bom(n, gia=g), "Item", SO, "Manufacturer")
			self.assertEqual(thu_tu, [SO, "Manufacturer", "Item"])

	# --- Khi nào chạy ---

	def test_chi_chay_ban_dem(self):
		ma = self._bom()
		for ngay, gio in (("2026-12-01", "21:59:00"), ("2026-12-02", "06:00:00"), ("2026-12-02", "09:00:00")):
			self.assertEqual(self._dem_bom(ngay, gio), KHONG_LAM)
			self.assertEqual(self.phien.so_lan_mo, 0)
		self.assertEqual(self._dem_bom("2026-12-02", "05:59:00")["so_da_tra"], [BOM])
		frappe.db.set_single_value(CAI_DAT, "bat_tra_vimda", 0)
		frappe.db.set_value("Item", ma, "tbyt_ngay_tra", "2026-01-01")
		self.assertEqual(self._dem_bom("2026-12-03"), KHONG_LAM)

	def test_dung_luc_06_gio(self):
		"""Chạy qua nửa đêm; đến 06:00 thì số chưa tra để đêm sau, số lâu chưa tra nhất đi trước."""
		self._bung()
		bom = self._bom(ngay="2026-10-01")
		that = tac_vu_vimda.tra_mot_so
		gio = self._va(
			frappe.utils.data, "now_datetime", MagicMock(return_value=get_datetime("2026-12-01 23:59:00"))
		)

		def tra(*args, **kwargs):
			gio.return_value = get_datetime("2026-12-02 06:00:00")
			return that(*args, **kwargs)

		phien = t20.PhienNhieuSo(self, **{BOM: PhienGia("c_bom_tiem_dien"), BUNG: PhienGia("d_bung_du")})
		self._va(tac_vu_vimda, "PhienVimda", lambda: phien)
		with patch.object(tac_vu_vimda, "tra_mot_so", tra):
			self.assertEqual(tac_vu_vimda.chay_tra_lai()["so_da_tra"], [BOM])
		self.assertEqual((phien.da_hoi, item(bom, "tbyt_ngay_tra")), ([BOM], getdate("2026-12-02")))

	def test_xep_hang(self):
		with patch.object(frappe, "enqueue") as enqueue:
			tac_vu_vimda.tra_lai_dinh_ky()
			(ham,), doi_so = enqueue.call_args
			frappe.db.set_single_value(CAI_DAT, "bat_tra_vimda", 0)
			tac_vu_vimda.tra_lai_dinh_ky()
			self.assertEqual(enqueue.call_count, 1)
		self.assertIs(frappe.get_attr(ham), tac_vu_vimda.chay_tra_lai)
		self.assertEqual((doi_so["queue"], doi_so["timeout"], doi_so["deduplicate"]), ("long", 30600, True))
		self.assertTrue(doi_so["job_id"])
		cron = frappe.get_hooks("scheduler_events", app_name="miyano_erp")["cron"]
		self.assertIn("miyano_erp.tbyt.tac_vu_vimda.tra_lai_dinh_ky", cron["0 22 * * *"])
