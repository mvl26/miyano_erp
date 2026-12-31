# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Kịch bản helpdesk — chạy được trên site đối chứng (ERPNext + helpdesk + Server Script nguyên
bản của site chính trong `goc/`) và trên site cài miyano_erp (cùng có app helpdesk). Hai site
phải cho ra kết quả giống hệt: khách hàng mặc định, thời gian xử lý, email giao việc, Task tự
tạo và tự hoàn thành, đồng bộ Khách hàng / NCC sang HD Customer.

Phiếu được đặt số cố định (9000xx) để nội dung email giống nhau giữa hai site; thời gian đóng
băng ở `HOM_NAY`.
"""

import contextlib
import datetime
import json
from unittest.mock import patch

import frappe

HOM_NAY = datetime.datetime(2026, 12, 7, 10, 0, 0)
SCRIPT_MOI_GIO = "HD Ticket - Đếm thời gian xử lý (mỗi giờ)"
SCRIPT_HOAN_THANH = "HD Ticket - Tự hoàn thành Task khi xử lý xong"
DU_AN = "PROJ-0094"
NGUOI_NHAN, NGUOI_GIAO = "hd.nhan@example.com", "hd.giao@example.com"


class KichBan:
	def __init__(self):
		self.ket_qua = {}
		self.thu = []
		self.dem = 0
		self.so_phieu = 900000
		self.doi_chung = "miyano_erp" not in frappe.get_installed_apps()
		self.cong_ty = frappe.db.get_value("Company", {"abbr": "M"}, "name")
		self.url = frappe.utils.get_url()

	def dong_ho(self):
		self.dem += 1
		return HOM_NAY + datetime.timedelta(microseconds=self.dem)

	def _ghi_thu(self, **kw):
		if not str(kw.get("subject") or "").startswith("[Giao việc #"):
			return  # thư của chính app helpdesk (xác nhận phiếu, SLA…) không thuộc kịch bản này
		self.thu.append(
			{
				"nguoi_nhan": sorted(kw.get("recipients") or []),
				"tieu_de": kw.get("subject"),
				"noi_dung": (kw.get("message") or "").replace(self.url, "<URL>"),
				"chung_tu": [kw.get("reference_doctype"), kw.get("reference_name")],
				"gui_ngay": kw.get("now"),
			}
		)

	def buoc(self, ten, ham):
		self.thu = []
		frappe.db.savepoint("kich_ban_hd")
		try:
			kq = {"ok": ham()}
		except Exception as e:
			frappe.db.rollback(save_point="kich_ban_hd")
			kq = {"loi": type(e).__name__ + ": " + str(e)}
		kq["thu"] = self.thu
		self.ket_qua[ten] = json.loads(json.dumps(kq, ensure_ascii=False, default=str))

	# ------------------------------------------------------------ dữ liệu nền

	def nen(self):
		if self.doi_chung:
			# Script gốc gọi `frappe.parse_json`, hàm KHÔNG có trong Server Script: trên site chính
			# nó lỗi ở mọi Task (ghi Error Log) nên Task chưa từng tự hoàn thành. Để đối chứng được
			# PHẦN LOGIC, riêng lần chạy này đổi đúng lời gọi đó sang `json.loads` (cùng kết quả),
			# phần còn lại giữ nguyên văn.
			goc = frappe.db.get_value("Server Script", SCRIPT_HOAN_THANH, "script")
			sua = goc.replace("frappe.parse_json(", "json.loads(")
			assert sua != goc
			frappe.db.set_value("Server Script", SCRIPT_HOAN_THANH, "script", sua, update_modified=False)
			frappe.cache.delete_value("server_script_map")
		for email, ten in ((NGUOI_NHAN, "Người Nhận"), (NGUOI_GIAO, "Người Giao")):
			if not frappe.db.exists("User", email):
				d = frappe.get_doc(
					{"doctype": "User", "email": email, "first_name": ten, "send_welcome_email": 0}
				)
				d.flags.no_welcome_mail = True
				d.insert(ignore_permissions=True)
		if not frappe.db.exists("Project", DU_AN):
			frappe.get_doc(
				{
					"doctype": "Project",
					"project_name": "Helpdesk - Xử lý phiếu hỗ trợ",
					"company": self.cong_ty,
				}
			).insert(set_name=DU_AN)
		# Site chính có công ty mặc định "Miyano"; app lấy khách hàng, công ty mặc định từ đây.
		frappe.db.set_single_value("Global Defaults", "default_company", self.cong_ty)
		frappe.db.delete("HD Customer", {"name": ["in", ["Miyano", "[KH] HD Khách thử", "[NCC] HD NCC thử"]]})

	def phieu(self, **gia_tri):
		self.so_phieu += 1
		d = frappe.get_doc({"doctype": "HD Ticket", "subject": "Phiếu thử", **gia_tri})
		d.insert(set_name=str(self.so_phieu))
		return d.name

	def lui_gio(self, ten, **khoang):
		luc = HOM_NAY - datetime.timedelta(**khoang)
		frappe.db.set_value("HD Ticket", ten, "creation", luc, update_modified=False)

	def xem(self, ten):
		cot = ["status", "customer", "custom_thoi_gian_xu_ly", "custom_tg_xu_ly"]
		return frappe.db.get_value("HD Ticket", ten, cot, as_dict=True)

	def giao(self, phieu, nguoi, trang_thai="Open", nguoi_giao=NGUOI_GIAO):
		frappe.get_doc(
			{
				"doctype": "ToDo",
				"allocated_to": nguoi,
				"assigned_by": nguoi_giao,
				"reference_type": "HD Ticket",
				"reference_name": phieu,
				"description": "Xử lý phiếu",
				"status": trang_thai,
			}
		).insert(ignore_permissions=True)
		return self.viec(phieu)

	def viec(self, phieu):
		cot = [
			"name",
			"subject",
			"project",
			"company",
			"priority",
			"status",
			"exp_start_date",
			"exp_end_date",
			"description",
			"completed_on",
			"completed_by",
			"_assign",
		]
		ds = frappe.get_all("Task", filters={"custom_hd_ticket": phieu}, fields=cot, order_by="creation")
		for t in ds:
			ten = t.pop("name")
			t["viec_can_lam"] = frappe.get_all(
				"ToDo",
				filters={"reference_type": "Task", "reference_name": ten},
				fields=["allocated_to", "assigned_by", "description", "priority", "date", "status"],
				order_by="creation",
			)
			t["ghi_chu"] = frappe.get_all(
				"Comment",
				filters={"reference_doctype": "Task", "reference_name": ten, "comment_type": "Info"},
				pluck="content",
				order_by="creation",
			)
		return ds

	def noi_tam_hoan_thanh_task(self):
		"""`tu_hoan_thanh_task` chưa được nối trong hooks.py (chờ quyết định): trên site cài app,
		nối tạm vào `on_update` của HD Ticket trong lúc lưu để đo đúng logic đó."""
		if self.doi_chung:
			return contextlib.nullcontext()
		from frappe.model.document import Document

		from miyano_erp.miyano_helpdesk import ticket

		goc = Document.run_method

		def run_method(doc, method, *args, **kwargs):
			kq = goc(doc, method, *args, **kwargs)
			if doc.doctype == "HD Ticket" and method == "on_update":
				ticket.tu_hoan_thanh_task(doc)
			return kq

		return patch.object(Document, "run_method", run_method)

	def moi_gio(self):
		if self.doi_chung:
			frappe.get_doc("Server Script", SCRIPT_MOI_GIO).execute_scheduled_method()
		else:
			from miyano_erp.miyano_helpdesk import ticket

			ticket.dem_thoi_gian_moi_gio()

	# ------------------------------------------------------------ kịch bản

	def chay(self):
		self.nen()
		b = self.buoc
		p = {}

		def khong_khach():
			p["a"] = self.phieu(description="<p>Máy in <b>kẹt giấy</b></p>", priority="Urgent")
			return [self.xem(p["a"]), bool(frappe.db.exists("HD Customer", "Miyano"))]

		b("T01 phiếu mới không chọn khách hàng: mặc định Miyano, thời gian 0 phút", khong_khach)

		def co_khach():
			frappe.get_doc({"doctype": "HD Customer", "customer_name": "HD Khách riêng"}).insert()
			p["b"] = self.phieu(
				customer="HD Khách riêng", priority="Low", custom_tinh_chat_phieu="Yêu cầu phần mềm"
			)
			return self.xem(p["b"])

		b("T02 phiếu đã chọn khách hàng: giữ nguyên", co_khach)

		def luu_sau(ten, **khoang):
			self.lui_gio(ten, **khoang)
			d = frappe.get_doc("HD Ticket", ten)
			d.subject = d.subject + " (sửa)"
			d.save()
			return self.xem(ten)

		b("T03 lưu lại sau 1 ngày 2 giờ 5 phút", lambda: luu_sau(p["a"], days=1, hours=2, minutes=5))
		b("T04 lưu lại sau 3 giờ 10 phút", lambda: luu_sau(p["b"], hours=3, minutes=10))

		def giao_day_du():
			frappe.db.set_value(
				"HD Ticket",
				p["a"],
				{
					"resolution_by": "2026-12-09 17:00:00",
					"custom_han_hoan_thanh": "2026-12-10",
					"custom_nguon_phat_sinh": "Chỉ đạo BGĐ",
					"custom_project": DU_AN,
				},
			)
			return self.giao(p["a"], NGUOI_NHAN)

		b("T05 giao phiếu khẩn có hạn: email đủ thông tin, tạo Task ưu tiên cao", giao_day_du)
		b(
			"T06 giao lại cho cùng người: gửi email, không tạo Task thứ hai",
			lambda: self.giao(p["a"], NGUOI_NHAN),
		)

		def giao_qua_han():
			p["c"] = self.phieu(subject="Phiếu " + "rất dài " * 16, priority="")
			frappe.db.set_value(
				"HD Ticket",
				p["c"],
				{"resolution_by": "2026-12-01 09:00:00", "description": None, "priority": None},
			)
			return self.giao(p["c"], NGUOI_NHAN, nguoi_giao=None)

		b("T07 phiếu quá hạn, không mô tả, không mức ưu tiên, tiêu đề dài", giao_qua_han)
		b("T08 giao cho Administrator: không email, không Task", lambda: self.giao(p["b"], "Administrator"))
		b(
			"T09 việc đã huỷ: không email, không Task",
			lambda: self.giao(p["b"], NGUOI_NHAN, trang_thai="Cancelled"),
		)
		b(
			"T10 việc đã đóng: có email, không Task",
			lambda: self.giao(p["b"], NGUOI_NHAN, trang_thai="Closed"),
		)

		def xu_ly_xong():
			d = frappe.get_doc("HD Ticket", p["a"])
			d.status = "Resolved"
			with self.noi_tam_hoan_thanh_task():
				d.save()
			return {"phieu": self.xem(p["a"]), "task": self.viec(p["a"])}

		b("T11 phiếu chuyển Resolved: Task tự hoàn thành, thời gian chốt", xu_ly_xong)

		def luu_sau_khi_xong():
			d = frappe.get_doc("HD Ticket", p["a"])
			d.subject = d.subject + " (ghi chú)"
			with self.noi_tam_hoan_thanh_task():
				d.save()
			return {"phieu": self.xem(p["a"]), "task": self.viec(p["a"])}

		b("T12 lưu lại phiếu đã xong: không đổi gì", luu_sau_khi_xong)

		def xong_chua_co_ngay_xu_ly():
			frappe.db.set_value("HD Ticket", p["a"], "resolution_date", None, update_modified=False)
			self.lui_gio(p["a"], days=3)
			d = frappe.get_doc("HD Ticket", p["a"])
			d.subject = d.subject + " (lần nữa)"
			with self.noi_tam_hoan_thanh_task():
				d.save()
			return [self.xem(p["a"]), str(frappe.db.get_value("HD Ticket", p["a"], "resolution_date"))]

		b(
			"T12b phiếu đã xong, chưa có ngày xử lý, lưu lại sau 3 ngày: giữ số đã chốt",
			xong_chua_co_ngay_xu_ly,
		)

		def moi_gio():
			p["d"] = self.phieu(subject="Phiếu đang mở")
			self.lui_gio(p["d"], hours=5, minutes=59)
			p["e"] = self.phieu(subject="Phiếu xong không có ngày xử lý")
			frappe.db.set_value(
				"HD Ticket",
				p["e"],
				{
					"status": "Closed",
					"resolution_date": None,
					"custom_thoi_gian_xu_ly": 7200,
					"custom_tg_xu_ly": "cũ",
				},
				update_modified=False,
			)
			p["f"] = self.phieu(subject="Phiếu xong có ngày xử lý")
			self.lui_gio(p["f"], days=2)
			frappe.db.set_value(
				"HD Ticket",
				p["f"],
				{"status": "Resolved", "resolution_date": "2026-12-06 13:30:00"},
				update_modified=False,
			)
			self.moi_gio()
			return {k: self.xem(p[k]) for k in ("a", "b", "c", "d", "e", "f")}

		b("T13 job mỗi giờ: phiếu mở đếm tiếp, phiếu xong giữ số đã chốt", moi_gio)

		def dong_bo():
			nhom_kh = frappe.db.get_value("Customer Group", {"is_group": 0}, "name")
			vung = frappe.db.get_value("Territory", {"is_group": 0}, "name")
			nhom_ncc = frappe.db.get_value("Supplier Group", {"is_group": 0}, "name")
			kh = frappe.get_doc(
				{
					"doctype": "Customer",
					"customer_name": "HD Khách thử",
					"customer_group": nhom_kh,
					"territory": vung,
				}
			).insert()
			kh.save()
			ncc = frappe.get_doc(
				{"doctype": "Supplier", "supplier_name": "HD NCC thử", "supplier_group": nhom_ncc}
			).insert()
			ncc.save()
			return frappe.get_all(
				"HD Customer", filters={"name": ["like", "[%] HD %"]}, pluck="name", order_by="name"
			)

		b("T14 lưu Khách hàng / NCC: có trong danh sách khách hàng helpdesk, không trùng", dong_bo)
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
