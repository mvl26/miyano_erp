# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Kịch bản cảnh báo lô sắp hết hạn — chạy được trên site đối chứng (ERPNext gốc + Script
Report và Server Script nguyên bản của site chính trong `goc/`) và trên site cài miyano_erp.
Hai site phải cho ra kết quả giống hệt: bảng báo cáo, số trên thẻ, email, chuông.

Tồn kho được ghi thẳng vào sổ kho (không qua chứng từ) để kịch bản chỉ đo logic cảnh báo; tồn
có sẵn trên site bị gạt ra trong giao dịch. Thời gian đóng băng ở `HOM_NAY`.
"""

import datetime
import json
from unittest.mock import patch

import frappe

HOM_NAY = datetime.datetime(2026, 12, 7, 7, 0, 0)  # thứ Hai
BAO_CAO = "Lô hàng sắp hết hạn"
SCRIPT_LICH = "Cảnh báo HSD - Lô hàng sắp hết hạn (7h T2, T5)"
API = "miyano_hsd_count_lo_sap_het_han"
NHOM_THUONG, NHOM_CHA, NHOM_CON, NHOM_RIENG = (
	"HSD Nhóm thường",
	"HSD Nhóm cha",
	"HSD Nhóm con",
	"HSD Nhóm riêng",
)
# (mã, tên, nhóm, ngưỡng riêng của mã)
HANG = (
	("HSD-A", "Hàng A", NHOM_THUONG, 2),
	("HSD-B", "Hàng B", NHOM_THUONG, None),
	("HSD-C", "Hàng C", NHOM_CON, None),
	("HSD-D", "Hàng D", NHOM_RIENG, None),
	("HSD-E", "Hàng <E> & Co", NHOM_THUONG, None),
)
# (lô, mã, hạn dùng) — hôm nay 07/12/2026
LO = (
	("L-A1", "HSD-A", "2027-01-20"),  # ngưỡng mã 2 tháng (07/02/2027): khẩn
	("L-A2", "HSD-A", "2027-03-01"),  # ngoài ngưỡng 2 tháng: không cảnh báo
	("L-B1", "HSD-B", "2026-11-30"),  # đã hết hạn
	("L-B2", "HSD-B", "2027-04-15"),  # mặc định 6 tháng (07/06/2027): dưới ngưỡng
	("L-B3", "HSD-B", "2027-06-07"),  # đúng ngày ngưỡng: không cảnh báo
	("L-C1", "HSD-C", "2027-10-01"),  # nhóm con để trống, lấy 12 tháng của nhóm cha
	("L-D1", "HSD-D", "2027-02-20"),  # nhóm riêng 3 tháng (07/03/2027): khẩn
	("L-E1", "HSD-E", "2027-01-01"),  # tồn ở hai kho; tên hàng có ký tự đặc biệt
	("L-KHONG-HAN", "HSD-B", None),  # lô không khai hạn dùng
	("L-HET-TON", "HSD-B", "2026-12-20"),  # nhập 5 xuất 5: không còn tồn
)


class KichBan:
	def __init__(self):
		self.ket_qua = {}
		self.thu = []
		self.dem = 0
		self.doi_chung = "miyano_erp" not in frappe.get_installed_apps()
		self.cong_ty = frappe.db.get_value("Company", {"abbr": "M"}, "name")

	def dong_ho(self):
		self.dem += 1
		return HOM_NAY + datetime.timedelta(microseconds=self.dem)

	def _ghi_thu(self, **kw):
		if not str(kw.get("subject") or "").startswith("[ERP] Cảnh báo hạn dùng"):
			return  # thư của nghiệp vụ khác không thuộc kịch bản này
		self.thu.append(
			{
				"nguoi_nhan": sorted(kw.get("recipients") or []),
				"tieu_de": kw.get("subject"),
				"noi_dung": kw.get("message"),
			}
		)

	def buoc(self, ten, ham):
		self.thu = []
		frappe.db.savepoint("kich_ban_hsd")
		try:
			kq = {"ok": ham()}
		except Exception as e:
			frappe.db.rollback(save_point="kich_ban_hsd")
			kq = {"loi": type(e).__name__ + ": " + str(e)}
		kq["thu"] = self.thu
		self.ket_qua[ten] = json.loads(json.dumps(kq, ensure_ascii=False, default=str))

	# ------------------------------------------------------------ dữ liệu nền

	def nen(self):
		# Tồn và người dùng có sẵn trên site không thuộc kịch bản.
		frappe.db.sql("update `tabStock Ledger Entry` set is_cancelled = 1")
		frappe.db.sql("update `tabUser` set enabled = 0 where name not in ('Administrator', 'Guest')")
		kho = frappe.get_all(
			"Warehouse", filters={"company": self.cong_ty, "is_group": 0}, pluck="name", order_by="name"
		)
		self.kho_1, self.kho_2 = kho[0], kho[1]
		goc = frappe.db.get_value("Item Group", {"is_group": 1, "parent_item_group": ["in", ["", None]]})
		for ten, cha, la_nhom, nguong in (
			(NHOM_THUONG, goc, 0, None),
			(NHOM_CHA, goc, 1, 12),
			(NHOM_CON, NHOM_CHA, 0, None),
			(NHOM_RIENG, NHOM_CHA, 0, 3),
		):
			frappe.get_doc(
				{
					"doctype": "Item Group",
					"item_group_name": ten,
					"parent_item_group": cha,
					"is_group": la_nhom,
					"custom_hsd_toi_thieu_thang": nguong,
				}
			).insert()
		for ma, ten, nhom, nguong in HANG:
			frappe.get_doc(
				{
					"doctype": "Item",
					"item_code": ma,
					"item_name": ten,
					"item_group": nhom,
					"stock_uom": "Nos",
					"is_stock_item": 1,
					"has_batch_no": 1,
					"has_expiry_date": 1,
					"custom_hsd_toi_thieu_thang": nguong,
				}
			).insert()
		# Frappe lọc thẻ HTML khi lưu tên hàng: ghi thẳng để tên có đủ ba ký tự phải thoát.
		frappe.db.set_value("Item", "HSD-E", "item_name", "Hàng E <5ml> & Co")
		for lo, ma, han in LO:
			d = frappe.get_doc({"doctype": "Batch", "batch_id": lo, "item": ma, "expiry_date": han})
			d.name = lo
			d.db_insert()
		# Sổ kho kiểu cũ: số lô nằm ngay trên dòng sổ.
		self.so_kho("L-A1", "HSD-A", self.kho_1, 10)
		self.so_kho("L-A2", "HSD-A", self.kho_1, 4)
		self.so_kho("L-B1", "HSD-B", self.kho_1, 7.456)
		self.so_kho("L-B3", "HSD-B", self.kho_1, 1)
		self.so_kho("L-C1", "HSD-C", self.kho_2, 30)
		self.so_kho("L-C1", "HSD-C", self.kho_2, -5)
		self.so_kho("L-D1", "HSD-D", self.kho_1, 2)
		self.so_kho("L-E1", "HSD-E", self.kho_1, 3)
		self.so_kho("L-E1", "HSD-E", self.kho_2, 6)
		self.so_kho("L-KHONG-HAN", "HSD-B", self.kho_1, 9)
		self.so_kho("L-HET-TON", "HSD-B", self.kho_1, 5)
		self.so_kho("L-HET-TON", "HSD-B", self.kho_1, -5)
		# Sổ kho kiểu mới: số lô nằm trong Serial and Batch Bundle.
		self.so_kho_theo_bo("HSD-BO-1", "HSD-B", self.kho_2, [("L-B2", 8), ("L-B1", 1)])
		self.so_kho_theo_bo("HSD-BO-2", "HSD-B", self.kho_2, [("L-B2", -3)])
		# Dòng sổ vừa ghi số lô vừa có bộ lô: chỉ được tính một lần (theo bộ lô).
		self.so_kho_theo_bo("HSD-BO-3", "HSD-D", self.kho_1, [("L-D1", 4)], lo_tren_so="L-D1")
		self.nguoi_dung()

	def so_kho(self, lo, ma, kho, sl, bo=None):
		d = frappe.get_doc(
			{
				"doctype": "Stock Ledger Entry",
				"item_code": ma,
				"warehouse": kho,
				"actual_qty": sl,
				"batch_no": lo,
				"serial_and_batch_bundle": bo,
				"is_cancelled": 0,
				"posting_date": str(HOM_NAY.date()),
				"company": self.cong_ty,
			}
		)
		d.name = frappe.generate_hash(length=12)
		d.db_insert()

	def so_kho_theo_bo(self, bo, ma, kho, dong, lo_tren_so=None):
		self.so_kho(lo_tren_so, ma, kho, sum(sl for _, sl in dong), bo=bo)
		for i, (lo, sl) in enumerate(dong):
			d = frappe.get_doc(
				{
					"doctype": "Serial and Batch Entry",
					"parent": bo,
					"parenttype": "Serial and Batch Bundle",
					"parentfield": "entries",
					"idx": i + 1,
					"batch_no": lo,
					"qty": sl,
					"warehouse": kho,
				}
			)
			d.name = frappe.generate_hash(length=12)
			d.db_insert()

	def nguoi_dung(self):
		# (email, vai trò, bật, kiểu) — chỉ người đang bật, là System User, có vai trò trong danh
		# sách của script mới được nhận; hộp thư bị loại trừ vẫn nhận chuông.
		for email, vai_tro, bat in (
			("hsd.ban@example.com", ["Sales User"], 1),
			("hsd.kho@example.com", ["Stock Manager", "Purchase Manager"], 1),
			("hsd.nghi@example.com", ["Sales Manager"], 0),
			("ai.agent@miyano.com.vn", ["Stock Manager"], 1),
			("hsd.thukho@example.com", ["Stock User"], 1),
		):
			if frappe.db.exists("User", email):
				frappe.delete_doc("User", email, force=True)
			d = frappe.get_doc(
				{
					"doctype": "User",
					"email": email,
					"first_name": email.split("@")[0],
					"send_welcome_email": 0,
					"roles": [{"role": r} for r in vai_tro],
				}
			)
			d.flags.no_welcome_mail = True
			d.insert(ignore_permissions=True)
			if not bat:
				frappe.db.set_value("User", email, "enabled", 0)

	# ------------------------------------------------------------ thao tác

	def bao_cao(self, **loc):
		from frappe.desk.query_report import run

		kq = run(BAO_CAO, filters=loc, ignore_prepared_report=True)
		cot = [
			{k: c.get(k) for k in ("fieldname", "label", "fieldtype", "options", "width")}
			for c in kq["columns"]
		]
		return {"cot": cot, "dong": kq["result"]}

	def the_so(self):
		from frappe.handler import execute_cmd

		frappe.local.form_dict = frappe._dict()
		frappe.response.pop("message", None)
		try:
			with patch("frappe.handler.is_valid_http_method"):
				kq = execute_cmd(API)
			return kq if kq is not None else frappe.response.get("message")
		finally:
			frappe.response.pop("message", None)

	def lich(self):
		if self.doi_chung:
			frappe.get_doc("Server Script", SCRIPT_LICH).execute_scheduled_method()
		else:
			from miyano_erp.expiry_alert import lo_sap_het_han

			lo_sap_het_han.gui_canh_bao()
		return frappe.get_all(
			"Notification Log",
			filters={"document_type": "Report", "document_name": BAO_CAO},
			fields=["for_user", "type", "subject", "link", "email_content"],
			order_by="for_user",
		)

	def chay(self):
		self.nen()
		b = self.buoc
		b("H01 báo cáo không lọc", self.bao_cao)
		b("H02 báo cáo lọc theo kho", lambda: self.bao_cao(warehouse=self.kho_2))
		b("H03 báo cáo lọc theo nhóm hàng", lambda: self.bao_cao(item_group=NHOM_THUONG))
		b("H04 số trên thẻ", self.the_so)
		b("H05 lịch gửi email và chuông", self.lich)

		def het_ton():
			frappe.db.sql("update `tabStock Ledger Entry` set is_cancelled = 1")
			frappe.db.delete("Notification Log", {"document_type": "Report", "document_name": BAO_CAO})
			return {"bao_cao": self.bao_cao()["dong"], "the_so": self.the_so(), "chuong": self.lich()}

		b("H06 không còn lô nào: báo cáo trống, thẻ bằng 0, không gửi gì", het_ton)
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
			patch("frappe.sendmail", side_effect=kb._ghi_thu),
		):
			return kb.chay()
	finally:
		frappe.flags.in_test = cu
