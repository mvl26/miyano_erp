# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Yêu cầu NCC bổ sung: nháp do hệ thống tạo, vòng đời, thư gửi NCC (FR-09). Thư kiểm qua Email Queue."""

import email
import json
import threading
from unittest.mock import patch

import frappe
from frappe.email.doctype.email_account.email_account import EmailAccount
from frappe.model.rename_doc import rename_doc
from frappe.tests.utils import FrappeTestCase
from frappe.utils import getdate

from miyano_erp.tbyt import don_hang, setup, yeu_cau_ncc
from miyano_erp.tbyt import trang_thai as mod_trang_thai
from miyano_erp.tbyt.constants import (
	AUTH_STATUS_EXPIRED,
	AUTH_STATUS_REVOKED,
	KL_HET_HIEU_LUC,
	KL_KHONG_KHOP,
	KL_KHONG_THAY,
	KL_KHOP,
	KL_MOT_PHAN,
	NHOM_THUONG,
	PL_CAN_THEM,
	PL_KHONG_PHAI,
	PL_TBYT,
	TT_CHO_NCC,
	TT_CHO_TRA,
	TT_CHUA_PHAN_LOAI,
	TT_DU_DIEU_KIEN,
	TT_KHONG_PHAI,
	TT_TAM_NGUNG,
	YC_DA_GUI,
	YC_DA_PHAN_HOI,
	YC_DONG,
	YC_HUY,
	YC_NHAP,
)
from miyano_erp.tbyt.doi_chieu import ghi_ket_qua_tra, xu_ly_tra_lai
from miyano_erp.tbyt.duyet import mo_lai_phan_loai, phan_loai, xem_lai
from miyano_erp.tbyt.tests.test_doi_chieu import (
	NGUOI_DUYET,
	NenDoiChieu,
	item,
	ket_qua_dat,
	tao_mat_hang,
)
from miyano_erp.tbyt.tests.tien_ich import dat_trang_thai, tao_nguoi, vao_ngay
from miyano_erp.tbyt.trang_thai import chuyen
from miyano_erp.testing import _ensure_outgoing_email_account

YC = yeu_cau_ncc.YEU_CAU
QUAN_LY = "tbyt-yc-quan-ly@example.com"
MUA_HANG = "tbyt-yc-mua-hang@example.com"
EMAIL_NCC = "lien-he@ncc.example.com"
LECH_MA = [{"truong": "ma", "erp": "ITV05F180", "vimda": "9-ITV05F180/60", "ghi_chu": "ghi chú nội bộ"}]
LECH_CO_SO = [{"truong": "co_so_san_xuat", "erp": "TeDan", "vimda": "Sunoptic", "ghi_chu": None}]
LECH_CHU = [{"truong": "chu_so_huu", "erp": "A Corp", "vimda": "B Inc", "ghi_chu": None}]


def cac_yeu_cau(ma, *trang_thai):
	loc = {"mat_hang": ma}
	if trang_thai:
		loc["trang_thai"] = ("in", trang_thai)
	return [frappe.get_doc(YC, ten) for ten in frappe.get_all(YC, loc, pluck="name", order_by="creation")]


def trang_thai_yc(doc):
	return frappe.db.get_value(YC, doc.name, "trang_thai")


def viec(khoa):
	return yeu_cau_ncc._cac_viec()[khoa]


class NenYeuCau(NenDoiChieu):
	def setUp(self):
		super().setUp()
		self.addCleanup(frappe.db.rollback)
		self.addCleanup(frappe.clear_messages)
		_ensure_outgoing_email_account()
		tao_nguoi(QUAN_LY, "Item Manager")
		tao_nguoi(MUA_HANG, "Purchase User")
		# Lịch nghỉ thật của site không được làm lệch hạn.
		self.cong_ty = frappe.db.get_single_value("Global Defaults", "default_company")
		frappe.db.set_value("Company", self.cong_ty, "default_holiday_list", None)
		self.ncc = self._tao_ncc("Vietmed")

	def _tao_ncc(self, ten, dia_chi=EMAIL_NCC):
		doc = frappe.new_doc("Supplier")
		doc.supplier_name = f"_Test {ten} {self.suffix}"
		doc.supplier_group = frappe.db.get_value("Supplier Group", {"is_group": 0})
		doc.tbyt_lien_he_email = dia_chi
		return doc.insert().name

	def _hang(self, so=None, ncc=True, **truong):
		if ncc:
			truong["supplier_items"] = [{"supplier": self.ncc, "is_default": 1}]
		return tao_mat_hang(so, **truong)

	def _khong_thay(self, ma):
		"""Một lần tra Không tìm thấy: T07."""
		dat_trang_thai(ma, TT_CHO_TRA)
		return ghi_ket_qua_tra(ma, KL_KHONG_THAY, so_luu_hanh=item(ma, "so_luu_hanh"))

	def _nhap(self, ma):
		(doc,) = cac_yeu_cau(ma, YC_NHAP)
		return doc

	def _da_gui(self, ma):
		doc = self._nhap(ma)
		yeu_cau_ncc.gui(doc.name)
		return frappe.get_doc(YC, doc.name)

	def _so_thu(self, doc):
		return frappe.db.count("Email Queue", {"reference_doctype": YC, "reference_name": doc.name})

	def _noi_dung_thu(self, doc):
		ten = frappe.db.get_value("Email Queue", {"reference_doctype": YC, "reference_name": doc.name})
		thu = email.message_from_string(frappe.db.get_value("Email Queue", ten, "message"))
		return next(
			p.get_payload(decode=True).decode() for p in thu.walk() if p.get_content_type() == "text/html"
		)

	def _ghi_chu(self, doc):
		return " ".join(
			frappe.get_all(
				"Comment",
				{"reference_doctype": YC, "reference_name": doc.name, "comment_type": "Info"},
				pluck="content",
			)
		)


class TestTaoNhap(NenYeuCau):
	def test_tao_mat_hang_co_chua_so(self):
		"""TC-01."""
		ma = self._hang()
		doc = self._nhap(ma)
		self.assertEqual(
			(item(ma), doc.supplier, doc.email_nhan, doc.so_khai, doc.viec_can_lam),
			(TT_CHO_NCC, self.ncc, EMAIL_NCC, None, viec("chua_co_so")),
		)
		self.assertFalse(doc.ngay_gui or doc.han_phan_hoi or doc.ket_luan)

	def test_chua_co_ncc_mac_dinh(self):
		doc = self._nhap(self._hang(ncc=False))
		self.assertFalse(doc.supplier or doc.email_nhan)

	def test_da_co_so_thi_khong_co_nhap(self):
		self.assertEqual(cac_yeu_cau(self._hang(self.so)), [])

	def test_can_them_thong_tin(self):
		"""TC-08."""
		ma = self._hang(tbyt_lua_chon="Chưa rõ")
		self.assertEqual(cac_yeu_cau(ma), [])
		with self.set_user(NGUOI_DUYET):
			phan_loai(ma, PL_CAN_THEM, "nhãn không rõ", cau_hoi="Có dùng cho mẫu người không?")
		doc = self._nhap(ma)
		self.assertEqual((item(ma), doc.cau_hoi), (TT_CHUA_PHAN_LOAI, "Có dùng cho mẫu người không?"))
		self.assertFalse(doc.viec_can_lam)  # chưa biết có phải TBYT không thì chưa đòi số
		self.assertIn("nhãn không rõ", self._ghi_chu(doc))

		with self.set_user(NGUOI_DUYET):
			phan_loai(ma, PL_TBYT, "NCC xác nhận", nhom=NHOM_THUONG)
		doc = self._nhap(ma)
		self.assertEqual(
			(doc.cau_hoi, doc.viec_can_lam), ("Có dùng cho mẫu người không?", viec("chua_co_so"))
		)

	def test_khong_dong_y(self):
		"""TC-25."""
		ma = self._hang(self.so)
		ket_qua = ket_qua_dat(ma, KL_MOT_PHAN, truong_lech=json.dumps(LECH_MA), url="https://vimda.example/1")
		self._duyet(ket_qua, 0, ly_do="<b>mã khác hẳn</b>")
		doc = self._nhap(ma)
		self.assertEqual(item(ma), TT_CHO_NCC)
		self.assertEqual([d["truong"] for d in json.loads(doc.truong_lech)], ["ma"])
		self.assertEqual(
			(doc.so_khai, doc.ket_luan, doc.link_bang_chung, doc.viec_can_lam),
			(
				frappe.db.get_value("TBYT Marketing Authorization", self.so, "so_luu_hanh"),
				KL_MOT_PHAN,
				"https://vimda.example/1",
				viec("khong_co_trong_phu_luc"),
			),
		)
		self.assertIn("mã khác hẳn", self._ghi_chu(doc))
		self.assertNotIn("mã khác hẳn", f"{doc.viec_can_lam}{doc.cau_hoi}")

	def test_tam_ngung_va_tra_lai(self):
		"""T09, T12, T15 đều có nháp."""
		bi_tat = self._du_dieu_kien()
		self._doi_so(trang_thai=AUTH_STATUS_REVOKED)
		doc = self._nhap(bi_tat)
		self.assertEqual(
			(item(bi_tat), doc.ket_luan, doc.viec_can_lam),
			(TT_TAM_NGUNG, KL_HET_HIEU_LUC, viec("het_hieu_luc")),
		)

		so = self._tao_so("2")
		mat_dong = self._du_dieu_kien(so)
		ket_qua = ket_qua_dat(mat_dong, KL_KHONG_KHOP)
		self.assertEqual(xu_ly_tra_lai(mat_dong, ket_qua, thay_doi=True, con_trong_phu_luc=False), "T12")
		self.assertEqual(self._nhap(mat_dong).viec_can_lam, viec("khong_co_trong_phu_luc"))

		khong_dat = self._du_dieu_kien(so)
		frappe.db.set_value("Item", khong_dat, "tbyt_can_duyet_lai", 1)
		with self.set_user(NGUOI_DUYET):
			xem_lai(khong_dat, 0, "đổi chủ sở hữu")
		self._nhap(khong_dat)

	def test_t09_khong_lay_ket_luan_dat_cu(self):
		ma = self._du_dieu_kien()
		ket_qua_dat(ma, truong_lech=json.dumps(LECH_CO_SO))
		self._doi_so(trang_thai=AUTH_STATUS_EXPIRED)
		doc = self._nhap(ma)
		self.assertEqual((doc.ket_luan, doc.viec_can_lam), (KL_HET_HIEU_LUC, viec("het_hieu_luc")))
		self.assertFalse(doc.truong_lech)

	def test_nguoi_khong_co_quyen_tren_yeu_cau(self):
		ma = self._hang(self.so)
		with self.set_user(MUA_HANG):
			chuyen(ma, "T07", TT_CHO_NCC, tu=(TT_CHO_TRA,))
			self.assertFalse(frappe.has_permission(YC, "create"))
		self._nhap(ma)

	def test_khong_tu_gui(self):
		truoc = frappe.db.count("Email Queue")
		self._khong_thay(self._hang(self.so))
		self._hang()
		self.assertEqual(frappe.db.count("Email Queue"), truoc)

	def test_mot_nhap_moi_mat_hang(self):
		ma = self._hang(self.so)
		for _lan in range(3):
			self._khong_thay(ma)
		doc = self._nhap(ma)
		self.assertEqual(len(cac_yeu_cau(ma)), 1)
		self.assertEqual(doc.viec_can_lam, viec("khong_thay"))  # việc trùng không lặp lại

	def test_giu_phan_nguoi_dung_da_sua(self):
		ma = self._hang()
		doc = self._nhap(ma)
		khac = self._tao_ncc("Khác", "khac@ncc.example.com")
		doc.update({"supplier": khac, "viec_can_lam": "Gửi kèm catalogue."})
		doc.save()
		self.assertEqual(doc.email_nhan, "khac@ncc.example.com")  # địa chỉ đi theo NCC

		frappe.db.set_value("Item", ma, "so_luu_hanh", self.so)
		self._khong_thay(ma)
		doc = self._nhap(ma)
		self.assertEqual(
			(doc.supplier, doc.email_nhan, doc.viec_can_lam, doc.ket_luan),
			(khac, "khac@ncc.example.com", f"Gửi kèm catalogue.\n{viec('khong_thay')}", KL_KHONG_THAY),
		)

	def test_goi_y_cu_khong_con_trong_thu(self):
		"""Nháp chỉ giữ gợi ý của lần sau cùng, và phần người dùng tự viết."""
		ma = self._hang()
		doc = self._nhap(ma)
		doc.viec_can_lam += "\nGửi kèm catalogue."
		doc.save()
		frappe.db.set_value("Item", ma, "so_luu_hanh", self.so)
		self._khong_thay(ma)
		self.assertEqual(self._nhap(ma).viec_can_lam, f"Gửi kèm catalogue.\n{viec('khong_thay')}")

		dat_trang_thai(ma, TT_CHO_TRA)
		self._duyet(ket_qua_dat(ma, KL_MOT_PHAN), 0, ly_do="không rõ")
		self.assertEqual(self._nhap(ma).viec_can_lam, "Gửi kèm catalogue.")

	def test_t12_khong_ro_nguyen_nhan(self):
		ma = self._du_dieu_kien()
		xu_ly_tra_lai(ma, ket_qua_dat(ma, KL_KHOP), thay_doi=True, con_trong_phu_luc=False)
		self.assertEqual(self._nhap(ma).viec_can_lam, viec("khong_co_trong_phu_luc"))

	def test_tu_gop_nhap_thua(self):
		ma = self._hang()
		giu = self._nhap(ma)
		thua = frappe.get_doc({"doctype": YC, "mat_hang": ma, "cau_hoi": "Câu tạo tay?"})
		thua.flags.tbyt_he_thong = True
		thua.insert()
		yeu_cau_ncc.tao_nhap(ma, "T04")
		doc = self._nhap(ma)
		self.assertEqual((doc.cau_hoi, doc.viec_can_lam), ("Câu tạo tay?", viec("chua_co_so")))
		self.assertEqual(len(cac_yeu_cau(ma, YC_HUY)), 1)
		self.assertIn(doc.name, {giu.name, thua.name})

	def test_tu_huy_nhap(self):
		def khong_phai(ma):
			dat_trang_thai(ma, TT_CHUA_PHAN_LOAI)
			phan_loai(ma, PL_KHONG_PHAI, "dung môi")

		def mo_lai(ma):
			mo_lai_phan_loai(ma, "duyệt nhầm")

		def du_dieu_kien(ma):
			dat_trang_thai(ma, TT_CHO_TRA)
			chuyen(ma, "T06", TT_DU_DIEU_KIEN, tu=(TT_CHO_TRA,))

		for lam in (khong_phai, mo_lai, du_dieu_kien):
			with self.subTest(lam.__name__):
				ma = self._hang()
				doc = self._nhap(ma)
				with self.set_user(NGUOI_DUYET):
					lam(ma)
				self.assertEqual(trang_thai_yc(doc), YC_HUY)
				self.assertIn(item(ma), self._ghi_chu(doc))

		da_gui = self._da_gui(self._hang())
		with self.set_user(NGUOI_DUYET):
			mo_lai(da_gui.mat_hang)
		self.assertEqual(trang_thai_yc(da_gui), YC_DA_GUI)  # NCC đã nhận thư: người dùng tự quyết

	def test_da_gui_thi_lan_sau_la_nhap_moi(self):
		ma = self._hang(self.so)
		self._khong_thay(ma)
		cu = self._da_gui(ma)
		self._khong_thay(ma)
		self.assertNotEqual(self._nhap(ma).name, cu.name)
		self.assertEqual(yeu_cau_ncc.dang_mo(ma)["name"], cu.name)  # đang chờ thật là thư đã gửi

	def test_tao_tay(self):
		ma = self._hang()
		moi = {"doctype": YC, "mat_hang": ma}
		with self.set_user(QUAN_LY):
			self.assertRaisesRegex(frappe.ValidationError, self._nhap(ma).name, frappe.get_doc(moi).insert)
			yeu_cau_ncc.huy(self._nhap(ma).name, "trùng")
			doc = frappe.get_doc({**moi, "trang_thai": YC_DONG, "ngay_gui": "2026-01-01"}).insert()
		self.assertEqual((doc.trang_thai, doc.ngay_gui), (YC_NHAP, None))
		with self.set_user(MUA_HANG):
			self.assertTrue(frappe.has_permission(YC, "read", doc.name))
			self.assertRaises(frappe.PermissionError, frappe.get_doc(moi).insert)


class TestTaoNhapHong(NenYeuCau):
	def _hong(self, loi):
		def ghi_do_roi_hong(*a, **k):
			frappe.get_doc({"doctype": "ToDo", "description": f"_yc {self.suffix}"}).insert()
			raise loi

		return patch.object(yeu_cau_ncc, "tao_nhap", side_effect=ghi_do_roi_hong)

	def test_khong_lam_hong_lan_chuyen(self):
		ma = self._du_dieu_kien()
		loi_truoc = frappe.db.count("Error Log")
		with self._hong(ValueError("hỏng")):
			self._doi_so(trang_thai=AUTH_STATUS_REVOKED)
		self.assertEqual(item(ma, ["tbyt_trang_thai", "is_purchase_item"]), (TT_TAM_NGUNG, 0))
		self.assertEqual(frappe.db.count("TBYT Status Log", {"mat_hang": ma, "ma_chuyen": "T09"}), 1)
		self.assertGreater(frappe.db.count("Error Log"), loi_truoc)
		self.assertFalse(frappe.db.exists("ToDo", {"description": f"_yc {self.suffix}"}))
		self.assertEqual(cac_yeu_cau(ma), [])

	def test_xung_dot_van_nem(self):
		ma = self._hang(self.so)
		for loi in (frappe.QueryDeadlockError, mod_trang_thai.PhienKhacVuaDoi):
			with self._hong(loi()), self.assertRaises(loi):
				self._khong_thay(ma)

	def test_t09_du_phong_van_co_nhap(self):
		ma = self._du_dieu_kien()
		goc = mod_trang_thai.chuyen
		with patch.object(mod_trang_thai, "chuyen", side_effect=ValueError("hỏng")):
			self._doi_so(trang_thai=AUTH_STATUS_EXPIRED)
		self.assertIs(mod_trang_thai.chuyen, goc)
		self.assertEqual(item(ma), TT_TAM_NGUNG)
		self._nhap(ma)


class TestVongDoi(NenYeuCau):
	def test_vong_doi(self):
		"""TC-27: gửi thứ Hai, hạn thứ Hai tuần sau; nhập số mới thì Đã phản hồi."""
		ma = self._hang()
		doc = self._nhap(ma)
		with vao_ngay("2026-12-21"), self.set_user(QUAN_LY):
			yeu_cau_ncc.gui(doc.name)
		doc.reload()
		self.assertEqual(
			(doc.trang_thai, doc.ngay_gui, doc.han_phan_hoi),
			(YC_DA_GUI, getdate("2026-12-21"), getdate("2026-12-28")),
		)
		self.assertEqual(self._so_thu(doc), 1)
		self.assertRaises(frappe.ValidationError, yeu_cau_ncc.gui, doc.name)
		self.assertEqual(self._so_thu(doc), 1)

		hang = frappe.get_doc("Item", ma)
		hang.so_luu_hanh = self.so
		hang.save()
		self.assertEqual((item(ma), trang_thai_yc(doc)), (TT_CHO_TRA, YC_DA_PHAN_HOI))
		yeu_cau_ncc.dong(doc.name, "đã đủ")
		self.assertEqual(trang_thai_yc(doc), YC_DONG)
		self.assertIn("đã đủ", self._ghi_chu(doc))

	def test_ngay_le(self):
		lich = frappe.get_doc(
			{
				"doctype": "Holiday List",
				"holiday_list_name": f"_Test TBYT YC {self.suffix}",
				"from_date": "2026-01-01",
				"to_date": "2026-12-31",
				"holidays": [{"holiday_date": "2026-12-25", "description": "Nghỉ"}],
			}
		).insert()
		frappe.db.set_value("Company", self.cong_ty, "default_holiday_list", lich.name)
		doc = self._nhap(self._hang())
		with vao_ngay("2026-12-21"):
			yeu_cau_ncc.gui(doc.name)
		self.assertEqual(frappe.db.get_value(YC, doc.name, "han_phan_hoi"), getdate("2026-12-29"))

	def test_tam_ngung_co_so_moi(self):
		"""T13: số mới thì Đã phản hồi; chỉ bỏ trống số thì NCC chưa trả lời gì."""
		for so_moi, mong_doi in ((self._tao_so("moi"), YC_DA_PHAN_HOI), (None, YC_DA_GUI)):
			with self.subTest(so_moi=so_moi):
				so = self._tao_so(f"cu-{bool(so_moi)}")
				ma = self._du_dieu_kien(so, supplier_items=[{"supplier": self.ncc, "is_default": 1}])
				chuyen(ma, "T09", TT_TAM_NGUNG, tu=(TT_DU_DIEU_KIEN,))
				doc = self._da_gui(ma)
				hang = frappe.get_doc("Item", ma)
				hang.so_luu_hanh = so_moi
				hang.save()
				self.assertEqual(trang_thai_yc(doc), mong_doi)

	def test_duong_di(self):
		for tu, duoc in {
			YC_NHAP: {YC_DA_GUI, YC_HUY},
			YC_DA_GUI: {YC_DA_PHAN_HOI, YC_DONG, YC_HUY},
			YC_DA_PHAN_HOI: {YC_DONG},
			YC_DONG: set(),
			YC_HUY: set(),
		}.items():
			for den in (YC_NHAP, YC_DA_GUI, YC_DA_PHAN_HOI, YC_DONG, YC_HUY):
				with self.subTest(tu=tu, den=den):
					doc = self._nhap(self._hang())
					frappe.db.set_value(YC, doc.name, "trang_thai", tu)
					doc.reload()
					if den in duoc:
						doc.chuyen(den)
						self.assertEqual(trang_thai_yc(doc), den)
					else:
						self.assertRaises(frappe.ValidationError, doc.chuyen, den)

	def test_khong_tu_sua_trang_thai(self):
		doc = self._nhap(self._hang())
		doc.trang_thai = YC_DA_GUI
		self.assertRaises(frappe.ValidationError, doc.save)
		doc.reload()
		doc.han_phan_hoi = "2030-01-01"
		doc.save()
		self.assertFalse(frappe.db.get_value(YC, doc.name, "han_phan_hoi"))

	def test_da_gui_thi_khong_sua_noi_dung(self):
		doc = self._da_gui(self._hang())
		for truong, gia_tri in (
			("viec_can_lam", "khác"),
			("email_nhan", "x@example.com"),
			("supplier", self._tao_ncc("Khác")),
			("truong_lech", "[]"),
		):
			with self.subTest(truong):
				doc.reload()
				doc.set(truong, gia_tri)
				self.assertRaises(frappe.ValidationError, doc.save)
		doc.reload()
		doc.nguoi_phu_trach = QUAN_LY
		doc.save()
		self.assertEqual(frappe.db.get_value(YC, doc.name, "nguoi_phu_trach"), QUAN_LY)

	def test_quyen(self):
		doc = self._nhap(self._hang())
		with self.set_user(MUA_HANG):
			self.assertRaises(frappe.PermissionError, yeu_cau_ncc.gui, doc.name)
			self.assertRaises(frappe.PermissionError, yeu_cau_ncc.dong, doc.name, "x")
			self.assertRaises(frappe.PermissionError, yeu_cau_ncc.huy, doc.name, "x")
		self.assertEqual((trang_thai_yc(doc), self._so_thu(doc)), (YC_NHAP, 0))
		for ham in (yeu_cau_ncc.gui, yeu_cau_ncc.dong, yeu_cau_ncc.huy):
			self.assertEqual(tuple(frappe.allowed_http_methods_for_whitelisted_func[ham]), ("POST",))

	def test_dong_huy_can_ly_do(self):
		doc = self._nhap(self._hang())
		self.assertRaises(frappe.ValidationError, yeu_cau_ncc.huy, doc.name, "  ")
		yeu_cau_ncc.huy(doc.name, "NCC ngừng bán")
		self.assertEqual(trang_thai_yc(doc), YC_HUY)
		self.assertIn("NCC ngừng bán", self._ghi_chu(doc))

	def test_xoa_mat_hang_van_huy_duoc(self):
		ma = self._hang()
		doc = self._nhap(ma)
		frappe.delete_doc("Item", ma)
		yeu_cau_ncc.huy(doc.name, "đã xoá mặt hàng")
		self.assertEqual(trang_thai_yc(doc), YC_HUY)


class TestGui(NenYeuCau):
	def _khong_gui_duoc(self, doc, loi=frappe.ValidationError):
		self.assertRaises(loi, yeu_cau_ncc.gui, doc.name)
		self.assertEqual((trang_thai_yc(doc), self._so_thu(doc)), (YC_NHAP, 0))

	def _sua(self, doc, **truong):
		doc.reload()
		doc.update(truong)
		doc.save()

	def test_thieu_email_khong_gui_duoc(self):
		doc = self._nhap(self._hang(ncc=False))
		self._khong_gui_duoc(doc)  # chưa có NCC
		self._sua(doc, supplier=self._tao_ncc("Không email", None))
		self._khong_gui_duoc(doc)
		for sai in ("khong-phai-email", "a@example.com, hỏng"):
			self._sua(doc, email_nhan=sai)
			self._khong_gui_duoc(doc)
		self._sua(doc, email_nhan="a@example.com, b@example.com")
		yeu_cau_ncc.gui(doc.name)
		thu = frappe.get_doc("Email Queue", {"reference_doctype": YC, "reference_name": doc.name})
		self.assertEqual({d.recipient for d in thu.recipients}, {"a@example.com", "b@example.com"})

	def test_khong_co_noi_dung_thi_khong_gui(self):
		doc = self._nhap(self._hang())
		self._sua(doc, viec_can_lam="", cau_hoi="")
		self._khong_gui_duoc(doc)

	def test_mat_hang_khong_con_cho_ncc(self):
		ma = self._hang()
		doc = self._nhap(ma)
		for trang_thai in (TT_CHO_TRA, TT_DU_DIEU_KIEN, TT_KHONG_PHAI):
			dat_trang_thai(ma, trang_thai)
			self._khong_gui_duoc(doc)
		dat_trang_thai(ma, TT_TAM_NGUNG)
		yeu_cau_ncc.gui(doc.name)
		self.assertEqual(trang_thai_yc(doc), YC_DA_GUI)

	def test_thu_khac_cung_tham_chieu_khong_tinh(self):
		"""Đã có thư gửi tay từ form của yêu cầu, còn NCC thì huỷ nhận thư: vẫn là chưa gửi."""
		doc = self._nhap(self._hang())
		frappe.sendmail(
			recipients=["khac@example.com"],
			subject="x",
			message="x",
			reference_doctype=YC,
			reference_name=doc.name,
		)
		frappe.get_doc({"doctype": "Email Unsubscribe", "email": EMAIL_NCC, "global_unsubscribe": 1}).insert()
		self.assertRaises(frappe.ValidationError, yeu_cau_ncc.gui, doc.name)
		self.assertEqual(trang_thai_yc(doc), YC_NHAP)

	def test_gui_hong_thi_van_la_nhap(self):
		doc = self._nhap(self._hang())
		with (
			patch.object(EmailAccount, "find_default_outgoing", return_value=None),
			patch.object(frappe.local, "outgoing_email_account", {}, create=True),
		):
			self._khong_gui_duoc(doc, Exception)

	def test_ncc_da_huy_nhan_thu(self):
		"""Frappe bỏ qua người đã huỷ nhận thư mà không báo lỗi: không được ghi là Đã gửi."""
		frappe.get_doc({"doctype": "Email Unsubscribe", "email": EMAIL_NCC, "global_unsubscribe": 1}).insert()
		self._khong_gui_duoc(self._nhap(self._hang()))

	def test_canh_bao_cho_nguoi_duyet_khong_vao_thu(self):
		canh_bao = [
			{"truong": truong, "erp": "", "vimda": f"nội bộ {truong}", "ghi_chu": "x"}
			for truong in ("Hạn trên giấy", "Nghi thu hồi", "Ghi chú")
		]
		for lech, co_bang in ((canh_bao, False), (LECH_MA + canh_bao, True)):
			ma = self._hang(self.so)
			self._duyet(ket_qua_dat(ma, KL_MOT_PHAN, truong_lech=json.dumps(lech)), 0, ly_do="x")
			doc = self._nhap(ma)
			self._sua(doc, viec_can_lam="Gửi lại số")
			yeu_cau_ncc.gui(doc.name)
			noi_dung = self._noi_dung_thu(doc)
			self.assertNotIn("nội bộ", noi_dung)
			self.assertEqual("9-ITV05F180/60" in noi_dung, co_bang)
			self.assertEqual("VIMDA</th>" in noi_dung, co_bang)

	def test_noi_dung_thu(self):
		ma = self._hang(self.so, item_name="Ống <script>x</script> thông")
		ket_qua = ket_qua_dat(ma, KL_MOT_PHAN, truong_lech=json.dumps(LECH_MA), url="javascript:alert(1)")
		self._duyet(ket_qua, 0, ly_do="NCC này hay khai sai")
		doc = self._nhap(ma)
		self._sua(doc, viec_can_lam="Dòng 1 & <i>x</i>\nDòng 2", cau_hoi="Mã nào đúng?")
		yeu_cau_ncc.gui(doc.name)
		noi_dung = self._noi_dung_thu(doc)
		for co in ("ITV05F180", "9-ITV05F180/60", "Dòng 2", "Mã nào đúng?", doc.name):
			self.assertIn(co, noi_dung)
		for khong in ("<script>x", "<i>x</i>", "javascript:", "NCC này hay khai sai", "ghi chú nội bộ"):
			self.assertNotIn(khong, noi_dung)


class TestThongBaoVaGopMa(NenYeuCau):
	def _cau(self, ma):
		return don_hang.thong_bao(ma, "mua")

	def test_thong_bao_tren_po(self):
		"""TC-44."""
		ma = self._hang()
		doc = self._nhap(ma)
		ten_ncc = frappe.db.get_value("Supplier", self.ncc, "supplier_name")
		cau = self._cau(ma)
		self.assertIn(ten_ncc, cau)
		self.assertIn(f"{doc.name})", cau)  # còn Nháp thì chưa có hạn
		with vao_ngay("2026-12-21"):
			yeu_cau_ncc.gui(doc.name)
		cau = self._cau(ma)
		for co in (ten_ncc, doc.name, frappe.utils.formatdate("2026-12-28")):
			self.assertIn(co, cau)
		with patch.object(frappe.local, "lang", "vi"):
			self.assertEqual(
				self._cau(ma),
				f"Mặt hàng {ma} đang ở trạng thái TBYT, chờ NCC bổ sung; đang chờ NCC {ten_ncc} cung cấp số"
				f" lưu hành có phụ lục chứa mã sản phẩm (Yêu cầu {doc.name},"
				f" hạn {frappe.utils.formatdate('2026-12-28')}).",
			)
		yeu_cau_ncc.huy(doc.name, "x")
		self.assertNotIn(doc.name, self._cau(ma))

	def test_thu_chi_hoi_khong_phai_xin_so(self):
		"""Thư T05 đã gửi chỉ hỏi thêm thông tin: câu trên PO dùng nháp xin số."""
		ma = self._hang(tbyt_lua_chon="Chưa rõ")
		with self.set_user(NGUOI_DUYET):
			phan_loai(ma, PL_CAN_THEM, "x", cau_hoi="Dùng làm gì?")
		chi_hoi = self._da_gui(ma)
		dat_trang_thai(ma, TT_CHO_NCC)
		self.assertNotIn(chi_hoi.name, self._cau(ma))
		yeu_cau_ncc.tao_nhap(ma, "T04")
		cau = self._cau(ma)
		self.assertNotIn(chi_hoi.name, cau)
		self.assertIn(self._nhap(ma).name, cau)

	def test_doc_gop_cho_ca_don(self):
		cac_ma = [self._hang() for _lan in range(3)]
		cac_cau = don_hang._cac_thong_bao(cac_ma, "mua")
		for ma, cau in zip(cac_ma, cac_cau, strict=True):
			self.assertEqual(cau, self._cau(ma))
			self.assertIn(self._nhap(ma).name, cau)
		with patch.object(don_hang, "dang_mo_nhieu", wraps=don_hang.dang_mo_nhieu) as doc_yeu_cau:
			don_hang._cac_thong_bao(cac_ma, "mua")
		self.assertEqual(doc_yeu_cau.call_count, 1)

	def test_nhap_chua_co_ncc(self):
		ma = self._hang(ncc=False)
		self.assertIn(self._nhap(ma).name, self._cau(ma))

	def test_doi_ma(self):
		ma = self._hang()
		ten = self._nhap(ma).name
		moi = rename_doc("Item", ma, f"{ma}-MOI", force=True, show_alert=False)
		self.assertEqual([d.name for d in cac_yeu_cau(moi)], [ten])
		self.assertEqual(cac_yeu_cau(ma), [])

	def test_gop_ma(self):
		cu, dich = self._hang(), self._hang(ncc=False)
		gui_o_cu = self._da_gui(cu)
		yeu_cau_ncc.tao_nhap(cu, "T05", cau_hoi="Câu của mã cũ?")
		nhap_cu, nhap_dich = self._nhap(cu), self._nhap(dich)
		rename_doc("Item", cu, dich, merge=True, force=True, show_alert=False)

		self.assertEqual(
			{d.name: d.trang_thai for d in cac_yeu_cau(dich)},
			{gui_o_cu.name: YC_DA_GUI, nhap_cu.name: YC_HUY, nhap_dich.name: YC_NHAP},
		)
		doc = self._nhap(dich)
		self.assertEqual((doc.cau_hoi, doc.supplier, doc.email_nhan), ("Câu của mã cũ?", self.ncc, EMAIL_NCC))

	def test_gop_ma_chi_mot_ben_co_nhap(self):
		cu, dich = self._hang(), self._hang(self.so)
		ten = self._nhap(cu).name
		rename_doc("Item", cu, dich, merge=True, force=True, show_alert=False)
		self.assertEqual(self._nhap(dich).name, ten)


class TestNoiDungGoiY(NenYeuCau):
	def _goi_y(self, so, ket_luan=KL_KHONG_THAY, **truong):
		"""Đặt chữ số thẳng DB: số cũ trong dữ liệu có cả dạng mà form nay không nhận."""
		ban_ghi = self._tao_so(frappe.generate_hash(length=6))
		frappe.db.set_value("TBYT Marketing Authorization", ban_ghi, "so_luu_hanh", so)
		ma = self._hang(ban_ghi)
		ket_qua = ghi_ket_qua_tra(ma, ket_luan, so_luu_hanh=ban_ghi, **truong)
		return yeu_cau_ncc.noi_dung_goi_y(ma, ket_qua)

	def test_noi_dung_theo_nguyen_nhan(self):
		def so():
			return f"{frappe.generate_hash(length=9)}/PCBB-HN"

		for ten, khoa, doi_so in (
			("giấy phép nhập khẩu", "nham_loai_giay", {"so": f"12{self.suffix}/BYT-GPNK"}),
			("số CBMB", "nham_loai_giay", {"so": f"13{self.suffix}/PCBMB-HN"}),
			("số cũ", "so_cu", {"so": f"14{self.suffix}NK/BYT-TB-CT"}),
			("gõ sai", "khong_thay", {"so": so()}),
			(
				"model mới",
				"khong_co_trong_phu_luc",
				{"so": so(), "ket_luan": KL_KHONG_KHOP, "truong_lech": json.dumps(LECH_MA)},
			),
			(
				"sai cơ sở sản xuất, xét trước mã",
				"sai_co_so",
				{"so": so(), "ket_luan": KL_MOT_PHAN, "truong_lech": json.dumps(LECH_MA + LECH_CO_SO)},
			),
			(
				"chỉ lệch chủ sở hữu",
				"sai_chu_so_huu",
				{"so": so(), "ket_luan": KL_KHONG_KHOP, "truong_lech": json.dumps(LECH_CHU)},
			),
			(
				"lệch chủ sở hữu và mã",
				"khong_co_trong_phu_luc",
				{"so": so(), "ket_luan": KL_KHONG_KHOP, "truong_lech": json.dumps(LECH_CHU + LECH_MA)},
			),
			(
				"không khớp, không rõ trường",
				"khong_co_trong_phu_luc",
				{"so": so(), "ket_luan": KL_KHONG_KHOP},
			),
			(
				"bị thu hồi, xét trước cơ sở sản xuất và mã",
				"het_hieu_luc",
				{
					"so": so(),
					"ket_luan": KL_KHONG_KHOP,
					"bi_thu_hoi": 1,
					"truong_lech": json.dumps(LECH_CO_SO + LECH_MA),
				},
			),
			("hết hiệu lực", "het_hieu_luc", {"so": so(), "ket_luan": KL_HET_HIEU_LUC}),
			("không rõ nguyên nhân", None, {"so": so(), "ket_luan": KL_MOT_PHAN}),
			("JSON hỏng", "khong_thay", {"so": so(), "truong_lech": "không phải JSON"}),
		):
			with self.subTest(ten):
				self.assertEqual(self._goi_y(**doi_so), viec(khoa) if khoa else "")

	def test_sai_hau_to(self):
		"""`goi_y` do bước tra VIMDA ghi: cùng phần số, khác hậu tố."""
		for so_goi_y, dung in (
			("260002566/PCBB-HCM", True),
			("260002566/PCBB-HN", False),
			("260009999/PCBB-HCM", False),
		):
			with self.subTest(so_goi_y):
				self.assertIs(yeu_cau_ncc._chi_khac_hau_to("260002566/PCBB-HN", [{"so": so_goi_y}]), dung)


def chay_rieng(ham):
	"""Chạy `ham` trong kết nối DB riêng, commit thật; ném lại lỗi của nó."""
	site, ket_qua = frappe.local.site, {}

	def than():
		frappe.init(site=site)
		frappe.connect()
		try:
			ket_qua["tra"] = ham()
			frappe.db.commit()
		except Exception as e:
			frappe.db.rollback()
			ket_qua["loi"] = e
		finally:
			frappe.destroy()

	luong = threading.Thread(target=than)
	luong.start()
	luong.join(60)
	if luong.is_alive():
		raise AssertionError("phiên riêng bị treo")
	if "loi" in ket_qua:
		raise ket_qua["loi"]
	return ket_qua["tra"]


class TestHaiPhien(FrappeTestCase):
	"""Hai kết nối thật, có commit; dọn sạch sau bài. Kết nối của bài test không ghi gì."""

	def setUp(self):
		self.hau_to = frappe.generate_hash(length=8)
		self.addCleanup(chay_rieng, self._don)
		self.cac_ma = chay_rieng(self._tao)

	def _tao(self):
		nhom = frappe.db.get_value("Item Group", {"is_group": 0})
		return [
			frappe.get_doc(
				{
					"doctype": "Item",
					"item_code": f"_TEST-TBYT-HP-{i}-{self.hau_to}",
					"item_name": "Mặt hàng thử",
					"item_group": nhom,
					"stock_uom": "Nos",
					"is_stock_item": 0,
					"tbyt_lua_chon": "Chưa rõ",
				}
			)
			.insert()
			.name
			for i in range(2)
		]

	def _don(self):
		cac_ma = frappe.get_all("Item", {"name": ("like", f"_TEST-TBYT-HP-%{self.hau_to}")}, pluck="name")
		for ma in cac_ma:
			for ten in frappe.get_all(YC, {"mat_hang": ma}, pluck="name"):
				frappe.delete_doc(YC, ten, force=True, delete_permanently=True)
			frappe.delete_doc("Item", ma, force=True, delete_permanently=True)
			for doctype in ("TBYT Status Log", "TBYT Classification"):
				frappe.db.delete(doctype, {"mat_hang": ma})

	def test_phien_co_snapshot_cu_van_tao_duoc_nhap(self):
		mot, hai = self.cac_ma

		def phien_cu():
			frappe.db.sql("select name from `tabItem` limit 1")  # chụp snapshot
			ten_hai = chay_rieng(lambda: yeu_cau_ncc.tao_nhap(hai, "T04"))
			return yeu_cau_ncc.tao_nhap(mot, "T04"), ten_hai

		cua_mot, cua_hai = chay_rieng(phien_cu)
		self.assertNotEqual(cua_mot, cua_hai)
		for ten in (cua_mot, cua_hai):
			self.assertRegex(ten, r"^YC-NCC-\d{4,}$")

	def test_hai_phien_cung_mo(self):
		"""Phiên đầu chưa commit thì phiên sau vẫn không phải chờ."""
		mot, hai = self.cac_ma

		def phien_dau():
			ten = yeu_cau_ncc.tao_nhap(mot, "T04")
			return ten, chay_rieng(lambda: yeu_cau_ncc.tao_nhap(hai, "T04"))

		self.assertEqual(len(set(chay_rieng(phien_dau))), 2)


class TestDanhSo(NenYeuCau):
	def test_trung_ten_thi_lay_so_ke_tiep(self):
		so = int(self._nhap(self._hang()).name.rsplit("-", 1)[1])
		cu = self._nhap(self._hang())
		with patch.object(frappe.db, "get_next_sequence_val", side_effect=[so, so + 1, so + 5000]):
			ten = self._nhap(self._hang()).name
		self.assertEqual(cu.name, f"YC-NCC-{so + 1:04d}")
		self.assertEqual(ten, f"YC-NCC-{so + 5000:04d}")

	def test_tao_day_so_bat_dau_sau_so_lon_nhat(self):
		lon_nhat = max(int(ten.rsplit("-", 1)[1]) for ten in [self._nhap(self._hang()).name])
		with (
			patch.object(setup, "_co_day_so", return_value=False),
			patch.object(frappe.db, "create_sequence") as tao,
		):
			setup.tao_day_so_yeu_cau()
		self.assertGreaterEqual(tao.call_args.kwargs["start_value"], lon_nhat + 1)
		self.assertTrue(tao.call_args.kwargs["check_not_exists"])

	def test_moc_cai_dat(self):
		moc = "miyano_erp.tbyt.setup.tao_day_so_yeu_cau"
		self.assertIn(moc, frappe.get_hooks("after_install", app_name="miyano_erp"))
		with patch.object(frappe.db, "create_sequence") as tao:
			setup.tao_day_so_yeu_cau()  # đã có thì không tạo lại
		tao.assert_not_called()
