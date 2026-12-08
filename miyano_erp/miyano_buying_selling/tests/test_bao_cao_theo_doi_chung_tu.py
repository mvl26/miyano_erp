# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Báo cáo "Bảng theo dõi chứng từ Mua hàng - Bán hàng" của module phải cho kết quả GIỐNG HỆT
Script Report gốc của site chính (`goc/report_theo_doi_chung_tu.json`): cùng dữ liệu, cùng bộ
lọc, một lần chạy script gốc trong sandbox của Frappe, một lần chạy `execute` của module.

Chứng từ của kịch bản được ghi thẳng vào bảng (không qua nghiệp vụ ERPNext): báo cáo chỉ đọc.
"""

import datetime
import importlib
import json
import os
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils.safe_exec import safe_exec

from miyano_erp.miyano_buying_selling.patches.v1_0 import chuyen_bao_cao

GOC = os.path.join(os.path.dirname(__file__), "goc", "report_theo_doi_chung_tu.json")
TEN = "Bảng theo dõi chứng từ Mua hàng - Bán hàng"
HOM_NAY = datetime.datetime(2026, 12, 7, 9, 0, 0)
KY = {"from_date": "2026-09-01", "to_date": "2026-12-31"}
VIEWS = ["Tất cả", "Chưa hoàn tất", "Có cảnh báo", "Còn nợ NCC", "Còn phải thu", "Đơn mua chưa gắn đơn bán"]
VIEWS_EN = ["All", "Not completed", "With alerts", "Payable outstanding", "Receivable outstanding"]


def _goc():
	with open(GOC, encoding="utf-8") as f:
		return json.load(f)


def _bao_cao():
	duong_dan = frappe.scrub(TEN)
	return importlib.import_module(f"miyano_erp.miyano_buying_selling.report.{duong_dan}.{duong_dan}")


def _chen(doctype, ten, **gia_tri):
	d = frappe.get_doc({"doctype": doctype, **gia_tri})
	d.name = ten
	d.db_insert()


class TestBaoCaoTheoDoiChungTu(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		dem = iter(range(1, 1000))

		def dong(doctype, cha, **gia_tri):
			_chen(
				doctype, f"TDCT-D{next(dem)}", parent=cha, parenttype=doctype.replace(" Item", ""), **gia_tri
			)

		po = dict(
			docstatus=1,
			supplier="TDCT NCC 1",
			supplier_name="TDCT Nhà cung cấp <1> & Co",
			grand_total=1080000,
			net_total=1000000,
		)
		_chen(
			"Purchase Order",
			"TDCT-PO-2026-00001",
			**dict(po, transaction_date="2026-12-01", status="To Receive and Bill"),
		)
		_chen(
			"Purchase Order",
			"TDCT-PO-2026-00002",
			**dict(po, transaction_date="2026-11-10", status="To Receive and Bill"),
		)
		_chen(
			"Purchase Order",
			"TDCT-PO-2026-00003",
			**dict(po, transaction_date="2026-11-20", status="Draft", docstatus=0, custom_khong_can_so=1),
		)
		_chen(
			"Purchase Order",
			"TDCT-PO-2026-00004",
			**dict(
				po,
				transaction_date="2026-10-15",
				status="Completed",
				grand_total=2000000,
				net_total=1850000,
				custom_so_theo_doi="TDCT-SO-2026-00004",
			),
		)
		_chen(
			"Purchase Order", "TDCT-PO-2026-00005", **dict(po, transaction_date="2026-09-01", status="Closed")
		)
		_chen(
			"Purchase Order",
			"TDCT-PO-2025-00006",
			**dict(
				po,
				transaction_date="2025-01-01",
				status="Completed",
				supplier="TDCT NCC 2",
				supplier_name="TDCT NCC 2",
			),
		)
		dong("Purchase Order Item", "TDCT-PO-2026-00001", docstatus=1, sales_order="TDCT-SO-2026-00001")
		dong("Purchase Order Item", "TDCT-PO-2026-00002", docstatus=1, material_request="TDCT-MR-2026-00001")
		dong("Purchase Order Item", "TDCT-PO-2026-00003", docstatus=0)
		dong("Purchase Order Item", "TDCT-PO-2026-00004", docstatus=1, sales_order="TDCT-SO-2026-00001")
		dong("Purchase Order Item", "TDCT-PO-2026-00005", docstatus=1)
		_chen("Material Request", "TDCT-MR-2026-00001", docstatus=1)
		_chen("Material Request", "TDCT-MR-2026-00007", docstatus=0)
		dong("Material Request Item", "TDCT-MR-2026-00001", docstatus=1, sales_order="TDCT-SO-2026-00002")
		dong("Material Request Item", "TDCT-MR-2026-00007", docstatus=0, sales_order="TDCT-SO-2026-00007")
		for ten, ds in (("TDCT-PR-2026-00001", 1), ("TDCT-PR-2026-00004", 1), ("TDCT-PR-2026-0004B", 0)):
			_chen("Purchase Receipt", ten, docstatus=ds)
		dong("Purchase Receipt Item", "TDCT-PR-2026-00001", docstatus=1, purchase_order="TDCT-PO-2026-00001")
		dong(
			"Purchase Receipt Item",
			"TDCT-PR-2026-00004",
			docstatus=1,
			purchase_order="TDCT-PO-2026-00004",
			purchase_invoice="TDCT-PI-2026-0004A",
		)
		dong("Purchase Receipt Item", "TDCT-PR-2026-0004B", docstatus=0, purchase_order="TDCT-PO-2026-00004")
		_chen(
			"Purchase Invoice",
			"TDCT-PI-2026-00004",
			docstatus=1,
			grand_total=2005000,
			outstanding_amount=500000,
			due_date="2026-11-30",
		)
		_chen(
			"Purchase Invoice",
			"TDCT-PI-2026-0004A",
			docstatus=0,
			grand_total=100,
			outstanding_amount=100,
			due_date="2026-12-30",
		)
		dong(
			"Purchase Invoice Item",
			"TDCT-PI-2026-00004",
			docstatus=1,
			purchase_order="TDCT-PO-2026-00004",
			purchase_receipt="TDCT-PR-2026-00004",
		)
		_chen(
			"Payment Request",
			"TDCT-PRQ-2026-00004",
			docstatus=1,
			payment_request_type="Outward",
			reference_name="TDCT-PI-2026-00004",
		)
		_chen(
			"Payment Request",
			"TDCT-PRQ-2026-0004I",
			docstatus=1,
			payment_request_type="Inward",
			reference_name="TDCT-PI-2026-00004",
		)
		for ten, ds, tham_chieu in (
			("TDCT-PE-2026-00004", 1, "TDCT-PI-2026-00004"),
			("TDCT-PE-2026-0004D", 0, "TDCT-PO-2026-00004"),
			("TDCT-PE-2026-0004R", 1, "TDCT-SI-2026-00004"),
		):
			_chen("Payment Entry", ten, docstatus=ds)
			_chen(
				"Payment Entry Reference",
				f"TDCT-D{next(dem)}",
				parent=ten,
				parenttype="Payment Entry",
				reference_name=tham_chieu,
			)
		so = dict(docstatus=1, customer="TDCT KH 1", customer_name="TDCT Khách <1>", grand_total=1500000)
		_chen(
			"Sales Order",
			"TDCT-SO-2026-00001",
			**dict(so, transaction_date="2026-11-28", status="To Deliver and Bill"),
		)
		_chen(
			"Sales Order",
			"TDCT-SO-2026-00002",
			**dict(
				so,
				transaction_date="2026-11-05",
				status="Draft",
				docstatus=0,
				customer="TDCT KH 2",
				customer_name="TDCT Khách 2",
			),
		)
		_chen(
			"Sales Order",
			"TDCT-SO-2026-00004",
			**dict(so, transaction_date="2026-10-10", status="Completed", grand_total=3000000),
		)
		_chen(
			"Sales Order",
			"TDCT-SO-2026-00007",
			**dict(
				so,
				transaction_date="2026-12-02",
				status="To Deliver and Bill",
				customer="TDCT KH 2",
				customer_name="TDCT Khách 2",
			),
		)
		_chen(
			"Sales Order", "TDCT-SO-2025-00008", **dict(so, transaction_date="2025-02-02", status="Completed")
		)
		_chen("Customer", "TDCT KH 1", customer_name="TDCT Khách <1> đầy đủ")
		for ten, so_goc in (
			("TDCT-DN-2026-00001", "TDCT-SO-2026-00001"),
			("TDCT-DN-2026-00004", "TDCT-SO-2026-00004"),
		):
			_chen("Delivery Note", ten, docstatus=1)
			dong("Delivery Note Item", ten, docstatus=1, against_sales_order=so_goc)
		_chen(
			"Sales Invoice",
			"TDCT-SI-2026-00004",
			docstatus=1,
			grand_total=3000000,
			outstanding_amount=1000000,
			due_date="2026-12-01",
		)
		dong(
			"Sales Invoice Item",
			"TDCT-SI-2026-00004",
			docstatus=1,
			sales_order="TDCT-SO-2026-00004",
			delivery_note="TDCT-DN-2026-00004",
		)
		_chen(
			"Fast EInvoice Document",
			"TDCT-FEI-00004",
			status="08 - Đã phát hành",
			sales_invoice="TDCT-SI-2026-00004",
		)
		_chen(
			"Fast EInvoice Document", "TDCT-FEI-0004N", status="01 - Nháp", delivery_note="TDCT-DN-2026-00004"
		)
		# Hóa đơn mua đến hạn đúng hôm nay: còn nợ nhưng chưa quá hạn.
		_chen(
			"Purchase Order",
			"TDCT-PO-2026-00007",
			**dict(po, transaction_date="2026-12-03", status="To Bill", custom_khong_can_so=1),
		)
		dong("Purchase Order Item", "TDCT-PO-2026-00007", docstatus=1)
		_chen("Purchase Receipt", "TDCT-PR-2026-00007", docstatus=1)
		dong("Purchase Receipt Item", "TDCT-PR-2026-00007", docstatus=1, purchase_order="TDCT-PO-2026-00007")
		_chen(
			"Purchase Invoice",
			"TDCT-PI-2026-00007",
			docstatus=1,
			grand_total=1080000,
			outstanding_amount=1080000,
			due_date="2026-12-07",
		)
		dong("Purchase Invoice Item", "TDCT-PI-2026-00007", docstatus=1, purchase_order="TDCT-PO-2026-00007")
		# Đơn bán đã giao, chưa có hóa đơn bán nhưng đã có HĐĐT lập theo phiếu giao: không cảnh báo.
		_chen(
			"Sales Order", "TDCT-SO-2026-00009", **dict(so, transaction_date="2026-12-04", status="To Bill")
		)
		_chen("Delivery Note", "TDCT-DN-2026-00009", docstatus=1)
		dong(
			"Delivery Note Item", "TDCT-DN-2026-00009", docstatus=1, against_sales_order="TDCT-SO-2026-00009"
		)
		_chen(
			"Fast EInvoice Document",
			"TDCT-FEI-00009",
			status="08 - Đã phát hành",
			delivery_note="TDCT-DN-2026-00009",
		)

	def _chay(self, cach, loc, ngon_ngu="vi", xuat=False):
		frappe.db.set_value("User", frappe.session.user, "language", ngon_ngu)
		cu = frappe.local.form_dict
		frappe.local.form_dict = frappe._dict(cmd="frappe.desk.query_report.export_query" if xuat else "run")
		try:
			with (
				patch("frappe.utils.data.now_datetime", return_value=HOM_NAY),
				patch("frappe.utils.now_datetime", return_value=HOM_NAY),
			):
				if cach == "goc":
					script = _goc()["report_script"]
					# Cột "Nguồn đơn" là trường của cổng khách hàng: site không có thì cả hai bên đọc rỗng.
					script = script.replace("custom_nguon_don src", _bao_cao().cot_nguon_don() + " src")
					with patch("frappe.utils.safe_exec.is_safe_exec_enabled", return_value=True):
						_, bien = safe_exec(script, None, {"filters": frappe._dict(loc)})
					kq = bien["data"]
				else:
					kq = _bao_cao().execute(frappe._dict(loc))
		finally:
			frappe.local.form_dict = cu
		cot, dong, bang, bieu_do, tong = json.loads(json.dumps(kq, default=str, ensure_ascii=False))
		# Site có thể có chứng từ khác: chỉ so các dòng của kịch bản, còn bảng tổng thì so nguyên.
		return {
			"cot": cot,
			"dong": [d for d in dong if "TDCT" in json.dumps(d)],
			"bang": bang,
			"bieu_do": bieu_do,
			"tong": tong,
		}

	def test_moi_bo_loc_nhu_script_goc(self):
		tinh_huong = [dict(KY, view=v) for v in VIEWS]
		tinh_huong += [
			dict(KY, supplier="TDCT NCC 1"),
			dict(KY, customer="TDCT KH 1"),
			dict(KY, customer="TDCT KH 2", view="Có cảnh báo"),
			{},
			dict(from_date="2025-01-01", to_date="2025-12-31"),
		]
		ket_qua = {}
		for loc in tinh_huong:
			goc, moi = self._chay("goc", loc), self._chay("moi", loc)
			self.assertEqual(goc, moi, loc)
			ket_qua[json.dumps(loc, ensure_ascii=False, sort_keys=True)] = moi
		for loc in [dict(KY, view=v) for v in VIEWS_EN]:
			self.assertEqual(self._chay("goc", loc, "en"), self._chay("moi", loc, "en"), ("en", loc))
		for ngon_ngu in ("vi", "en"):
			self.assertEqual(
				self._chay("goc", KY, ngon_ngu, xuat=True),
				self._chay("moi", KY, ngon_ngu, xuat=True),
				("xuất", ngon_ngu),
			)
		tat_ca = ket_qua[json.dumps(dict(KY, view="Tất cả"), ensure_ascii=False, sort_keys=True)]
		canh_bao = " | ".join(d["alert"] for d in tat_ca["dong"])
		for mong_doi in (
			"Đã nhập kho, chưa có HĐ mua",
			"Đơn mua hàng treo 27 ngày chưa nhập kho",
			"Đơn mua hàng còn nháp",
			"Phiếu nhập còn nháp dù đã có HĐ mua",
			"Quá hạn trả NCC",
			"Lệch đơn mua hàng/HĐ mua 5.000 đ",
			"Đơn bán hàng còn nháp",
			"Đã giao, chưa xuất HĐ bán",
			"Quá hạn thu",
		):
			self.assertIn(mong_doi, canh_bao)
		self.assertEqual(len(tat_ca["dong"]), 8)
		theo_po = {d["po"]: d["alert"] for d in tat_ca["dong"]}
		self.assertEqual(theo_po["TDCT-PO-2026-00007~s"], "")
		theo_so = {d["so"]: d["alert"] for d in tat_ca["dong"]}
		self.assertEqual(theo_so["TDCT-SO-2026-00009~s"], "")
		so_dong = {k: len(v["dong"]) for k, v in ket_qua.items()}
		self.assertEqual(len(set(so_dong.values())) > 4, True, so_dong)
		self.assertIn("TDCT Khách &lt;1&gt; đầy đủ", tat_ca["bang"])
		self.assertEqual(self._chay("moi", KY, "en")["cot"][1]["label"], "Supplier")

	def test_bao_cao_chuan_va_patch_chuyen(self):
		goc = _goc()
		bc = frappe.get_doc("Report", TEN)
		self.assertEqual(
			(bc.is_standard, bc.module, bc.report_type, bc.ref_doctype),
			("Yes", "Miyano Buying Selling", "Script Report", goc["ref_doctype"]),
		)
		self.assertFalse(bc.report_script)
		self.assertEqual(sorted(r.role for r in bc.roles), sorted(r["role"] for r in goc["roles"]))
		frappe.db.set_value(
			"Report",
			TEN,
			{"is_standard": "No", "module": "Buying", "report_script": "data = [], []", "javascript": "//"},
		)
		chuyen_bao_cao.execute()
		sau = frappe.db.get_value(
			"Report", TEN, ["is_standard", "module", "report_script", "javascript", "modified"], as_dict=True
		)
		self.assertEqual(
			(sau.is_standard, sau.module, sau.report_script, sau.javascript),
			("Yes", "Miyano Buying Selling", None, None),
		)
		self.assertLess(str(sau.modified), "2026-01-01")
