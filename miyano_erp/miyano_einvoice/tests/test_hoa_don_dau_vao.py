# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Hóa đơn đầu vào: đọc XML, sáu tình huống kiểm thử của kế hoạch triển khai, cảnh báo, kiểm tra lại."""

import zipfile
from io import BytesIO
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, now_datetime, today

from miyano_erp.miyano_einvoice.dau_vao import doc_xml, kiem_tra, nhan, tep_nen, tra_cuu
from miyano_erp.miyano_einvoice.fast_settings import SETTINGS_DOCTYPE
from miyano_erp.miyano_einvoice.tests.test_fixtures import COMPANY

HOP_THU = "_Test Hop Hoa Don"
MST_TA = "0109529507"
MST_TA_SAI = "0109529537"
MST_NCC = "0108192307"
MST_KHAC = "0102353068"
NCC = "_Test NCC Đầu Vào An Hưng"
DIA_CHI_TA = "số 8, Khu K5, ngõ 12/34, đường Hoa Thụy, Phường Mẫu Đơn, TP Hà Nội, Việt Nam"
DT = kiem_tra.DOCTYPE


def xml(boc=False, **thay):
	d = frappe._dict(
		so="649",
		ky_hieu="C26TAA",
		ngay=today(),
		mst_ban=MST_NCC,
		ten_ban=NCC.upper(),
		mst_mua=MST_TA,
		ten_mua="CÔNG TY TNHH MIYANO VIỆT NAM",
		hang="1000000",
		thue="80000",
		tong="1080000",
		thue_suat="8%",
		dong=[("1", "600000"), ("1", "400000"), ("4", "0")],
		ma_cqt="M1-26-TEST-0001",
		chu_ky="<Signature><SignatureValue>x</SignatureValue></Signature>",
		lien_quan="",
		them_tien="",
		dia_chi_ban="",
		dia_chi_mua=DIA_CHI_TA,
	)
	d.update(thay)
	dong = "".join(
		f"<HHDVu><TChat>{t}</TChat><THHDVu>{(*ten, 'Hàng')[0]}</THHDVu><ThTien>{tien}</ThTien></HHDVu>"
		for t, tien, *ten in d.dong
	)
	hd = f"""<HDon><DLHDon><TTChung><PBan>2.1.0</PBan><THDon>Hóa đơn giá trị gia tăng</THDon>
<KHMSHDon>1</KHMSHDon><KHHDon>{d.ky_hieu}</KHHDon><SHDon>{d.so}</SHDon><NLap>{d.ngay}</NLap>
<DVTTe>VND</DVTTe>{d.lien_quan}</TTChung><NDHDon><NBan><Ten>{d.ten_ban}</Ten><MST>{d.mst_ban}</MST>
<DChi>{d.dia_chi_ban}</DChi></NBan>
<NMua><Ten>{d.ten_mua}</Ten><MST>{d.mst_mua}</MST><DChi>{d.dia_chi_mua}</DChi></NMua><DSHHDVu>{dong}</DSHHDVu>
<TToan><THTTLTSuat><LTSuat><TSuat>{d.thue_suat}</TSuat><ThTien>{d.hang}</ThTien><TThue>{d.thue}</TThue></LTSuat>
</THTTLTSuat><TgTCThue>{d.hang}</TgTCThue><TgTThue>{d.thue}</TgTThue>{d.them_tien}<TgTTTBSo>{d.tong}</TgTTTBSo></TToan>
</NDHDon></DLHDon><MCCQT>{d.ma_cqt}</MCCQT><DSCKS><NBan>{d.chu_ky}</NBan></DSCKS></HDon>"""
	if boc:
		hd = f"<TDiep><DLieu><DSHDon>{hd}</DSHDon></DLieu></TDiep>"
	return ('<?xml version="1.0" encoding="UTF-8"?>\n' + hd).encode()


def pdf(ghi_chu=""):
	"""PDF một trang trắng, hợp lệ: Frappe mở PDF để kiểm tra khi lưu file."""
	from pypdf import PdfWriter

	viet = PdfWriter()
	viet.add_blank_page(100, 100)
	viet.add_metadata({"/Title": str(ghi_chu)})
	ra = BytesIO()
	viet.write(ra)
	return ra.getvalue()


def zip_cua(**tep):
	"""ZIP chứa các file; tên viết `hd_xml` thành `thu_muc/hd.xml`."""
	ra = BytesIO()
	with zipfile.ZipFile(ra, "w", zipfile.ZIP_DEFLATED) as nen:
		for ten, noi_dung in tep.items():
			goc, duoi = ten.rsplit("_", 1)
			nen.writestr(f"thu_muc/{goc}.{duoi}", noi_dung)
	return ra.getvalue()


def thay_the(so_goc, ky_hieu="C26TAA", loai="1"):
	return (
		f"<TTHDLQuan><TCHDon>{loai}</TCHDon><KHHDCLQuan>{ky_hieu}</KHHDCLQuan>"
		f"<SHDCLQuan>{so_goc}</SHDCLQuan></TTHDLQuan>"
	)


class TestTepNen(FrappeTestCase):
	def test_lay_xml_va_pdf_bo_phan_con_lai(self):
		nen = zip_cua(a_xml=b"<a/>", a_pdf=b"%PDF", logo_png=b"x", mau_xsl=b"x")
		self.assertEqual(tep_nen.doc_zip(nen), [("a.xml", b"<a/>"), ("a.pdf", b"%PDF")])

	def test_file_phu_cua_macos(self):
		self.assertEqual(
			[t for t, _nd in tep_nen.doc_zip(zip_cua(a_xml=b"1", **{"._a_xml": b"2"}))], ["a.xml"]
		)

	def test_zip_hong_hoac_khong_phai_zip(self):
		nen = zip_cua(a_xml=xml())
		for rac in (None, b"", b"Rar!\x1a\x07", nen[: len(nen) // 2]):
			self.assertEqual(tep_nen.doc_zip(rac), [])

	def test_co_mat_khau(self):
		nen = bytearray(zip_cua(a_xml=xml()))
		nen[nen.index(b"PK\x01\x02") + 8] |= 1
		nen[6] |= 1
		self.assertEqual(tep_nen.doc_zip(bytes(nen)), [])

	def test_bom_zip(self):
		"""File bung ra quá hạn bị bỏ, các file khác vẫn đọc; tổng dung lượng và số file cũng có hạn."""
		with patch.object(tep_nen, "CO_TOI_DA", 1000):
			nen = zip_cua(bom_xml=b"0" * 5000, a_xml=b"<a/>")
			self.assertEqual(tep_nen.doc_zip(nen), [("a.xml", b"<a/>")])
		with patch.object(tep_nen, "TONG_TOI_DA", 1000):
			self.assertEqual(len(tep_nen.doc_zip(zip_cua(a_xml=b"0" * 900, b_xml=b"0" * 900))), 1)
		with patch.object(tep_nen, "SO_TEP_TOI_DA", 3):
			self.assertEqual(len(tep_nen.doc_zip(zip_cua(**{f"a{i}_xml": b"x" for i in range(9)}))), 3)

	def test_mot_file_hong_khong_mat_file_khac(self):
		nen = bytearray(zip_cua(a_xml=b"<a/>", a_pdf=b"%PDF"))
		nen[nen.index(b"PK\x03\x04", 4) + 14] ^= 0xFF  # sai mã kiểm CRC của file PDF ở đầu mục
		nen[nen.rindex(b"PK\x01\x02") + 16] ^= 0xFF
		self.assertEqual(tep_nen.doc_zip(bytes(nen)), [("a.xml", b"<a/>")])

	def test_kieu_nen_la_bi_bo_qua(self):
		"""LZMA hỏng báo một loại lỗi riêng, từng làm dừng cả email 07:30."""
		for kieu in (zipfile.ZIP_BZIP2, zipfile.ZIP_LZMA):
			ra = BytesIO()
			with zipfile.ZipFile(ra, "w") as nen:
				nen.writestr("la.xml", xml(), compress_type=kieu)
				nen.writestr("a.xml", b"<a/>")
			hong = bytearray(ra.getvalue())
			dau = hong.index(b"la.xml") + len("la.xml")
			hong[dau + 12 : dau + 60] = b"\xff" * 48
			for noi_dung in (ra.getvalue(), bytes(hong)):
				self.assertEqual(tep_nen.doc_zip(noi_dung), [("a.xml", b"<a/>")])


class TestDocXml(FrappeTestCase):
	def test_doc_du_truong(self):
		(hd,) = doc_xml.doc(xml())
		self.assertEqual((hd.so, hd.ky_hieu, hd.mst_ban, hd.mst_mua), ("649", "C26TAA", MST_NCC, MST_TA))
		self.assertEqual(hd.tong_tien, 1080000)
		self.assertTrue(hd.ky_so_nguoi_ban)
		self.assertEqual(len(hd.dong), 3)

	def test_doc_ca_khi_co_khong_gian_ten_va_boc_thong_diep(self):
		self.assertEqual(len(doc_xml.doc(xml(boc=True))), 1)
		co_ns = xml().replace(b"<HDon>", b'<HDon xmlns="http://kekhaithue.gdt.gov.vn/HDDT">')
		self.assertEqual(doc_xml.doc(co_ns)[0].so, "649")

	def test_file_khong_phai_hoa_don(self):
		for rac in (b"", b"khong phai xml", b"<a/>", b"<HDon></HDon>", None):
			self.assertEqual(doc_xml.doc(rac), [])

	def test_tu_choi_doctype(self):
		"""File của người ngoài: không phân giải entity (đọc file máy chủ, bom XML)."""
		doc = (
			b'<?xml version="1.0"?><!DOCTYPE a [<!ENTITY x SYSTEM "file:///etc/passwd">]>'
			+ xml().split(b"\n", 1)[1]
		)
		self.assertEqual(doc_xml.doc(doc.replace(b"649", b"&x;")), [])


class CoSan(FrappeTestCase):
	"""Hộp thư, công ty, nhà cung cấp; email gửi đi được chụp lại thay vì gửi."""

	SHOW_TRANSACTION_COMMIT_WARNINGS = True

	def setUp(self):
		frappe.db.rollback()
		frappe.db.set_value("Company", COMPANY, "tax_id", MST_TA)
		if not frappe.db.exists("Email Account", HOP_THU):
			hop = frappe.get_doc(
				{
					"doctype": "Email Account",
					"email_account_name": HOP_THU,
					"email_id": "hop.hoa.don@miyano.test",
					"enable_incoming": 0,
				}
			)
			hop.insert(ignore_permissions=True)
		self.cai_dat = frappe.get_single(SETTINGS_DOCTYPE)
		self.cai_dat.update(
			{
				"enabled": 0,
				"auto_send_invoice": 0,
				"read_incoming_invoices": 1,
				"incoming_email_account": HOP_THU,
				"buyer_legal_names": "CÔNG TY TNHH MIYANO VIỆT NAM",
				"buyer_legal_addresses": DIA_CHI_TA,
			}
		)
		self.cai_dat.set("notify_on_error", [{"user": "Administrator"}])
		self.cai_dat.save(ignore_permissions=True)
		self.ncc = self._ncc(NCC, MST_NCC)

		p = patch.object(frappe, "sendmail")
		self.sendmail = p.start()
		self.addCleanup(p.stop)
		self.addCleanup(frappe.db.rollback)

	def _ncc(self, ten, mst):
		doc = frappe.get_doc(
			{
				"doctype": "Supplier",
				"supplier_name": ten,
				"supplier_group": frappe.db.get_value("Supplier Group", {"is_group": 0}),
				"tax_id": mst,
			}
		)
		doc.flags.ignore_permissions = doc.flags.ignore_mandatory = True
		return doc.insert().name

	def _thu(self, tieu_de="Hóa đơn", **tep):
		thu = frappe.get_doc(
			{
				"doctype": "Communication",
				"communication_type": "Communication",
				"communication_medium": "Email",
				"sent_or_received": "Received",
				"subject": tieu_de,
				"sender": "ncc@example.com",
				"email_account": HOP_THU,
				"communication_date": now_datetime(),
			}
		).insert(ignore_permissions=True)
		ra = []
		for ten, noi_dung in tep.items():
			ra.append(
				frappe.get_doc(
					{
						"doctype": "File",
						"file_name": ten.replace("_", "."),
						"attached_to_doctype": "Communication",
						"attached_to_name": thu.name,
						"is_private": 1,
						"content": noi_dung,
					}
				).insert(ignore_permissions=True)
			)
		return thu, ra

	def _nhan(self, **thay):
		"""Thư có một XML và một PDF, xử lý như việc nền. Trả bản ghi mới, None nếu không tạo."""
		_thu, (tep, _pdf) = self._thu(hd_xml=xml(**thay), hd_pdf=pdf(thay))
		truoc = set(frappe.get_all(DT, pluck="name"))
		nhan.doc_tep(tep.name)
		moi = set(frappe.get_all(DT, pluck="name")) - truoc
		return frappe.get_doc(DT, moi.pop()) if moi else None

	def _ma(self, doc):
		return [(f.level, f.code) for f in doc.findings]


class TestSauTinhHuong(CoSan):
	def test_1_hoa_don_dung(self):
		doc = self._nhan()
		self.assertEqual((doc.status, self._ma(doc)), ("Hợp lệ", []))
		self.assertEqual((doc.supplier, doc.company, doc.grand_total), (self.ncc, COMPANY, 1080000))
		self.sendmail.assert_not_called()
		tep = frappe.get_all(
			"File", {"attached_to_doctype": DT, "attached_to_name": doc.name}, pluck="file_name"
		)
		self.assertEqual(sorted(t.rsplit(".", 1)[1] for t in tep), ["pdf", "xml"])

	def test_2_sai_mst_nguoi_mua(self):
		doc = self._nhan(mst_mua=MST_TA_SAI)
		self.assertEqual((doc.status, self._ma(doc)), ("Sai", [("Sai", "BUYER_TAX_ID")]))
		self.sendmail.assert_called_once()
		self.assertIn(doc.name, self.sendmail.call_args.kwargs["message"])
		self.assertTrue(frappe.db.get_value(DT, doc.name, "alerted"))

	def test_3_ncc_cung_ten_khac_mst(self):
		doc = self._nhan(mst_ban=MST_KHAC)
		self.assertEqual((doc.status, self._ma(doc)), ("Sai", [("Sai", "SUPPLIER_TAX_ID")]))
		self.sendmail.assert_called_once()

	def test_4_ncc_chua_co(self):
		doc = self._nhan(mst_ban=MST_KHAC, ten_ban="Công ty chưa có trên ERP")
		self.assertEqual((doc.status, self._ma(doc)), ("Cần xem", [("Cần xem", "SUPPLIER")]))
		self.sendmail.assert_not_called()

	def test_5_gui_lai(self):
		self.assertTrue(self._nhan())
		self.assertIsNone(self._nhan())
		self.assertEqual(frappe.db.count(DT, {"seller_tax_id": MST_NCC, "invoice_no": "649"}), 1)
		self.sendmail.assert_not_called()

	def test_6_thu_chi_co_pdf(self):
		thu, _tep = self._thu("Hóa đơn GTGT", hd_pdf=pdf("chi pdf"))
		co_xml, _tep = self._thu("Thư có XML", hd_xml=xml())
		ds = nhan.bao_thu_khong_co_xml(today())
		self.assertIn(thu.name, ds)
		self.assertNotIn(co_xml.name, ds)
		self.sendmail.assert_called_once()
		self.assertEqual(frappe.db.count(DT, {"communication": thu.name}), 0)


class TestKiemTra(CoSan):
	def test_trung_so_khac_tien(self):
		dau = self._nhan()
		doc = self._nhan(tong="2160000", hang="2000000", thue="160000", dong=[("1", "2000000")])
		self.assertEqual(self._ma(doc), [("Sai", "DUPLICATE")])
		self.assertEqual(nhan.kiem_tra_lai_ban_ghi(dau.name), "Hợp lệ")  # bản nhận trước không bị vạ lây

	def test_nguoi_ban_khac_co_cung_so_va_ky_hieu(self):
		self._nhan()
		self._ncc("_Test NCC Đầu Vào Khác", MST_KHAC)
		doc = self._nhan(mst_ban=MST_KHAC, ten_ban="_Test NCC Đầu Vào Khác")
		self.assertEqual((doc.status, self._ma(doc)), ("Hợp lệ", []))

	def test_mst_nguoi_ban(self):
		for mst in ("", "01081923", "0108192308"):
			doc = self._nhan(mst_ban=mst, ten_ban="Người bán lạ", so=f"9{len(mst)}")
			self.assertIn(("Sai", "SELLER_TAX_ID"), self._ma(doc), mst)
		ho = self._nhan(mst_ban="001085012345", ten_ban="Hộ kinh doanh X", so="77")
		self.assertNotIn(("Sai", "SELLER_TAX_ID"), self._ma(ho))

	def test_chi_nhanh_cua_nha_cung_cap(self):
		doc = self._nhan(mst_ban=MST_NCC + "-001", ten_ban="Chi nhánh An Hưng")
		self.assertEqual((doc.status, doc.supplier), ("Hợp lệ", self.ncc))

	def test_ncc_chua_khai_mst(self):
		frappe.db.set_value("Supplier", self.ncc, "tax_id", "")
		doc = self._nhan()
		self.assertEqual((self._ma(doc), doc.supplier), ([("Cần xem", "SUPPLIER")], self.ncc))
		# Bổ sung mã số thuế rồi kiểm tra lại thì hết báo.
		frappe.db.set_value("Supplier", self.ncc, "tax_id", MST_NCC)
		nhan.kiem_tra_lai_chua_xu_ly()
		self.assertEqual(frappe.db.get_value(DT, doc.name, "status"), "Hợp lệ")

	def test_ten_nguoi_mua(self):
		self.assertEqual(self._nhan(ten_mua="Cty TNHH Miyano Viêt Nam.").status, "Hợp lệ")
		doc = self._nhan(ten_mua="Công ty TNHH Medcons", so="650")
		self.assertEqual(self._ma(doc), [("Cần xem", "BUYER_NAME")])

	def test_dia_chi_nguoi_mua(self):
		cung_noi = (
			"Số 8, Khu K5, Ngõ 12/34, Đường Hoa Thụy, Phường Mẫu Đơn, Thành phố Hà Nội, Việt Nam",
			"số 8, khu K5, ngõ 12/34, đường Hoa Thụy,P. Mẫu Đơn,TP. Hà Nội.",
			"8 Khu K5 ngõ 12/34 Hoa Thuỵ, Mẫu Đơn, Hà Nội",
		)
		for so, dia_chi in enumerate(cung_noi, 1):
			self.assertEqual(self._ma(self._nhan(so=str(so), dia_chi_mua=dia_chi)), [], dia_chi)
		khac_noi = (
			"",
			"Số 8 dãy B, khu TT K5, ngõ 12/34, đường Hoa Thụy, Phường Mẫu Đơn, TP Hà Nội, Việt Nam",
			"Số 9, Khu K5, ngõ 12/34, đường Hoa Thụy, Phường Mẫu Đơn, TP Hà Nội",
		)
		for so, dia_chi in enumerate(khac_noi, 11):
			doc = self._nhan(so=str(so), dia_chi_mua=dia_chi)
			self.assertEqual(self._ma(doc), [("Cần xem", "BUYER_ADDRESS")], dia_chi)
			self.assertEqual(doc.buyer_address or "", dia_chi)
		self.cai_dat.buyer_legal_addresses = ""
		self.cai_dat.save(ignore_permissions=True)
		self.assertEqual(self._ma(self._nhan(so="21", dia_chi_mua="Nơi khác")), [])

	def test_ten_nguoi_ban(self):
		frappe.db.set_value("Supplier", self.ncc, "supplier_name", "CTCP Dịch vụ & Thương mại ABC")
		doc = self._nhan(so="1", ten_ban="CÔNG TY CỔ PHẦN DỊCH VỤ VÀ THƯƠNG MẠI ABC")
		self.assertEqual(self._ma(doc), [])
		self.assertEqual(
			kiem_tra.chuan_ten("CT TNHH Thử Nghiệm"), kiem_tra.chuan_ten("CÔNG TY TNHH THỬ NGHIỆM")
		)
		doc = self._nhan(so="2", ten_ban="CÔNG TY CỔ PHẦN KHÁC")
		self.assertEqual(self._ma(doc), [("Cần xem", "SELLER_NAME")])
		self.sendmail.assert_not_called()

	def test_dia_chi_nguoi_ban(self):
		self.assertEqual(self._ma(self._nhan(so="1", dia_chi_ban="Số 5, Hà Nội")), [])  # ERP chưa có địa chỉ
		frappe.get_doc(
			{
				"doctype": "Address",
				"address_title": NCC,
				"address_type": "Billing",
				"address_line1": "Số nhà Y9-2, Khu B, Tập thể ĐH Thử Nghiệm, P. Cũ",
				"city": "Hà Nội",
				"country": "Vietnam",
				"links": [{"link_doctype": "Supplier", "link_name": self.ncc}],
			}
		).insert(ignore_permissions=True)
		# Phường đổi tên sau sáp nhập thì không báo.
		moi = "số nhà Y9-2, Khu B, Tập thể Đại học Thử Nghiệm, Phường Mới, Thành phố Hà Nội"
		self.assertEqual(self._ma(self._nhan(so="2", dia_chi_ban=moi)), [])
		doc = self._nhan(so="3", dia_chi_ban="Số 77 Phố Thử, Hà Nội")
		self.assertEqual(self._ma(doc), [("Cần xem", "SELLER_ADDRESS")])
		self.sendmail.assert_not_called()

	def test_dong_thanh_toan_bang_diem(self):
		"""Hãng taxi ghi phần trả bằng điểm là một dòng số dương."""
		doc = self._nhan(
			dong=[("5", "1500000", "Cước phí vận chuyển"), ("5", "500000", "Thanh toán bằng điểm_Cước")]
		)
		self.assertEqual(self._ma(doc), [])

	def test_thue_lech_vai_tram_dong_khong_gui_email(self):
		doc = self._nhan(so="1", thue="80400", tong="1080400")
		self.assertEqual(self._ma(doc), [("Cần xem", "TAX_ROUNDING")])
		self.sendmail.assert_not_called()
		self._nhan(so="2", thue="82000", tong="1082000")
		self.sendmail.assert_called_once()

	def test_hai_nhom_thue_sai_bu_nhau(self):
		(hd,) = doc_xml.doc(xml())
		so = type(hd.tien_thue)

		def ma(*tien_thue):
			hd.nhom_thue = [
				frappe._dict(thue_suat=so(8), tien_hang=so(500000), tien_thue=so(t)) for t in tien_thue
			]
			return [p.code for p in kiem_tra.kiem_tra(hd).phat_hien]

		self.assertEqual(ma(40000, 40000), [])
		self.assertEqual(ma(90000, -10000), ["TAX"])
		self.assertEqual(ma(40300, 39700), ["TAX_ROUNDING"])

	def test_so_tien(self):
		cho = {
			"TOTAL": dict(tong="1090000"),
			"LINES": dict(dong=[("1", "900000")]),
			"TAX": dict(thue="100000", tong="1100000"),
		}
		for so, (ma, thay) in enumerate(cho.items(), 1):
			self.assertEqual(self._ma(self._nhan(so=str(so), **thay)), [("Cần xem", ma)], ma)

	def test_chiet_khau_va_phi_khong_bao_nham(self):
		dong_ck = self._nhan(so="1", dong=[("1", "1100000"), ("3", "100000"), ("2", "50000")])
		tong_ck = self._nhan(so="2", dong=[("1", "1100000")], them_tien="<TTCKTMai>100000</TTCKTMai>")
		phi = self._nhan(
			so="3",
			tong="1130000",
			them_tien="<DSLPhi><LPhi><TLPhi>Phí</TLPhi><TPhi>50000</TPhi></LPhi></DSLPhi>",
		)
		lam_tron = self._nhan(so="4", dong=[("1", "600001"), ("1", "400000")])
		for doc in (dong_ck, tong_ck, phi, lam_tron):
			self.assertEqual(self._ma(doc), [], doc.invoice_no)

	def test_hinh_thuc(self):
		doc = self._nhan(so="1", ma_cqt="", chu_ky="")
		self.assertEqual(self._ma(doc), [("Cần xem", "TAX_AUTHORITY_CODE"), ("Cần xem", "SIGNATURE")])
		self.assertEqual(self._ma(self._nhan(so="2", ky_hieu="K26TAA", ma_cqt="")), [])
		# Hóa đơn máy tính tiền không bắt buộc có chữ ký số.
		self.assertEqual(self._ma(self._nhan(so="3", ky_hieu="C26MHD", chu_ky="")), [])
		doc = self._nhan(
			so="4",
			lien_quan="<TTHDLQuan><TCHDon>2</TCHDon><KHHDCLQuan>C26TAA</KHHDCLQuan><SHDCLQuan>9</SHDCLQuan></TTHDLQuan>",
		)
		self.assertEqual((self._ma(doc), doc.relation_type), ([("Cần xem", "RELATED")], "Điều chỉnh"))

	def test_chua_khai_mst_cong_ty(self):
		frappe.db.sql("update `tabCompany` set tax_id = ''")
		self.assertEqual(self._ma(self._nhan()), [("Cần xem", "BUYER_TAX_ID")])

	def test_hoa_don_mua(self):
		"""576, 614 trong kế hoạch: Cần xem cho tới khi điền số hóa đơn vào hóa đơn mua."""
		hdm = frappe.new_doc("Purchase Invoice")
		hdm.update(
			{
				"supplier": self.ncc,
				"company": COMPANY,
				"posting_date": today(),
				"grand_total": 1080003,
				"docstatus": 0,
			}
		)
		hdm.name = "_TEST-HDM-DAU-VAO"
		hdm.db_insert()
		doc = self._nhan()
		self.assertEqual((self._ma(doc), doc.purchase_invoice), ([("Cần xem", "PURCHASE_INVOICE")], hdm.name))

		hdm.db_set("bill_no", "00000649")
		self.assertEqual(nhan.kiem_tra_lai_ban_ghi(doc.name), "Hợp lệ")

		hdm.db_set("grand_total", 999)
		self.assertEqual(nhan.kiem_tra_lai_ban_ghi(doc.name), "Cần xem")


class TestThayThe(CoSan):
	def _tinh(self, doc):
		doc.reload()
		return doc.status, self._ma(doc)

	def test_ban_goc_ve_truoc(self):
		goc = self._nhan(so="00000101")
		self.assertEqual(goc.status, "Hợp lệ")
		moi = self._nhan(so="00000102", tong="1080001", lien_quan=thay_the("101"))
		self.assertEqual(self._tinh(moi), ("Cần xem", [("Cần xem", "RELATED")]))
		self.assertEqual(self._tinh(goc), ("Cần xem", [("Cần xem", "REPLACED")]))
		self.assertIn("00000102", goc.findings[0].message)
		self.sendmail.assert_called_once()
		self.assertIn(goc.name, self.sendmail.call_args.kwargs["message"])
		nhan.kiem_tra_lai_chua_xu_ly()
		self.sendmail.assert_called_once()

	def test_ban_goc_ve_sau(self):
		self._nhan(so="102", tong="1080001", lien_quan=thay_the("00000101"))
		goc = self._nhan(so="00000101")
		self.assertEqual(self._ma(goc), [("Cần xem", "REPLACED")])
		self.sendmail.assert_called_once()

	def test_ban_goc_da_xu_ly_thi_mo_lai(self):
		goc = self._nhan(so="101", mst_mua=MST_TA_SAI)
		goc.reload()
		goc.processed = 1
		goc.save()
		self.sendmail.reset_mock()
		self._nhan(so="102", lien_quan=thay_the("101"))
		goc.reload()
		self.assertEqual((goc.processed, goc.processed_by), (0, None))
		self.assertIn(("Cần xem", "REPLACED"), self._ma(goc))
		self.sendmail.assert_called_once()

	def test_khong_va_lay_hoa_don_khac(self):
		self._ncc("_Test NCC Đầu Vào Khác", MST_KHAC)
		khac_ncc = self._nhan(so="101", mst_ban=MST_KHAC, ten_ban="_Test NCC Đầu Vào Khác")
		khac_ky_hieu = self._nhan(so="101", ky_hieu="C26TBB")
		khac_so = self._nhan(so="1101")
		self._nhan(so="102", lien_quan=thay_the("101"))
		for doc in (khac_ncc, khac_ky_hieu, khac_so):
			self.assertEqual(self._tinh(doc), ("Hợp lệ", []))

	def test_dieu_chinh_khong_gui_email(self):
		goc = self._nhan(so="101")
		self._nhan(so="102", lien_quan=thay_the("101", loai="2"))
		self.assertEqual(self._tinh(goc), ("Cần xem", [("Cần xem", "ADJUSTED")]))
		self.sendmail.assert_not_called()

	def test_dieu_chinh_khong_mo_lai_ban_da_xu_ly(self):
		goc = self._nhan(so="101")
		goc.reload()
		goc.processed = 1
		goc.save()
		self._nhan(so="102", lien_quan=thay_the("101", loai="2"))
		self.assertEqual(self._tinh(goc), ("Cần xem", [("Cần xem", "ADJUSTED")]))
		self.assertEqual((goc.processed, goc.processed_by), (1, "Administrator"))


class TestNhan(CoSan):
	def test_hook_nhan_file_zip(self):
		self.assertEqual(len(self._hook(hd_zip=zip_cua(a_xml=xml()))), 1)

	def _nhan_zip(self, **tep):
		_thu, (nen,) = self._thu("Hóa đơn", hd_zip=zip_cua(**tep))
		return _thu, [frappe.get_doc(DT, ten) for ten in nhan.nhan_tep(nen.name)]

	def _tep_cua(self, doc):
		return sorted(
			frappe.get_all(
				"File", {"attached_to_doctype": DT, "attached_to_name": doc.name}, pluck="file_name"
			)
		)

	def test_zip_mot_hoa_don(self):
		thu, (doc,) = self._nhan_zip(ban_the_hien_pdf=pdf("zip"), hd1_xml=xml())
		self.assertEqual((doc.status, doc.communication), ("Hợp lệ", thu.name))
		self.assertEqual([t.rsplit(".", 1)[1] for t in self._tep_cua(doc)], ["pdf", "xml"])
		self.assertEqual(nhan.kiem_tra_lai_ban_ghi(doc.name), "Hợp lệ")
		self.assertNotIn(thu.name, nhan.bao_thu_khong_co_xml(today()))

	def test_zip_nhieu_hoa_don(self):
		_thu, cac_doc = self._nhan_zip(
			a_xml=xml(so="1"), b_xml=xml(so="2"), a_pdf=pdf("zip a"), b_pdf=pdf("zip b")
		)
		self.assertEqual([d.invoice_no for d in cac_doc], ["1", "2"])
		for doc, goc in zip(cac_doc, "ab", strict=True):
			self.assertEqual({t[0] for t in self._tep_cua(doc)}, {goc})

	def test_zip_co_ban_de_xem_khong_chu_ky(self):
		_thu, (doc,) = self._nhan_zip(hd_view_xml=xml(chu_ky=""), hd_xml=xml())
		self.assertEqual((doc.status, doc.has_seller_signature), ("Hợp lệ", 1))

	def test_zip_khong_doc_duoc_thi_nam_trong_email_buoi_sang(self):
		lzma = BytesIO()
		with zipfile.ZipFile(lzma, "w", zipfile.ZIP_LZMA) as nen:
			nen.writestr("hd.xml", xml())
		for noi_dung in (b"Rar!khong phai zip", lzma.getvalue()):
			thu, _tep = self._thu("Hóa đơn", hd_zip=noi_dung)
			self.assertIn(thu.name, nhan.bao_thu_khong_co_xml(today()))

	def test_loi_ten_va_so_tien_cung_gui_email(self):
		for so, thay in enumerate((dict(ten_mua="Công ty khác"), dict(tong="1090000")), 1):
			self.sendmail.reset_mock()
			doc = self._nhan(so=str(so), **thay)
			self.assertEqual(doc.status, "Cần xem")
			self.sendmail.assert_called_once()
			self.assertIn(doc.name, self.sendmail.call_args.kwargs["message"])

	def test_them_loai_loi_moi_thi_bao_lai(self):
		doc = self._nhan(mst_mua=MST_TA_SAI, ten_mua="Công ty TNHH Medcons")
		self.sendmail.assert_called_once()
		self.cai_dat.buyer_legal_addresses = "Số 1, phố Khác"
		self.cai_dat.save(ignore_permissions=True)
		nhan.kiem_tra_lai_chua_xu_ly()
		self.assertEqual(self.sendmail.call_count, 2)
		nhan.kiem_tra_lai_chua_xu_ly()
		self.assertEqual(self.sendmail.call_count, 2)
		self.assertTrue(frappe.db.get_value(DT, doc.name, "alerted"))

	def test_doc_thu_cu_kiem_tra_lai_ban_da_nhan(self):
		"""Bản Hợp lệ đã có hóa đơn mua không nằm trong việc 07:30, nên nút này phải kiểm tra lại."""
		self.cai_dat.buyer_legal_addresses = ""
		self.cai_dat.save(ignore_permissions=True)
		doc = self._nhan(dia_chi_mua="Nơi khác")
		frappe.db.set_value(DT, doc.name, {"purchase_invoice": "X", "buyer_address": None})
		self.cai_dat.reload()
		self.cai_dat.buyer_legal_addresses = DIA_CHI_TA
		self.cai_dat.save(ignore_permissions=True)
		self.assertEqual(nhan.chay_thu_cu(90), [])
		doc.reload()
		self.assertEqual((self._ma(doc), doc.buyer_address), ([("Cần xem", "BUYER_ADDRESS")], "Nơi khác"))
		self.sendmail.assert_called_once()

	def _hook(self, **kw):
		with patch.object(frappe, "enqueue") as enqueue:
			self._thu(**kw)
		return [c for c in enqueue.call_args_list if "dau_vao" in str(c.args)]

	def test_hook_chi_nhan_xml_cua_hop_hoa_don(self):
		self.assertEqual(len(self._hook(hd_xml=xml(), hd_pdf=pdf("hook"))), 1)
		self.cai_dat.db_set("read_incoming_invoices", 0)
		frappe.clear_document_cache(SETTINGS_DOCTYPE, SETTINGS_DOCTYPE)
		self.assertEqual(self._hook(hd_xml=xml()), [])

	def test_hook_loi_khong_lam_hong_viec_luu_file(self):
		with patch.object(nhan, "cai_dat", side_effect=Exception("hong")):
			_thu, (tep,) = self._thu(hd_xml=xml())
		self.assertTrue(frappe.db.exists("File", tep.name))

	def test_bo_qua_hoa_don_ban_cua_cong_ty(self):
		self.assertIsNone(self._nhan(mst_ban=MST_TA, mst_mua=MST_NCC))

	def test_pdf_hong_khong_lam_mat_hoa_don(self):
		goc = nhan._dinh_kem

		def dinh_kem(ten, ten_tep, noi_dung):
			if ten_tep.endswith("pdf"):
				raise frappe.ValidationError("PDF hỏng")
			goc(ten, ten_tep, noi_dung)

		with patch.object(nhan, "_dinh_kem", dinh_kem):
			doc = self._nhan()
		self.assertEqual(doc.status, "Hợp lệ")

	def test_noi_dung_luon_la_tieng_viet(self):
		cu = frappe.local.lang
		self.addCleanup(setattr, frappe.local, "lang", cu)
		frappe.local.lang = "en"
		doc = self._nhan(mst_mua=MST_TA_SAI)
		self.assertIn("Mã số thuế người mua", doc.findings[0].message)
		self.assertIn("Hóa đơn đầu vào", self.sendmail.call_args.kwargs["subject"])
		self.assertEqual(frappe.local.lang, "en")

	def test_viec_nen_van_la_tieng_viet(self):
		"""Frappe v16 đặt ngôn ngữ của việc nền ở lần dịch đầu tiên; v15 không có bước này."""
		cu, viec = frappe.local.lang, getattr(frappe.local, "job", None)
		self.addCleanup(setattr, frappe.local, "job", viec)
		self.addCleanup(setattr, frappe.local, "lang", cu)
		frappe.local.job = frappe._dict(user="Administrator", lang_resolved=False)
		frappe.local.lang = "en"
		doc = self._nhan(mst_mua=MST_TA_SAI)
		self.assertIn("Mã số thuế người mua", doc.findings[0].message)

	def test_canh_bao_mot_lan_va_bo_qua_ban_da_xu_ly(self):
		doc = self._nhan(mst_mua=MST_TA_SAI)
		nhan.kiem_tra_lai_chua_xu_ly()
		self.sendmail.assert_called_once()
		doc.reload()
		doc.processed = 1
		doc.save()
		self.assertEqual(doc.processed_by, frappe.session.user)
		with patch.object(nhan, "kiem_tra_lai_ban_ghi") as lai:
			nhan.kiem_tra_lai_chua_xu_ly()
		self.assertNotIn(doc.name, [c.args[0] for c in lai.call_args_list])

	def test_chua_gui_duoc_thi_lan_sau_bao_lai(self):
		self.sendmail.side_effect = Exception("SMTP")
		doc = self._nhan(mst_mua=MST_TA_SAI)
		self.assertFalse(frappe.db.get_value(DT, doc.name, "alerted"))
		self.sendmail.side_effect = None
		nhan.gui_canh_bao([doc.name])
		self.assertTrue(frappe.db.get_value(DT, doc.name, "alerted"))

	def test_doc_thu_cu_gop_mot_email(self):
		self._thu(a_xml=xml(so="1", mst_mua=MST_TA_SAI))
		self._thu(b_xml=xml(so="2", mst_mua=MST_TA_SAI), c_xml=xml(so="3"))
		cu, _tep = self._thu(d_xml=xml(so="4"))
		cu.db_set("communication_date", add_days(now_datetime(), -100))
		self.assertEqual(len(nhan.chay_thu_cu(90)), 3)
		self.assertEqual(nhan.chay_thu_cu(90), [])
		self.sendmail.assert_called_once()

	def test_thu_cu_moi_lay_ve_khong_bi_bao(self):
		thu, _tep = self._thu("Hóa đơn", hd_pdf=pdf("cu"))
		thu.db_set("communication_date", add_days(now_datetime(), -30))
		self.assertNotIn(thu.name, nhan.bao_thu_khong_co_xml(today()))

	def test_cai_dat_bat_can_hop_thu_va_nguoi_nhan(self):
		for truong, trong in (("incoming_email_account", None), ("notify_on_error", [])):
			doc = frappe.get_single(SETTINGS_DOCTYPE)
			doc.set(truong, trong)
			self.assertRaises(frappe.MandatoryError, doc.save)

	def test_mat_xml_thi_khong_kiem_tra_lai(self):
		doc = self._nhan()
		for t in frappe.get_all(
			"File", {"attached_to_doctype": DT, "attached_to_name": doc.name}, pluck="name"
		):
			frappe.db.delete("File", t)
		self.assertRaises(frappe.ValidationError, nhan.kiem_tra_lai_ban_ghi, doc.name)


def xml_cu(**thay):
	"""XML dạng cũ mà MISA còn trả cho một số người bán."""
	d = frappe._dict(so="00000123", mst_ban=MST_NCC, ten_ban=NCC.upper(), tong="1050000", loai="1")
	d.update(thay)
	return f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<inv:invoice xmlns:inv="http://laphoadon.gdt.gov.vn/2014/09/invoicexml/v1"><inv:invoiceData id="data">
<inv:templateCode>1</inv:templateCode><inv:invoiceSeries>1C26TYY</inv:invoiceSeries>
<inv:invoiceName>Hóa đơn giá trị gia tăng</inv:invoiceName>
<inv:invoiceIssuedDate>2026-12-08T00:00:00</inv:invoiceIssuedDate><inv:currencyCode>VND</inv:currencyCode>
<inv:adjustmentType>{d.loai}</inv:adjustmentType><inv:sellerLegalName>{d.ten_ban}</inv:sellerLegalName>
<inv:sellerTaxCode>{d.mst_ban}</inv:sellerTaxCode>
<inv:buyerLegalName>CÔNG TY TNHH MIYANO VIỆT NAM</inv:buyerLegalName><inv:buyerTaxCode>{MST_TA}</inv:buyerTaxCode>
<inv:buyerAddressLine>{DIA_CHI_TA}</inv:buyerAddressLine>
<inv:items><inv:item><inv:itemTotalAmountWithoutVat>1000000 </inv:itemTotalAmountWithoutVat>
<inv:vatPercentage>5</inv:vatPercentage><inv:vatAmount>50000 </inv:vatAmount><inv:promotion>0</inv:promotion>
</inv:item></inv:items><inv:totalAmountWithoutVAT>1000000 </inv:totalAmountWithoutVAT>
<inv:totalVATAmount>50000 </inv:totalVATAmount><inv:totalAmountWithVAT>{d.tong} </inv:totalAmountWithVAT>
<inv:discountAmount>0 </inv:discountAmount><inv:invoiceNumber>{d.so}</inv:invoiceNumber></inv:invoiceData>
<Signature Id="seller" xmlns="http://www.w3.org/2000/09/xmldsig#"/></inv:invoice>"""


class TraLoi:
	def __init__(self, kq=None, status_code=200):
		self.kq, self.status_code = kq, status_code

	def json(self):
		if self.kq is None:
			raise ValueError
		return self.kq


class TestTraCuu(CoSan):
	"""Lấy XML bằng mã tra cứu MISA. Không test nào ra mạng."""

	def setUp(self):
		super().setUp()
		self.cai_dat.lookup_xml_by_code = 1
		self.cai_dat.save(ignore_permissions=True)
		self._xoa_nho()
		self.addCleanup(self._xoa_nho)
		for dich, gia in (("requests.post", None), ("time.sleep", None)):
			p = patch.object(getattr(tra_cuu, dich.split(".")[0]), dich.split(".")[1], return_value=gia)
			gia_lap = p.start()
			self.addCleanup(p.stop)
			if dich == "requests.post":
				self.post = gia_lap

	def _xoa_nho(self):
		frappe.cache.delete_value(tra_cuu._KHOA_NGHI)
		frappe.cache.delete_value(tra_cuu._KHOA_MA)

	def _thu_misa(self, ma, noi_dung=None):
		thu, _tep = self._thu()
		link = f'<a href="https://www.meinvoice.vn/tra-cuu/?sc={ma}&amp;m=a@b.vn">Xem hoá đơn</a>'
		thu.db_set("content", noi_dung or link)
		return thu.name

	def _xml_cua(self, thu):
		return nhan._tep_cua_thu(thu, (".xml",))

	def test_tim_ma(self):
		self.assertEqual(
			tra_cuu.ma_trong_thu(
				'<a href="https://www.meinvoice.vn/tra-cuu/?m=a@b.vn&amp;sc=MAGIA0000002">x</a>'
			),
			"MAGIA0000002",
		)
		chu = (
			"Mã cơ quan thuế: 00AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA<br>Hoặc tra cứu tại: "
			"<a>https://www.meinvoice.vn/tra-cuu</a> với mã: <b>MAGIA0000001</b><br>Trân trọng"
		)
		self.assertEqual(tra_cuu.ma_trong_thu(chu), "MAGIA0000001")
		self.assertEqual(
			tra_cuu.ma_trong_thu("https://www.meinvoice.vn/tra-cuu và nhập mã số: MAGIA0000003"),
			"MAGIA0000003",
		)
		for khong in ("", None, "https://gia-mao.vn/?sc=MAGIA0000002", "mã số: MAGIA0000003"):
			self.assertIsNone(tra_cuu.ma_trong_thu(khong))

	def test_tai_ve_thanh_hoa_don(self):
		thu = self._thu_misa("MAGIA0000002")
		self.post.return_value = TraLoi({"success": True, "data": xml().decode()})
		self.assertEqual(tra_cuu.tai_xml_con_thieu(), 1)
		# Chỉ gửi mã, tới địa chỉ cố định.
		self.assertEqual(self.post.call_args.args, (tra_cuu.DIA_CHI,))
		self.assertEqual(self.post.call_args.kwargs["data"], {"transactionID": "MAGIA0000002"})
		(tep,) = self._xml_cua(thu)
		(ten,) = nhan.nhan_tep(tep.name)
		doc = frappe.get_doc(DT, ten)
		self.assertEqual((doc.status, doc.communication), ("Hợp lệ", thu))
		# Đã có XML thì không tra nữa.
		self.assertEqual(tra_cuu.tai_xml_con_thieu(), 0)
		self.post.assert_called_once()

	def test_tat_thi_khong_ra_mang(self):
		self._thu_misa("MAGIA0000002")
		self.cai_dat.lookup_xml_by_code = 0
		self.cai_dat.save(ignore_permissions=True)
		self.assertEqual(tra_cuu.tai_xml_con_thieu(), 0)
		self.post.assert_not_called()

	def test_bi_chan_thi_nghi(self):
		self._thu_misa("MAAAAAAAAAA1")
		self._thu_misa("MAAAAAAAAAA2")
		self.post.return_value = TraLoi(status_code=429)
		tra_cuu.tai_xml_con_thieu()
		tra_cuu.tai_xml_con_thieu()
		self.post.assert_called_once()

	def test_sai_ma_thi_bo_va_dung_truoc_captcha(self):
		for i in range(4):
			self._thu_misa(f"MSAIAAAAAAA{i}")
		self.post.side_effect = [
			TraLoi({"success": False, "errorCode": "InvalidTransactionID", "customData": n})
			for n in (1, 2, 3)
		]
		tra_cuu.tai_xml_con_thieu()
		self.assertEqual(self.post.call_count, 2)
		self.assertTrue(frappe.cache.get_value(tra_cuu._KHOA_NGHI))
		frappe.cache.delete_value(tra_cuu._KHOA_NGHI)
		cac_ma_cu = [c.kwargs["data"]["transactionID"] for c in self.post.call_args_list]
		tra_cuu.tai_xml_con_thieu()
		self.assertNotIn(self.post.call_args.kwargs["data"]["transactionID"], cac_ma_cu)

	def test_chua_co_thi_hen_lai(self):
		self._thu_misa("MCHOAAAAAAA1")
		self.post.return_value = TraLoi({"success": False, "errorCode": "NoneGrantCodeInvoice"})
		tra_cuu.tai_xml_con_thieu()
		tra_cuu.tai_xml_con_thieu()
		self.post.assert_called_once()
		with patch.object(
			tra_cuu, "now_datetime", return_value=frappe.utils.add_to_date(now_datetime(), hours=2)
		):
			tra_cuu.tai_xml_con_thieu()
		self.assertEqual(self.post.call_count, 2)

	def test_mat_mang_khong_tinh_la_loi_cua_ma(self):
		self._thu_misa("MMANGAAAAAA1")
		self.post.side_effect = tra_cuu.requests.ConnectionError
		tra_cuu.tai_xml_con_thieu()
		tra_cuu.tai_xml_con_thieu()
		self.assertEqual(self.post.call_count, 2)

	def test_moi_luot_co_han(self):
		for i in range(tra_cuu.MOI_LUOT + 2):
			self._thu_misa(f"MNHIEUAAAAA{i}")
		self.post.return_value = TraLoi({"success": True, "data": None})
		tra_cuu.tai_xml_con_thieu()
		self.assertEqual(self.post.call_count, tra_cuu.MOI_LUOT)

	def test_xml_dang_cu(self):
		(hd,) = doc_xml.doc(xml_cu())
		self.assertEqual((hd.mau_so, hd.ky_hieu, hd.so, hd.tong_tien), ("1", "C26TYY", "00000123", 1050000))
		self.assertTrue(hd.ky_so_nguoi_ban)
		self.assertEqual(hd.dia_chi_mua, DIA_CHI_TA)
		kq = kiem_tra.kiem_tra(hd)
		self.assertEqual((kq.trang_thai, kq.phat_hien), ("Hợp lệ", []))
		sai_tong = kiem_tra.kiem_tra(doc_xml.doc(xml_cu(tong="1060000"))[0])
		self.assertEqual([p.code for p in sai_tong.phat_hien], ["TOTAL"])
		self.assertEqual(doc_xml.doc(xml_cu(loai="3"))[0].quan_he, "Thay thế")
