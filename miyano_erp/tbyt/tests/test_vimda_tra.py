# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""VIMDA: tra một số, lượt chạy, thu hồi, chỉ thêm. Dùng một "VIMDA giả" dựng từ trang/tệp giả lập, không gọi
VIMDA thật. Ca nghiệm thu: TC-12, TC-13, TC-14, TC-15, TC-16, TC-22 (phần crawl), TC-30 (phần crawl)."""

import json
from contextlib import contextmanager
from datetime import datetime, timedelta
from unittest.mock import patch

import frappe

try:  # Frappe 16: lớp mới, không dựng sẵn bản ghi thử cho toàn app
	from frappe.tests import IntegrationTestCase as FrappeTestCase
except ImportError:  # Frappe 15
	from frappe.tests.utils import FrappeTestCase

from miyano_erp.tbyt.doctype.tbyt_marketing_authorization.test_tbyt_marketing_authorization import (
	make_authorization,
)
from miyano_erp.tbyt.tests import vimda_mau as M
from miyano_erp.tbyt.tests.test_item_fields import make_item
from miyano_erp.tbyt.vimda import client as C
from miyano_erp.tbyt.vimda import luot, thu_hoi, tra

MAU = "990000001/PCBB-HN"


class VimdaGia:
	"""Thế giới VIMDA giả: hồ sơ theo số, lịch sử, chi tiết, tệp, văn bản thu hồi."""

	def __init__(self):
		self.ho_so = []  # dict cho trang danh sách + "ban", "chi_tiet"
		self.tep = {}  # fileId -> bytes
		self.thu_hoi = []  # (ma_ho_so, ngay, dn)
		self.ep = {}  # (loại trang) -> (mã, nội dung) để ép lỗi
		self.dem = {}
		self.them(MAU, "MAU-1", "9001", "9101", "B", ban=[("Cấp mới", 0, "PTN_HOSO_MAU.pdf", 99001)])

	def them(
		self,
		so,
		ma_ho_so,
		ho_so_id,
		van_ban_id,
		loai,
		ban,
		phu_luc=None,
		kem_theo=(),
		trang_thai="Còn hiệu lực",
		ma_sp="Theo phụ lục",
	):
		"""ban: [(lần_txt, lần_số, tên tệp kết quả, fileId)] theo thứ tự. phu_luc: (tên, fileId, bytes)."""
		for _l, _n, ten, fid in ban:
			self.tep.setdefault(
				fid,
				M.pdf_bang(
					[["1", "May thu", "MT-1", "MT-1-A", "", "Nha may", "Dia chi", "VN"]],
					tieu_de=f"KET QUA {so} {ten}",
				),
			)
		pl_url = ""
		if phu_luc:
			pl_url = M.url_tep(phu_luc[0], phu_luc[1])
			self.tep[phu_luc[1]] = phu_luc[2]
		kt = []
		for i, (nhan, ten, nd) in enumerate(kem_theo):
			fid = int(ho_so_id) * 100 + i
			self.tep[fid] = nd
			kt.append((nhan, ten, M.url_tep(f"upload_{fid}.pdf", fid)))
		self.ho_so.append(
			{
				"ma_ho_so": ma_ho_so,
				"so": so,
				"ho_so_id": ho_so_id,
				"van_ban_id": van_ban_id,
				"trang_thai": trang_thai,
				"tep": M.url_tep(ban[0][2], ban[0][3]),
				"da_cap_nhat": len(ban) > 1,
				"ten": f"TB {so}",
				"ban": ban,
				"loai": loai,
				"pl_url": pl_url,
				"kem_theo": kt,
				"ma_sp": ma_sp,
			}
		)

	def _ep(self, loai):
		if loai in self.ep:
			return self.ep[loai]
		return None

	def __call__(self, url):
		q = M.tham_so(url)
		path = url.split("?")[0]
		if "/documents/" in path:
			self.dem["tep"] = self.dem.get("tep", 0) + 1
			fid = int(q.get("fileId", 0))
			if (e := self._ep("tep")) is not None:
				return e
			if fid not in self.tep:
				return (404, b"", "text/html")
			return (200, self.tep[fid], "application/pdf")
		if "van-ban-thu-hoi" in path:
			self.dem["thu_hoi"] = self.dem.get("thu_hoi", 0) + 1
			if (e := self._ep("thu_hoi")) is not None:
				return e
			kw = q.get("keyword", "")
			dong = [d for d in self.thu_hoi if not kw or d[0] == kw]
			return (200, M.trang_thu_hoi(dong, f"Hiển thị {len(dong)} kết quả."), "text/html")
		jsp = q.get("jspPage", "")
		if "lichsu.jsp" in jsp:
			self.dem["lich_su"] = self.dem.get("lich_su", 0) + 1
			h = next(h for h in self.ho_so if h["van_ban_id"] == q["vanBanId"])
			return (
				200,
				M.trang_lich_su(
					h["so"],
					h["ma_ho_so"],
					[(l, h["ho_so_id"], h["van_ban_id"], n, M.url_tep(t, f)) for l, n, t, f in h["ban"]],
				),
				"text/html",
			)
		if "xemhoso" in jsp:
			self.dem["chi_tiet"] = self.dem.get("chi_tiet", 0) + 1
			if (e := self._ep("chi_tiet")) is not None:
				return e
			h = next(h for h in self.ho_so if h["ho_so_id"] == q["hoSoId"])
			lan = int(q.get("lanCapNhat", h["ban"][-1][1] if len(h["ban"]) == 1 else 0))
			kq = [
				("Thông tin công bố" if n == 0 else "Thông tin công bố cập nhật", M.url_tep(t, f))
				for _l, n, t, f in h["ban"]
				if n <= lan
			]
			return (
				200,
				M.trang_chi_tiet(
					h["loai"],
					phu_luc_url=h["pl_url"],
					ket_qua=kq,
					kem_theo=h["kem_theo"],
					chung_loai="Theo phụ lục" if h["pl_url"] else "MT-1",
					ma_sp=h["ma_sp"] if h["pl_url"] else "MT-1-A",
				),
				"text/html",
			)
		self.dem["tim"] = self.dem.get("tim", 0) + 1
		if (e := self._ep("tim")) is not None:
			return e
		kw = q.get("keyword", "")
		dong = [h for h in self.ho_so if h["so"].startswith(kw) or h["so"] == kw or h["ma_ho_so"] == kw]
		return (200, M.trang_danh_sach(dong), "text/html")


def _client(vg):
	gio = M.GioGia()
	return C.VimdaClient(nhip=C.NhipCucBo(2, ngu=gio.ngu, gio=gio.gio), phien=M.PhienGia(vg), ngu=gio.ngu)


def _rollback_chi_savepoint(save_point=None, chain=False, _goc=None):
	if save_point:
		return _goc(save_point=save_point)


@contextmanager
def khong_commit():
	"""Mã công cụ commit sau từng số; trong test giữ mọi thứ trong một giao dịch để FrappeTestCase rollback được
	(bản ghi chỉ thêm không xóa được)."""
	goc = frappe.db.rollback
	with (
		patch.object(frappe.db, "commit", lambda *a, **k: None),
		patch.object(
			frappe.db,
			"rollback",
			lambda save_point=None, chain=False: _rollback_chi_savepoint(save_point, chain, goc),
		),
	):
		yield


class VimdaTestCase(FrappeTestCase):
	def setUp(self):
		# mỗi test một savepoint: dữ liệu (kể cả bản ghi chỉ thêm) không lan sang test sau
		frappe.db.savepoint("vimda_test")
		self.addCleanup(
			lambda: (
				frappe.db.sql("rollback to savepoint vimda_test"),
				frappe.clear_document_cache("TBYT VIMDA Settings", "TBYT VIMDA Settings"),
			)
		)
		self.cm = khong_commit()
		self.cm.__enter__()
		self.addCleanup(self.cm.__exit__, None, None, None)
		# Error Log thoát khỏi rollback của test (23/12 để lại 2 bản ghi trên miyano2): chỉ ghi nhận, không ghi CSDL
		self.loi = []
		p_loi = patch.object(
			frappe, "log_error", lambda title=None, message=None, **k: self.loi.append(title)
		)
		p_loi.start()
		self.addCleanup(p_loi.stop)
		# lượt thật vừa chạy trên site (trong 1 giờ) không được làm test bỏ qua kiểm tra đầu lượt
		goc = luot._kiem_dau_dat_gan
		moc = frappe.utils.now_datetime() - timedelta(seconds=1)
		p = patch.object(luot, "_kiem_dau_dat_gan", lambda bo_qua: goc(bo_qua, khong_truoc=moc))
		p.start()
		self.addCleanup(p.stop)
		frappe.clear_document_cache("TBYT VIMDA Settings", "TBYT VIMDA Settings")
		s = frappe.get_single("TBYT VIMDA Settings")
		s.set("so_mau", [{"so": MAU, "ma_ho_so": "MAU-1", "ho_so_id": "9001", "loai_tbyt": "B"}])
		s.dung_claude = 0
		s.da_quet_toan_bo = 1
		s.ngay_quet_gan_nhat = "2026-12-20"
		s.save(ignore_permissions=True)
		frappe.cache().delete(frappe.cache().make_key(luot.KHOA))
		self.vg = VimdaGia()
		self.vg.thu_hoi.append(("KHAC-0", "20/12/2026", "CÔNG TY KHÁC"))

	def ma(self, so, phan_loai="B", item=True):
		a = make_authorization(
			so_luu_hanh=so,
			phan_loai=phan_loai,
			loai_hinh="Số đăng ký lưu hành" if phan_loai in "CD" else "Số công bố tiêu chuẩn",
		)
		if item:
			make_item(f"_TEST-VIMDA-{frappe.generate_hash(length=8)}", la_thiet_bi_y_te=1, so_luu_hanh=a.name)
		return a.name

	def check(self, ten):
		return frappe.get_doc("TBYT VIMDA Check", ten)


class TestTraMotSo(VimdaTestCase):
	def test_TC12_chon_dung_ho_so_HN(self):
		for i, so in enumerate(
			["269990001/PCBA-HCM", "269990001/PCBA-HN", "269990001/PCBB-HCM", "269990001/PCBB-HN"]
		):
			self.vg.them(
				so,
				f"H-{i}",
				str(100 + i),
				str(200 + i),
				"B",
				ban=[("Cấp mới", 0, f"PTN_HOSO_{i}.pdf", 1000 + i)],
			)
		ma = self.ma("269990001/PCBB-HN")
		c = self.check(tra.tra_mot_so(_client(self.vg), ma, luot.TRA_TAY))
		self.assertEqual(c.ket_qua, tra.TIM_THAY)
		self.assertEqual((c.ma_ho_so, c.ho_so_id), ("H-3", "103"))
		self.assertEqual(c.loai_tbyt, "B")

	def test_TC13_ban_moi_nhat_va_tai_ca_ban_truoc_loai_D(self):
		self.vg.them(
			"2409990ĐKLH/BYT-HTTB",
			"19010559/ĐKLH-BYT-TB-CT",
			"113747",
			"331694",
			"D",
			ban=[
				("Cấp mới", 0, "BIENBAN_CAPSO_DKLH_1.pdf", 5001),
				("1", 1, "PTN_HOSO_1.pdf", 5002),
				("2", 2, "PTN_HOSO_2.pdf", 5003),
			],
		)
		ma = self.ma("2409990ĐKLH/BYT-HTTB", "D")
		c = self.check(tra.tra_mot_so(_client(self.vg), ma, luot.TRA_TAY))
		self.assertEqual(c.ket_qua, tra.TIM_THAY)
		self.assertEqual((c.lan_cap_nhat, c.so_ban_cap_nhat, c.loai_tbyt), ("2", 3, "D"))
		self.assertIn("lanCapNhat=2", c.url_chi_tiet)
		slh = sorted((t.lan_cap_nhat, t.file_id) for t in c.tep if t.ma_chung_tu == "SLH")
		self.assertEqual(slh, [("1", "5002"), ("2", "5003"), ("Cấp mới", "5001")])
		self.assertTrue(all(t.trang_thai_tai == "Đã tải" for t in c.tep if t.ma_chung_tu == "SLH"))

	def test_TC14_scan_bat_can_doc_file_goc(self):
		self.vg.them(
			"260000111/PCBB-HN",
			"H-S",
			"300",
			"301",
			"B",
			ban=[("Cấp mới", 0, "PTN_HOSO_S.pdf", 3001)],
			phu_luc=("PHU_LUC_S.pdf", 3002, M.pdf_scan()),
		)
		self.vg.tep[3001] = M.pdf_scan()
		c = self.check(tra.tra_mot_so(_client(self.vg), self.ma("260000111/PCBB-HN"), luot.TRA_TAY))
		self.assertEqual(c.ket_qua, tra.TIM_THAY)
		self.assertEqual(c.can_doc_file_goc, 1)
		self.assertEqual(len(c.dong_phu_luc), 0)
		self.assertTrue([t for t in c.tep if t.ma_chung_tu == "PHULUC" and t.la_scan])

	def test_phu_luc_doc_thang(self):
		pl = M.pdf_bang(
			[
				["1", "Luoi moc", "Blade 45", "CT-0414", "", "TeDan", "Sugar Land", "US"],
				["2", "Luoi moc", "Blade 50", "CT-0415", "", "TeDan", "Sugar Land", "US"],
			]
		)
		self.vg.them(
			"260000222/PCBB-HN",
			"H-P",
			"400",
			"401",
			"B",
			ban=[("Cấp mới", 0, "PTN_HOSO_P.pdf", 4001)],
			phu_luc=("PHU_LUC_P.pdf", 4002, pl),
		)
		c = self.check(tra.tra_mot_so(_client(self.vg), self.ma("260000222/PCBB-HN"), luot.TRA_TAY))
		self.assertEqual([d.ma_san_pham for d in c.dong_phu_luc], ["CT-0414", "CT-0415"])
		self.assertEqual(c.can_doc_file_goc, 0)
		self.assertIn("Chủng loại", c.vi_tri_phu_luc)

	def test_TC15_so_dang_cu_tra_lai_mot_lan(self):
		ma = self.ma("190123/2021/NK/BYT-TB-CT", "C")
		c = self.check(tra.tra_mot_so(_client(self.vg), ma, luot.TRA_TAY))
		self.assertEqual(c.ket_qua, tra.KHONG_THAY)
		self.assertEqual(c.loai_so, "CU")
		self.assertEqual(self.vg.dem["tim"], 2, "một lần theo phần số, một lần tra lại theo nguyên số")

	def test_TC16_thieu_bang_3_lan_khong_ket_luan(self):
		self.vg.ep["tim"] = (200, M.TRANG_LA, "text/html")
		ma = self.ma("260000333/PCBB-HN")
		c = self.check(tra.tra_mot_so(_client(self.vg), ma, luot.TRA_TAY))
		self.assertEqual(c.ket_qua, tra.THIEU)
		self.assertEqual(self.vg.dem["tim"], 3)
		self.assertFalse(c.ma_ho_so)
		self.assertEqual(
			frappe.db.get_value("TBYT Marketing Authorization", ma, "trang_thai"),
			"Còn hiệu lực",
			"không đổi gì trên bản ghi Số lưu hành",
		)
		# lượt đêm sau chọn lại số này
		self.assertIn(ma, luot.chon_hang_dem([ma], 30, [], datetime(2026, 12, 24, 22)))

	def test_TC22_ten_tep_sha_url(self):
		self.vg.them(
			"260000444/PCBB-HN",
			"H-T",
			"500",
			"501",
			"B",
			ban=[("Cấp mới", 0, "PTN_HOSO_T.pdf", 6001)],
			kem_theo=[
				("Giấy ủy quyền của chủ sở hữu thiết bị y tế", "LoA.pdf", M.pdf_chu(["Giay uy quyen " * 8])),
				(
					"Giấy chứng nhận đạt tiêu chuẩn quản lý chất lượng ISO 13485",
					"ISO.pdf",
					M.pdf_chu(["ISO 13485 " * 8]),
				),
				("Tài liệu lạ", "x.pdf", M.pdf_scan()),
			],
		)
		c = self.check(tra.tra_mot_so(_client(self.vg), self.ma("260000444/PCBB-HN"), luot.TRA_TAY))
		theo_ma = {t.ma_chung_tu: t for t in c.tep}
		self.assertEqual(set(theo_ma), {"CBTC", "UQCSH", "ISO13485", "KHAC"})
		import hashlib

		for ma_ct in ("CBTC", "UQCSH", "ISO13485"):
			t = theo_ma[ma_ct]
			self.assertEqual(t.trang_thai_tai, "Đã tải")
			self.assertTrue(t.url_nguon.startswith("https://vimda.moh.gov.vn/documents/"))
			f = frappe.get_doc("File", {"file_url": t.file, "attached_to_name": c.name})
			self.assertTrue(f.is_private)
			self.assertEqual(hashlib.sha256(f.get_content()).hexdigest(), t.sha256)
			self.assertTrue(f.file_name.startswith(f"260000444-PCBB-HN_{ma_ct}_lan0"), f.file_name)
		self.assertEqual(theo_ma["UQCSH"].document_key, "giay_uy_quyen_csh")
		self.assertEqual(theo_ma["KHAC"].trang_thai_tai, "Chưa tải")

	def test_pdf_co_javascript_khong_lam_hong_ca_so(self):
		# Gặp thật ở lượt chuyển đổi 23/12 (250003806/PCBB-HCM): Frappe từ chối lưu PDF có JavaScript
		from io import BytesIO

		from pypdf import PdfWriter

		w = PdfWriter()
		w.add_blank_page(200, 200)
		w.add_js("app.alert('x');")
		b = BytesIO()
		w.write(b)
		self.vg.them(
			"260001111/PCBB-HN",
			"H-JS",
			"900",
			"901",
			"B",
			ban=[("Cấp mới", 0, "PTN_HOSO_JS.pdf", 9201)],
			kem_theo=[("Giấy ủy quyền của chủ sở hữu thiết bị y tế", "LoA.pdf", b.getvalue())],
		)
		c = self.check(tra.tra_mot_so(_client(self.vg), self.ma("260001111/PCBB-HN"), luot.TRA_TAY))
		self.assertEqual(c.ket_qua, tra.TIM_THAY)
		theo_ma = {t.ma_chung_tu: t for t in c.tep}
		self.assertEqual(theo_ma["CBTC"].trang_thai_tai, "Đã tải")
		uq = theo_ma["UQCSH"]
		self.assertEqual(uq.trang_thai_tai, "Lỗi tải")
		self.assertFalse(uq.file)
		self.assertIn("ERP không cho lưu tệp", uq.ghi_chu)
		self.assertEqual(len(uq.sha256), 64, "vẫn ghi dấu vân tay tệp gốc")
		self.assertIn("ERP không cho lưu", c.thong_bao)
		self.assertNotIn("lượt đêm sẽ tải lại", c.thong_bao)
		self.assertFalse(c.can_doc_file_goc, "tệp ủy quyền không phải kết quả/phụ lục")

	def test_loi_vimda_khong_ket_luan(self):
		self.vg.ep["tim"] = (503, "loi", "text/html")
		c = self.check(tra.tra_mot_so(_client(self.vg), self.ma("260000555/PCBB-HN"), luot.TRA_TAY))
		self.assertEqual(c.ket_qua, tra.LOI_VIMDA)

	def test_thu_hoi_theo_ma_ho_so(self):
		self.vg.them(
			"260000666/PCBB-HN", "H-TH", "600", "601", "B", ban=[("Cấp mới", 0, "PTN_HOSO_TH.pdf", 7001)]
		)
		ma = self.ma("260000666/PCBB-HN")
		cl = _client(self.vg)
		self.assertEqual(self.check(tra.tra_mot_so(cl, ma, luot.TRA_TAY)).ket_qua, tra.TIM_THAY)
		# hồ sơ bị thu hồi: biến mất khỏi trang công bố, xuất hiện trên trang thu hồi (không có cột số)
		self.vg.ho_so = [h for h in self.vg.ho_so if h["so"] != "260000666/PCBB-HN"]
		self.vg.thu_hoi.append(("H-TH", "22/12/2026", "CÔNG TY TNHH THỬ NGHIỆM"))
		c = self.check(tra.tra_mot_so(cl, ma, luot.TRA_TAY))
		self.assertEqual((c.ket_qua, c.ma_ho_so, str(c.ngay_thu_hoi)), (tra.DA_THU_HOI, "H-TH", "2026-12-22"))
		self.assertTrue(frappe.db.exists("TBYT VIMDA Recall", {"ma_ho_so": "H-TH"}))
		self.assertEqual(c.truong_doi and "da_thu_hoi" in c.truong_doi, True)

	def test_bi_chan_nem_len_khong_ghi_ket_qua(self):
		self.vg.ep["tim"] = (200, M.TRANG_CAPTCHA, "text/html")
		ma = self.ma("260000777/PCBB-HN")
		with self.assertRaises(C.BiChan):
			tra.tra_mot_so(_client(self.vg), ma, luot.TRA_TAY)
		self.assertFalse(frappe.db.exists("TBYT VIMDA Check", {"marketing_authorization": ma}))

	def test_gan_lai_tep_da_tai(self):
		self.vg.them(
			"260000888/PCBB-HN",
			"H-G",
			"700",
			"701",
			"B",
			ban=[("Cấp mới", 0, "PTN_HOSO_G.pdf", 8001)],
			kem_theo=[("Giấy ủy quyền", "LoA.pdf", M.pdf_scan())],
		)
		ma = self.ma("260000888/PCBB-HN")
		cl = _client(self.vg)
		tra.tra_mot_so(cl, ma, luot.TRA_TAY)
		tep_truoc = self.vg.dem["tep"]
		c2 = self.check(tra.tra_mot_so(cl, ma, luot.TRA_TAY))
		self.assertEqual(self.vg.dem["tep"] - tep_truoc, 1, "chỉ tải lại tệp kết quả, ủy quyền gắn lại")
		self.assertFalse(c2.truong_doi, "không có gì đổi")


class TestChiThem(VimdaTestCase):
	def test_khong_sua_khong_xoa(self):
		self.vg.them(
			"260000999/PCBB-HN", "H-X", "800", "801", "B", ban=[("Cấp mới", 0, "PTN_HOSO_X.pdf", 9101)]
		)
		c = self.check(tra.tra_mot_so(_client(self.vg), self.ma("260000999/PCBB-HN"), luot.TRA_TAY))
		c.thong_bao = "sửa"
		with self.assertRaises(frappe.PermissionError):
			c.save(ignore_permissions=True)
		with self.assertRaises(frappe.PermissionError):
			frappe.delete_doc("TBYT VIMDA Check", c.name, ignore_permissions=True, force=True)
		thu_hoi.ghi_dong(
			[
				type(
					"D",
					(),
					{
						"ma_ho_so": "R-1",
						"thu_tuc": "x",
						"ngay_thu_hoi": "01/12/2026",
						"doanh_nghiep": "A",
						"url_chi_tiet": "",
						"url_tep": "",
					},
				)()
			],
			None,
		)
		r = frappe.get_doc("TBYT VIMDA Recall", {"ma_ho_so": "R-1"})
		r.doanh_nghiep = "B"
		with self.assertRaises(frappe.PermissionError):
			r.save(ignore_permissions=True)
		with self.assertRaises(frappe.PermissionError):
			frappe.delete_doc("TBYT VIMDA Recall", r.name, ignore_permissions=True, force=True)

	def test_settings_san_2_giay(self):
		s = frappe.get_single("TBYT VIMDA Settings")
		s.khoang_yeu_cau = 0.5
		s.save(ignore_permissions=True)
		self.assertEqual(s.khoang_yeu_cau, 2)
		self.assertEqual((s.bat_moi_gio, s.bat_hang_dem, s.bat_quet_thu_hoi), (0, 0, 0), "mặc định tắt")


class TestLuot(VimdaTestCase):
	def test_kiem_tra_dau_luot_sai_thi_dung(self):
		ma = self.ma("261000001/PCBB-HN")
		self.vg.ho_so[0]["ma_ho_so"] = "DOI-KHAC"  # số mẫu trả mã hồ sơ khác mong đợi
		ten = luot.chay_luot(luot.TRA_TAY, ma=ma, client=_client(self.vg))
		r = frappe.get_doc("TBYT VIMDA Run", ten)
		self.assertEqual((r.ket_qua, r.kiem_tra_dau_luot), ("Dừng do kiểm tra đầu lượt", "Không đạt"))
		self.assertEqual(self.loi, ["TBYT VIMDA: kiểm tra đầu lượt không đạt"])
		self.assertFalse(frappe.db.exists("TBYT VIMDA Check", {"marketing_authorization": ma}))

	def test_dung_lai_kiem_dau_chi_tu_luot_da_kiem_that(self):
		ma = self.ma("261000004/PCBB-HN")
		r1 = frappe.get_doc("TBYT VIMDA Run", luot.chay_luot(luot.TRA_TAY, ma=ma, client=_client(self.vg)))
		self.assertNotIn("dung_lai", r1.chi_tiet_kiem_tra or "")
		r2 = frappe.get_doc("TBYT VIMDA Run", luot.chay_luot(luot.TRA_TAY, ma=ma, client=_client(self.vg)))
		self.assertEqual(json.loads(r2.chi_tiet_kiem_tra), {"dung_lai": r1.name})
		# lượt thứ ba dùng lại r1 (đã kiểm thật), không dùng lại r2 (chỉ dùng lại)
		r3 = frappe.get_doc("TBYT VIMDA Run", luot.chay_luot(luot.TRA_TAY, ma=ma, client=_client(self.vg)))
		self.assertEqual(json.loads(r3.chi_tiet_kiem_tra), {"dung_lai": r1.name})

	def test_chay_tay_mot_so(self):
		self.vg.them(
			"261000002/PCBB-HN", "H-L", "900", "901", "B", ban=[("Cấp mới", 0, "PTN_HOSO_L.pdf", 9201)]
		)
		ma = self.ma("261000002/PCBB-HN")
		ten = luot.chay_luot(luot.TRA_TAY, ma=ma, client=_client(self.vg))
		r = frappe.get_doc("TBYT VIMDA Run", ten)
		self.assertEqual((r.ket_qua, r.kiem_tra_dau_luot, r.so_da_tra, r.so_tim_thay), ("Xong", "Đạt", 1, 1))
		self.assertGreater(r.so_yeu_cau, 3)

	def test_bi_chan_dung_luot(self):
		ma = self.ma("261000003/PCBB-HN")
		self.vg.ep["tim"] = (403, "cam", "text/html")
		ten = luot.chay_luot(luot.TRA_TAY, ma=ma, client=_client(self.vg))
		self.assertEqual(frappe.db.get_value("TBYT VIMDA Run", ten, "ket_qua"), "Dừng do bị chặn")
		self.assertEqual(self.loi, ["TBYT VIMDA: bị chặn / CAPTCHA, đã dừng lượt"])

	def test_khoa_chong_luot(self):
		self.assertTrue(luot._lay_khoa(60))
		try:
			ten = luot.chay_luot(luot.MOI_GIO, client=_client(self.vg))
			r = frappe.get_doc("TBYT VIMDA Run", ten)
			self.assertEqual(r.ket_qua, "Bỏ qua")
			self.assertEqual(self.vg.dem, {}, "không gửi yêu cầu nào")
		finally:
			luot._tra_khoa()

	def test_het_gio_khong_nhan_so_moi(self):
		ma = self.ma("261000004/PCBB-HN")
		ten = luot.chay_luot(luot.MOI_GIO, client=_client(self.vg), bay_gio=datetime(2026, 12, 23, 17, 40))
		r = frappe.get_doc("TBYT VIMDA Run", ten)
		self.assertEqual((r.ket_qua, r.so_da_tra), ("Hết giờ", 0))
		self.assertFalse(frappe.db.exists("TBYT VIMDA Check", {"marketing_authorization": ma}))

	def test_chuyen_doi_chay_lai_khong_tra_trung(self):
		self.vg.them(
			"261000005/PCBB-HN", "H-C", "910", "911", "B", ban=[("Cấp mới", 0, "PTN_HOSO_C.pdf", 9301)]
		)
		ma = self.ma("261000005/PCBB-HN")
		khong_item = self.ma("261000006/PCBB-HN", item=False)
		that = luot.ma_dang_dung

		def chi_test():  # bỏ dữ liệu mẫu có sẵn trên site
			return [m for m in that() if m in (ma, khong_item)]

		self.assertNotIn(khong_item, chi_test(), "chỉ số gắn mặt hàng đang dùng")
		with patch.object(luot, "ma_dang_dung", chi_test):
			r1 = luot.chay_luot(luot.CHUYEN_DOI, client=_client(self.vg))
			self.assertTrue(frappe.db.exists("TBYT VIMDA Check", {"marketing_authorization": ma, "luot": r1}))
			r2 = luot.chay_luot(luot.CHUYEN_DOI, client=_client(self.vg))
		self.assertFalse(frappe.db.exists("TBYT VIMDA Check", {"marketing_authorization": ma, "luot": r2}))
		self.assertNotIn(ma, luot.chon_chuyen_doi(that()))

	def test_TC30_tra_lai_sau_30_ngay(self):
		self.vg.them(
			"261000007/PCBB-HN", "H-30", "920", "921", "B", ban=[("Cấp mới", 0, "PTN_HOSO_30.pdf", 9401)]
		)
		ma = self.ma("261000007/PCBB-HN")
		ten = tra.tra_mot_so(_client(self.vg), ma, luot.HANG_DEM)
		frappe.db.set_value(
			"TBYT VIMDA Check", ten, "thoi_diem", "2026-11-01 22:10:00", update_modified=False
		)
		self.assertNotIn(ma, luot.chon_hang_dem([ma], 30, [], datetime(2026, 11, 30, 22)))
		self.assertIn(ma, luot.chon_hang_dem([ma], 30, [], datetime(2026, 12, 1, 22)))
		s = frappe.get_single("TBYT VIMDA Settings")
		s.bat_hang_dem = 1
		s.save(ignore_permissions=True)
		with patch.object(luot, "ma_dang_dung", return_value=[ma]):
			r = luot.chay_luot(luot.HANG_DEM, client=_client(self.vg), bay_gio=datetime(2026, 12, 1, 22))
		moi = frappe.get_all(
			"TBYT VIMDA Check", filters={"marketing_authorization": ma, "luot": r}, pluck="ket_qua"
		)
		self.assertEqual(moi, [tra.TIM_THAY])

	def test_lich_mac_dinh_tat(self):
		with patch.object(luot, "_day_vao_hang") as day:
			luot.cron_moi_gio()
			luot.cron_hang_dem()
		day.assert_not_called()

	def test_quet_thu_hoi_va_tra_lai_so_bi_thu_hoi(self):
		self.vg.them(
			"261000008/PCBB-HN", "H-Q", "930", "931", "B", ban=[("Cấp mới", 0, "PTN_HOSO_Q.pdf", 9501)]
		)
		ma = self.ma("261000008/PCBB-HN")
		tra.tra_mot_so(_client(self.vg), ma, luot.HANG_DEM)
		self.vg.ho_so = [h for h in self.vg.ho_so if h["so"] != "261000008/PCBB-HN"]
		self.vg.thu_hoi.append(("H-Q", "23/12/2026", "CÔNG TY TNHH THỬ NGHIỆM"))
		s = frappe.get_single("TBYT VIMDA Settings")
		s.bat_hang_dem = 1
		s.bat_quet_thu_hoi = 1
		s.save(ignore_permissions=True)
		with patch.object(luot, "ma_dang_dung", return_value=[ma]):
			r = luot.chay_luot(luot.HANG_DEM, client=_client(self.vg), bay_gio=datetime(2026, 12, 23, 22))
		run = frappe.get_doc("TBYT VIMDA Run", r)
		self.assertGreaterEqual(run.so_thu_hoi_moi, 1)
		kq = frappe.get_all(
			"TBYT VIMDA Check", filters={"marketing_authorization": ma, "luot": r}, pluck="ket_qua"
		)
		self.assertEqual(kq, [tra.DA_THU_HOI])

	def test_bam_tay_luot_hang_dem_khi_lich_tat(self):
		"""Nút Chạy ngay → Lượt hằng đêm làm đủ quét thu hồi + tra lại dù hai công tắc lịch đang tắt."""
		self.vg.them(
			"261000009/PCBB-HN", "H-T", "940", "941", "B", ban=[("Cấp mới", 0, "PTN_HOSO_T.pdf", 9601)]
		)
		ma = self.ma("261000009/PCBB-HN")
		tra.tra_mot_so(_client(self.vg), ma, luot.HANG_DEM)
		self.vg.ho_so = [h for h in self.vg.ho_so if h["so"] != "261000009/PCBB-HN"]
		self.vg.thu_hoi.append(("H-T", "23/12/2026", "CÔNG TY TNHH THỬ NGHIỆM"))
		s = frappe.get_single("TBYT VIMDA Settings")
		self.assertEqual((s.bat_hang_dem, s.bat_quet_thu_hoi), (0, 0))
		with patch.object(luot, "ma_dang_dung", return_value=[ma]):
			r = luot.chay_luot(
				luot.HANG_DEM,
				nguoi="Administrator",
				client=_client(self.vg),
				bay_gio=datetime(2026, 12, 23, 22),
			)
		run = frappe.get_doc("TBYT VIMDA Run", r)
		self.assertGreaterEqual(run.so_thu_hoi_moi, 1)
		kq = frappe.get_all(
			"TBYT VIMDA Check", filters={"marketing_authorization": ma, "luot": r}, pluck="ket_qua"
		)
		self.assertEqual(kq, [tra.DA_THU_HOI])
