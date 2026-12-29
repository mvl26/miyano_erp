# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Email tổng hợp 08:00 cho người duyệt và người quản lý sản phẩm (FR-19). Thư kiểm qua Email Queue."""

import email
import re
from email.header import decode_header, make_header
from html import unescape
from unittest.mock import call, patch
from urllib.parse import parse_qs, urlsplit

import frappe
from frappe.utils import getdate

from miyano_erp import hooks
from miyano_erp.tbyt import thu_hang_ngay
from miyano_erp.tbyt.constants import AUTH_STATUS_PENDING, YC_DA_GUI, YC_DA_PHAN_HOI
from miyano_erp.tbyt.tests.test_doi_chieu import NGUOI_DUYET, ket_qua_dat, tao_mat_hang
from miyano_erp.tbyt.tests.test_yeu_cau_ncc import NenYeuCau
from miyano_erp.tbyt.tests.tien_ich import bat_kiem_soat, dat_nguoi_duyet, tao_nguoi, tat_kiem_soat, vao_ngay
from miyano_erp.tbyt.thu_hang_ngay import gui_hang_ngay

DUYET_2 = "tbyt-thn-duyet-2@example.com"
PHU_TRACH = "tbyt-thn-phu-trach@example.com"
NGUOI_TAO = "tbyt-thn-nguoi-tao@example.com"
MAC_DINH = "tbyt-thn-mac-dinh@example.com"
YC = "TBYT Supplier Request"


class NenThuHangNgay(NenYeuCau):
	def setUp(self):
		super().setUp()
		# Chỉ còn việc do bài test tạo ra; `NenYeuCau` rollback sau mỗi bài.
		frappe.db.sql("update `tabItem` set disabled = 1 where disabled = 0")
		frappe.db.delete(YC)
		frappe.db.delete("DefaultValue", {"parent": thu_hang_ngay.DA_GUI})
		tao_nguoi(DUYET_2, "Item Manager")
		for nguoi in (PHU_TRACH, NGUOI_TAO, MAC_DINH):
			tao_nguoi(nguoi)
		bat_kiem_soat("2026-12-01")
		self._dat("bat_email", 1)
		self._dat("nguoi_nhan_mac_dinh", MAC_DINH)
		self.loi_cu = set(frappe.get_all("Error Log", pluck="name"))

	def _dat(self, truong, gia_tri):
		frappe.db.set_single_value("TBYT Settings", truong, gia_tri)
		frappe.clear_document_cache("TBYT Settings", "TBYT Settings")

	def _chua_phan_loai(self, ngay="2026-12-18", **truong):
		ma = tao_mat_hang(tbyt_lua_chon="", tbyt_nhom=None, **truong)
		frappe.db.set_value("TBYT Status Log", {"mat_hang": ma}, "thoi_diem", f"{ngay} 09:00:00")
		return ma

	def _yeu_cau(self, han="2026-12-28", nguoi_tao="Administrator", **truong):
		"""Yêu cầu đã gửi, hạn `han`; mặt hàng không còn việc nào chờ người duyệt."""
		ma = tao_mat_hang(self.so)
		frappe.db.set_value("Item", ma, "owner", nguoi_tao)
		doc = frappe.get_doc({"doctype": YC, "mat_hang": ma, "supplier": self.ncc})
		doc.insert(ignore_permissions=True)
		frappe.db.set_value(
			YC,
			doc.name,
			{"trang_thai": YC_DA_GUI, "ngay_gui": "2026-12-21", "han_phan_hoi": han, **truong},
		)
		return doc.name

	def _chay(self, ngay):
		"""`[(người nhận, tiêu đề, HTML)]` của các thư mà lần chạy này xếp vào hàng đợi."""
		truoc = set(frappe.get_all("Email Queue", pluck="name"))
		with vao_ngay(ngay, "08:00:00"):
			gui_hang_ngay()
		cac_thu = []
		for ten in set(frappe.get_all("Email Queue", pluck="name")) - truoc:
			doc = frappe.get_doc("Email Queue", ten)
			goc = email.message_from_string(doc.message)
			html = next(
				p.get_payload(decode=True).decode() for p in goc.walk() if p.get_content_type() == "text/html"
			)
			(nguoi,) = [r.recipient for r in doc.recipients]
			cac_thu.append((nguoi, str(make_header(decode_header(goc["Subject"]))), html))
		return sorted(cac_thu)

	def _so_cua(self, ma):
		return frappe.db.get_value("Item", ma, "so_luu_hanh")

	def _dong_bang(self, html, chu):
		"""Các ô của dòng bảng có ô đúng bằng `chu`."""
		for dong in re.findall(r"<tr>(.*?)</tr>", html, re.S):
			cac_o = re.findall(r"<td[^>]*>(.*?)</td>", dong, re.S)
			if chu in cac_o:
				return cac_o
		self.fail(f"Không có dòng {chu}")

	def _error_log(self):
		"""Error Log do bài test này tạo ra."""
		return [
			dong
			for dong in frappe.get_all("Error Log", fields=["name", "method", "error"])
			if dong.name not in self.loi_cu
		]


class TestNguoiDuyet(NenThuHangNgay):
	def test_qua_hai_ngay_lam_viec(self):
		"""TC-55: vào hàng chờ thứ Sáu 18/12; thứ Ba là 2 ngày làm việc, thứ Tư là 3."""
		ma = self._chua_phan_loai()
		((nguoi, tieu_de, html),) = self._chay("2026-12-22")
		self.assertEqual(nguoi, NGUOI_DUYET)
		self.assertEqual(tieu_de, "[SLH-TBYT] Hàng chờ duyệt ngày 22/12/2026: 1 việc, 0 quá hạn")
		self.assertIn(ma, html)
		((_, tieu_de, html),) = self._chay("2026-12-23")
		self.assertEqual(tieu_de, "[SLH-TBYT] Hàng chờ duyệt ngày 23/12/2026: 1 việc, 1 quá hạn")
		self.assertIn("Phân loại: 1", html)
		self.assertIn(f'href="{frappe.utils.get_url("/app/hang-cho-duyet-tbyt")}"', html)

	def test_viec_qua_han_dung_dau(self):
		"""Kết quả tra đứng trước Phân loại trong hàng chờ, nhưng việc quá hạn vẫn lên đầu bảng."""
		cu = self._chua_phan_loai("2026-12-14")
		moi = tao_mat_hang(self.so)
		frappe.db.set_value("TBYT VIMDA Check", ket_qua_dat(moi), "thoi_diem", "2026-12-22 09:00:00")
		((_, tieu_de, html),) = self._chay("2026-12-23")
		self.assertIn("2 việc, 1 quá hạn", tieu_de)
		self.assertIn("Kết quả tra: 1", html)
		self.assertLess(html.index(cu), html.index(moi))

	def test_qua_han_cho_lau_nhat_len_truoc(self):
		"""Kết quả tra đứng trước trong hàng chờ, nhưng Phân loại chờ lâu hơn thì lên trước."""
		tra = tao_mat_hang(self.so)
		frappe.db.set_value("TBYT VIMDA Check", ket_qua_dat(tra), "thoi_diem", "2026-12-17 09:00:00")
		phan_loai = self._chua_phan_loai("2026-12-14")
		((_, tieu_de, html),) = self._chay("2026-12-23")
		self.assertIn("2 việc, 2 quá hạn", tieu_de)
		self.assertLess(html.index(phan_loai), html.index(tra))

	def test_so_luu_hanh_trong_bang(self):
		tra = tao_mat_hang(self.so)
		ket_qua_dat(tra)
		chua_co = self._chua_phan_loai()
		dang_ky = self._chua_phan_loai(so_luu_hanh=self._tao_so("CHO", trang_thai=AUTH_STATUS_PENDING))
		frappe.db.set_value(
			"TBYT Marketing Authorization", self._so_cua(dang_ky), "so_luu_hanh", "Chưa được cấp"
		)
		((_, _td, html),) = self._chay("2026-12-23")
		so = frappe.db.get_value("TBYT Marketing Authorization", self.so, "so_luu_hanh")
		self.assertIn("Số lưu hành", html)
		self.assertIn(so, self._dong_bang(html, tra))
		for ma in (chua_co, dang_ky):
			self.assertIn("—", self._dong_bang(html, ma))

	def test_qua_han_tinh_tu_ngay_chay(self):
		"""Mặt hàng cũ vào hàng chờ từ ngày tạo: đồng hồ của thư chỉ chạy từ Ngày chạy."""
		self._chua_phan_loai("2025-06-02")
		for ngay_chay, qua_han in (("2026-12-21", 0), ("2026-12-18", 1), ("2027-01-04", 0)):
			with self.subTest(ngay_chay=ngay_chay):
				bat_kiem_soat(ngay_chay)
				frappe.db.delete("DefaultValue", {"parent": thu_hang_ngay.DA_GUI})
				((_, tieu_de, _html),) = self._chay("2026-12-23")
				self.assertIn(f"1 việc, {qua_han} quá hạn", tieu_de)

	def test_chua_co_ngay_chay(self):
		"""Phân loại hàng cũ diễn ra trước Ngày chạy: vẫn báo số việc, chưa tính quá hạn."""
		self._chua_phan_loai("2025-06-02")
		tat_kiem_soat()
		((_, tieu_de, _html),) = self._chay("2026-12-23")
		self.assertIn("1 việc, 0 quá hạn", tieu_de)

	def test_bang_toi_da_50_dong(self):
		dong = [
			{
				"loai_viec": "phan_loai",
				"item_code": f"MA-{i:03}",
				"item_name": "<b>x</b>",
				"item_group": "A & B",
				"supplier": None,
				"ten_ncc": None,
				"ngay_vao": getdate("2026-12-14"),
			}
			for i in range(53)
		]
		with patch.object(thu_hang_ngay, "hang_cho", return_value=dong):
			((_, tieu_de, html),) = self._chay("2026-12-23")
		self.assertIn("53 việc, 53 quá hạn", tieu_de)
		self.assertIn("MA-049", html)
		self.assertNotIn("MA-050", html)
		self.assertIn("Còn 3 dòng nữa không liệt kê ở đây.", html)
		self.assertNotIn("<b>x</b>", html)
		self.assertIn("&lt;b&gt;x&lt;/b&gt;", html)

	def test_thu_bay_va_ngay_le(self):
		self._chua_phan_loai("2026-12-14")
		self._yeu_cau("2026-12-14")
		self.assertEqual(self._chay("2026-12-19"), [])
		self.assertEqual(self._chay("2026-12-20"), [])
		lich = frappe.get_doc(
			{
				"doctype": "Holiday List",
				"holiday_list_name": f"_Test TBYT THN {self.suffix}",
				"from_date": "2026-01-01",
				"to_date": "2026-12-31",
				"holidays": [{"holiday_date": "2026-12-23", "description": "Nghỉ"}],
			}
		).insert()
		frappe.db.set_value("Company", self.cong_ty, "default_holiday_list", lich.name)
		self.assertEqual(self._chay("2026-12-23"), [])
		self.assertEqual(len(self._chay("2026-12-24")), 2)

	def test_khong_co_viec(self):
		tao_mat_hang(self.so)
		self.assertEqual(self._chay("2026-12-23"), [])
		self.assertEqual(self._error_log(), [])

	def test_tat_cong_tac(self):
		self._chua_phan_loai()
		self._dat("bat_email", 0)
		with patch.object(thu_hang_ngay, "hang_cho") as hang_cho:
			self.assertEqual(self._chay("2026-12-23"), [])
		hang_cho.assert_not_called()
		self._dat("bat_email", 1)
		self.assertEqual(len(self._chay("2026-12-23")), 1)

	def test_cai_dat_trong_hoac_chua_migrate(self):
		self._chua_phan_loai()
		with patch.object(frappe.db, "table_exists", return_value=False):
			self.assertEqual(self._chay("2026-12-23"), [])
		frappe.db.delete("Singles", {"doctype": "TBYT Settings"})
		self.assertEqual(self._chay("2026-12-23"), [])

	def test_chay_lai_khong_gui_trung(self):
		self._chua_phan_loai()
		self._yeu_cau("2026-12-21")
		self.assertEqual(len(self._chay("2026-12-23")), 2)
		self.assertEqual(self._chay("2026-12-23"), [])
		self.assertEqual(len(self._chay("2026-12-24")), 2)

	def test_mot_nguoi_loi_khong_mat_thu_nguoi_khac(self):
		"""Người đầu hỏng: người sau vẫn có thư, chạy lại chỉ gửi bù cho người hỏng."""
		self._chua_phan_loai()
		dat_nguoi_duyet(NGUOI_DUYET, DUYET_2)
		that = frappe.sendmail

		def hong(**doi_so):
			if doi_so["recipients"] == [NGUOI_DUYET]:
				raise frappe.ValidationError("dia chi hong")
			return that(**doi_so)

		with patch.object(frappe, "sendmail", hong):
			self.assertEqual([t[0] for t in self._chay("2026-12-23")], [DUYET_2])
		self.assertEqual(len(self._error_log()), 1)
		self.assertEqual([t[0] for t in self._chay("2026-12-23")], [NGUOI_DUYET])

	def _hong_vi_deadlock(self, so_lan, nguoi=DUYET_2):
		"""`sendmail` gặp deadlock `so_lan` lần đầu khi gửi cho `nguoi`.

		Rollback của job gốc chỉ được lùi về trước lần chạy, nếu không dữ liệu của bài test cũng mất.
		"""
		gui_that, rollback_that = frappe.sendmail, frappe.db.rollback
		con_lai = [so_lan]
		frappe.db.savepoint("truoc_khi_chay")

		def sendmail(**doi_so):
			if doi_so["recipients"] == [nguoi] and con_lai[0]:
				con_lai[0] -= 1
				raise frappe.QueryDeadlockError
			return gui_that(**doi_so)

		def rollback(*, save_point=None, **doi_so):
			rollback_that(save_point=save_point or "truoc_khi_chay", **doi_so)

		self.enterContext(patch.object(frappe, "sendmail", sendmail))
		return self.enterContext(patch.object(frappe.db, "rollback", side_effect=rollback))

	def test_deadlock_chay_lai_ca_luot(self):
		"""Thư của người đầu mất theo rollback rồi được gửi lại: mỗi người đúng một thư."""
		self._chua_phan_loai()
		dat_nguoi_duyet(NGUOI_DUYET, DUYET_2)
		rollback = self._hong_vi_deadlock(2)
		self.assertEqual([t[0] for t in self._chay("2026-12-23")], sorted([NGUOI_DUYET, DUYET_2]))
		self.assertEqual(rollback.call_args_list, [call(), call()])

	def test_deadlock_khong_gui_lai_thu_da_commit(self):
		self._chua_phan_loai()
		dat_nguoi_duyet(NGUOI_DUYET)
		self.assertEqual(len(self._chay("2026-12-23")), 1)
		dat_nguoi_duyet(NGUOI_DUYET, DUYET_2)
		self._hong_vi_deadlock(1)
		self.assertEqual([t[0] for t in self._chay("2026-12-23")], [DUYET_2])

	def test_deadlock_mai_thi_nem(self):
		self._chua_phan_loai()
		self._hong_vi_deadlock(99, NGUOI_DUYET)
		self.assertRaises(frappe.QueryDeadlockError, self._chay, "2026-12-23")

	def test_hang_cho_hong_van_nhac_yeu_cau(self):
		self._yeu_cau("2026-12-21", nguoi_phu_trach=PHU_TRACH)
		with patch.object(thu_hang_ngay, "hang_cho", side_effect=frappe.ValidationError("hong")):
			self.assertEqual([t[0] for t in self._chay("2026-12-23")], [PHU_TRACH])
		self.assertEqual(len(self._error_log()), 1)

	def test_nguoi_duyet_da_nghi(self):
		self._chua_phan_loai()
		dat_nguoi_duyet(NGUOI_DUYET, DUYET_2)
		frappe.db.set_value("User", NGUOI_DUYET, "enabled", 0)
		self.assertEqual([t[0] for t in self._chay("2026-12-23")], [DUYET_2])
		(loi,) = self._error_log()
		self.assertIn(NGUOI_DUYET, loi.error)
		self.assertNotIn(DUYET_2, loi.error)

	def test_nguoi_duyet_khong_co_email(self):
		self._chua_phan_loai()
		dat_nguoi_duyet(NGUOI_DUYET, DUYET_2)
		frappe.db.set_value("User", NGUOI_DUYET, "email", "")
		self.assertEqual([t[0] for t in self._chay("2026-12-23")], [DUYET_2])
		(loi,) = self._error_log()
		self.assertIn(NGUOI_DUYET, loi.error)

	def test_administrator_trong_danh_sach(self):
		"""Được giao duyệt thì nhận thư như người khác, ở địa chỉ của tài khoản."""
		self._chua_phan_loai()
		frappe.db.set_value("User", "Administrator", "email", "tbyt-thn-admin@example.com")
		dat_nguoi_duyet("Administrator")
		self.assertEqual([t[0] for t in self._chay("2026-12-23")], ["tbyt-thn-admin@example.com"])
		self.assertEqual(self._error_log(), [])


class TestNhacYeuCau(NenThuHangNgay):
	def test_nhac_yeu_cau_qua_han(self):
		"""TC-27: hạn 28/12 thì hết ngày 28 mới là quá hạn."""
		ten = self._yeu_cau("2026-12-28", nguoi_phu_trach=PHU_TRACH)
		self.assertEqual(self._chay("2026-12-28"), [])
		((nguoi, tieu_de, html),) = self._chay("2026-12-29")
		self.assertEqual(nguoi, PHU_TRACH)
		self.assertEqual(tieu_de, "[SLH-TBYT] Yêu cầu NCC quá hạn phản hồi ngày 29/12/2026: 1 yêu cầu")
		for chu in (ten, "21/12/2026", "28/12/2026", frappe.utils.get_url_to_list(YC)):
			self.assertIn(chu, html)
		self.assertIn(
			frappe.utils.escape_html(frappe.db.get_value("Supplier", self.ncc, "supplier_name")), html
		)

	def test_so_luu_hanh_va_nhom_hang(self):
		co_so, chua_co = self._yeu_cau(), self._yeu_cau()
		ma = frappe.db.get_value(YC, chua_co, "mat_hang")
		frappe.db.set_value("Item", ma, "so_luu_hanh", None)
		((_, _td, html),) = self._chay("2026-12-29")
		so = frappe.db.get_value("TBYT Marketing Authorization", self.so, "so_luu_hanh")
		self.assertIn(so, self._dong_bang(html, co_so))
		self.assertIn("_Test Nhom Thuong", self._dong_bang(html, co_so))
		self.assertIn("—", self._dong_bang(html, chua_co))

	def test_bi_cat_thi_link_loc_san(self):
		self._yeu_cau()
		self._yeu_cau()
		with patch.object(thu_hang_ngay, "SO_DONG_TOI_DA", 1):
			((_, _td, html),) = self._chay("2026-12-29")
		self.assertIn("Còn 1 dòng nữa", html)
		(link,) = re.findall(r'href="([^"]*tbyt-supplier-request[^"]*)"', html)
		loc = parse_qs(urlsplit(unescape(link)).query)
		self.assertEqual(loc, {"trang_thai": [YC_DA_GUI], "han_phan_hoi": ['["<", "2026-12-29"]']})

	def test_chi_yeu_cau_dang_cho_ncc(self):
		self._yeu_cau("2026-12-21", trang_thai=YC_DA_PHAN_HOI)
		self.assertEqual(self._chay("2026-12-29"), [])

	def test_moi_nguoi_mot_thu(self):
		"""Phụ trách, trống thì người tạo mặt hàng, không nữa thì người mặc định."""
		a = self._yeu_cau(nguoi_phu_trach=PHU_TRACH, nguoi_tao=NGUOI_TAO)
		b = self._yeu_cau(nguoi_phu_trach=PHU_TRACH)
		c = self._yeu_cau(nguoi_tao=NGUOI_TAO)
		d = self._yeu_cau()  # mặt hàng do Administrator tạo: không phải một người
		cac_thu = {nguoi: html for nguoi, _, html in self._chay("2026-12-29")}
		self.assertEqual(set(cac_thu), {PHU_TRACH, NGUOI_TAO, MAC_DINH})
		co = {nguoi: {ten for ten in (a, b, c, d) if ten in html} for nguoi, html in cac_thu.items()}
		self.assertEqual(co, {PHU_TRACH: {a, b}, NGUOI_TAO: {c}, MAC_DINH: {d}})

	def test_nguoi_phu_trach_da_nghi(self):
		self._yeu_cau(nguoi_phu_trach=PHU_TRACH, nguoi_tao=NGUOI_TAO)
		frappe.db.set_value("User", PHU_TRACH, "enabled", 0)
		self.assertEqual([t[0] for t in self._chay("2026-12-29")], [NGUOI_TAO])
		self.assertIn(PHU_TRACH, self._error_log()[0].error)

	def test_khong_con_ai_nhan(self):
		ten = self._yeu_cau()
		self._dat("nguoi_nhan_mac_dinh", None)
		self.assertEqual(self._chay("2026-12-29"), [])
		self.assertIn(ten, self._error_log()[0].error)


class TestLich(NenThuHangNgay):
	def test_noi_vao_khoa_cron_co_san(self):
		viec = hooks.scheduler_events["cron"]["0 8 * * *"]
		self.assertIn("miyano_erp.tbyt.thu_hang_ngay.gui_hang_ngay", viec)
		self.assertIn("miyano_erp.miyano_debt_reconciliation.tasks.send_due_reminders", viec)
