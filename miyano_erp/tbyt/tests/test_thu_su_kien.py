# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Email khi mặt hàng bị tạm ngưng, về chờ NCC, và email gộp theo lượt tra đêm (FR-19).

Không gọi mạng: phiên giả trả hồ sơ mẫu thật. Thư kiểm qua Email Queue.
"""

import email
import re
from email.header import decode_header, make_header
from html import unescape
from unittest.mock import patch

import frappe
from frappe.utils import add_days, getdate, today
from rq.timeouts import JobTimeoutException

from miyano_erp.tbyt import doi_chieu, expiry, ho_so_ncc, tac_vu_vimda, thu, thu_su_kien
from miyano_erp.tbyt import trang_thai as mod_trang_thai
from miyano_erp.tbyt.constants import (
	AUTH_STATUS_EXPIRED,
	AUTH_STATUS_REVOKED,
	KL_HET_HIEU_LUC,
	TT_CHO_NCC,
	TT_CHO_TRA,
	TT_DU_DIEU_KIEN,
	TT_TAM_NGUNG,
	YC_NHAP,
)
from miyano_erp.tbyt.expiry import bao_so_sap_het_han, het_han_so_luu_hanh, update_document_status
from miyano_erp.tbyt.tests import test_tac_vu_vimda as t20
from miyano_erp.tbyt.tests import test_tra_lai as t21
from miyano_erp.tbyt.tests.test_doi_chieu import NGUOI_DUYET, SO, cac_ma, item, tao_mat_hang
from miyano_erp.tbyt.tests.test_vimda_tra_so import PhienGia
from miyano_erp.tbyt.tests.test_yeu_cau_ncc import NenYeuCau, cac_yeu_cau
from miyano_erp.tbyt.tests.tien_ich import (
	CAI_DAT,
	chi_so_cua_bai,
	dat_nguoi_duyet,
	doc_tep_mau,
	gia_giao_dich,
	tao_nguoi,
	tat_kiem_soat,
	vao_ngay,
)
from miyano_erp.tbyt.vimda import doc_chu, phu_luc
from miyano_erp.tbyt.vimda.ket_noi import DangTraVimda, LoiVimda

CHINH = "tbyt-tsk-chinh@example.com"
DU_PHONG = "tbyt-tsk-du-phong@example.com"
MAC_DINH = "tbyt-tsk-mac-dinh@example.com"
DUYET_2, DUYET_3 = "tbyt-tsk-duyet-2@example.com", "tbyt-tsk-duyet-3@example.com"
BOM, BUNG = t21.BOM, t21.BUNG
CBMB = "220001975/PCBMB-HN"
DOC_DOI_TAC = ("Purchase User", "Sales User")


class PhienLoi(t20.PhienNhieuSo):
	"""Số không khai trong `theo_so` thì cổng lỗi, chứ không phải "không tìm thấy"."""

	def lay_trang(self, url, tham_so=None, *, kiem=None):
		tu_khoa = next((v for k, v in (tham_so or {}).items() if k.endswith("_keyword")), "")
		if tu_khoa and "van-ban-cong-bo" in url and tu_khoa not in self.theo_so:
			raise LoiVimda("hỏng")
		return super().lay_trang(url, tham_so, kiem=kiem)


class NenThuSuKien(NenYeuCau):
	"""Chỉ đụng bản ghi do bài tạo: nhóm hàng riêng, còn dữ liệu có sẵn trên site thì lọc ra khỏi lượt."""

	def setUp(self):
		co_san = {loai: set(frappe.get_all(loai, pluck="name")) for loai in ("Item", "Supplier", SO)}
		super().setUp()
		gia_giao_dich(self)
		self._va(tac_vu_vimda, "bat_tra_vimda", lambda: True)
		den_han, ncc_den_han = tac_vu_vimda._cac_so_den_han, ho_so_ncc.den_han
		dong_mat_hang = thu_su_kien._dong_mat_hang
		self._va(
			tac_vu_vimda,
			"_cac_so_den_han",
			lambda ngay: {
				so: ten for so, ten in den_han(ngay).items() if so in (BOM, BUNG) or ten not in co_san[SO]
			},
		)
		self._va(
			ho_so_ncc, "den_han", lambda ngay: [n for n in ncc_den_han(ngay) if n not in co_san["Supplier"]]
		)
		self._va(
			thu_su_kien,
			"_dong_mat_hang",
			lambda *a: [d for d in dong_mat_hang(*a) if d["mat_hang"] not in co_san["Item"]],
		)
		cbmb = ho_so_ncc.cbmb_het_hieu_luc
		self._va(
			ho_so_ncc,
			"cbmb_het_hieu_luc",
			lambda *a: [d for d in cbmb(*a) if d["supplier"] not in co_san["Supplier"]],
		)
		chi_so_cua_bai(self, co_san[SO])
		tao_nguoi(CHINH, *DOC_DOI_TAC)
		for nguoi in (DU_PHONG, MAC_DINH):
			tao_nguoi(nguoi)
		self._dat("bat_email", 1)
		self._dat("nguoi_nhan_mac_dinh", MAC_DINH)
		self.nhom = self._nhom_moi("Chinh")
		self.phu_trach = self._giao(self.nhom)
		self.loi_cu = set(frappe.get_all("Error Log", pluck="name"))

	def _va(self, doi_tuong, ten, gia):
		va = patch.object(doi_tuong, ten, gia)
		va.start()
		self.addCleanup(va.stop)

	def _dat(self, truong, gia_tri):
		frappe.db.set_single_value(CAI_DAT, truong, gia_tri)
		frappe.clear_document_cache(CAI_DAT, CAI_DAT)

	def _giao(self, nhom):
		with self.set_user(NGUOI_DUYET):
			return (
				frappe.get_doc({"doctype": thu.PHU_TRACH, "item_group": nhom, "nguoi_chinh": CHINH})
				.insert()
				.name
			)

	def _them_du_phong(self, user):
		frappe.db.set_value(thu.PHU_TRACH, self.phu_trach, "du_phong", user)

	def _nhom_moi(self, ten):
		nhom = {"doctype": "Item Group", "item_group_name": f"_Test TSK {ten} {self.suffix}"}
		return frappe.get_doc(nhom).insert().name

	def _thu(self, ham):
		"""`[(các người nhận, tiêu đề, HTML)]` của các thư mà `ham` để lại trong hàng đợi."""
		truoc = set(frappe.get_all("Email Queue", pluck="name"))
		self.ket_qua = ham()
		cac_thu = []
		for ten in set(frappe.get_all("Email Queue", pluck="name")) - truoc:
			doc = frappe.get_doc("Email Queue", ten)
			goc = email.message_from_string(doc.message)
			html = next(
				p.get_payload(decode=True).decode() for p in goc.walk() if p.get_content_type() == "text/html"
			)
			tieu_de = " ".join(str(make_header(decode_header(goc["Subject"]))).split())
			cac_thu.append((sorted(r.recipient for r in doc.recipients), tieu_de, html))
		return sorted(cac_thu, key=lambda t: (t[1], t[0]))

	def _chu(self, html):
		return " ".join(unescape(re.sub(r"<[^>]+>", " ", html)).split())

	def _dong(self, html, chu):
		"""Chữ của dòng bảng có `chu`."""
		cac_dong = [self._chu(d) for d in re.findall(r"<tr>(.*?)</tr>", html, re.S)]
		(dong,) = [d for d in cac_dong if chu in d]
		return dong

	def _error_log(self):
		cac_loi = frappe.get_all("Error Log", fields=["name", "method", "error"])
		return [dong for dong in cac_loi if dong.name not in self.loi_cu]

	def _don(self, loai, ma, so_dong=1, docstatus=0, trang_thai="Draft"):
		"""Đơn ghi thẳng DB, `so_dong` dòng cùng mặt hàng."""
		truong = "supplier" if loai == "Purchase Order" else "customer"
		don = frappe.new_doc(loai)
		don.update(
			{
				"name": f"_TEST-TSK-{frappe.generate_hash(length=8)}",
				truong: f"{truong}-tsk",
				f"{truong}_name": f"<b>Đối tác {truong}</b>",
				"transaction_date": "2026-11-20",
				"docstatus": docstatus,
				"status": trang_thai,
			}
		)
		don.db_insert()
		for i in range(so_dong):
			dong = frappe.new_doc(f"{loai} Item")
			dong.update(
				{
					"name": frappe.generate_hash(length=10),
					"parent": don.name,
					"parenttype": loai,
					"parentfield": "items",
					"idx": i + 1,
					"item_code": ma,
					"qty": 10,
				}
			)
			dong.db_insert()
		return don.name

	def _thu_hoi(self, so=None):
		doi_chieu.ghi_so_mat_hieu_luc(so or self.so, bi_thu_hoi=True, tac_vu="Tra lại VIMDA")

	def _so_co_han(self, han="2027-01-30", duoi="HAN1"):
		return self._tao_so(duoi, khong_thoi_han=0, loai_co_thoi_han=t21.LOAI_IVD, ngay_het_han=han)

	def _hang_ban(self, **truong):
		ncc = [{"supplier": self.ncc, "is_default": 1}]
		return self._du_dieu_kien(**{"supplier_items": ncc, "item_group": self.nhom, **truong})


class TestThuNgay(NenThuSuKien):
	def test_tam_ngung_liet_ke_don(self):  # TC-31, 46
		ma = self._hang_ban()
		po = self._don("Purchase Order", ma, so_dong=3)
		so = self._don("Sales Order", ma, so_dong=2, docstatus=1, trang_thai="To Deliver and Bill")
		dong = self._don("Sales Order", ma, docstatus=1, trang_thai="Closed")
		((nguoi, tieu_de, html),) = self._thu(self._thu_hoi)
		self.assertEqual(nguoi, [CHINH])
		self.assertEqual(tieu_de, f"[SLH-TBYT] Tạm ngưng – {ma} – {self._so_chu()}")
		self.assertEqual((html.count(po), html.count(so), html.count(dong)), (1, 1, 0))
		self.assertIn("20/11/2026", self._dong(html, po))
		self.assertIn("<b>Đối tác supplier</b>", self._dong(html, po))
		self.assertNotIn("<b>Đối tác", html)
		self.assertEqual(frappe.db.get_value("Purchase Order", po, "docstatus"), 0)

	def _so_chu(self, so=None):
		return frappe.db.get_value(SO, so or self.so, "so_luu_hanh")

	def test_du_nam_phan_noi_dung(self):
		ma = self._hang_ban(item_name="Bơm <i>tiêm</i> điện")
		doi_chieu.ghi_ket_qua_tra(
			ma,
			KL_HET_HIEU_LUC,
			so_luu_hanh=self.so,
			bi_thu_hoi=1,
			ma_ho_so="HS-<1>",
			url="https://vimda.example.com/ho-so?a=1&b=2",
		)
		with vao_ngay("2026-12-01", "22:15:00"):
			((_, _tieu_de, html),) = self._thu(self._thu_hoi)
		chu = self._chu(html)
		(yc,) = cac_yeu_cau(ma, YC_NHAP)
		ten_ncc = frappe.db.get_value("Supplier", self.ncc, "supplier_name")
		for phan in (
			# 1. Mặt hàng, số, NCC
			ma,
			"Bơm <i>tiêm</i> điện",
			self.nhom,
			self._so_chu(),
			ten_ncc,
			# 2. Trạng thái, mã chuyển, thời điểm
			f"{TT_DU_DIEU_KIEN} → {TT_TAM_NGUNG} (T09)",
			"01/12/2026 22:15",
			# 3. Lý do
			f"{self._so_chu()}: {AUTH_STATUS_REVOKED}",
			"HS-<1>",
			# 4. Đơn
			"Không có PO, SO nào",
			# 5. Việc cần làm, người làm
			yc.name,
			"quyết định thu hồi",
			CHINH,
		):
			with self.subTest(phan):
				self.assertIn(phan, chu)
		self.assertNotIn("<i>tiêm", html)
		self.assertIn('href="https://vimda.example.com/ho-so?a=1&amp;b=2"', html)
		thu_xep = frappe.get_last_doc("Email Queue", {"reference_name": ma})
		self.assertEqual(thu_xep.reference_doctype, "Item")

	def test_het_han_cung_co_thu(self):
		so = self._tao_so("HAN1", khong_thoi_han=0, loai_co_thoi_han=t21.LOAI_IVD, ngay_het_han="2027-01-30")
		ma = self._hang_ban(so=so)
		((_, tieu_de, html),) = self._thu(lambda: het_han_so_luu_hanh("2027-01-30"))
		self.assertIn(f"Tạm ngưng – {ma}", tieu_de)
		self.assertIn(f"{AUTH_STATUS_EXPIRED} (ngày hết hạn 30/01/2027)", self._chu(html))
		self.assertNotIn("quyết định thu hồi", self._chu(html))
		self.assertEqual(self._thu(lambda: het_han_so_luu_hanh("2027-01-30")), [])

	def test_nguoi_dung_sua_so_cung_co_thu(self):
		ma = self._hang_ban()
		((_, tieu_de, _html),) = self._thu(lambda: self._doi_so(trang_thai=AUTH_STATUS_REVOKED))
		self.assertIn(ma, tieu_de)

	def test_ma_khac_khong_gui(self):
		self.assertEqual(self._thu(lambda: self._doi_so(so_luu_hanh=f"_TEST-TSK-{self.suffix}")), [])
		self.assertEqual(self._thu(lambda: tao_mat_hang(self.so)), [])
		self.assertEqual(self._thu(self._hang_ban), [])

	def test_moi_mat_hang_mot_thu(self):
		cac_hang = [self._hang_ban() for _ in range(3)]
		cac_thu = self._thu(self._thu_hoi)
		self.assertEqual(len(cac_thu), 3)
		for ma in cac_hang:
			self.assertEqual(sum(ma in tieu_de for _, tieu_de, _html in cac_thu), 1)

	def test_du_phong_khong_doc_duoc_doi_tac(self):
		"""Người dự phòng nhận bản không có tên NCC, khách hàng; mỗi người vẫn chỉ một thư."""
		self._them_du_phong(DU_PHONG)
		ma = self._hang_ban()
		self._don("Purchase Order", ma)
		self._don("Sales Order", ma)
		theo_nguoi = {tuple(nguoi): self._chu(html) for nguoi, _, html in self._thu(self._thu_hoi)}
		self.assertCountEqual(theo_nguoi, [(CHINH,), (DU_PHONG,)])
		for chu in ("Đối tác supplier", "Đối tác customer", f"_Test Vietmed {self.suffix}"):
			self.assertIn(chu, theo_nguoi[(CHINH,)])
			self.assertNotIn(chu, theo_nguoi[(DU_PHONG,)])
		self.assertIn(ma, theo_nguoi[(DU_PHONG,)])

	def test_cung_quyen_thi_mot_thu_co_ban_sao(self):
		self._them_du_phong(tao_nguoi(DU_PHONG, *DOC_DOI_TAC))
		self._hang_ban()
		((nguoi, _, _html),) = self._thu(self._thu_hoi)
		self.assertEqual(nguoi, sorted([CHINH, DU_PHONG]))

	def test_tat_email_van_chuyen_trang_thai(self):
		self._dat("bat_email", 0)
		ma = self._hang_ban()
		self.assertEqual(self._thu(self._thu_hoi), [])
		self.assertEqual((item(ma), cac_ma(ma)[-1]), (TT_TAM_NGUNG, "T09"))
		self.assertEqual(self._error_log(), [])

	def test_chua_kich_hoat_thi_bao_con_mua_ban_duoc(self):
		ma = self._hang_ban()
		cau = "Kiểm soát chưa kích hoạt"
		tat_kiem_soat()
		((_, _tieu_de, html),) = self._thu(self._thu_hoi)
		self.assertEqual(item(ma, ["tbyt_trang_thai", "is_sales_item"]), (TT_TAM_NGUNG, 1))
		self.assertIn(cau, self._chu(html))

	def test_khong_ai_nhan(self):
		self._dat("nguoi_nhan_mac_dinh", None)
		ma = self._hang_ban(item_group=self._nhom_moi("Khong ai"))
		self.assertEqual(self._thu(self._thu_hoi), [])
		self.assertEqual(item(ma), TT_TAM_NGUNG)
		self.assertTrue(any(item(ma, "item_group") in loi.error for loi in self._error_log()))

	# --- Lỗi, giao dịch ---

	def test_soan_loi_khong_hong_viec_chuyen(self):
		ma = self._hang_ban()

		def hong(*_args, **_kw):
			bi_mat = CHINH.upper()
			raise ValueError("hỏng" + bi_mat[:0])

		with patch.object(thu_su_kien, "don_dang_mo", hong):
			self.assertEqual(self._thu(self._thu_hoi), [])
		self.assertEqual((item(ma), cac_ma(ma).count("T09")), (TT_TAM_NGUNG, 1))
		self.assertEqual(len(cac_yeu_cau(ma, YC_NHAP)), 1)
		(loi,) = self._error_log()
		self.assertIn(ma, loi.method)
		self.assertNotIn(CHINH.upper(), loi.error)

	def test_gui_loi_khong_hong_viec_chuyen(self):
		ma = self._hang_ban()
		with patch("frappe.sendmail", side_effect=ValueError("hỏng")):
			self.assertEqual(self._thu(self._thu_hoi), [])
		self.assertEqual(item(ma), TT_TAM_NGUNG)
		(loi,) = self._error_log()
		self.assertNotIn(CHINH, loi.error)

	def test_het_gio_va_xung_dot_nem_tiep(self):
		for loi in (JobTimeoutException, frappe.QueryDeadlockError):
			for cho in ("miyano_erp.tbyt.thu_su_kien.don_dang_mo", "frappe.sendmail"):
				with self.subTest(loi=loi.__name__, cho=cho):
					so = self._tao_so(f"1{frappe.generate_hash(length=5)}")
					self._hang_ban(so=so)
					with patch(cho, side_effect=loi), self.assertRaises(loi):
						self._thu_hoi(so)

	def test_cho_khoa_qua_gio_thi_chi_mat_thu(self):
		"""Cố ý: tạm ngưng quan trọng hơn thư."""
		ma = self._hang_ban()
		with patch("frappe.sendmail", side_effect=frappe.QueryTimeoutError):
			self.assertEqual(self._thu(self._thu_hoi), [])
		self.assertEqual((item(ma), len(self._error_log())), (TT_TAM_NGUNG, 1))

	def test_rollback_thi_thu_khong_di(self):
		ma = self._hang_ban()
		frappe.db.commit()

		def chuyen_roi_lui():
			self._thu_hoi()
			self.assertTrue(frappe.db.exists("Email Queue", {"reference_name": ma}))
			frappe.db.rollback()

		self.assertEqual(self._thu(chuyen_roi_lui), [])
		self.assertEqual(item(ma), TT_DU_DIEU_KIEN)

	def test_ghi_lai_thi_chi_mot_thu(self):
		so = self._tao_so("LL1", khong_thoi_han=0, loai_co_thoi_han=t21.LOAI_IVD, ngay_het_han="2027-01-30")
		ma = self._hang_ban(so=so)
		that, con_lai = doi_chieu.ghi_so_mat_hieu_luc, [frappe.QueryDeadlockError]

		def ghi(*args, **kw):
			that(*args, **kw)
			if con_lai:
				raise con_lai.pop()

		with patch.object(doi_chieu, "ghi_so_mat_hieu_luc", ghi):
			cac_thu = self._thu(lambda: het_han_so_luu_hanh("2027-01-30"))
		self.assertEqual((len(cac_thu), item(ma), con_lai), (1, TT_TAM_NGUNG, []))

	def test_duong_du_phong_cung_mot_thu(self):
		"""Tạm ngưng không theo đường thường được thì phần dự phòng gửi, và chỉ một thư."""
		ma = self._hang_ban()
		that = mod_trang_thai._mat_hieu_luc

		def hong(*args):
			that(*args)
			raise ValueError("hỏng")

		with patch.object(mod_trang_thai, "_mat_hieu_luc", hong):
			((_, tieu_de, _html),) = self._thu(self._thu_hoi)
		self.assertEqual(item(ma), TT_TAM_NGUNG)
		self.assertIn(ma, tieu_de)


class TestThuGop(NenThuSuKien):
	noi_dung_tep = t21.TestTraLai.noi_dung_tep
	_so_that = t21.TestTraLai._so_that
	_da_duyet = t21.TestTraLai._da_duyet
	_ket_qua = t21.TestTraLai._ket_qua
	_trang = t21.TestTraLai._trang

	def setUp(self):
		super().setUp()
		self.addCleanup(frappe.cache.delete_keys, tac_vu_vimda.KHOA_LOI)
		self.chu = {}  # `noi_dung_tep` ghi chữ của từng tệp mẫu vào đây
		trich_that = phu_luc.trich_chu
		self._va(phu_luc, "trich_chu", lambda nd, giu_cot=True: self.chu.get(nd) or trich_that(nd, giu_cot))
		self._va(doc_chu, "doc_tep", doc_tep_mau(self.chu))

	def _dem(self, ngay="2026-12-01", gio="22:00:00", **theo_so):
		return t21.TestTraLai._dem(self, ngay, gio, PhienLoi(self, **theo_so))

	def _bom(self, **truong):
		return t21.TestTraLai._bom(self, item_group=self.nhom, **truong)

	def _bung(self):
		return self._da_duyet(
			BUNG, "d_bung_du", chu="Abbott Medical", loai="D", ma="ITV05F180", item_group=self.nhom
		)

	def _doi_phu_luc(self):
		"""Hồ sơ bóng nong thêm một mã: T11."""
		return self._trang("d_bung_du", "9-ITV05F180/60; ", "9-ITV05F180/60; 9-ITV05F180/90; ")

	def _da_tra(self, ngay, **truong):
		ma = self._hang_ban(**truong)
		frappe.db.set_value("Item", ma, "tbyt_ngay_tra", ngay)
		return ma

	def _dem_ncc(self, ngay, gia=None, **kw):
		return self._thu(lambda: self._dem(ngay, **{CBMB: gia or PhienGia()}, **kw))

	# --- Theo lượt ---

	def test_t12_gui_ngay(self):  # TC-33
		ma = self._bung()
		gia = self._trang("d_bung_du", "9-ITV05F180/60; ", "")
		cac_thu = self._thu(lambda: self._dem(**{BUNG: gia}))
		self.assertEqual(self.ket_qua["chuyen"], [(ma, "T12")])
		self.assertEqual([t[1] for t in cac_thu], [f"[SLH-TBYT] {TT_CHO_NCC} – {ma} – {BUNG}"])
		((nguoi, tieu_de, html),) = cac_thu
		self.assertEqual((nguoi, tieu_de), ([CHINH], f"[SLH-TBYT] {TT_CHO_NCC} – {ma} – {BUNG}"))
		chu = self._chu(html)
		self.assertIn(f"{TT_DU_DIEU_KIEN} → {TT_CHO_NCC} (T12)", chu)
		self.assertIn("dòng phụ lục đã duyệt không còn trên VIMDA", chu)
		self.assertIn('href="https://', html)

	def test_gop_theo_nhom(self):  # TC-54
		tao_nguoi(NGUOI_DUYET, "Item Manager", *DOC_DOI_TAC)
		bom = self._bom()
		bung = [self._bung() for _ in range(3)]
		cac_thu = self._thu(
			lambda: self._dem(
				**{BOM: PhienGia(thu_hoi="thu_hoi.html", so_thu_hoi=BOM), BUNG: self._doi_phu_luc()}
			)
		)
		self.assertCountEqual(self.ket_qua["chuyen"], [(bom, "T09"), *((ma, "T11") for ma in bung)])
		ngay, tong_hop = sorted(cac_thu, key=lambda t: "Tổng hợp" in t[1])
		self.assertIn(bom, ngay[1])
		self.assertEqual(tong_hop[1], f"[SLH-TBYT] Tổng hợp lượt tra ngày 01/12/2026 – {self.nhom}")
		self.assertNotIn(bom, tong_hop[2])
		for ma in bung:
			self.assertIn("phụ lục", self._dong(tong_hop[2], ma))

	def test_t11_gui_ca_nguoi_duyet(self):  # TC-32
		for nguoi in (NGUOI_DUYET, DUYET_2, DUYET_3):
			tao_nguoi(nguoi, "Item Manager", *DOC_DOI_TAC)
		dat_nguoi_duyet(NGUOI_DUYET, DUYET_2, DUYET_3)
		ma = self._bung()
		po = self._don("Purchase Order", ma, so_dong=2)
		((nguoi, _, html),) = self._thu(lambda: self._dem(**{BUNG: self._doi_phu_luc()}))
		self.assertEqual(nguoi, sorted([CHINH, NGUOI_DUYET, DUYET_2, DUYET_3]))
		self.assertEqual(html.count(po), 1)
		dong = self._dong(html, ma)
		for phan in ("(T11)", "khác lần tra trước", BUNG, "Vẫn đạt"):
			self.assertIn(phan, dong)
		self.assertIn('href="https://', html)

	def test_khong_co_t11_thi_khong_gui_nguoi_duyet(self):
		self._da_tra("2026-10-31")
		((nguoi, _, _html),) = self._thu(lambda: self._dem("2026-12-01"))
		self.assertEqual(nguoi, [CHINH])

	def test_khong_co_gi_thi_khong_gui(self):
		self._bom()
		self.assertEqual(self._thu(lambda: self._dem(**{BOM: PhienGia("c_bom_tiem_dien")})), [])
		self.assertEqual(thu_su_kien.gui_tong_hop("2026-12-01", []), 0)

	def test_moi_nhom_mot_thu(self):
		nhom = [self._nhom_moi(i) for i in range(2)]
		cac_hang = [self._da_tra("2026-10-31", item_group=n) for n in nhom]
		cac_thu = self._thu(lambda: self._dem("2026-12-01"))
		self.assertEqual([t[0] for t in cac_thu], [[MAC_DINH], [MAC_DINH]])
		for ma, n, (_, tieu_de, html) in zip(cac_hang, nhom, cac_thu, strict=True):
			self.assertTrue(tieu_de.endswith(f"– {n}"))
			self.assertIn(ma, html)

	# --- Quá 30 ngày ---

	def test_qua_30_ngay(self):
		"""01/12/2026 là thứ Ba: báo đêm đầu tiên vượt hạn, rồi mỗi thứ Hai."""
		ma = self._da_tra("2026-10-31")
		for ngay, co in (
			("2026-11-29", False),
			("2026-11-30", False),  # thứ Hai, nhưng mới đúng 30 ngày
			("2026-12-01", True),
			("2026-12-02", False),
			("2026-12-06", False),
			("2026-12-07", True),
			("2026-12-08", False),
			("2026-12-14", True),
		):
			with self.subTest(ngay):
				cac_thu = self._thu(lambda n=ngay: self._dem(n))
				self.assertEqual([ma in html for _, _, html in cac_thu], [True] if co else [])
		self.assertIn("31/10/2026", self._dong(cac_thu[0][2], ma))

	def test_chua_tra_lan_nao_chi_bao_thu_hai_mot_dong(self):
		chua, cu = self._da_tra(None), self._da_tra("2026-10-01")
		self.assertEqual(self._thu(lambda: self._dem("2026-12-08")), [])
		((_, _, html),) = self._thu(lambda: self._dem("2026-12-14"))
		self.assertIn("Số lưu hành chưa được tra trên VIMDA", self._dong(html, chua))
		self.assertIn("01/10/2026", self._dong(html, cu))
		self.assertEqual(self._chu(html).count("Quá 30 ngày chưa tra được"), 2)

	def test_khong_co_t11_thi_khong_lay_nham_mat_hang(self):
		with patch.object(thu_su_kien.frappe, "get_all", return_value=[]) as get_all:
			self.assertEqual(thu_su_kien._dong_duyet_lai(getdate("2026-12-01")), [])
			self.assertEqual([c.args[0] for c in get_all.call_args_list], ["TBYT Status Log"])

	def test_vua_tra_duoc_thi_khong_bao_qua_han(self):
		self._bom(ngay="2026-10-01")
		self.assertEqual(self._thu(lambda: self._dem("2026-12-07", **{BOM: PhienGia("c_bom_tiem_dien")})), [])

	def test_vimda_loi_thi_bao_qua_han(self):
		ma = self._bom(ngay="2026-10-31")
		((_, _, html),) = self._thu(lambda: self._dem("2026-12-01", **{BOM: LoiVimda("hỏng")}))
		self.assertIn(ma, html)
		self.assertEqual(item(ma), TT_DU_DIEU_KIEN)

	# --- CBMB ---

	def test_cbmb_moi_het_va_van_het(self):  # TC-52
		ma = self._da_tra("2026-12-01")
		frappe.db.set_value("Supplier", self.ncc, "tbyt_so_cbmb", CBMB)
		truoc = (item(ma, "*"), cac_ma(ma))
		((nguoi, tieu_de, html),) = self._dem_ncc("2026-12-01")
		self.assertEqual(self.ket_qua["cbmb_moi_het"], [self.ncc])
		self.assertEqual(nguoi, [CHINH])
		self.assertTrue(tieu_de.endswith(f"– {self.nhom}"))
		dong = self._dong(html, CBMB)
		self.assertIn(f"_Test Vietmed {self.suffix}", dong)
		self.assertNotIn("nhờ người có quyền", dong)
		self.assertEqual((item(ma, "*"), cac_ma(ma)), truoc)

		self.assertEqual(self._dem_ncc("2026-12-02"), [])
		self.assertEqual(self.ket_qua["cbmb_van_het"], [self.ncc])
		((_, _, html),) = self._dem_ncc("2026-12-07")
		self.assertIn(CBMB, html)
		self.assertEqual(self._dem_ncc("2026-12-08"), [])
		self.assertEqual(self._dem_ncc("2026-12-14", PhienGia("cbmb")), [])

	def test_cbmb_thu_hai_khong_phu_thuoc_tra_duoc(self):
		self._da_tra("2026-12-01")
		vo_hieu = self._tao_ncc("Vo Hieu")
		for ncc, so, tat in ((self.ncc, CBMB, 0), (vo_hieu, "260000011/PCBMB-HN", 1)):
			frappe.db.set_value(
				"Supplier",
				ncc,
				{
					"tbyt_so_cbmb": so,
					"tbyt_cbmb_trang_thai": ho_so_ncc.CBMB_HET_HIEU_LUC,
					"tbyt_cbmb_ngay_tra": "2026-12-01",
					"disabled": tat,
				},
			)
		self.assertEqual(self._dem_ncc("2026-12-08", LoiVimda("hỏng")), [])
		((_, _, html),) = self._dem_ncc("2026-12-14", LoiVimda("hỏng"))
		self.assertEqual(self.ket_qua["cbmb_van_het"], [])
		self.assertIn(CBMB, html)
		self.assertNotIn("260000011/PCBMB-HN", html)

	def test_cbmb_nhieu_nhom_va_khong_nhom(self):
		nhom = [self._nhom_moi(i) for i in range(2)]
		for n in nhom:
			self._da_tra("2026-12-01", item_group=n)
		khong_hang = self._tao_ncc("Khong Hang")
		frappe.db.set_value("Supplier", self.ncc, "tbyt_so_cbmb", CBMB)
		frappe.db.set_value("Supplier", khong_hang, "tbyt_so_cbmb", "260000011/PCBMB-HN")
		cac_thu = self._dem_ncc("2026-12-01", **{"260000011/PCBMB-HN": PhienGia()})
		self.assertEqual([t[0] for t in cac_thu], [[MAC_DINH]] * 3)
		theo_so = {
			so: sorted(t[1].split(" – ")[1] for t in cac_thu if so in t[2])
			for so in (CBMB, "260000011/PCBMB-HN")
		}
		self.assertEqual(theo_so, {CBMB: nhom, "260000011/PCBMB-HN": ["Chưa thuộc nhóm hàng nào"]})
		# MAC_DINH không có quyền đọc NCC
		self.assertFalse(any(f"_Test Vietmed {self.suffix}" in t[2] for t in cac_thu))
		for t in cac_thu:
			self.assertIn("nhờ người có quyền xem báo cáo Hồ sơ NCC", self._chu(t[2]))

	# --- Gửi trùng, ngày của lượt ---

	def test_chay_lai_trong_dem_khong_gui_trung(self):
		ma = self._bung()
		frappe.db.set_value("Supplier", self.ncc, "tbyt_so_cbmb", CBMB)
		phien = {BUNG: self._doi_phu_luc(), CBMB: PhienGia()}
		self.assertTrue(self._thu(lambda: self._dem("2026-12-01", **phien)))
		self.assertEqual(self._thu(lambda: self._dem("2026-12-01", "23:30:00", **phien)), [])
		self.assertEqual(self._thu(lambda: self._dem("2026-12-02", "03:00:00", **phien)), [])
		# dòng mới trong lần chạy lại vẫn được báo, dòng cũ thì không
		moi = self._da_tra("2026-10-31")
		((_, tieu_de, html),) = self._thu(lambda: self._dem("2026-12-02", "04:00:00", **phien))
		self.assertIn("01/12/2026", tieu_de)
		self.assertIn(moi, html)
		self.assertNotIn(ma, html)

	def test_luot_truoc_dut_thi_lan_chay_lai_bao_bu(self):
		ma = self._bung()
		with (
			patch.object(thu_su_kien, "gui_tong_hop_dem", side_effect=JobTimeoutException),
			self.assertRaises(JobTimeoutException),
		):
			self._dem("2026-12-01", **{BUNG: self._doi_phu_luc()})
		cac_thu = self._thu(lambda: self._dem("2026-12-02", "01:00:00", **{BUNG: self._doi_phu_luc()}))
		self.assertEqual(self.ket_qua["chuyen"], [])
		self.assertTrue(cac_thu)
		for _, tieu_de, html in cac_thu:
			self.assertIn("01/12/2026", tieu_de)
			self.assertIn(ma, html)
		self.assertEqual(self._thu(lambda: self._dem("2026-12-02")), [])

	def test_qua_nua_dem_tinh_cho_ngay_bat_dau(self):
		"""Lượt bắt đầu sau 00:00 thứ Ba là lượt của đêm thứ Hai."""
		self._da_tra("2026-10-01")
		((_, tieu_de, _html),) = self._thu(lambda: self._dem("2026-12-08", "00:30:00"))
		self.assertIn("07/12/2026", tieu_de)

	def test_xung_dot_thi_gui_lai_mot_lan(self):
		"""Deadlock, chờ khoá quá giờ: làm lại cả lượt gửi, không mất thư, không gửi hai lần."""
		that = thu.gui
		for ngay, loi in (
			("2026-12-01", frappe.QueryDeadlockError),
			("2026-12-02", frappe.QueryTimeoutError),
		):
			with self.subTest(loi.__name__):
				ma = self._da_tra(add_days(ngay, -31))
				con_lai = [loi]

				def gui(*args, con_lai=con_lai, **kw):
					ket_qua = that(*args, **kw)
					if con_lai:
						raise con_lai.pop()
					return ket_qua

				with patch.object(thu, "gui", gui):
					((_, _, html),) = self._thu(lambda n=ngay: self._dem(n))
				self.assertIn(ma, html)
				self.assertEqual(con_lai, [])

	def test_gui_duoc_mot_phan_thi_chi_gui_bu_ban_loi(self):
		self._them_du_phong(DU_PHONG)  # không đọc được NCC: bản riêng
		ma = self._da_tra("2026-10-31")
		that = thu.gui

		def gui(to, *args, **kw):
			return False if DU_PHONG in to else that(to, *args, **kw)

		with patch.object(thu, "gui", gui):
			((nguoi, _, _html),) = self._thu(lambda: self._dem("2026-12-01"))
		self.assertEqual(nguoi, [CHINH])
		((nguoi, _, html),) = self._thu(lambda: self._dem("2026-12-01", "23:00:00"))
		self.assertEqual(nguoi, [DU_PHONG])
		self.assertIn(ma, html)
		self.assertEqual(self._thu(lambda: self._dem("2026-12-02", "01:00:00")), [])

	def test_dau_qua_dai_van_gui(self):
		"""Ô ghi dấu có giới hạn: quá dài thì ghi "đã báo hết", thư vẫn đi và không gửi trùng."""
		self._da_tra("2026-10-31")
		with patch.object(thu_su_kien, "DAU_TOI_DA", 10):
			self.assertEqual(len(self._thu(lambda: self._dem("2026-12-01"))), 1)
			self.assertEqual(self._thu(lambda: self._dem("2026-12-01", "23:00:00")), [])
		self._da_tra("2026-11-01")
		self.assertEqual(len(self._thu(lambda: self._dem("2026-12-02"))), 1)

	def test_nhieu_nghin_dong_khong_tran_o_ghi_dau(self):
		dong = [
			{
				"loai": thu_su_kien.QUA_HAN,
				"nhom": self.nhom,
				"mat_hang": f"_TEST-TSK-{i}",
				"ban_ghi_so": None,
				"ten": "x",
				"ncc": None,
				"so": "1",
				"trang_thai": "x",
				"luc": "x",
				"ly_do": "x",
				"viec": "x",
			}
			for i in range(9000)
		]
		with patch.object(thu_su_kien, "SO_DONG_TOI_DA", 1):
			self.assertEqual(len(self._thu(lambda: thu_su_kien.gui_tong_hop("2026-12-01", dong))), 1)
			self.assertEqual(self._thu(lambda: thu_su_kien.gui_tong_hop("2026-12-01", dong)), [])
		self.assertEqual(self._error_log(), [])

	def test_thu_gop_loi_khong_mat_ket_qua_luot(self):
		ma = self._bung()
		with patch.object(thu_su_kien, "gui_tong_hop_dem", side_effect=ValueError("hỏng")):
			self.assertEqual(self._thu(lambda: self._dem(**{BUNG: self._doi_phu_luc()})), [])
		self.assertEqual(self.ket_qua["chuyen"], [(ma, "T11")])
		self.assertEqual(item(ma, "tbyt_can_duyet_lai"), 1)
		self.assertEqual(len(self._error_log()), 1)

	def test_mot_nhom_loi_khong_mat_nhom_khac(self):
		nhom = [self._nhom_moi(i) for i in range(2)]
		for n in nhom:
			self._da_tra("2026-10-31", item_group=n)
		that = thu.nguoi_nhan

		def nguoi_nhan(n):
			if n == nhom[0]:
				raise ValueError("hỏng")
			return that(n)

		with patch.object(thu, "nguoi_nhan", nguoi_nhan):
			((_, tieu_de, _html),) = self._thu(lambda: self._dem("2026-12-01"))
		self.assertIn(nhom[1], tieu_de)
		((_, tieu_de, _html),) = self._thu(lambda: self._dem("2026-12-01", "23:00:00"))
		self.assertIn(nhom[0], tieu_de)

	def test_khi_khong_gui(self):
		self._da_tra("2026-10-31")
		self.assertEqual(self._thu(lambda: self._dem("2026-12-01", "21:00:00")), [])  # ngoài giờ đêm
		self._dat("bat_email", 0)
		self.assertEqual(self._thu(lambda: self._dem("2026-12-01")), [])
		self._dat("bat_email", 1)
		self.assertEqual(len(self._thu(lambda: self._dem("2026-12-01"))), 1)

	def test_luot_khac_dang_tra_van_bao(self):
		"""Cổng bận thì không tra, nhưng mặt hàng vừa quá hạn vẫn được báo đúng đêm này."""
		self._da_tra("2026-10-31")

		def ban():
			raise DangTraVimda

		def chay():
			with vao_ngay("2026-12-01", "22:00:00"), patch.object(tac_vu_vimda, "PhienVimda", ban):
				return tac_vu_vimda.chay_tra_lai()

		self.assertEqual(len(self._thu(chay)), 1)

	def test_thoat_ky_tu_va_gioi_han_dong(self):
		cac_hang = [self._da_tra("2026-10-31", item_name=f"<img src=x> {i}") for i in range(3)]
		with patch.object(thu_su_kien, "SO_DONG_TOI_DA", 2):
			((_, _, html),) = self._thu(lambda: self._dem("2026-12-01"))
		self.assertNotIn("<img src=x>", html)
		self.assertEqual(sum(ma in html for ma in cac_hang), 2)
		self.assertIn("Còn 1 dòng nữa", self._chu(html))


class TestSapHetHan(NenThuSuKien):
	"""FR-12 điểm 2: tác vụ hằng ngày báo, không cần bật tra VIMDA."""

	def setUp(self):
		super().setUp()
		self._va(tac_vu_vimda, "bat_tra_vimda", lambda: False)

	def _ngay(self, ngay):
		return self._thu(lambda: bao_so_sap_het_han(ngay))

	def _da_bao(self, so):
		return frappe.db.get_value(SO, so, "da_bao_het_han")

	def test_con_30_ngay(self):  # TC-35 phần 1
		so = self._so_co_han()
		ma, cho_tra = self._hang_ban(so=so), tao_mat_hang(so, item_group=self.nhom)
		self._hang_ban()  # số vô thời hạn
		po = self._don("Purchase Order", ma)
		self.assertEqual(self._ngay("2026-12-30"), [])
		((nguoi, tieu_de, html),) = self._ngay("2026-12-31")
		self.assertEqual(nguoi, [CHINH])
		self.assertEqual(tieu_de, f"[SLH-TBYT] Số lưu hành sắp hết hạn – {self.nhom}")
		self.assertIn("30/01/2027", self._dong(html, ma))
		self.assertIn(po, self._dong(html, ma))
		self.assertIn(cho_tra, html)
		self.assertEqual(self._da_bao(so), getdate("2027-01-30"))
		self.assertEqual(self._ngay("2027-01-01"), [])

	def test_hom_truoc_khong_chay_thi_bao_bu(self):
		so = self._so_co_han()
		self._hang_ban(so=so)
		self.assertEqual(len(self._ngay("2027-01-01")), 1)
		self.assertEqual(self._ngay("2027-01-02"), [])

	def test_duyet_khi_con_duoi_30_ngay(self):
		"""Chưa mặt hàng nào dùng thì chưa báo ai, nên chưa ghi dấu."""
		so = self._so_co_han()
		self.assertEqual(self._ngay("2027-01-05"), [])
		self.assertIsNone(self._da_bao(so))
		self._hang_ban(so=so)
		self.assertEqual(len(self._ngay("2027-01-10")), 1)

	def test_ngay_het_han_khong_con_la_sap(self):
		self._hang_ban(so=self._so_co_han())
		for ngay in ("2027-01-30", "2027-02-01"):
			self.assertEqual(self._ngay(ngay), [])

	def test_doi_ngay_het_han_thi_bao_lai(self):
		so = self._so_co_han()
		self._hang_ban(so=so)
		self.assertEqual(len(self._ngay("2026-12-31")), 1)
		doc = frappe.get_doc(SO, so)
		doc.ngay_het_han = "2027-02-15"
		doc.save()
		self.assertEqual(self._ngay("2027-01-10"), [])
		self.assertEqual(len(self._ngay("2027-01-16")), 1)

	def test_form_cu_khong_de_dau(self):
		so = self._so_co_han()
		self._hang_ban(so=so)
		form = frappe.get_doc(SO, so)
		self.assertEqual(len(self._ngay("2026-12-31")), 1)
		form.save()
		self.assertEqual(self._da_bao(so), getdate("2027-01-30"))
		self.assertEqual(self._ngay("2027-01-01"), [])
		self.assertIsNone(frappe.copy_doc(frappe.get_doc(SO, so), ignore_no_copy=False).da_bao_het_han)

	def test_moi_nhom_mot_thu(self):
		"""Hai số cùng nhóm chung một thư; một số ở hai nhóm thì mỗi nhóm một thư."""
		a, b = self._so_co_han(), self._so_co_han("2027-01-20", "HAN2")
		khac = self._nhom_moi("Khac")
		cac_hang = [self._hang_ban(so=a), self._hang_ban(so=b)]
		o_khac = self._hang_ban(so=a, item_group=khac)
		theo_nhom = {t[1].split(" – ")[1]: t[2] for t in self._ngay("2026-12-31")}
		self.assertCountEqual(theo_nhom, [self.nhom, khac])
		self.assertTrue(all(ma in theo_nhom[self.nhom] for ma in cac_hang))
		self.assertIn(o_khac, theo_nhom[khac])

	def test_thu_gop_dem_khong_bao_trung(self):
		ma = self._hang_ban(so=self._so_co_han())
		frappe.db.set_value("Item", ma, "tbyt_ngay_tra", "2026-12-30")
		self._va(tac_vu_vimda, "bat_tra_vimda", lambda: True)
		phien = t20.PhienNhieuSo(self)

		def dem():
			with vao_ngay("2026-12-31", "22:00:00"), patch.object(tac_vu_vimda, "PhienVimda", lambda: phien):
				tac_vu_vimda.chay_tra_lai()

		self.assertEqual(self._thu(dem), [])

	def test_tat_email_thi_khong_ghi_dau(self):
		so = self._so_co_han()
		self._hang_ban(so=so)
		self._dat("bat_email", 0)
		self.assertEqual(self._ngay("2026-12-31"), [])
		self.assertIsNone(self._da_bao(so))
		self._dat("bat_email", 1)
		self.assertEqual(len(self._ngay("2027-01-02")), 1)

	def test_khong_ai_nhan_thi_khong_ghi_dau(self):
		self._dat("nguoi_nhan_mac_dinh", None)
		so = self._so_co_han()
		self._hang_ban(so=so, item_group=self._nhom_moi("Khong ai"))
		self.assertEqual(self._ngay("2026-12-31"), [])
		self.assertIsNone(self._da_bao(so))

	def test_loi_thi_khong_ghi_dau_va_khong_nem(self):
		so = self._so_co_han()
		self._hang_ban(so=so)
		with patch.object(thu_su_kien, "don_dang_mo", side_effect=ValueError("hỏng")):
			self.assertEqual(self._ngay("2026-12-31"), [])
		self.assertIsNone(self._da_bao(so))
		self.assertEqual(len(self._error_log()), 1)
		self.assertEqual(len(self._ngay("2027-01-01")), 1)

	def test_xung_dot_thi_lam_lai(self):
		self._hang_ban(so=self._so_co_han())
		that = thu.gui
		con_lai = [frappe.QueryTimeoutError, frappe.QueryDeadlockError]

		def gui(*args, **kw):
			ket_qua = that(*args, **kw)
			if con_lai:
				raise con_lai.pop()
			return ket_qua

		with patch.object(thu, "gui", gui):
			self.assertEqual(len(self._ngay("2026-12-31")), 1)
		self.assertEqual(con_lai, [])

	def test_tac_vu_hang_ngay_goi(self):
		"""Các bước khác của tác vụ được giả, để không đụng chứng từ, mặt hàng có sẵn trên site."""
		self._hang_ban(so=self._so_co_han(add_days(today(), 30)))
		with (
			patch.object(expiry, "het_han_so_luu_hanh", return_value=[]),
			patch.object(expiry, "_cap_nhat_chung_tu", return_value=0),
			patch("miyano_erp.tbyt.refresh.refresh_items"),
		):
			self.assertEqual(len(self._thu(update_document_status)), 1)
			self.assertEqual(self._thu(update_document_status), [])

	def test_qua_gioi_han_dong_thi_hom_sau_bao_tiep(self):
		"""Chỉ đánh dấu số có mọi mặt hàng đã nằm trong bảng, số hết hạn sớm nhất đi trước."""
		som, muon = self._so_co_han("2027-01-20", "SOM1"), self._so_co_han("2027-01-25", "MUON1")
		cua_muon = [self._hang_ban(so=muon) for _ in range(2)]
		cua_som = [self._hang_ban(so=som) for _ in range(2)]
		with patch.object(thu_su_kien, "SO_DONG_TOI_DA", 3):
			((_, _, html),) = self._ngay("2026-12-31")
			self.assertTrue(all(ma in html for ma in cua_som))
			self.assertEqual(sum(ma in html for ma in cua_muon), 1)
			self.assertEqual((self._da_bao(som), self._da_bao(muon)), (getdate("2027-01-20"), None))
			((_, _, html),) = self._ngay("2027-01-01")
			self.assertTrue(all(ma in html for ma in cua_muon))
			self.assertFalse(any(ma in html for ma in cua_som))
			self.assertEqual(self._ngay("2027-01-02"), [])

	def test_so_nhieu_hon_gioi_han_van_xong(self):
		dau, lon = self._so_co_han("2027-01-20", "DAU1"), self._so_co_han("2027-01-25", "LON1")
		self._hang_ban(so=dau)
		for _ in range(3):
			self._hang_ban(so=lon)
		with patch.object(thu_su_kien, "SO_DONG_TOI_DA", 2):
			self.assertEqual(len(self._ngay("2026-12-31")), 1)
			self.assertEqual((bool(self._da_bao(dau)), self._da_bao(lon)), (True, None))
			((_, _, html),) = self._ngay("2027-01-01")
			self.assertIn("Còn 1 dòng nữa", self._chu(html))
			self.assertEqual(self._ngay("2027-01-02"), [])

	def test_bi_cat_o_mot_nhom_thi_chua_danh_dau(self):
		"""Số đủ dòng ở nhóm này nhưng bị cắt ở nhóm kia: hôm sau báo lại, không để nhóm kia mất tên."""
		som, chung = self._so_co_han("2027-01-20", "SOM1"), self._so_co_han("2027-01-25", "CHUNG1")
		self._hang_ban(so=som)
		bi_cat = self._hang_ban(so=chung)
		self._hang_ban(so=chung, item_group=self._nhom_moi("Khac"))
		with patch.object(thu_su_kien, "SO_DONG_TOI_DA", 1):
			self.assertEqual(len(self._ngay("2026-12-31")), 2)
			self.assertIsNone(self._da_bao(chung))
			self.assertTrue(any(bi_cat in html for _, _, html in self._ngay("2027-01-01")))
			self.assertEqual(self._ngay("2027-01-02"), [])

	def test_api_khong_ghi_duoc_dau(self):
		"""Client gửi sẵn dấu lúc tạo, lúc sửa hay lúc đổi chữ số đều bị bỏ."""
		han = "2027-01-30"
		moi = frappe.copy_doc(frappe.get_doc(SO, self._so_co_han(han)))
		moi.update({"so_luu_hanh": f"_TEST-TSK-8{self.suffix}", "da_bao_het_han": han})
		so = moi.insert().name
		self.assertIsNone(self._da_bao(so))
		for truong in ({}, {"so_luu_hanh": f"_TEST-TSK-9{self.suffix}"}):
			with self.subTest(truong):
				doc = frappe.get_doc(SO, so)
				doc.update({"da_bao_het_han": han, **truong})
				doc.save()
				self.assertIsNone(self._da_bao(so))
