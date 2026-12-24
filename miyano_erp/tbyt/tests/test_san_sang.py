# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Sẵn sàng cho Ngày chạy: ba nhóm ưu tiên, báo cáo, thư lúc kích hoạt và báo khi không kích hoạt được.

Kích hoạt đổi cờ của mọi mặt hàng: mỗi bài chạy với `frappe.db.commit` bị cấm và kết thúc bằng rollback.
"""

import email
import json
from email.header import decode_header, make_header
from pathlib import Path
from unittest.mock import patch

import frappe
from frappe import _
from frappe.desk.query_report import run
from frappe.model.db_query import DatabaseQuery
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, add_months, formatdate, today

from miyano_erp.access.permissions.ui_roles import _set_custom_role
from miyano_erp.tbyt import cai_dat, co_mua_ban, constants, thu_ngay_chay
from miyano_erp.tbyt.co_mua_ban import tac_vu_hang_dem
from miyano_erp.tbyt.doctype.tbyt_marketing_authorization.test_tbyt_marketing_authorization import (
	make_authorization,
)
from miyano_erp.tbyt.report.san_sang_ngay_chay_tbyt import san_sang_ngay_chay_tbyt as bao_cao
from miyano_erp.tbyt.tests.test_item_fields import make_item, make_item_group
from miyano_erp.tbyt.tests.tien_ich import (
	chup_cai_dat,
	dat_nguoi_duyet,
	dat_trang_thai,
	tao_nguoi,
	tat_kiem_soat,
	tra_cai_dat,
	vao_ngay,
)

BAO_CAO = "San Sang Ngay Chay TBYT"
MA_TRAN = Path(__file__).resolve().parents[2] / "access" / "permissions" / "matrix"


class NenSanSang(FrappeTestCase):
	def setUp(self):
		self.addCleanup(frappe.db.rollback)
		self.addCleanup(tra_cai_dat, chup_cai_dat())
		self.addCleanup(frappe.clear_messages)
		self.addCleanup(frappe.set_user, "Administrator")
		self.enqueue = self._va(frappe, "enqueue")
		self._va(frappe.db, "commit", side_effect=AssertionError("test không được commit"))
		self._va(cai_dat.core_patches, "da_va", return_value=True)

		tat_kiem_soat()
		dat_nguoi_duyet("Administrator")
		self.suffix = frappe.generate_hash(length=6)
		self.nhom_1 = make_item_group(f"_Test TBYT SS1 {self.suffix}")
		self.nhom_2 = make_item_group(f"_Test TBYT SS2 {self.suffix}")
		self.chinh = tao_nguoi(f"tbyt-ss-chinh-{self.suffix}@example.com")
		self.du_phong = tao_nguoi(f"tbyt-ss-dp-{self.suffix}@example.com")
		self.mac_dinh = tao_nguoi(f"tbyt-ss-md-{self.suffix}@example.com")
		self._cai(bat_email=1, nguoi_nhan_mac_dinh=self.mac_dinh)
		self.thu_cu = set(frappe.get_all("Email Queue", pluck="name"))
		self.loi_cu = set(frappe.get_all("Error Log", pluck="name"))

	def _va(self, doi_tuong, ten, **thay):
		va = patch.object(doi_tuong, ten, **thay)
		self.addCleanup(va.stop)
		return va.start()

	def _cai(self, **gia_tri):
		for truong, moi in gia_tri.items():
			frappe.db.set_single_value(cai_dat.CAI_DAT, truong, moi)

	def _mat_hang(self, ma, trang_thai=constants.TT_CHUA_PHAN_LOAI, **truong):
		ten = make_item(f"_TEST-TBYT-SS-{ma}-{self.suffix}", item_group=self.nhom_1).name
		if truong:
			frappe.db.set_value("Item", ten, truong)
		dat_trang_thai(ten, trang_thai)
		return ten

	def _don(self, loai, mat_hang, docstatus=1, ngay=None, status=None, don=None, dong=None):
		mua = loai == "Purchase Order"
		ten = f"_TEST-SS-{frappe.generate_hash(length=8)}"
		frappe.get_doc(
			{
				"doctype": loai,
				"name": ten,
				("supplier_name" if mua else "customer_name"): "Đối tác <b>thử</b>",
				"transaction_date": ngay or today(),
				"docstatus": docstatus,
				"status": status or ("Draft" if not docstatus else "To Bill"),
				"grand_total": 987654321,
				**(don or {}),
			}
		).db_insert()
		for idx, ma in enumerate(mat_hang, 1):
			frappe.get_doc(
				{
					"doctype": f"{loai} Item",
					"name": f"{ten}-{idx}",
					"parent": ten,
					"parenttype": loai,
					"parentfield": "items",
					"idx": idx,
					"item_code": ma,
					"qty": 10,
					"rate": 987654321,
					"docstatus": docstatus,
					**(dong or {}),
				}
			).db_insert()
		return ten

	def _giao_dich_kho(self, mat_hang, ngay=None, da_huy=0):
		frappe.get_doc(
			{
				"doctype": "Stock Ledger Entry",
				"name": f"_TEST-SS-{frappe.generate_hash(length=8)}",
				"item_code": mat_hang,
				"posting_date": ngay or today(),
				"actual_qty": 1,
				"is_cancelled": da_huy,
				"docstatus": 1,
			}
		).db_insert()

	def _co_tay(self, mat_hang, han, hanh_dong="Bật", co="mua"):
		frappe.get_doc(
			{
				"doctype": "TBYT Manual Flag",
				"mat_hang": mat_hang,
				"co": co,
				"hanh_dong": hanh_dong,
				"ly_do": "test",
				"ngay_het_han": han,
			}
		).insert(ignore_permissions=True, ignore_mandatory=True)

	def _giao_nhom(self, nhom, chinh, du_phong=None):
		frappe.get_doc(
			{
				"doctype": "TBYT Item Group Owner",
				"item_group": nhom,
				"nguoi_chinh": chinh,
				"du_phong": du_phong,
			}
		).insert(ignore_permissions=True)

	def _luu(self, ngay):
		doc = frappe.get_doc(cai_dat.CAI_DAT)
		doc.ngay_chay = ngay
		return doc.save()

	def _thu(self) -> dict:
		"""`{người nhận: (tiêu đề, HTML)}` của các thư do bài test xếp; mỗi người chỉ được một thư."""
		thu = {}
		for ten in set(frappe.get_all("Email Queue", pluck="name")) - self.thu_cu:
			doc = frappe.get_doc("Email Queue", ten)
			goc = email.message_from_string(doc.message)
			html = next(
				p.get_payload(decode=True).decode() for p in goc.walk() if p.get_content_type() == "text/html"
			)
			(nguoi,) = [r.recipient for r in doc.recipients]
			self.assertNotIn(nguoi, thu)
			thu[nguoi] = (str(make_header(decode_header(goc["Subject"]))), html)
		return thu

	def _loi(self):
		return [
			d.method
			for d in frappe.get_all("Error Log", fields=["name", "method"])
			if d.name not in self.loi_cu
		]

	def _da_kich_hoat(self):
		return frappe.db.get_single_value(cai_dat.CAI_DAT, "da_kich_hoat", cache=False)


class TestNhomUuTien(NenSanSang):
	def _nhom(self, mat_hang):
		"""Nhóm theo cả hai đường: từng mặt hàng và cả loạt."""
		mot = cai_dat.nhom_uu_tien(mat_hang)
		(hang_loat,) = [i.nhom for i in cai_dat.danh_sach_mat_hang() if i.name == mat_hang]
		self.assertEqual(mot, hang_loat)
		return mot

	def test_ba_nhom_khong_chong_nhau(self):
		ca_hai = self._mat_hang("A")
		self._don("Purchase Order", [ca_hai])
		self._giao_dich_kho(ca_hai)
		nhap = self._mat_hang("A2")
		self._don("Sales Order", [nhap], docstatus=0)
		kho = self._mat_hang("B")
		self._giao_dich_kho(kho)
		don_xong = self._mat_hang("B2")
		self._don("Sales Order", [don_xong], status="Closed")
		trong = self._mat_hang("C")

		self.assertEqual(
			[self._nhom(i) for i in (ca_hai, nhap, kho, don_xong, trong)], ["a", "a", "b", "b", "c"]
		)

	def test_moc_6_thang(self):
		moc = add_months(today(), -6)
		dung, truoc, huy, don_cu = (self._mat_hang(ma) for ma in ("DUNG", "TRUOC", "HUY", "DON"))
		self._giao_dich_kho(dung, moc)
		self._giao_dich_kho(truoc, add_days(moc, -1))
		self._giao_dich_kho(huy, da_huy=1)
		self._don("Purchase Order", [don_cu], status="Completed", ngay=add_days(moc, -1))
		self._don("Purchase Order", [don_cu], docstatus=2, status="Cancelled")
		self.assertEqual([self._nhom(i) for i in (dung, truoc, huy, don_cu)], ["b", "c", "c", "c"])

		# Ngày chạy ở tương lai không làm hụt sáu tháng đã qua.
		nhom = {i.name: i.nhom for i in cai_dat.danh_sach_mat_hang(add_months(today(), 3))}
		self.assertEqual(nhom[dung], "b")

	def test_don_ban_bo_qua_phieu_giao(self):
		"""Không có phiếu giao thì số đã giao luôn là 0: tính theo phần chưa xuất hoá đơn."""
		con, xong = self._mat_hang("CON"), self._mat_hang("XONG")
		bo = {"skip_delivery_note": 1}
		don = self._don("Sales Order", [con], don=bo, dong={"amount": 100, "billed_amt": 40})
		self._don("Sales Order", [xong], don=bo, dong={"amount": 100, "billed_amt": 100})
		self._don("Sales Order", [xong], dong={"delivered_qty": 10, "amount": 100, "billed_amt": 0})
		# Dòng tặng không có gì để xuất hoá đơn: còn mở tới khi đơn xong.
		tang = self._don("Sales Order", [con], don=bo, dong={"amount": 0, "billed_amt": 0})
		self._don("Sales Order", [con], don=bo, dong={"amount": 0, "billed_amt": 0}, status="Completed")
		cac_don = cai_dat.don_dang_mo([con, xong])["don_ban"]
		self.assertCountEqual([d.name for d in cac_don], [don, tang])
		self.assertEqual([self._nhom(con), self._nhom(xong)], ["a", "b"])

	def test_da_xong(self):
		ngay = add_days(today(), 10)
		mong_doi = {
			self._mat_hang("CPL"): False,
			self._mat_hang("CTRA", constants.TT_CHO_TRA): False,
			self._mat_hang("CNCC", constants.TT_CHO_NCC): False,
			self._mat_hang("TN", constants.TT_TAM_NGUNG): False,
			self._mat_hang("DU", constants.TT_DU_DIEU_KIEN): True,
			self._mat_hang("KP", constants.TT_KHONG_PHAI): True,
			self._mat_hang("CO", constants.TT_CHO_NCC): True,
			self._mat_hang("HET", constants.TT_CHO_NCC): False,
			self._mat_hang("BO", constants.TT_CHO_NCC): False,
		}
		co, het, bo = list(mong_doi)[-3:]
		self._co_tay(co, ngay)
		self._co_tay(het, add_days(ngay, -1))
		self._co_tay(bo, ngay)
		self._co_tay(bo, None, "Bỏ")
		xong = {i.name: i.da_xong for i in cai_dat.danh_sach_mat_hang(ngay)}
		self.assertEqual({ma: xong[ma] for ma in mong_doi}, mong_doi)

		# Không truyền ngày thì xét tại Ngày chạy đã đặt.
		self._cai(ngay_chay=add_days(ngay, 1))
		xong = {i.name: i.da_xong for i in cai_dat.danh_sach_mat_hang()}
		self.assertFalse(xong[co])

	def test_co_tay_khong_co_tac_dung(self):
		"""Cờ Tắt trên mặt hàng chưa duyệt, cờ Bật trên số bị thu hồi không làm mặt hàng xong."""
		thu_hoi = make_authorization(so_luu_hanh=f"_TEST-SLH-TH-{self.suffix}").name
		frappe.db.set_value(
			"TBYT Marketing Authorization", thu_hoi, "trang_thai", constants.AUTH_STATUS_REVOKED
		)
		tat = self._mat_hang("TAT", constants.TT_CHO_NCC)
		self._co_tay(tat, add_days(today(), 5), "Tắt")
		bi_thu_hoi = self._mat_hang("TH", constants.TT_TAM_NGUNG, so_luu_hanh=thu_hoi)
		self._co_tay(bi_thu_hoi, add_days(today(), 5))
		xong = {i.name: i.da_xong for i in cai_dat.danh_sach_mat_hang()}
		self.assertFalse(xong[tat])
		self.assertFalse(xong[bi_thu_hoi])

	def test_nhom_a_xet_theo_chieu_cua_don(self):
		"""Nhóm (a) xong khi cờ mà đơn đang mở cần không bị tắt, nên khớp với `anh_huong`."""
		han = add_days(today(), 5)
		truoc = cai_dat.anh_huong()
		cac = {}
		for ma, trang_thai, co, hanh_dong, cac_don in (
			("MUA-PO", constants.TT_CHO_NCC, "mua", "Bật", ["Purchase Order"]),
			("MUA-SO", constants.TT_CHO_NCC, "mua", "Bật", ["Sales Order"]),
			("BAN-SO", constants.TT_CHO_NCC, "ban", "Bật", ["Sales Order"]),
			("MUA-CA2", constants.TT_CHO_NCC, "mua", "Bật", ["Purchase Order", "Sales Order"]),
			("TAT-PO", constants.TT_DU_DIEU_KIEN, "mua", "Tắt", ["Purchase Order"]),
			("TAT-SO", constants.TT_DU_DIEU_KIEN, "mua", "Tắt", ["Sales Order"]),
		):
			cac[ma] = self._mat_hang(ma, trang_thai, is_purchase_item=1, is_sales_item=1)
			self._co_tay(cac[ma], han, hanh_dong, {"mua": "mua", "ban": "bán"}[co])
			for loai in cac_don:
				self._don(loai, [cac[ma]])
		xong = {i.name: i.da_xong for i in cai_dat.danh_sach_mat_hang()}
		self.assertEqual(
			{ma: xong[ten] for ma, ten in cac.items()},
			{
				"MUA-PO": True,
				"MUA-SO": False,
				"BAN-SO": True,
				"MUA-CA2": False,
				"TAT-PO": False,
				"TAT-SO": True,
			},
		)
		# Đơn mà `anh_huong` đếm đúng là đơn của các mặt hàng chưa xong.
		sau = cai_dat.anh_huong()
		moi = sum(len(sau[k]) - len(truoc[k]) for k in ("don_mua", "don_ban"))
		self.assertEqual(moi, 3)
		cua_bai = [
			(d.loai, d.item_code) for d in cai_dat.don_cho_duyet(today()) if self.suffix in d.item_code
		]
		self.assertCountEqual(
			cua_bai,
			[
				("Purchase Order", cac["TAT-PO"]),
				("Sales Order", cac["MUA-SO"]),
				("Sales Order", cac["MUA-CA2"]),
			],
		)

	def test_san_sang(self):
		truoc = cai_dat.san_sang(today())
		don = [self._mat_hang(f"A{i}", constants.TT_DU_DIEU_KIEN) for i in range(2)]
		don.append(self._mat_hang("A3", constants.TT_CHO_NCC))
		self._don("Purchase Order", don)
		self._don("Purchase Order", [self._mat_hang("TAT", disabled=1)])
		sau = cai_dat.san_sang(today())
		self.assertEqual(sau["a"]["tong"] - truoc["a"]["tong"], 3)
		self.assertEqual(sau["a"]["da_xong"] - truoc["a"]["da_xong"], 2)
		self.assertEqual((sau["b"], sau["c"]), (truoc["b"], truoc["c"]))

	def test_phan_tram_lam_tron_xuong(self):
		mat_hang = [{"nhom": "a", "da_xong": i > 0} for i in range(1000)]
		ket_qua = cai_dat.tong_hop(mat_hang)
		self.assertEqual(ket_qua["a"], {"tong": 1000, "da_xong": 999, "phan_tram": 99})
		self.assertEqual(ket_qua["b"], {"tong": 0, "da_xong": 0, "phan_tram": 100})

	def test_san_sang_can_quyen(self):
		frappe.set_user(tao_nguoi(f"tbyt-ss-im-{self.suffix}@example.com", "Item Manager"))
		self.assertRaises(frappe.PermissionError, cai_dat.san_sang)


class TestBaoCao(NenSanSang):
	def setUp(self):
		super().setUp()
		self.so = make_authorization(so_luu_hanh=f"_TEST-SLH-SS-{self.suffix}").name
		self.a = self._mat_hang("A", constants.TT_CHO_NCC, so_luu_hanh=self.so)
		self._don("Purchase Order", [self.a])
		self.b = self._mat_hang("B", constants.TT_CHO_TRA)
		self._giao_dich_kho(self.b)
		self.c = self._mat_hang("C")
		self.xong = self._mat_hang("X", constants.TT_KHONG_PHAI)

	def _dong(self, **loc):
		return [
			(d["phan"], d["mat_hang"])
			for d in run(BAO_CAO, filters=loc)["result"]
			if self.suffix in d["mat_hang"]
		]

	def test_chua_xong_theo_nhom(self):
		nhan = bao_cao.ten_phan()
		self.assertEqual(self._dong(), [(nhan["a"], self.a), (nhan["b"], self.b), (nhan["c"], self.c)])
		self.assertEqual(self._dong(phan="b"), [(nhan["b"], self.b)])

	def test_serial_lo(self):
		vat_tu, thiet_bi = constants.NHOM_NHAP_VAT_TU, constants.NHOM_NHAP_THIET_BI
		cac = {}
		for ma, trang_thai, nhom, serial, lo, giao_dich in (
			("VT", constants.TT_DU_DIEU_KIEN, vat_tu, 0, 0, 1),
			("TB", constants.TT_CHO_NCC, thiet_bi, 0, 1, 1),
			("TRONG", constants.TT_CHO_NCC, None, 0, 0, 1),
			("VTDU", constants.TT_DU_DIEU_KIEN, vat_tu, 0, 1, 1),
			("TBDU", constants.TT_DU_DIEU_KIEN, thiet_bi, 1, 0, 1),
			("CHUA", constants.TT_DU_DIEU_KIEN, vat_tu, 0, 0, 0),
			("KP", constants.TT_KHONG_PHAI, vat_tu, 0, 0, 1),
		):
			cac[ma] = self._mat_hang(
				ma,
				trang_thai,
				is_stock_item=1,
				tbyt_nhom_nhap_hang=nhom,
				has_serial_no=serial,
				has_batch_no=lo,
			)
			if giao_dich:
				self._giao_dich_kho(cac[ma], "2020-01-01")
		self.assertCountEqual(
			[ma for _p, ma in self._dong(phan="serial_lo")], [cac["VT"], cac["TB"], cac["TRONG"]]
		)

	def test_chua_chon_nhom_kiem_tra(self):
		cac = {}
		for ma, serial in (("KHONG", 0), ("SERIAL", 1)):
			cac[ma] = self._mat_hang(
				ma, constants.TT_CHO_NCC, is_stock_item=1, tbyt_nhom_nhap_hang=None, has_serial_no=serial
			)
			self._giao_dich_kho(cac[ma])
		dong = {d["mat_hang"]: d for d in run(BAO_CAO, filters={"phan": "serial_lo"})["result"]}
		for ten in cac.values():
			self.assertEqual(dong[ten]["nhom_kiem_tra"], _("Group not selected"))
		self.assertEqual(dong[cac["KHONG"]]["can_bat"], _("Serial No or Batch No"))
		self.assertEqual(dong[cac["SERIAL"]]["can_bat"], _("Batch No"))

	def test_vai_tro(self):
		"""Từng vai trò được cấp mở được báo cáo có đủ dữ liệu; vai trò khác thì không."""
		vai_tro = json.loads((MA_TRAN / "roles.json").read_text(encoding="utf-8"))["roles"]
		bao_cao = json.loads((MA_TRAN / "reports_ui.json").read_text(encoding="utf-8"))["reports"][BAO_CAO]
		cap = [ten for ma in bao_cao for ten in vai_tro[ma]["names"]]
		for ten in cap:
			if not frappe.db.exists("Role", ten):
				frappe.get_doc({"doctype": "Role", "role_name": ten}).insert(ignore_permissions=True)
		_set_custom_role("report", BAO_CAO, cap, "Item")
		for ma in bao_cao:
			ten = vai_tro[ma]["names"][0]
			with self.subTest(ten):
				frappe.set_user("Administrator")
				nguoi = tao_nguoi(f"tbyt-ss-{ma.lower()}-{self.suffix}@example.com", ten)
				frappe.set_user(nguoi)
				ket_qua = run(BAO_CAO)
				(dong,) = [d for d in ket_qua["result"] if d["mat_hang"] == self.a]
				self.assertEqual((dong["so_luu_hanh"], dong["item_group"]), (self.so, self.nhom_1))
				for cot in ket_qua["columns"]:
					if cot["fieldtype"] == "Link":  # v15 ném lỗi ở đây nếu không đọc được đích
						DatabaseQuery(cot["options"], user=nguoi).build_match_conditions(as_condition=False)
		frappe.set_user("Administrator")
		frappe.set_user(tao_nguoi(f"tbyt-ss-kho-{self.suffix}@example.com", "Stock Manager"))
		self.assertRaises(frappe.PermissionError, run, BAO_CAO)

	def test_gioi_han_nhom_hang(self):
		ngoai = self._mat_hang("NGOAI", item_group=self.nhom_2)
		nguoi = tao_nguoi(f"tbyt-ss-gh-{self.suffix}@example.com", "Item Manager")
		self.addCleanup(frappe.cache.hdel, "user_permissions", nguoi)
		frappe.get_doc(
			{"doctype": "User Permission", "user": nguoi, "allow": "Item Group", "for_value": self.nhom_1}
		).insert(ignore_permissions=True)
		self.assertIn(ngoai, [ma for _p, ma in self._dong()])
		frappe.set_user(nguoi)
		ket_qua = run(BAO_CAO)
		self.assertEqual([d["mat_hang"] for d in ket_qua["result"]], [self.a, self.b, self.c])
		# Số tổng cũng chỉ đếm mặt hàng được xem.
		self.assertEqual(
			[t["value"] for t in ket_qua["report_summary"]], ["0% (0/1)", "0% (0/1)", "50% (1/2)", 0]
		)


class TestThuKichHoat(NenSanSang):
	def setUp(self):
		super().setUp()
		self.cho = self._mat_hang("CHO", constants.TT_CHO_NCC)
		self.khac = self._mat_hang("KHAC", item_group=self.nhom_2)
		self.du = self._mat_hang("DU", constants.TT_DU_DIEU_KIEN)
		self.po = self._don("Purchase Order", [self.cho, self.du])
		self.so = self._don("Sales Order", [self.khac], docstatus=0)
		self._giao_nhom(self.nhom_1, self.chinh, self.du_phong)
		self._giao_nhom(self.nhom_2, self.chinh)

	def test_moi_nguoi_mot_thu(self):
		self._luu(today())
		self.assertTrue(self._da_kich_hoat())
		thu = self._thu()
		tieu_de, html = thu[self.chinh]
		self.assertIn("2 đơn đang mở", tieu_de)
		for chu in (self.po, self.so, self.cho, self.khac, "Đơn mua hàng", "Đơn bán hàng"):
			self.assertIn(chu, html)
		self.assertNotIn(self.du, html)
		self.assertNotIn("987654321", html.replace(".", "").replace(",", ""))
		self.assertNotIn("<b>thử</b>", html)
		self.assertIn(self.po, thu[self.du_phong][1])
		self.assertNotIn(self.so, thu[self.du_phong][1])

		# Lưu lại, chạy lại job: vẫn chỉ một lượt thư.
		self._luu(today())
		tac_vu_hang_dem()
		self.assertEqual(self._thu(), thu)

	def test_kich_hoat_bang_job_dem(self):
		ngay = add_days(today(), 2)
		self._luu(ngay)
		tac_vu_hang_dem()
		self.assertEqual(self._thu(), {})
		with vao_ngay(ngay):
			tac_vu_hang_dem()
			tac_vu_hang_dem()
		self.assertTrue(self._da_kich_hoat())
		self.assertIn(self.chinh, self._thu())

	def test_tat_email_van_kich_hoat(self):
		self._cai(bat_email=0)
		self._luu(today())
		self.assertTrue(self._da_kich_hoat())
		self.assertEqual(self._thu(), {})

	def test_khong_ai_phu_trach(self):
		frappe.db.delete("TBYT Item Group Owner")
		self.assertGreaterEqual(cai_dat.gui_danh_sach_don(today()), 1)
		self.assertEqual(list(self._thu()), [self.mac_dinh])
		self._cai(nguoi_nhan_mac_dinh=None)
		self.assertEqual(cai_dat.gui_danh_sach_don(today()), 0)
		self.assertTrue([loi for loi in self._loi() if "không có ai nhận" in loi])

	def test_thu_hong_van_kich_hoat(self):
		for cho_hong in ("don_cho_duyet", "_thu_danh_sach"):
			with (
				self.subTest(cho_hong),
				patch.object(thu_ngay_chay, cho_hong, side_effect=RuntimeError("hỏng")),
			):
				self._luu(today())
				self.assertTrue(self._da_kich_hoat())
				self.assertEqual(self._thu(), {})
				self.assertTrue([loi for loi in self._loi() if "danh sách đơn đang mở" in loi])
				self._luu(None)

	def test_ly_do_bi_chan_trong_thu(self):
		"""Hàng đã duyệt mà bị cờ tay tắt, hay có số bị thu hồi, thì thư nói đúng lý do."""
		han = add_days(today(), 5)
		thu_hoi = make_authorization(so_luu_hanh=f"_TEST-SLH-LD-{self.suffix}").name
		frappe.db.set_value(
			"TBYT Marketing Authorization", thu_hoi, "trang_thai", constants.AUTH_STATUS_REVOKED
		)
		tat = self._mat_hang("TAT", constants.TT_DU_DIEU_KIEN)
		self._co_tay(tat, han, "Tắt")
		bi_thu_hoi = self._mat_hang("TH", constants.TT_TAM_NGUNG, so_luu_hanh=thu_hoi)
		self._co_tay(bi_thu_hoi, han)
		self._don("Purchase Order", [tat, bi_thu_hoi])
		cai_dat.gui_danh_sach_don(today())
		_tieu_de, html = self._thu()[self.chinh]
		self.assertIn(f"Đủ điều kiện; Mua: tắt đến {formatdate(han, 'dd/MM/yyyy')}", html)
		self.assertIn("Tạm ngưng; Số lưu hành bị thu hồi", html)
		self.assertIn("TBYT, chờ NCC bổ sung<", html)
		self.assertNotIn("chưa duyệt", _tieu_de + html)

	def test_xep_thu_qua_gio_thi_lam_lai_ca_luot(self):
		"""Lỗi chờ khoá quá giờ khi xếp thư: job đêm rollback rồi kích hoạt lại, thư vẫn đủ, không lặp."""
		self._cai(ngay_chay=today())
		goc, lan = frappe.sendmail, []

		def sendmail(**thu):
			lan.append(1)
			if len(lan) == 1:
				raise frappe.QueryTimeoutError("chờ khoá")
			return goc(**thu)

		frappe.db.savepoint("dau_job_dem")
		goc_rollback = frappe.db.rollback

		def rollback(*, save_point=None, **khac):
			goc_rollback(save_point=save_point or "dau_job_dem")

		with (
			patch.object(frappe, "sendmail", side_effect=sendmail),
			patch.object(frappe.db, "rollback", side_effect=rollback),
		):
			tac_vu_hang_dem()
		self.assertTrue(self._da_kich_hoat())
		self.assertLessEqual({self.chinh, self.du_phong}, set(self._thu()))
		self.assertEqual(self._loi(), [])

	def test_hai_bang_cat_rieng(self):
		"""Nhiều PO không được đẩy mất SO: mỗi loại một bảng, một giới hạn, một số còn lại."""
		self._don("Purchase Order", [self.cho])
		for _i in range(3):
			self._don("Sales Order", [self.khac])
		with patch.object(thu_ngay_chay, "SO_DONG_TOI_DA", 1):
			cai_dat.gui_danh_sach_don(today())
		html = self._thu()[self.chinh][1]
		mua, ban = html.split("Đơn bán hàng")
		self.assertIn("Đơn mua hàng", mua)
		self.assertIn("Còn 1 dòng nữa", mua)
		self.assertIn("Còn 3 dòng nữa", ban)
		# Mỗi dòng bảng có mã hai lần: mã và tên mặt hàng.
		self.assertEqual((html.count(self.cho), html.count(self.khac)), (2, 2))

	def test_ten_doi_tac_theo_quyen_nguoi_nhan(self):
		"""Tên NCC, tên khách chỉ có trong thư của người đọc được Supplier, Customer."""
		for vai_tro, thay_ncc, thay_khach in (
			([], False, False),
			(["Purchase User"], True, False),
			(["Sales User"], False, True),
		):
			with self.subTest(vai_tro):
				tao_nguoi(self.chinh, *vai_tro)
				for doctype, thay in (("Supplier", thay_ncc), ("Customer", thay_khach)):
					self.assertEqual(bool(frappe.has_permission(doctype, "read", user=self.chinh)), thay)
				self.thu_cu = set(frappe.get_all("Email Queue", pluck="name"))
				cai_dat.gui_danh_sach_don(today())
				mua, ban = self._thu()[self.chinh][1].split("Đơn bán hàng")
				self.assertEqual("Đối tác" in mua, thay_ncc)
				self.assertEqual("Nhà cung cấp" in mua, thay_ncc)
				self.assertEqual("Đối tác" in ban, thay_khach)
				self.assertEqual("Khách hàng" in ban, thay_khach)

	def test_link_bao_cao_theo_quyen_nguoi_nhan(self):
		tao_nguoi(self.du_phong, "Item Manager")
		cai_dat.gui_danh_sach_don(today())
		thu = self._thu()
		self.assertIn("query-report", thu[self.du_phong][1])
		self.assertNotIn("query-report", thu[self.chinh][1])


class TestKichHoatHong(NenSanSang):
	def _job_hong(self, loi, ngay):
		with vao_ngay(ngay), patch.object(cai_dat, "kiem_ban_va", side_effect=loi):
			self.assertRaises(type(loi), tac_vu_hang_dem)

	def test_bao_nguoi_mac_dinh(self):
		ngay = add_days(today(), 1)
		self._luu(ngay)
		self._job_hong(frappe.ValidationError("Bản vá <b>không</b> khớp"), ngay)
		self.assertFalse(self._da_kich_hoat())
		(goi,) = [g for g in self.enqueue.call_args_list if "bao_job_dem_hong" in str(g)]
		doi_so = {**goi.kwargs}
		self.assertEqual(doi_so.pop("queue"), "short")
		# Có `enqueue_after_commit` là mất tin: giao dịch này sẽ rollback.
		self.assertEqual(set(doi_so), {"ly_do", "chi_tiet"})
		with vao_ngay(ngay):
			frappe.get_attr(goi.args[0])(**doi_so)
		tieu_de, html = self._thu()[self.mac_dinh]
		self.assertIn("Không kích hoạt được", tieu_de)
		self.assertIn("Bản vá không khớp", html)
		self.assertTrue([loi for loi in self._loi() if "tác vụ đêm" in loi])

	def test_khong_bao_khi_het_chuyen(self):
		"""Tác vụ báo chạy sau: đã kích hoạt được, đã bỏ hoặc chưa tới Ngày chạy thì thôi."""
		for cai in (
			{"ngay_chay": today(), "da_kich_hoat": 1},
			{"ngay_chay": None, "da_kich_hoat": 0},
			{"ngay_chay": add_days(today(), 1), "da_kich_hoat": 0},
		):
			self._cai(**cai)
			thu_ngay_chay.bao_job_dem_hong("x", "y")
		self.assertEqual(self._thu(), {})
		self.assertEqual(len([loi for loi in self._loi() if "tác vụ đêm" in loi]), 3)

	def test_chua_co_nguoi_mac_dinh_thi_bao_nguoi_duyet(self):
		duyet = tao_nguoi(f"tbyt-ss-duyet-{self.suffix}@example.com", "Item Manager")
		dat_nguoi_duyet(duyet)
		self._cai(nguoi_nhan_mac_dinh=None, ngay_chay=today())
		thu_ngay_chay.bao_job_dem_hong("x", "y")
		self.assertEqual(list(self._thu()), [duyet])

	def _viec(self, ten):
		return [g for g in self.enqueue.call_args_list if ten in str(g)]

	def _chay_xung_dot(self, ham, cac_loi):
		"""Chạy job đêm, `ham` của co_mua_ban lần lượt gặp `cac_loi` (None: chạy thật) sau khi đã làm việc.

		`rollback` cả giao dịch được thay bằng rollback về savepoint, để giữ dữ liệu của bài test.
		"""
		goc_ham, goc_rollback, con_lai = getattr(co_mua_ban, ham), frappe.db.rollback, list(cac_loi)
		so_lan = []
		frappe.db.savepoint("dau_job_dem")

		def chay():
			ket_qua = goc_ham()
			loi = con_lai.pop(0)
			if loi:
				raise loi
			return ket_qua

		def rollback(*, save_point=None, **khac):
			if not save_point:
				so_lan.append(1)
			goc_rollback(save_point=save_point or "dau_job_dem")

		with (
			patch.object(co_mua_ban, ham, side_effect=chay),
			patch.object(frappe.db, "rollback", side_effect=rollback),
		):
			if cac_loi[-1]:
				self.assertRaises(type(cac_loi[-1]), tac_vu_hang_dem)
			else:
				tac_vu_hang_dem()
		self.assertEqual(con_lai, [])
		return len(so_lan)

	def test_xung_dot_lan_dau_khi_kich_hoat(self):
		cho = self._mat_hang("CHO")
		self._don("Purchase Order", [cho])
		self._cai(ngay_chay=today())
		for loi in co_mua_ban.XUNG_DOT:
			with self.subTest(loi.__name__):
				self.enqueue.reset_mock()
				self._cai(da_kich_hoat=0)
				frappe.db.delete("Email Queue Recipient", {"recipient": self.mac_dinh})
				self.thu_cu = set(frappe.get_all("Email Queue", pluck="name"))
				self.assertEqual(self._chay_xung_dot("kich_hoat", [loi("x"), None]), 1)
				self.assertTrue(self._da_kich_hoat())
				# `_thu` hỏng nếu một người có hai thư.
				self.assertEqual(list(self._thu()), [self.mac_dinh])
				(xoa,) = self._viec("xoa_file_cu")
				self.assertTrue(xoa.kwargs["enqueue_after_commit"])
				self.assertFalse(self._viec("bao_job_dem_hong"))

	def test_xung_dot_lan_dau_dem_thuong(self):
		self._cai(ngay_chay=today(), da_kich_hoat=1)
		for loi in co_mua_ban.XUNG_DOT:
			with self.subTest(loi.__name__):
				self.enqueue.reset_mock()
				lech = self._mat_hang(f"L{loi.__name__}")
				frappe.db.set_value("Item", lech, "is_purchase_item", 1)
				self.assertEqual(self._chay_xung_dot("ghi_co_moi_mat_hang", [loi("x"), None]), 1)
				self.assertEqual(frappe.db.get_value("Item", lech, "is_purchase_item"), 0)
				self.assertEqual(len(self._viec("xoa_file_cu")), 1)

	def test_xung_dot_ca_ba_lan(self):
		for loi in co_mua_ban.XUNG_DOT:
			for ham, da_kich_hoat in (("kich_hoat", 0), ("ghi_co_moi_mat_hang", 1)):
				with self.subTest(loi=loi.__name__, ham=ham):
					self.enqueue.reset_mock()
					self._cai(ngay_chay=today(), da_kich_hoat=da_kich_hoat)
					self.assertEqual(self._chay_xung_dot(ham, [loi("x")] * 3), 2)
					(xoa,) = self._viec("xoa_file_cu")
					self.assertFalse(xoa.kwargs["enqueue_after_commit"])
					self.assertEqual(len(self._viec("bao_job_dem_hong")), 1)

	def test_redis_hong_khong_che_loi_goc(self):
		self._cai(ngay_chay=today())
		self.enqueue.side_effect = ConnectionError("redis")
		self.assertEqual(self._chay_xung_dot("kich_hoat", [RuntimeError("gốc")]), 0)

	def test_loi_khac_khong_chay_lai(self):
		self._cai(ngay_chay=today())
		self.assertEqual(self._chay_xung_dot("kich_hoat", [RuntimeError("x")]), 0)
