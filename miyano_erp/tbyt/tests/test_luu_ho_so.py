# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Lưu bằng chứng và hồ sơ từ VIMDA (FR-07 điểm 1, 4; TC-22, TC-23). Không gọi mạng."""

import hashlib
import json
import re
import unittest
from datetime import date
from pathlib import Path

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, today

from miyano_erp.tbyt import xuat_ho_so
from miyano_erp.tbyt.constants import (
	DOC_STATUS_EXPIRED,
	DOC_STATUS_EXPIRING,
	DOC_STATUS_VALID,
	KHONG_TINH_HAN,
	KL_KHOP,
	SCOPE_DOCTYPE,
)
from miyano_erp.tbyt.doctype.tbyt_marketing_authorization.test_tbyt_marketing_authorization import (
	make_authorization,
	make_manufacturer,
)
from miyano_erp.tbyt.expiry import compute_document_status, get_expiring_documents, update_document_status
from miyano_erp.tbyt.luu_ho_so import luu_tep, luu_trang, ma_chung_tu, truong_ket_qua
from miyano_erp.tbyt.resolver import get_item_documents, get_scope_values
from miyano_erp.tbyt.setup import DOCUMENT_TYPES, setup_tbyt_masters
from miyano_erp.tbyt.tests.pdf_mau import minimal_pdf_bytes
from miyano_erp.tbyt.tests.test_doi_chieu import NenDoiChieu, item, ket_qua_dat, tao_mat_hang
from miyano_erp.tbyt.tests.test_expiry import make_regulatory_document
from miyano_erp.tbyt.vimda.doc_trang import DongHoSo, HoSo, doc_chi_tiet
from miyano_erp.tbyt.vimda.ket_noi import CONG
from miyano_erp.tbyt.vimda.loc_trang import DA_BO, loc_trang

MAU = Path(__file__).parent / "vimda_mau"
CHUNG_TU = "TBYT Regulatory Document"
SO = "TBYT Marketing Authorization"
DA_XOA = "[đã xoá]"

# Người không có thật, đặt vào các ô đã xoá của hồ sơ mẫu.
CA_NHAN = {
	"Họ và tên": "TRẦN THỊ THỬ NGHIỆM",
	"CMND": "079123456789",
	"ngày cấp": "15/03/1999",
	"nơi cấp": "Cục Cảnh sát Thử Nghiệm",
	"Điện thoại": "0912 345 678",
	"Fax": "024.3999.8888",
	"Email": "nguoi.thu@vidu.example",
}


def trang_mau(ten):
	return (MAU / ten / "chi_tiet.html").read_text(encoding="utf-8")


def trang_co_ca_nhan(ten):
	"""Trang mẫu như trên cổng thật: ô đã xoá có lại giá trị, thêm các chỗ mẫu đã cắt bỏ."""
	trang = trang_mau(ten)
	gia_tri = list(CA_NHAN.values())
	dem = iter(range(10_000))
	trang = re.sub(re.escape(DA_XOA), lambda _m: gia_tri[next(dem) % len(gia_tri)], trang)
	la = '<p>Quốc tịch: <span class="text_value">Nước Thử</span></p><p>Hộ khẩu <b>Phố Thử 9</b></p>'
	trang, so_lan = re.subn(r"(<p>\s*Họ v&agrave; t&ecirc;n:)", la + r"\1", trang, count=1)
	assert so_lan == 1
	trang, so_lan = re.subn(
		r"(chức danh\)</i>\s*<br>)", r"\1</p><p>TRẦN THỊ THỬ NGHIỆM</p><p>", trang, count=1
	)
	assert so_lan == 1
	return trang.replace(
		'<div id="oep-hoso-content">',
		'<div id="oep-hoso-content"><!-- 0912 345 678 --><script>var e="nguoi.thu@vidu.example"</script>'
		'<input type="hidden" value="079123456789"><img src="x" onerror="alert(1)" alt="Nước Thử">',
	)


class TestLocTrang(unittest.TestCase):
	def _loc(self, html):
		return loc_trang(html, "SO-THU", "HS-THU", f"{CONG}/x?a=1&b=2")

	def _khung(self, noi_dung):
		return self._loc(f'<div id="oep-hoso-content">{noi_dung}</div>')

	def test_khong_con_du_lieu_ca_nhan(self):
		lo = [*CA_NHAN.values(), "Nước Thử", "Quốc tịch", "Phố Thử 9"]
		for tep in sorted(MAU.glob("*/chi_tiet.html")):
			ten = tep.parent.name
			with self.subTest(ten):
				tho = trang_co_ca_nhan(ten)
				self.assertIn("TRẦN THỊ THỬ NGHIỆM", tho)
				ra = self._loc(tho)
				for gia_tri in lo:
					self.assertNotIn(gia_tri, ra)
				self.assertIn(DA_BO, ra)

	def test_giu_thong_tin_ho_so(self):
		for tep_mau in sorted(MAU.glob("*/chi_tiet.html")):
			ten = tep_mau.parent.name
			with self.subTest(ten):
				ct = doc_chi_tiet(trang_mau(ten))
				ra = self._loc(trang_co_ca_nhan(ten))
				chu = " ".join(re.sub(r"<[^>]+>", " ", ra).replace("&amp;", "&").split())
				for gia_tri in (
					ct.ten,
					ct.co_so_san_xuat,
					ct.chu_so_huu,
					ct.chu_so_huu_so,
					ct.ngay_cap,
					*ct.ma,
				):
					self.assertIn(gia_tri, chu)
				self.assertRegex(chu, r"Mã số thuế[^:]*: \d{10}")
				for tep in ct.tep:
					self.assertIn(f'href="{CONG}{tep.url.replace("&", "&amp;")}"', ra)

	def test_khong_ma_chay_duoc(self):
		ra = self._khung(
			'<p onclick="x()">a</p><a href="javascript:x()">b</a><iframe src="//x"></iframe>'
			'<a href="https://la.example/documents/1">c</a><style>p{}</style><form action="/x">d</form>'
		)
		for cam in ("onclick", "javascript", "iframe", "la.example", "<form", "p{}"):
			self.assertNotIn(cam, ra)

	def test_nhan_va_gia_tri_o_hai_o_bang(self):
		ra = self._khung("<table><tr><td>Điện thoại</td><td>1900 1234</td><td>Giữ</td></tr></table>")
		self.assertNotIn("1900", ra)
		self.assertIn("Giữ", ra)

	def test_chu_ca_nhan_ngoai_o_co_nhan(self):
		ra = self._khung("<p>Địa chỉ: 12 Phố Vọng, gọi 0912345678 hoặc a.b@c.example, 079123456789</p>")
		self.assertIn("12 Phố Vọng", ra)
		for lot in ("0912345678", "a.b@c.example", "079123456789"):
			self.assertNotIn(lot, ra)

	def test_phan_ky_ten_khong_co_lop_rieng(self):
		ra = self._khung(
			"<p>Giữ</p><p>Người đại diện hợp pháp của cơ sở</p><p>Giám đốc</p><p>TRẦN THỊ THỬ</p>"
		)
		self.assertIn("Giữ", ra)
		for lot in ("Giám đốc", "TRẦN THỊ THỬ"):
			self.assertNotIn(lot, ra)

	def test_chay_lai_ra_cung_noi_dung(self):
		"""Cổng ghi giờ mở trang vào một ô ẩn: không được làm bản lưu khác đi."""
		tho = trang_mau("c_bom_tiem_dien")
		khac = tho.replace('value="1798080167496"', 'value="1799999999999"')
		self.assertNotEqual(tho, khac)
		self.assertEqual(self._loc(tho), self._loc(khac))


class TestMaChungTu(unittest.TestCase):
	def test_nhan_tren_cong(self):
		for nhan, ma in (
			("Giấy chứng nhận đạt tiêu chuẩn quản lý chất lượng ISO 13485", "iso_13485_nha_san_xuat"),
			("Giấy ủy quyền của chủ sở hữu trang thiết bị y tế", "giay_uy_quyen_csh"),
			("Giấy uỷ quyền của chủ sở hữu thiết bị y tế", "giay_uy_quyen_csh"),
			("Giấy xác nhận đủ điều kiện bảo hành", "giay_xac_nhan_bao_hanh"),
			("Giấy lưu hành đối với trang thiết bị y tế nhập khẩu", "cfs_giay_luu_hanh"),
			("Giấy chứng nhận lưu hành tự do đối với thiết bị y tế nhập khẩu.", "cfs_giay_luu_hanh"),
			("Bản phân loại trang thiết bị y tế", "ban_ket_qua_phan_loai"),
			("Mẫu nhãn lưu hành", "mau_nhan_hang_hoa"),
			("Tài liệu hướng dẫn sử dụng", "hdsd_tieng_viet"),
			("Tài liệu mô tả tóm tắt kỹ thuật trang thiết bị y tế bằng tiếng Việt", "tai_lieu_ky_thuat_csdt"),
			("Giấy chứng nhận hợp chuẩn", "hop_chuan_hop_quy"),
			# Nhãn gộp nhiều loại giấy, giấy không có trong danh mục
			(
				"Giấy chứng nhận hợp chuẩn hoặc bản tiêu chuẩn mà chủ sở hữu thiết bị y tế công bố áp dụng",
				None,
			),
			("Giấy lưu hành đối với thiết bị y tế nhập khẩu và Giấy phép nhập khẩu hoặc Số lưu hành", None),
			("Giấy chứng nhận lưu hành tự do còn hiệu lực hoặc Phiếu tiếp nhận hồ sơ công bố", None),
			("Thông tin công bố cập nhật", None),
			("Theo phụ lục", None),
			("Tài liệu khác (nếu có)", None),
			("", None),
		):
			with self.subTest(nhan):
				self.assertEqual(ma_chung_tu(nhan), ma)

	def test_ma_co_trong_danh_muc(self):
		self.assertLessEqual(set(KHONG_TINH_HAN), {d["document_key"] for d in DOCUMENT_TYPES})


class TestLuuHoSo(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		setup_tbyt_masters()

	def setUp(self):
		self.addCleanup(frappe.db.rollback)
		self.duoi = frappe.generate_hash(length=8)
		self.hang = make_manufacturer(f"_Test TBYT Hang {self.duoi}")
		self.so = self._tao_so()

	def _tao_so(self, **truong):
		return make_authorization(
			so_luu_hanh=f"_TEST-SLH-{frappe.generate_hash(length=8)}",
			**{"phan_loai": "C", "chu_so_huu": self.hang, **truong},
		)

	def _ho_so(self, mau="c_theo_doi_benh_nhan", ngay_cap=None):
		html = trang_mau(mau)
		ct = doc_chi_tiet(html)
		ct.ngay_cap = ngay_cap or ct.ngay_cap
		return HoSo(
			so="2501300ĐKLH/BYT-HTTB",
			tim_thay=True,
			trang_thai="Còn hiệu lực",
			ma_ho_so="HS-1",
			url="/web/guest/van-ban-cong-bo?id=1",
			chi_tiet=ct,
			html_chi_tiet=html,
		)

	def _pdf(self, khac=""):
		return minimal_pdf_bytes() + f"% {self.duoi} {khac}\n".encode()

	def _tep(self, ho_so):
		return {t.url: self._pdf(t.url) for t in ho_so.chi_tiet.tep}

	def _chung_tu(self, so=None):
		"""Chứng từ đang hiệu lực phủ số này hoặc hãng của bài, theo loại."""
		cha = frappe.get_all(
			"TBYT Document Scope",
			{"scope_name": ["in", [(so or self.so).name, self.hang]], "parenttype": CHUNG_TU},
			pluck="parent",
		)
		return {
			d.document_type: d for d in frappe.get_all(CHUNG_TU, {"name": ["in", cha], "is_active": 1}, ["*"])
		}

	def _tep_cua_so(self):
		return frappe.get_all(
			"File",
			{"attached_to_doctype": SO, "attached_to_name": self.so.name},
			["name", "file_name", "file_url", "is_private", "folder"],
		)

	def _doc(self, url):
		return Path(frappe.get_site_path(url.lstrip("/"))).read_bytes()

	def test_luu_dung_ten_va_ma_bam(self):
		ho_so = self._ho_so()
		tep = self._tep(ho_so)
		ten = luu_tep(self.so.name, ho_so, tep)
		co = self._chung_tu()
		self.assertCountEqual(ten, [d.name for d in co.values()])
		self.assertIn("gcn_dang_ky_luu_hanh", co)
		self.assertIn("iso_13485_nha_san_xuat", co)
		self.assertNotIn("so_cong_bo_tieu_chuan", co)

		theo_url = {CONG + url: noi_dung for url, noi_dung in tep.items()}
		ngay = date(*reversed([int(x) for x in ho_so.chi_tiet.ngay_cap.split("/")]))
		for loai, d in co.items():
			with self.subTest(loai):
				goc = theo_url[d.url_nguon]
				self.assertEqual(self._doc(d.file), goc)
				self.assertEqual(d.sha256, hashlib.sha256(goc).hexdigest())
				self.assertEqual((d.tu_vimda, d.ngay_cap, d.khong_thoi_han), (1, ngay, 1))
				f = frappe.get_doc("File", {"attached_to_doctype": CHUNG_TU, "attached_to_name": d.name})
				self.assertEqual((f.is_private, f.file_url), (1, d.file))
				self.assertTrue(f.file_name.startswith(f"{d.short_code}__"), f.file_name)
		self.assertEqual(co["gcn_dang_ky_luu_hanh"].short_code, "SLH")
		self.assertEqual(co["gcn_dang_ky_luu_hanh"].so_hieu, self.so.so_luu_hanh)

		# Tệp không thành chứng từ (phụ lục…) nằm ở bản ghi số, không tệp nào bị bỏ.
		o_so = self._tep_cua_so()
		self.assertTrue(o_so)
		self.assertTrue(all(f.is_private and f.folder.startswith("Home/TBYT/") for f in o_so))
		self.assertCountEqual(
			[self._doc(f.file_url) for f in o_so] + [self._doc(d.file) for d in co.values()], tep.values()
		)

	def test_loai_a_b_la_phieu_cong_bo(self):
		so = self._tao_so(phan_loai="B")
		ho_so = self._ho_so("b_banh_vet_mo")
		luu_tep(so.name, ho_so, self._tep(ho_so))
		co = self._chung_tu(so)
		self.assertIn("so_cong_bo_tieu_chuan", co)
		self.assertNotIn("gcn_dang_ky_luu_hanh", co)

	def test_chay_hai_lan_khong_nhan_doi(self):
		ho_so = self._ho_so()
		tep = self._tep(ho_so)
		lan_1, url_1 = luu_tep(self.so.name, ho_so, tep), luu_trang(self.so.name, ho_so)
		dem = [frappe.db.count(dt) for dt in (CHUNG_TU, "File")]
		self.assertCountEqual(luu_tep(self.so.name, ho_so, tep), lan_1)
		self.assertEqual(luu_trang(self.so.name, ho_so), url_1)
		self.assertEqual([frappe.db.count(dt) for dt in (CHUNG_TU, "File")], dem)

	def test_noi_dung_doi_thi_thay_the(self):
		ho_so = self._ho_so()
		tep = self._tep(ho_so)
		luu_tep(self.so.name, ho_so, tep)
		cu = self._chung_tu()["gcn_dang_ky_luu_hanh"]
		url = cu.url_nguon.removeprefix(CONG)
		luu_tep(self.so.name, ho_so, {**tep, url: self._pdf("bản mới")})
		moi = self._chung_tu()["gcn_dang_ky_luu_hanh"]
		self.assertNotEqual(moi.name, cu.name)
		self.assertEqual(moi.thay_the_cho, cu.name)
		cu_sau = frappe.get_doc(CHUNG_TU, cu.name)
		self.assertEqual((cu_sau.is_active, cu_sau.tu_vimda, cu_sau.sha256), (0, 1, cu.sha256))
		self.assertEqual(self._doc(cu_sau.file), tep[url])

	def test_khong_de_ban_nhap_tay(self):
		tay = make_regulatory_document("gcn_dang_ky_luu_hanh", SO, self.so.name)
		ho_so = self._ho_so()
		tep = self._tep(ho_so)
		self.assertNotIn(tay.name, luu_tep(self.so.name, ho_so, tep))
		self.assertEqual(self._chung_tu()["gcn_dang_ky_luu_hanh"].name, tay.name)
		url = next(t.url for t in ho_so.chi_tiet.tep if t.nhan == "Thông tin công bố")
		self.assertIn(tep[url], [self._doc(f.file_url) for f in self._tep_cua_so()])

	def test_nguoi_dung_doi_tep_thi_thanh_ban_nhap_tay(self):
		ho_so = self._ho_so()
		luu_tep(self.so.name, ho_so, self._tep(ho_so))
		ten = self._chung_tu()["gcn_dang_ky_luu_hanh"].name
		doc = frappe.get_doc(CHUNG_TU, ten)
		doc.so_hieu = "Sửa số hiệu"
		doc.sha256 = "giả"
		doc.save()
		self.assertEqual(doc.tu_vimda, 1)
		self.assertNotEqual(doc.sha256, "giả")
		doc.file = "/private/files/_test_tbyt_tay.pdf"
		doc.save()
		self.assertEqual((doc.tu_vimda, doc.sha256, doc.url_nguon), (0, None, None))
		self.assertNotIn(
			ten, luu_tep(self.so.name, ho_so, {u: self._pdf(f"khác {u}") for u in self._tep(ho_so)})
		)
		self.assertEqual(self._chung_tu()["gcn_dang_ky_luu_hanh"].name, ten)

	def test_ban_nguoi_dung_ngung_dung_khong_tao_lai(self):
		ho_so = self._ho_so()
		tep = self._tep(ho_so)
		luu_tep(self.so.name, ho_so, tep)
		doc = frappe.get_doc(CHUNG_TU, self._chung_tu()["giay_uy_quyen_csh"].name)
		doc.is_active = 0
		doc.save()
		luu_tep(self.so.name, ho_so, tep)
		self.assertNotIn("giay_uy_quyen_csh", self._chung_tu())

	def test_giay_cua_hang_dung_chung_nhieu_so(self):
		"""ISO gắn vào hãng: hồ sơ mới thay hồ sơ cũ một lần, tra lại hồ sơ cũ không thay ngược."""
		so_2 = self._tao_so()
		cu, moi = self._ho_so(ngay_cap="01/01/2024"), self._ho_so(ngay_cap="01/01/2025")
		tep_cu, tep_moi = self._tep(cu), {t.url: self._pdf(f"2 {t.url}") for t in moi.chi_tiet.tep}
		luu_tep(self.so.name, cu, tep_cu)
		luu_tep(so_2.name, moi, tep_moi)
		iso = self._chung_tu()["iso_13485_nha_san_xuat"]
		self.assertEqual(iso.ngay_cap, date(2025, 1, 1))
		luu_tep(self.so.name, cu, tep_cu)
		self.assertEqual(self._chung_tu()["iso_13485_nha_san_xuat"].name, iso.name)

	def test_nhieu_tep_mot_nhan(self):
		"""Tệp đầu thành chứng từ, tệp sau gắn vào số; lần sau thiếu tệp đầu cũng không đổi chứng từ."""
		ho_so = self._ho_so("c_bom_tiem_dien")
		tep = self._tep(ho_so)
		iso = [t.url for t in ho_so.chi_tiet.tep if ma_chung_tu(t.nhan) == "iso_13485_nha_san_xuat"]
		self.assertEqual(len(iso), 2)
		luu_tep(self.so.name, ho_so, tep)
		dau = self._chung_tu()["iso_13485_nha_san_xuat"]
		self.assertEqual(dau.url_nguon, CONG + iso[0])
		self.assertIn(tep[iso[1]], [self._doc(f.file_url) for f in self._tep_cua_so()])
		luu_tep(self.so.name, ho_so, {u: nd for u, nd in tep.items() if u != iso[0]})
		self.assertEqual(self._chung_tu()["iso_13485_nha_san_xuat"].name, dau.name)

	def test_so_co_thoi_han(self):
		so = self._tao_so(khong_thoi_han=0, ngay_het_han="2030-01-30")
		ho_so = self._ho_so()
		luu_tep(so.name, ho_so, self._tep(ho_so))
		co = self._chung_tu(so)
		self.assertEqual(co["gcn_dang_ky_luu_hanh"].ngay_het_han, date(2030, 1, 30))
		self.assertEqual(co["giay_uy_quyen_csh"].khong_thoi_han, 1)

	def test_tep_khong_luu_duoc_khong_lam_mat_tep_khac(self):
		"""Frappe từ chối PDF có JavaScript: bỏ tệp đó, có Error Log, các tệp khác vẫn lưu."""
		ho_so = self._ho_so()
		tep = self._tep(ho_so)
		phu_luc = next(t.url for t in ho_so.chi_tiet.tep if t.nhan == "Theo phụ lục")
		tep[phu_luc] = tep[phu_luc].replace(
			b"/Type /Catalog", b"/Type /Catalog /OpenAction << /S /JavaScript /JS (app.alert(1)) >>"
		)
		luu_tep(self.so.name, ho_so, tep)
		self.assertIn("gcn_dang_ky_luu_hanh", self._chung_tu())
		self.assertNotIn(tep[phu_luc], [self._doc(f.file_url) for f in self._tep_cua_so()])
		self.assertTrue(
			frappe.db.exists("Error Log", {"method": ["like", f"%tệp VIMDA của {self.so.name}%"]})
		)

	def test_khong_co_chi_tiet(self):
		ho_so = HoSo(so="x", tim_thay=True, bi_thu_hoi=True, ma_ho_so="HS")
		self.assertEqual(luu_tep(self.so.name, ho_so, {}), [])
		self.assertEqual(luu_trang(self.so.name, ho_so), "")

	def test_luu_trang_rieng_tu_da_loc(self):
		ho_so = self._ho_so()
		ho_so.html_chi_tiet = trang_co_ca_nhan("c_theo_doi_benh_nhan")
		url = luu_trang(self.so.name, ho_so)
		self.assertTrue(url.startswith("/private/files/"))
		self.assertEqual([f.file_url for f in self._tep_cua_so()], [url])
		trang = self._doc(url).decode()
		for gia_tri in CA_NHAN.values():
			self.assertNotIn(gia_tri, trang)
		self.assertIn(ho_so.ma_ho_so, trang)


class TestKhongTinhHan(NenDoiChieu):
	"""TC-23: ngày hết hạn của giấy tờ đi kèm chỉ để tham khảo."""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		setup_tbyt_masters()

	def setUp(self):
		super().setUp()
		self.addCleanup(frappe.db.rollback)

	def test_trang_thai(self):
		qua_han = add_days(today(), -5)
		for loai in KHONG_TINH_HAN:
			self.assertEqual(compute_document_status(1, 0, qua_han, document_type=loai), DOC_STATUS_VALID)
		self.assertEqual(
			compute_document_status(1, 0, qua_han, document_type="gcn_dang_ky_luu_hanh"), DOC_STATUS_EXPIRED
		)
		self.assertEqual(
			compute_document_status(0, 0, qua_han, document_type=KHONG_TINH_HAN[0]), "Đã thay thế"
		)

	def test_iso_qua_han_khong_canh_bao(self):
		ma = self._du_dieu_kien()
		truoc = item(ma)
		iso = make_regulatory_document(
			"iso_13485_nha_san_xuat",
			"Manufacturer",
			make_manufacturer(f"_Test TBYT Hang {self.suffix}"),
			khong_thoi_han=0,
			ngay_cap="2020-01-01",
			ngay_het_han=add_days(today(), 5),
		)
		self.assertEqual(iso.trang_thai, DOC_STATUS_VALID)
		self.assertNotIn(iso.name, [d.name for d in get_expiring_documents()])
		iso.ngay_het_han = add_days(today(), -30)
		iso.save()
		update_document_status()
		self.assertEqual(frappe.db.get_value(CHUNG_TU, iso.name, "trang_thai"), DOC_STATUS_VALID)
		self.assertEqual(item(ma), truoc)

	def test_trang_thai_cu_duoc_dua_ve_con_hieu_luc(self):
		"""Giấy đã mang "Hết hạn", "Sắp hết hạn" từ trước: tác vụ đêm sửa lại, và chỉ báo của mặt hàng theo."""
		ma = tao_mat_hang(so=self.so)
		doi_tuong = get_scope_values(ma)
		for d in get_item_documents(ma):
			if d["is_required"] and not d["document"]:
				cap = d["scope_level"]
				make_regulatory_document(d["document_key"], SCOPE_DOCTYPE[cap], doi_tuong[cap])
		giay = {d["document_key"]: d["document"] for d in get_item_documents(ma) if d["is_required"]}
		for loai, trang_thai in (
			("giay_uy_quyen_csh", DOC_STATUS_EXPIRED),
			("giay_xac_nhan_bao_hanh", DOC_STATUS_EXPIRING),
		):
			frappe.db.set_value(
				CHUNG_TU,
				giay[loai],
				{"khong_thoi_han": 0, "ngay_het_han": add_days(today(), -9), "trang_thai": trang_thai},
			)
		frappe.db.set_value("Item", ma, "tbyt_chi_bao_chung_tu", "Thiếu")

		update_document_status()
		for loai in ("giay_uy_quyen_csh", "giay_xac_nhan_bao_hanh"):
			self.assertEqual(frappe.db.get_value(CHUNG_TU, giay[loai], "trang_thai"), DOC_STATUS_VALID)
		self.assertEqual(item(ma, "tbyt_chi_bao_chung_tu"), "Đủ")


class TestKetQuaTra(NenDoiChieu):
	def setUp(self):
		super().setUp()
		self.addCleanup(frappe.db.rollback)

	def test_trang_va_du_lieu_vao_ket_qua_tra(self):
		"""`tep` có File gắn đúng bản ghi kết quả, nên gói hồ sơ truy vết không báo thiếu."""
		html = trang_mau("c_bom_tiem_dien")
		ho_so = HoSo(
			so="2602598ĐKLH/HTTB-ĐKKD",
			tim_thay=True,
			trang_thai="Còn hiệu lực",
			ma_ho_so="HS-1",
			url="/web/guest/x",
			chi_tiet=doc_chi_tiet(html),
			html_chi_tiet=html,
			goi_y=[DongHoSo("2602598ĐKLH/KHAC", "HS-2", "Bơm", "DN", "Còn hiệu lực", 0, "/x")],
		)
		tep = {ho_so.chi_tiet.tep[0].url: minimal_pdf_bytes()}
		url = luu_trang(self.so, ho_so)
		for _i in range(2):  # hai mặt hàng chung số dùng chung một tệp trên đĩa
			ten = ket_qua_dat(tao_mat_hang(so=self.so), KL_KHOP, **truong_ket_qua(ho_so, tep=tep), tep=url)
			self.assertTrue(xuat_ho_so._doc_tep("TBYT VIMDA Check", ten, url).duong_dan)
		kq = frappe.get_doc("TBYT VIMDA Check", ten)
		self.assertEqual(kq.tep, url)
		self.assertEqual(json.loads(kq.goi_y)[0]["so"], "2602598ĐKLH/KHAC")
		self.assertEqual(json.loads(kq.dong_phu_luc)["chu_so_huu"], "AMPALL Co., Ltd.")
		self.assertEqual(
			(kq.phan_loai_vimda, kq.ngay_cap, kq.url), ("C", date(2026, 6, 24), f"{CONG}/web/guest/x")
		)
		du_lieu = json.loads(kq.du_lieu)
		self.assertEqual(du_lieu["tep"][0]["sha256"], hashlib.sha256(minimal_pdf_bytes()).hexdigest())
		self.assertIsNone(du_lieu["tep"][1]["sha256"])
