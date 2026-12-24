# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Xuất hồ sơ truy vết theo mặt hàng, theo đơn bán (FR-21, TC-57)."""

import hashlib
import io
import os
import unicodedata
import zipfile
from unittest.mock import patch

import frappe
from frappe.core.doctype.file.utils import find_file_by_url
from frappe.permissions import add_user_permission
from frappe.utils import add_days, now_datetime, today
from pypdf import PdfReader

from miyano_erp.tbyt import co_mua_ban, core_patches, xuat_ho_so
from miyano_erp.tbyt.constants import KL_KHOP, KL_MOT_PHAN, TT_KHONG_PHAI
from miyano_erp.tbyt.tests.pdf_mau import minimal_pdf_bytes
from miyano_erp.tbyt.tests.test_doi_chieu import (
	NGUOI_DUYET,
	NenDoiChieu,
	bat_co_tay,
	ket_qua_dat,
	tao_mat_hang,
)
from miyano_erp.tbyt.tests.test_expiry import make_regulatory_document
from miyano_erp.tbyt.tests.tien_ich import dat_nguoi_duyet, dat_trang_thai, tao_nguoi, tat_kiem_soat

CONG_TY = "Miyano"
BAN_HANG = "tbyt-ban-hang-xuat@example.com"
KHO = "tbyt-kho-xuat@example.com"
BANG_BAM = "SHA256SUMS.txt"


def tao_tep(ten, noi_dung=None, **truong):
	return frappe.get_doc(
		{
			"doctype": "File",
			"file_name": ten,
			"is_private": 1,
			"content": noi_dung or f"noi dung {frappe.generate_hash()}".encode(),
			**truong,
		}
	).insert(ignore_permissions=True)


def chu_trong_pdf(pdf):
	"""Chữ trong PDF, bỏ khoảng trắng: ô hẹp thì mã dài bị ngắt giữa chừng."""
	chu = "".join(trang.extract_text() for trang in PdfReader(io.BytesIO(pdf)).pages)
	return "".join(unicodedata.normalize("NFC", chu).split())


class TestXuatHoSo(NenDoiChieu):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		core_patches.apply()

	def setUp(self):
		super().setUp()
		# Bỏ cả gói ZIP của bài này: `xoa_file_cu` xét mọi gói đang có.
		self.addCleanup(frappe.db.rollback)
		self.addCleanup(frappe.clear_messages)
		cam_commit = patch.object(frappe.db, "commit", side_effect=AssertionError("test không được commit"))
		cam_commit.start()
		self.addCleanup(cam_commit.stop)
		tao_nguoi(BAN_HANG, "Sales User")
		tao_nguoi(KHO, "Stock User")

	def _don_ban(self, *hang):
		khach = frappe.new_doc("Customer")
		khach.customer_name = f"_Test TBYT XHS {self.suffix}"
		khach.customer_group = frappe.db.get_value("Customer Group", {"is_group": 0})
		khach.insert(ignore_permissions=True)
		don = frappe.new_doc("Sales Order")
		don.update(
			{
				"company": CONG_TY,
				"currency": "VND",
				"customer": khach.name,
				"transaction_date": today(),
				"delivery_date": today(),
			}
		)
		for ma in hang:
			don.append("items", {"item_code": ma, "qty": 1, "rate": 1000, "delivery_date": today()})
		return don.insert(ignore_permissions=True).name

	def _mo(self, noi_dung):
		goi = zipfile.ZipFile(io.BytesIO(noi_dung))
		self.assertIsNone(goi.testzip())
		return goi

	def _kiem_bam(self, goi):
		"""Tính lại mã băm mọi tệp trong ZIP, trả các dòng ghi chú (tệp thiếu, liên kết)."""
		dong = goi.read(BANG_BAM).decode().splitlines()
		ghi_chu = [d for d in dong if d.startswith("#")]
		bam = dict(reversed(d.split("  ", 1)) for d in dong if not d.startswith("#"))
		self.assertEqual(
			bam,
			{ten: hashlib.sha256(goi.read(ten)).hexdigest() for ten in goi.namelist() if ten != BANG_BAM},
		)
		return ghi_chu

	def _tep_da_xuat(self, user):
		return frappe.get_all(
			"File",
			{"attached_to_field": xuat_ho_so.DAU_TRUONG, "owner": user},
			["name", "file_url", "is_private", "attached_to_doctype", "attached_to_name"],
		)

	def _thong_bao(self, user):
		return frappe.get_all(
			"Notification Log",
			{"for_user": user},
			["subject", "link", "document_type", "document_name"],
			order_by="creation desc",
		)

	# --- Nội dung gói ---

	def test_giay_da_nop_khi_dieu_kien_sai_van_vao_goi(self):
		ma = self._du_dieu_kien()
		frappe.db.set_value("TBYT Marketing Authorization", self.so, "hang_nhap_khau", 0)
		tep = tao_tep("giay phep nhap khau.pdf", minimal_pdf_bytes())
		make_regulatory_document(
			"giay_phep_nhap_khau", "TBYT Marketing Authorization", self.so, file=tep.file_url
		)

		goi = self._mo(xuat_ho_so.dong_goi([ma]))

		# Tệp đính vào chứng từ được đặt lại tên theo mã loại.
		self.assertTrue([t for t in goi.namelist() if t.startswith(f"{ma}/GPNK_")], goi.namelist())

	def test_theo_mat_hang(self):
		ma = self._du_dieu_kien()
		tep = [tao_tep(f"giấy số {i}.pdf", minimal_pdf_bytes() + b"%" * i) for i in (1, 2)]
		ket_qua_dat(ma, KL_KHOP, ma_ho_so="HS-LAN-1", tep=tep[0].file_url)
		ket_qua_dat(ma, KL_MOT_PHAN, ma_ho_so="HS-LAN-2", tep=tep[1].file_url)

		goi = self._mo(xuat_ho_so.dong_goi([ma, ma]))
		self.assertCountEqual(
			goi.namelist(),
			[f"{ma}/tom_tat.pdf", f"{ma}/giay-so-1.pdf", f"{ma}/giay-so-2.pdf", BANG_BAM],
		)
		self.assertEqual(self._kiem_bam(goi), [])
		self.assertEqual(goi.read(f"{ma}/giay-so-2.pdf"), minimal_pdf_bytes() + b"%%")
		chu = chu_trong_pdf(goi.read(f"{ma}/tom_tat.pdf"))
		for can_co in (
			ma,
			"HS-LAN-1",
			"HS-LAN-2",
			"Lịch sử tra VIMDA",
			"T06",
			f"_TEST-SLH-DC-{self.suffix}-1",
		):
			self.assertIn("".join(can_co.split()), chu)

	def test_theo_don_ban(self):
		hang = [self._du_dieu_kien() for _i in range(3)]
		khong_phai = tao_mat_hang()
		frappe.db.set_value("Item", khong_phai, "la_thiet_bi_y_te", 0)
		dat_trang_thai(khong_phai, TT_KHONG_PHAI)
		frappe.db.set_value("Item", khong_phai, {"is_sales_item": 1, "tbyt_dung_de_ban": 1})
		tep = tao_tep(
			"cbmb.pdf", minimal_pdf_bytes(), attached_to_doctype="Company", attached_to_name=CONG_TY
		)
		frappe.db.set_value("Company", CONG_TY, {"tbyt_so_cbmb": "CBMB-XHS-1", "tbyt_tep_cbmb": tep.file_url})
		don = self._don_ban(*hang, khong_phai, hang[0])

		self.assertEqual(xuat_ho_so.pham_vi("Sales Order", don), (hang, CONG_TY))
		goi = self._mo(xuat_ho_so.dong_goi(hang, company=CONG_TY))
		self._kiem_bam(goi)
		self.assertEqual({ten.split("/")[0] for ten in goi.namelist()}, {*hang, "Miyano", BANG_BAM})
		self.assertIn("CBMB-XHS-1", goi.read("Miyano/so_cbmb.txt").decode())
		self.assertIn("Miyano/cbmb.pdf", goi.namelist())

	def test_don_khong_co_hang_tbyt(self):
		khong_phai = tao_mat_hang()
		frappe.db.set_value("Item", khong_phai, {"la_thiet_bi_y_te": 0, "tbyt_dung_de_ban": 1})
		dat_trang_thai(khong_phai, TT_KHONG_PHAI)
		co_mua_ban.ghi_co(khong_phai)
		with patch("frappe.enqueue") as enqueue:
			self.assertRaises(
				frappe.ValidationError, xuat_ho_so.xuat, "Sales Order", self._don_ban(khong_phai)
			)
		enqueue.assert_not_called()

	def test_tep_goc_mat(self):
		ma = self._du_dieu_kien()
		mat, link = tao_tep("mat.pdf", minimal_pdf_bytes() + b"%mat"), "http://127.0.0.1:9/ngoai.pdf"
		ket_qua_dat(ma, tep=mat.file_url)
		ket_qua_dat(ma, tep=link)
		# Đường dẫn không có bản ghi File nào của lần tra này: không được đọc.
		cua_nguoi_khac = tao_tep("bang-luong.txt")
		lan_tra = ket_qua_dat(ma)
		frappe.db.set_value("TBYT VIMDA Check", lan_tra, "tep", cua_nguoi_khac.file_url)
		os.remove(mat.get_full_path())

		with patch("requests.sessions.Session.request", side_effect=AssertionError("không được gọi mạng")):
			goi = self._mo(xuat_ho_so.dong_goi([ma]))
		self.assertCountEqual(goi.namelist(), [f"{ma}/tom_tat.pdf", BANG_BAM])
		ghi_chu = "\n".join(self._kiem_bam(goi))
		for can_co in ("mat.pdf", link, "bang-luong"):
			self.assertIn(can_co, ghi_chu)

	def test_chung_tu_phap_ly(self):
		ma = self._du_dieu_kien()
		tep = tao_tep("hdsd.pdf", minimal_pdf_bytes() + b"%hdsd")
		make_regulatory_document(
			"hdsd_tieng_viet", "TBYT Marketing Authorization", self.so, so_hieu="HD-1", file=tep.file_url
		)
		goi = self._mo(xuat_ho_so.dong_goi([ma]))
		self.assertTrue([ten for ten in goi.namelist() if "/HDSD__HD-1__" in ten], goi.namelist())

	def test_khong_co_ghi_chu_noi_bo(self):
		"""Người duyệt ghi chú, chứng từ cờ tay và NCC không ra khỏi công ty theo gói này."""
		ma = tao_mat_hang(self.so)
		self._duyet(ket_qua_dat(ma), ly_do="GHICHUNOIBO")
		bat_co_tay(ma)  # lý do "Tồn cũ"
		ncc = frappe.get_doc({"doctype": "Supplier", "supplier_name": f"NCCBIMAT{self.suffix}"}).insert()
		frappe.db.set_value("TBYT Marketing Authorization", self.so, "ncc_cung_cap", ncc.name)
		chu = chu_trong_pdf(self._mo(xuat_ho_so.dong_goi([ma])).read(f"{ma}/tom_tat.pdf"))
		self.assertIn("Cờtay", chu)
		for cam in ("GHICHUNOIBO", "Tồncũ", "NCCBIMAT"):
			self.assertNotIn(cam, chu)

	def test_du_lieu_duoc_escape(self):
		ma = self._du_dieu_kien()
		doc_hai = '<img src="http://127.0.0.1:9/x.png"><script>1</script>{{ 7*7 }}'
		frappe.db.set_value("Item", ma, "item_name", doc_hai)
		with patch.object(xuat_ho_so, "get_pdf", return_value=b"") as get_pdf:
			xuat_ho_so.dong_goi([ma])
		html = get_pdf.call_args.args[0]
		for cam in ("<img", "<script"):
			self.assertNotIn(cam, html)
		self.assertIn("&lt;img", html)
		self.assertIn("{{ 7*7 }}", html)

	def test_ten_trong_goi(self):
		goi = xuat_ho_so.Goi()
		self.addCleanup(goi.close)
		ten = [
			goi.dat_ten("", "Miyano"),
			goi.dat_ten("A", "../../etc/passwd"),
			goi.dat_ten("A", ".."),
			goi.dat_ten("A", "Hồ sơ Đỏ.PDF"),
			goi.dat_ten("A", "ho so do.pdf"),
			goi.dat_ten("A", "..\\x.pdf"),
		]
		self.assertEqual(
			ten,
			["Miyano-2", "A/etc-passwd", "A/tep", "A/Ho-so-Do.PDF", "A/ho-so-do-2.pdf", "A/x.pdf"],
		)
		for dai in ("a" * 300 + ".pdf", "数" * 300 + ".pdf", "a." + "b" * 300):
			ten_dai = goi.dat_ten("A", dai)
			self.assertLessEqual(len(ten_dai.encode()), 130)
		self.assertTrue(goi.dat_ten("A", "c" * 300 + ".pdf").endswith(".pdf"))

	def test_qua_lon(self):
		ma = self._du_dieu_kien()
		ket_qua_dat(ma, tep=tao_tep("lon.txt", b"x" * 2048).file_url)
		with patch.object(xuat_ho_so, "TONG_TOI_DA", 1024), patch.object(xuat_ho_so, "get_pdf") as get_pdf:
			self.assertRaises(frappe.ValidationError, xuat_ho_so.dong_goi, [ma])
		get_pdf.assert_not_called()

	# --- Quyền, tác vụ ---

	def test_quyen(self):
		ma = self._du_dieu_kien()
		don = self._don_ban(ma)
		with patch("frappe.enqueue") as enqueue:
			for user, duoc in ((KHO, False), (BAN_HANG, True), (NGUOI_DUYET, True)):
				for doctype, ten in (("Item", ma), ("Sales Order", don)):
					with self.subTest(user=user, doctype=doctype), self.set_user(user):
						if duoc:
							self.assertTrue(xuat_ho_so.xuat(doctype, ten))
						else:
							self.assertRaises(frappe.PermissionError, xuat_ho_so.xuat, doctype, ten)
							# Tác vụ nền tự kiểm lại, không tin người gọi nó.
							self.assertRaises(frappe.PermissionError, xuat_ho_so.kiem_quyen, doctype, ten)
			self.assertEqual(enqueue.call_count, 4)

			with self.set_user(BAN_HANG):
				self.assertRaises(frappe.ValidationError, xuat_ho_so.xuat, "Supplier", ma)
				self.assertRaises(frappe.DoesNotExistError, xuat_ho_so.xuat, "Item", "KHONG-CO")

	def test_ban_hang_khong_doc_duoc_chung_tu(self):
		"""Có vai trò bán hàng nhưng User Permission chỉ cho xem mặt hàng khác."""
		ma, duoc_xem = self._du_dieu_kien(), self._du_dieu_kien()
		self.addCleanup(frappe.clear_cache, user=BAN_HANG)
		add_user_permission("Item", duoc_xem, BAN_HANG)
		with patch("frappe.enqueue") as enqueue, self.set_user(BAN_HANG):
			self.assertRaises(frappe.PermissionError, xuat_ho_so.xuat, "Item", ma)
			xuat_ho_so.xuat("Item", duoc_xem)
		enqueue.assert_called_once()

	def test_chi_nhan_post(self):
		self.assertEqual(list(frappe.allowed_http_methods_for_whitelisted_func[xuat_ho_so.xuat]), ["POST"])

	def test_bam_nhieu_lan_mot_tac_vu(self):
		ma = self._du_dieu_kien()
		with patch("frappe.enqueue") as enqueue:
			tac_vu = {xuat_ho_so.xuat("Item", ma) for _i in range(3)}
			with self.set_user(BAN_HANG):
				tac_vu_khac = xuat_ho_so.xuat("Item", ma)
		self.assertEqual(len(tac_vu), 1)
		self.assertNotIn(tac_vu_khac, tac_vu)
		for goi in enqueue.call_args_list:
			self.assertTrue(goi.kwargs["deduplicate"])
			self.assertIn(goi.kwargs["job_id"], {*tac_vu, tac_vu_khac})

	def test_tac_vu_luu_tep_va_bao(self):
		ma = self._du_dieu_kien()
		with self.set_user(BAN_HANG), patch("frappe.core.api.file.get_max_file_size", return_value=10):
			xuat_ho_so.tao_zip("Item", ma)
		[tep] = self._tep_da_xuat(BAN_HANG)
		self.assertEqual((tep.is_private, tep.attached_to_doctype, tep.attached_to_name), (1, None, None))
		thong_bao = self._thong_bao(BAN_HANG)[0]
		self.assertEqual(thong_bao.link, f"{tep.file_url}?fid={tep.name}")
		self.assertIn(ma, thong_bao.subject)
		self.assertEqual((thong_bao.document_type, thong_bao.document_name), ("Item", ma))
		with open(frappe.get_doc("File", tep.name).get_full_path(), "rb") as f:
			self._kiem_bam(self._mo(f.read()))

	def test_chi_nguoi_bam_tai_duoc(self):
		"""Đọc được mặt hàng thì chưa đủ: Thủ kho, và cả người bán hàng khác, không tải được gói."""
		ma = self._du_dieu_kien()
		khac = tao_nguoi("tbyt-ban-hang-khac@example.com", "Sales User")
		with self.set_user(BAN_HANG):
			xuat_ho_so.tao_zip("Item", ma)
		[tep] = self._tep_da_xuat(BAN_HANG)
		for user, duoc in ((KHO, False), (khac, False), (BAN_HANG, True)):
			with self.subTest(user=user), self.set_user(user):
				self.assertTrue(frappe.has_permission("Item", "read", ma))
				self.assertEqual(bool(find_file_by_url(tep.file_url, name=tep.name)), duoc)

	def test_amend_don_da_xuat(self):
		"""Gói lớn hơn giới hạn tải lên không chặn Amend, và không có bản chép nào."""
		don = frappe.get_doc("Sales Order", self._don_ban(self._du_dieu_kien()))
		don.submit()
		xuat_ho_so.tao_zip("Sales Order", don.name)
		don.cancel()
		moi = frappe.copy_doc(don)
		moi.update({"docstatus": 0, "amended_from": don.name})
		with patch("frappe.core.api.file.get_max_file_size", return_value=10):
			moi.insert()
		self.assertEqual(
			frappe.get_all("File", {"attached_to_doctype": "Sales Order", "attached_to_name": moi.name}), []
		)

	def test_ai_thay_nut(self):
		for user, duoc in ((KHO, False), (BAN_HANG, True), (NGUOI_DUYET, True)):
			with self.subTest(user=user), self.set_user(user):
				self.assertEqual(xuat_ho_so.duoc_xuat(), duoc)
		dat_nguoi_duyet()  # còn vai trò Item Manager nhưng không có tên trong danh sách
		with self.set_user(NGUOI_DUYET):
			self.assertFalse(xuat_ho_so.duoc_xuat())
		tat_kiem_soat()
		with self.set_user(BAN_HANG):
			self.assertFalse(xuat_ho_so.duoc_xuat())

	def test_tac_vu_hong_thi_bao(self):
		ma = self._du_dieu_kien()
		with (
			patch.object(frappe.db, "rollback"),
			patch.object(xuat_ho_so, "get_pdf", side_effect=RuntimeError("wkhtmltopdf bí mật")),
			self.set_user(BAN_HANG),
		):
			xuat_ho_so.tao_zip("Item", ma)
		self.assertEqual(self._tep_da_xuat(BAN_HANG), [])
		thong_bao = self._thong_bao(BAN_HANG)[0]
		self.assertIn(ma, thong_bao.subject)
		self.assertNotIn("bí mật", thong_bao.subject)
		self.assertFalse(thong_bao.link)

	# --- Xoá sau 7 ngày ---

	def _zip_da_xuat(self, ma, so_ngay):
		ten = xuat_ho_so.luu_zip(ma, xuat_ho_so.dong_goi([ma])).name
		self._lui_ngay(ten, so_ngay)
		return ten

	def _lui_ngay(self, ten, so_ngay):
		frappe.db.set_value(
			"File", ten, "creation", add_days(now_datetime(), -so_ngay), update_modified=False
		)

	def test_xoa_sau_7_ngay(self):
		ma = self._du_dieu_kien()
		with patch.object(xuat_ho_so, "get_pdf", side_effect=lambda *a, **k: frappe.generate_hash().encode()):
			cu, moi = self._zip_da_xuat(ma, 8), self._zip_da_xuat(ma, 6)
		cung_ten = frappe.db.get_value("File", cu, "file_name")
		goi_that = frappe.get_doc("File", moi).get_content()
		kem = {"attached_to_doctype": "Item", "attached_to_name": ma}
		nguoi_dung = [
			tao_tep(cung_ten, b"PK zip cua nguoi dung", **kem).name,
			# Trùng cả dấu ở trường nhưng không phải gói của tính năng này.
			tao_tep("cua-toi.zip", b"khong phai zip", attached_to_field=xuat_ho_so.DAU_TRUONG).name,
			# Gói thật người dùng đã đính vào chứng từ của mình.
			tao_tep("da-dinh.zip", goi_that, **kem).name,
		]
		for ten in nguoi_dung:
			self._lui_ngay(ten, 30)

		self.assertEqual(xuat_ho_so.xoa_file_cu(), 1)
		con = set(frappe.get_all("File", {"name": ["in", [cu, moi, *nguoi_dung]]}, pluck="name"))
		self.assertEqual(con, {moi, *nguoi_dung})
		# Tệp trên đĩa đã mất: bản ghi trỏ vào chỗ trống cũng dọn.
		os.remove(frappe.get_doc("File", moi).get_full_path())
		mat_ten_la = tao_tep("ten-la.zip", b"PK", attached_to_field=xuat_ho_so.DAU_TRUONG)
		os.remove(mat_ten_la.get_full_path())
		self.assertEqual(xuat_ho_so.xoa_file_cu(add_days(today(), 3)), 1)
		self.assertTrue(frappe.db.exists("File", mat_ten_la.name))

	def test_mot_tep_hong_khong_dung_viec_xoa(self):
		ma = self._du_dieu_kien()
		with patch.object(xuat_ho_so, "get_pdf", side_effect=lambda *a, **k: frappe.generate_hash().encode()):
			hong, tot = self._zip_da_xuat(ma, 9), self._zip_da_xuat(ma, 8)
		xoa_that = frappe.delete_doc

		def xoa(doctype, name, **doi_so):
			if name == hong:
				raise RuntimeError("hỏng")
			return xoa_that(doctype, name, **doi_so)

		with patch("frappe.delete_doc", xoa):
			self.assertEqual(xuat_ho_so.xoa_file_cu(), 1)
		self.assertTrue(frappe.db.exists("File", hong))
		self.assertFalse(frappe.db.exists("File", tot))

	def test_tac_vu_dem_goi_xoa(self):
		"""Xoá chạy ở tác vụ riêng, sau commit: hỏng cũng không mất phần tính lại cờ mua bán."""
		with patch("frappe.enqueue") as enqueue:
			co_mua_ban.tac_vu_hang_dem()
		enqueue.assert_called_once()
		self.assertIs(frappe.get_attr(enqueue.call_args.args[0]), xuat_ho_so.xoa_file_cu)
		self.assertTrue(enqueue.call_args.kwargs["enqueue_after_commit"])
		with patch("frappe.enqueue", side_effect=RuntimeError("redis hỏng")):
			co_mua_ban.tac_vu_hang_dem()
