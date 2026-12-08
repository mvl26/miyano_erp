# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""API `mg_lich_thang` của module phải trả về GIỐNG HỆT Server Script API gốc của site chính, với
từng loại người xem (lãnh đạo, trưởng bộ phận, nhân viên, người không có hồ sơ) và từng phạm vi."""

import json

import frappe
from frappe.tests.utils import FrappeTestCase

from miyano_erp.miyano_hr import lich_thang
from miyano_erp.miyano_hr.tests.chung import chay_goc, nguoi_dung, nhan_vien

TEN_SCRIPT = "Lịch tháng - dữ liệu theo người"
TU, DEN = "2026-12-01", "2026-12-31"


def _chen(doctype, **gia_tri):
	"""Ghi thẳng một dòng (không qua kiểm tra của HRMS): bài test chỉ đo phần đọc dữ liệu."""
	d = frappe.get_doc({"doctype": doctype, **gia_tri})
	d.name = gia_tri.get("name") or frappe.generate_hash(length=10)
	d.db_insert()
	return d.name


class TestLichThang(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		if not frappe.db.exists("DocType", "Leave Application"):
			return
		cong_ty = frappe.db.get_value("Company", {"abbr": "M"}, "name")
		for ten in ("Ban lãnh đạo", "LT Kho", "LT Kinh doanh"):
			if not frappe.db.exists("Department", {"department_name": ten, "company": cong_ty}):
				frappe.get_doc({"doctype": "Department", "department_name": ten, "company": cong_ty}).insert()
		bld, kho, kd = (
			frappe.db.get_value("Department", {"department_name": t, "company": cong_ty})
			for t in ("Ban lãnh đạo", "LT Kho", "LT Kinh doanh")
		)
		assert bld == lich_thang.LEADER_DEPT, bld
		# Người dùng có sẵn trên site không thuộc kịch bản.
		frappe.db.sql("update `tabEmployee` set status = 'Left'")
		u = {
			k: nguoi_dung(f"lt.{k}@example.com", "LT " + k)
			for k in ("sep", "truong", "kho1", "kd1", "nghi", "ngoai")
		}
		cls.u = u
		nv = {
			"sep": nhan_vien("LT Sếp", u["sep"], bld),
			# Trưởng kho thuộc bộ phận khác với bộ phận mình phụ trách: vẫn phải thấy lịch của mình.
			"truong": nhan_vien("LT Trưởng kho", u["truong"], kd),
			"kho1": nhan_vien("LT Thủ kho", u["kho1"], kho),
			"kd1": nhan_vien("LT Bán hàng", u["kd1"], kd),
			"nghi": nhan_vien("LT Đã nghỉ", u["nghi"], kho, trang_thai="Left"),
			"khong_tk": nhan_vien("LT Không tài khoản", None, kho),
		}
		cls.nv = nv
		frappe.db.set_value("Department", kho, "custom_truong_bo_phan", nv["truong"])
		# Việc cần làm: của từng người, có chứng từ gốc đã xong / chưa xong / đã duyệt / đã huỷ.
		viec_xong = frappe.get_doc({"doctype": "Task", "subject": "LT việc đã xong"}).insert().name
		frappe.db.set_value("Task", viec_xong, "status", "Completed")
		viec_mo = frappe.get_doc({"doctype": "Task", "subject": "LT việc đang mở"}).insert().name
		for nguoi, ngay, trang_thai, loai, ten in (
			("kho1", "2026-12-05", "Open", "Task", viec_xong),
			("kho1", "2026-12-06", "Open", "Task", viec_mo),
			("kd1", "2026-12-07", "Open", None, None),
			("truong", "2026-12-08", "Closed", None, None),
			("sep", "2026-12-09", "Cancelled", None, None),
			("kho1", "2027-01-05", "Open", None, None),
			("ngoai", "2026-12-10", "Open", None, None),
		):
			_chen(
				"ToDo",
				allocated_to=u[nguoi],
				assigned_by=u["sep"],
				date=ngay,
				status=trang_thai,
				priority="Medium",
				description="LT " + nguoi + " " + ngay,
				reference_type=loai,
				reference_name=ten,
			)
		# Task theo người được giao (`_assign`), trong và ngoài khoảng ngày.
		for chu_de, bat_dau, ket_thuc, giao, trang_thai in (
			("LT task kho", "2026-12-02", "2026-12-04", [u["kho1"]], "Open"),
			("LT task chung", "2026-11-28", "2026-12-03", [u["kd1"], u["ngoai"]], "Working"),
			("LT task không ai", "2026-12-10", "2026-12-12", [], "Open"),
			("LT task đã huỷ", "2026-12-10", "2026-12-12", [u["kho1"]], "Cancelled"),
			("LT task tháng sau", "2027-01-10", "2027-01-12", [u["kho1"]], "Open"),
		):
			t = frappe.get_doc({"doctype": "Task", "subject": chu_de}).insert().name
			frappe.db.set_value(
				"Task",
				t,
				{
					"exp_start_date": bat_dau,
					"exp_end_date": ket_thuc,
					"_assign": json.dumps(giao),
					"status": trang_thai,
				},
			)
		for nguoi, tu, den, ds in (
			("kho1", "2026-11-29", "2026-12-02", 1),
			("kd1", "2026-12-20", "2026-12-21", 0),
			("truong", "2026-12-24", "2026-12-24", 2),
			("kho1", "2027-01-02", "2027-01-03", 1),
		):
			_chen(
				"Leave Application",
				employee=nv[nguoi],
				employee_name="LT " + nguoi,
				leave_type="Nghỉ phép",
				from_date=tu,
				to_date=den,
				status="Approved",
				total_leave_days=1,
				docstatus=ds,
			)
		for nguoi, luc, kieu in (
			("kho1", "2026-12-01 07:58:00", "IN"),
			("kho1", "2026-12-01 17:31:00", "OUT"),
			("kd1", "2026-12-31 23:59:59", "IN"),
			("truong", "2026-11-30 23:59:59", "IN"),
		):
			_chen(
				"Employee Checkin", employee=nv[nguoi], employee_name="LT " + nguoi, time=luc, log_type=kieu
			)
		for nguoi, tu, den, ds in (
			("kho1", "2026-12-01", "2026-12-15", 1),
			("kd1", "2026-11-15", "2026-12-10", 1),
			("truong", "2026-12-05", None, 0),
		):
			_chen(
				"Shift Assignment",
				employee=nv[nguoi],
				employee_name="LT " + nguoi,
				shift_type="Ca ngày",
				start_date=tu,
				end_date=den,
				status="Active",
				docstatus=ds,
			)

	def _goi(self, ham, user, **tham_so):
		frappe.set_user(user)
		try:
			return json.loads(json.dumps(ham(**tham_so), default=str, ensure_ascii=False, sort_keys=True))
		except frappe.ValidationError as e:
			return {"loi": str(e)}
		finally:
			frappe.set_user("Administrator")

	def _goc(self, **tham_so):
		cu = frappe.local.form_dict
		frappe.local.form_dict = frappe._dict(tham_so)
		frappe.response.pop("message", None)
		try:
			chay_goc(TEN_SCRIPT)
			return frappe.response.get("message")
		finally:
			frappe.local.form_dict = cu
			frappe.response.pop("message", None)

	def test_moi_nguoi_xem_va_pham_vi_nhu_script_goc(self):
		if not frappe.db.exists("DocType", "Leave Application"):
			self.skipTest("Lịch tháng đọc dữ liệu nghỉ phép, chấm công, ca làm của app hrms.")
		u, nv = self.u, self.nv
		tinh_huong = []
		for nguoi in ("Administrator", u["sep"], u["truong"], u["kho1"], u["kd1"], u["nghi"], u["ngoai"]):
			for pham_vi in (None, "all", "me", nv["kho1"], nv["kd1"]):
				tinh_huong.append((nguoi, dict(start=TU, end=DEN, scope=pham_vi)))
		tinh_huong.append((u["sep"], dict(start=TU, end=None)))
		tinh_huong.append((u["sep"], dict(start="2027-01-01", end="2027-01-31", scope="all")))
		vai_tro, so_viec = {}, {}
		for nguoi, tham_so in tinh_huong:
			goc = self._goi(self._goc, nguoi, **tham_so)
			moi = self._goi(lich_thang.mg_lich_thang, nguoi, **tham_so)
			self.assertEqual(goc, moi, (nguoi, tham_so))
			if "loi" not in moi and tham_so.get("scope") in (None, "all") and tham_so["start"] == TU:
				vai_tro[nguoi] = moi["role"]
				so_viec[nguoi] = (
					len(moi["allowed"]),
					len(moi["todo"]),
					len(moi["task"]),
					len(moi["leave"]),
					len(moi["chk"]),
				)
		self.assertEqual(
			vai_tro,
			{
				"Administrator": "leader",
				u["sep"]: "leader",
				u["truong"]: "head",
				u["kho1"]: "staff",
				u["kd1"]: "staff",
				u["nghi"]: "staff",
				u["ngoai"]: "staff",
			},
		)
		# Lãnh đạo thấy nhiều hơn trưởng bộ phận, trưởng bộ phận thấy nhiều hơn nhân viên.
		self.assertGreater(so_viec[u["sep"]][0], so_viec[u["truong"]][0])
		self.assertGreater(so_viec[u["truong"]][0], so_viec[u["kho1"]][0])
		self.assertEqual(so_viec[u["ngoai"]], (0, 0, 0, 0, 0))
		self.assertGreater(so_viec[u["kho1"]][1], 0)
		self.assertGreater(so_viec[u["kho1"]][2], 0)
		self.assertGreater(so_viec[u["kho1"]][3], 0)
		self.assertGreater(so_viec[u["kho1"]][4], 0)
