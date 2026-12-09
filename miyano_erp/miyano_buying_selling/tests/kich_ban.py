# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Kịch bản nghiệp vụ mua bán — chạy được trên site đối chứng (ERPNext gốc + Server Script
nguyên bản của site chính trong `goc/server_scripts.json`) và trên site cài miyano_erp. Hai
site phải cho ra kết quả giống hệt.

- DH: email "hóa đơn mua đến hạn" — có gửi hay không, gửi cho ai, tiêu đề, toàn bộ HTML.
- GM: giá mua theo bảng giá (yêu cầu mua, đơn mua, API `get_item_buying_rate`).
- PO: giá gồm VAT trên dòng đơn mua, chặn trùng đơn mua từ một dòng yêu cầu vật tư,
  API `miyano_mr_po_status`.
- NH: nhắc khi NCC chưa phản hồi email PO sau 2 giờ làm việc; ghi nhận NCC đã phản hồi.
- PI: chặn duyệt hóa đơn mua thiếu chứng từ.

Tên chứng từ được thay bằng bí danh; thời gian đóng băng ở `HOM_NAY` (thứ Hai 07/12/2026 09:30).
"""

import datetime
from unittest.mock import patch

import frappe
from frappe.utils import add_days

from miyano_erp.miyano_buying_selling.tests.kich_ban_dot_2 import DotHai

HOM_NAY = datetime.datetime(2026, 12, 7, 9, 30, 0)
NCC_A, NCC_B = "MB NCC A", "MB NCC B & Co"
DV = "MB-DV-1"
SCRIPT_BAO_CAO = "Báo cáo đầu ngày - Hóa đơn mua đến hạn"


class KichBan(DotHai):
	def __init__(self):
		self.ket_qua = {}
		self.bi_danh = {}
		self.thu = []
		self.dem = 0
		self.doi_chung = "miyano_erp" not in frappe.get_installed_apps()
		self.cong_ty = frappe.db.get_value("Company", {"abbr": "M"}, "name")

	def dong_ho(self):
		self.dem += 1
		return HOM_NAY + datetime.timedelta(microseconds=self.dem)

	def chuan(self, x):
		if isinstance(x, dict):
			return {str(k): self.chuan(v) for k, v in x.items()}
		if isinstance(x, list | tuple):
			return [self.chuan(v) for v in x]
		if isinstance(x, str):
			for ten in sorted(self.bi_danh, key=len, reverse=True):
				x = x.replace(ten, self.bi_danh[ten])
		return x

	def _ghi_thu(self, **kw):
		if kw.get("reference_doctype") != "Purchase Invoice":
			return  # thư của module khác (thông báo, hợp đồng…) không thuộc kịch bản này
		self.thu.append(
			{
				"nguoi_nhan": sorted(kw.get("recipients") or []),
				"tieu_de": kw.get("subject"),
				"noi_dung": kw.get("message"),
				"chung_tu": [kw.get("reference_doctype"), kw.get("reference_name")],
			}
		)

	def buoc(self, ten, ham):
		self.thu = []
		frappe.db.savepoint("kich_ban_mb")
		try:
			kq = {"ok": ham()}
		except Exception as e:
			frappe.db.rollback(save_point="kich_ban_mb")
			kq = {"loi": type(e).__name__ + ": " + str(e)}
		kq["thu"] = self.thu
		self.ket_qua[ten] = self.chuan(kq)

	def nen(self):
		nhom = frappe.db.get_value("Supplier Group", {"is_group": 0}, "name")
		for ten in (NCC_A, NCC_B):
			if not frappe.db.exists("Supplier", ten):
				frappe.get_doc({"doctype": "Supplier", "supplier_name": ten, "supplier_group": nhom}).insert()
		if not frappe.db.exists("Item", DV):
			frappe.get_doc(
				{
					"doctype": "Item",
					"item_code": DV,
					"item_name": "Dịch vụ <thử> & kiểm",
					"item_group": frappe.db.get_value("Item Group", {"is_group": 0}, "name"),
					"stock_uom": "Nos",
					"is_stock_item": 0,
				}
			).insert()
		# Hóa đơn đến hạn có sẵn trên site (ngoài kịch bản) sẽ lọt vào báo cáo đầu ngày.
		frappe.db.sql("update `tabPurchase Invoice` set outstanding_amount = 0 where docstatus = 1")
		if not frappe.db.exists("Bank", "MB Vietcombank"):
			frappe.get_doc({"doctype": "Bank", "bank_name": "MB Vietcombank"}).insert()
		frappe.get_doc(
			{
				"doctype": "Bank Account",
				"account_name": "MB TK NCC A",
				"bank": "MB Vietcombank",
				"bank_account_no": "0011<22>33",
				"party_type": "Supplier",
				"party": NCC_A,
			}
		).insert()

	def hoa_don(self, bi_danh, ncc, han, tien=1500000, duyet=True, **kw):
		d = frappe.get_doc(
			{
				"doctype": "Purchase Invoice",
				"supplier": ncc,
				"company": self.cong_ty,
				"posting_date": str(HOM_NAY.date()),
				"set_posting_time": 1,
				"due_date": str(add_days(HOM_NAY.date(), han)),
				"items": [
					{"item_code": DV, "qty": 3, "rate": tien},
					{"item_code": DV, "qty": 1, "rate": 100},
				],
				**kw,
			}
		)
		d.insert()
		self.bi_danh[d.name] = "<" + bi_danh + ">"
		if duyet:
			d.submit()
		return d.name

	def bao_cao(self):
		if self.doi_chung:
			frappe.get_doc("Server Script", SCRIPT_BAO_CAO).execute_scheduled_method()
		else:
			from miyano_erp.miyano_buying_selling import hoa_don_mua_den_han

			hoa_don_mua_den_han.bao_cao_dau_ngay()

	def chay(self):
		self.nen()
		self.chan_pi(False)
		# Địa chỉ site nằm trong đường dẫn tới hóa đơn trong email.
		self.bi_danh[frappe.utils.get_url()] = "<URL>"
		b = self.buoc
		b("DH01 báo cáo đầu ngày khi không có hóa đơn đến hạn", self.bao_cao)
		b("DH02 duyệt hóa đơn đến hạn hôm nay: gửi ngay", lambda: self.hoa_don("PI_HOM_NAY", NCC_A, 0))
		b("DH03 duyệt hóa đơn chưa đến hạn: không gửi", lambda: self.hoa_don("PI_TUONG_LAI", NCC_A, 10))
		b(
			"DH04 có số hóa đơn GTGT, NCC chưa khai tài khoản, tên có ký tự đặc biệt",
			lambda: self.hoa_don(
				"PI_CO_SO_HD", NCC_B, 0, tien=250000, bill_no="00<12>&3", bill_date="2026-12-01"
			),
		)
		b("DH05 hóa đơn nháp không gửi", lambda: self.hoa_don("PI_NHAP", NCC_A, 0, duyet=False))

		def qua_han():
			ten = self.hoa_don("PI_QUA_HAN", NCC_B, 0, tien=700000)
			frappe.db.set_value("Purchase Invoice", ten, "due_date", str(add_days(HOM_NAY.date(), -5)))
			return ten

		b("DH06 hóa đơn (sau thành quá hạn 5 ngày)", qua_han)
		b("DH07 báo cáo đầu ngày nhiều hóa đơn", self.bao_cao)

		def da_tra():
			ten = next(n for n, a in self.bi_danh.items() if a == "<PI_HOM_NAY>")
			frappe.db.set_value("Purchase Invoice", ten, "outstanding_amount", 0)
			self.bao_cao()

		b("DH08 báo cáo đầu ngày sau khi một hóa đơn đã trả hết", da_tra)
		self.chay_dot_2()
		return self.ket_qua


def chay() -> dict:
	"""Chạy toàn bộ kịch bản trong giao dịch hiện tại. BÊN GỌI tự rollback."""
	kb = KichBan()
	if not kb.cong_ty:
		frappe.throw('Site cần công ty viết tắt "M" để chạy kịch bản.')
	cu = frappe.flags.in_test
	frappe.flags.in_test = True
	try:
		with (
			patch("frappe.utils.data.now_datetime", side_effect=kb.dong_ho),
			patch("frappe.utils.now_datetime", side_effect=kb.dong_ho),
			# `don_mua` import thẳng `now_datetime`: đã nạp trước (cả bộ test chạy chung) thì nó giữ
			# hàm thật, nhắc NCC tính theo giờ thật và lệch site gốc. Vá luôn tên nó đang giữ.
			patch("miyano_erp.miyano_buying_selling.don_mua.now_datetime", side_effect=kb.dong_ho),
			patch("frappe.sendmail", side_effect=kb._ghi_thu),
		):
			return kb.chay()
	finally:
		frappe.flags.in_test = cu
		frappe.flags.chan_hoa_don_mua_thieu_chung_tu = None
