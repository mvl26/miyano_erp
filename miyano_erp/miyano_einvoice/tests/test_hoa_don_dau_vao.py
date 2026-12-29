# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Hóa đơn đầu vào: đọc XML, sáu tình huống kiểm thử của kế hoạch triển khai, cảnh báo, kiểm tra lại."""

from io import BytesIO
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, now_datetime, today

from miyano_erp.miyano_einvoice.dau_vao import doc_xml, kiem_tra, nhan
from miyano_erp.miyano_einvoice.fast_settings import SETTINGS_DOCTYPE
from miyano_erp.miyano_einvoice.tests.test_fixtures import COMPANY

HOP_THU = "_Test Hop Hoa Don"
MST_TA = "0109529507"
MST_TA_SAI = "0109529537"
MST_NCC = "0108192307"
MST_KHAC = "0102353068"
NCC = "_Test NCC Đầu Vào An Hưng"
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
	)
	d.update(thay)
	dong = "".join(
		f"<HHDVu><TChat>{t}</TChat><THHDVu>Hàng</THHDVu><ThTien>{tien}</ThTien></HHDVu>" for t, tien in d.dong
	)
	hd = f"""<HDon><DLHDon><TTChung><PBan>2.1.0</PBan><THDon>Hóa đơn giá trị gia tăng</THDon>
<KHMSHDon>1</KHMSHDon><KHHDon>{d.ky_hieu}</KHHDon><SHDon>{d.so}</SHDon><NLap>{d.ngay}</NLap>
<DVTTe>VND</DVTTe>{d.lien_quan}</TTChung><NDHDon><NBan><Ten>{d.ten_ban}</Ten><MST>{d.mst_ban}</MST></NBan>
<NMua><Ten>{d.ten_mua}</Ten><MST>{d.mst_mua}</MST></NMua><DSHHDVu>{dong}</DSHHDVu>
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


class TestNhan(CoSan):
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
