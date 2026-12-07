# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Bộ kịch bản nghiệp vụ Bếp ăn — chạy được trên CẢ HAI loại site:

- site đối chứng (`site_doi_chung.py`): logic là 10 Server Script nguyên bản của site gốc;
- site cài miyano_erp: logic là code của module.

Mỗi bước đi qua đúng đường người dùng đi: lưu/gửi/hủy chứng từ dưới tài khoản có vai trò thật
(nhân viên, bếp, HCNS, kế toán), việc chạy nền 9:30, API của trang /bep-an, báo cáo, thẻ số,
biểu đồ, quyền, trang web. Kết quả mỗi bước: lỗi ném ra, thông báo, giá trị trường, email,
thông báo trên chuông, lời gọi Zalo. Thời gian bị "đóng băng" để kết quả không phụ thuộc ngày chạy.

Mọi thay đổi nằm trong một giao dịch và bị ROLLBACK ở cuối: chạy trên site thử nhiều lần
được, không để lại dữ liệu. Không tạo vai trò: dùng vai trò có sẵn (Bếp ăn, Employee, HR Manager,
Accounts Manager).
"""

import json
import re
from contextlib import contextmanager
from unittest.mock import patch

import frappe
import frappe.integrations.utils
import frappe.utils
import frappe.utils.data
from frappe.desk.doctype.dashboard_chart import dashboard_chart as bieu_do
from frappe.utils import strip_html

NGAY = "2026-11-18"  # thứ Tư
NGAY_MAI = "2026-11-19"
NGAY_LE = "2026-11-20"  # ngày nghỉ trong Holiday List thử
CHU_NHAT = "2026-11-22"
NGHI = ["2026-11-01", "2026-11-08", "2026-11-15", NGAY_LE, CHU_NHAT, "2026-11-29"]
HOLIDAY_LIST = "BEPAN Thu 2026"
CONG_TY = "Miyano"
NGUOI_DUNG = {
	"bep": ("bepan.bep@example.com", ["Bếp ăn"]),
	"hr": ("bepan.hr@example.com", ["HR Manager", "Employee"]),
	"kt": ("bepan.kt@example.com", ["Accounts Manager"]),
	"nv1": ("bepan.nv1@example.com", ["Employee"]),
	"nv2": ("bepan.nv2@example.com", ["Employee"]),
}
DOCTYPES = ("Daily Lunch Count", "Lunch Adjustment", "Lunch Fund Entry", "Lunch Settings")
QUYEN = (
	"read",
	"write",
	"create",
	"delete",
	"submit",
	"cancel",
	"amend",
	"report",
	"export",
	"print",
	"email",
	"share",
)
BAO_CAO = ("Sổ quỹ bếp ăn", "Suất ăn hôm nay", "Thống kê suất ăn trưa theo tháng")
THE_SO = (
	"Chi quỹ tháng này",
	"Tồn quỹ bếp ăn",
	"Chi thực tế tháng này",
	"Định mức chi tháng này",
	"Điều chỉnh báo hôm nay",
)
SCRIPT_GOC = (
	"Suất ăn trưa - Tính suất & chi phí (Before Save)",
	"Suất ăn trưa - Gửi thông báo bếp (After Save)",
	"Suất ăn trưa - Kiểm tra điều chỉnh",
	"Suất ăn trưa - Chốt 9h30 hằng ngày",
	"Quỹ bếp ăn - Kiểm tra & tính thu tháng (Before Save)",
	"Quỹ bếp ăn - Chặn chi vượt tồn (Before Submit)",
	"Quỹ bếp ăn - Cập nhật chi thực tế (After Submit)",
	"Quỹ bếp ăn - Cập nhật chi thực tế (After Cancel)",
	"Quỹ bếp ăn - Lập phiếu thu đầu tháng",
	"Bếp ăn - API dữ liệu ngày (trang /bep-an)",
)


@contextmanager
def luc(gio):
	"""Đóng băng đồng hồ của Frappe (today, nowtime, now_datetime, mốc creation/modified).

	Phần micro giây phải khác 0: nếu bằng 0, cột `modified` đọc từ DB ra "11:00:00" còn chứng từ
	trong bộ nhớ giữ "11:00:00.000000", Frappe báo TimestampMismatchError khi Gửi (submit) — lỗi chỉ
	có ở đồng hồ giả, request thật không bao giờ rơi đúng .000000.

	Mô-đun Dashboard Chart chép `now_datetime` vào tên của nó lúc import (`from frappe.utils import
	now_datetime`), nên phải vá cả tên đó: không thì biểu đồ chạy theo giờ thật mỗi khi mô-đun được
	import trước kịch bản (chạy chung với test khác).
	"""
	dt = frappe.utils.get_datetime(gio).replace(microsecond=123456)
	with (
		patch("frappe.utils.data.now_datetime", return_value=dt),
		patch("frappe.utils.now_datetime", return_value=dt),
		patch.object(bieu_do, "now_datetime", return_value=dt),
	):
		yield


class KichBan:
	def __init__(self):
		self.ket_qua = {}
		self.nhan = {}  # tên thật (số chứng từ, mã NV) -> nhãn cố định giữa các site
		self.email = []
		self.zalo = []
		self.zalo_loi = None
		self.nv = {}
		self.dem = 0

	# ------------------------------------------------------------ khung bước

	def buoc(self, ten, ham, user="Administrator"):
		"""Chạy một bước như một request: lỗi thì hoàn tác phần của bước đó (savepoint)."""
		self.dem += 1
		sp = f"bepan_{self.dem}"
		frappe.local.message_log = []
		self.email, self.zalo = [], []
		thong_bao_truoc = set(frappe.get_all("Notification Log", pluck="name"))
		frappe.db.savepoint(sp)
		frappe.set_user(user)
		kq = {}
		try:
			kq["ket_qua"] = ham()
			kq["ok"] = True
		except Exception as e:
			frappe.db.rollback(save_point=sp)
			kq["ok"] = False
			kq["loi"] = type(e).__name__
			kq["thong_bao_loi"] = strip_html(str(e))
		finally:
			frappe.set_user("Administrator")
		kq["msgprint"] = [
			{k: strip_html(str(m.get(k) or "")) for k in ("message", "title", "indicator")}
			for m in (json.loads(x) if isinstance(x, str) else x for x in frappe.local.message_log)
			if not m.get("raise_exception")
		]
		kq["email"] = list(self.email)
		kq["zalo"] = list(self.zalo)
		kq["chuong"] = sorted(
			(
				{k: str(v or "") for k, v in n.items()}
				for n in frappe.get_all(
					"Notification Log",
					filters={"name": ["not in", list(thong_bao_truoc) or [""]]},
					fields=["for_user", "type", "document_type", "document_name", "subject", "email_content"],
				)
			),
			key=lambda n: json.dumps(n, sort_keys=True),
		)
		self.ket_qua[ten] = kq
		return kq

	def gan_nhan(self, ten_that, nhan):
		self.nhan[ten_that] = nhan

	# ------------------------------------------------------------ chuẩn bị

	def chuan_bi(self):
		for _key, (email, roles) in NGUOI_DUNG.items():
			if not frappe.db.exists("User", email):
				frappe.get_doc(
					{
						"doctype": "User",
						"email": email,
						"first_name": email.split("@")[0],
						"send_welcome_email": 0,
						"roles": [{"role": r} for r in roles],
					}
				).insert(ignore_permissions=True)
			frappe.clear_cache(user=email)
		hl = frappe.get_doc(
			{
				"doctype": "Holiday List",
				"holiday_list_name": HOLIDAY_LIST,
				"from_date": "2026-01-01",
				"to_date": "2026-12-31",
				"holidays": [{"holiday_date": d, "description": "Nghỉ"} for d in NGHI],
			}
		).insert(ignore_permissions=True)
		frappe.db.set_single_value("Global Defaults", "default_company", CONG_TY)
		frappe.db.set_value("Company", CONG_TY, "default_holiday_list", hl.name)
		nv = [
			("E1", "BEPAN Mot", NGUOI_DUNG["nv1"][0], "Active", "2025-01-02"),
			("E2", "BEPAN Hai", NGUOI_DUNG["nv2"][0], "Active", "2025-01-02"),
			("E3", "BEPAN Ba", None, "Active", "2025-01-02"),
			("E4", "BEPAN Bon", None, "Inactive", "2025-01-02"),
			("E5", "BEPAN Nam", None, "Active", "2026-12-15"),
			("E6", "BEPAN Sau", NGUOI_DUNG["hr"][0], "Active", "2025-01-02"),
		]
		for nhan, ten, user, status, ngay_vao in nv:
			e = frappe.get_doc(
				{
					"doctype": "Employee",
					"first_name": ten,
					"gender": "Male",
					"date_of_birth": "1990-01-01",
					"date_of_joining": ngay_vao,
					"company": CONG_TY,
					"status": status,
					"user_id": user,
					# Không để hrms tự tạo User Permission theo nhân viên: HCNS thử phải chọn được
					# nhân viên khác (bước LA05, LA10, LF13).
					"create_user_permission": 0,
				}
			)
			if status == "Inactive":
				e.relieving_date = "2026-06-30"
			e.insert(ignore_permissions=True)
			self.nv[nhan] = e.name
			self.gan_nhan(e.name, f"<{nhan}>")
		# Site gốc dựng kết quả chuẩn chỉ có 6 nhân viên trên. Nhân viên khác có sẵn trên site (vd
		# "_Test Employee" mà test của app khác tạo và commit) làm đổi số người của phiếu thu bổ sung:
		# cho họ tạm nghỉ trong kịch bản (cuối kịch bản rollback, dữ liệu thật không đổi).
		frappe.db.sql(
			"""update `tabEmployee` set status = 'Inactive'
			where status = 'Active' and name not in %(nv)s""",
			{"nv": tuple(self.nv.values())},
		)
		self.cai_dat(
			enabled=1,
			cutoff_time="09:30:00",
			skip_holidays=1,
			office_device_ids="",
			food_cost_per_meal=35000,
			fruit_cost_per_meal=15000,
			fruit_grams_per_meal=150,
			norm_reference="QĐ thử",
			chef_user=NGUOI_DUNG["bep"][0],
			notify_emails="bep@example.com\nquanly@example.com",
			raven_channel="kenh-bep-thu",
			zalo_enabled=0,
			fund_manager=NGUOI_DUNG["hr"][0],
			reminder_enabled=1,
			include_vietqr=1,
			vietqr_bank_code="TPB",
			fund_excluded_employees=[{"employee": self.nv["E6"]}],
		)

	def cai_dat(self, **gia_tri):
		s = frappe.get_doc("Lunch Settings")
		s.update(gia_tri)
		s.flags.ignore_permissions = True
		s.save()

	# ------------------------------------------------------------ tiện ích

	def tao(self, doc, nhan=None, submit=False):
		d = frappe.get_doc(doc).insert()
		if submit:
			d.submit()
		if nhan:
			self.gan_nhan(d.name, f"<{nhan}>")
		return d

	def truong(self, doctype, name, fields):
		v = frappe.db.get_value(doctype, name, fields, as_dict=True) or {}
		return {k: (str(x) if x is not None else None) for k, x in v.items()}

	def dlc(self, name):
		if not frappe.db.exists("Daily Lunch Count", name):
			return None
		out = self.truong(
			"Daily Lunch Count",
			name,
			[
				"date",
				"cutoff_time",
				"auto_calculate",
				"total_meals",
				"checkin_count",
				"opt_out_count",
				"extra_count",
				"guest_count",
				"food_cost_per_meal",
				"fruit_cost_per_meal",
				"fruit_grams_per_meal",
				"food_cost_total",
				"fruit_cost_total",
				"fruit_qty_kg",
				"budget_total",
				"actual_cost",
				"variance",
				"send_notification",
				"notified_at",
				"notify_log",
			],
		)
		out["so_dong"] = frappe.db.count("Daily Lunch Count Item", {"parent": name})
		return out

	def lfe(self, name):
		return self.truong(
			"Lunch Fund Entry",
			name,
			[
				"docstatus",
				"posting_date",
				"entry_type",
				"category",
				"amount",
				"signed_amount",
				"description",
				"month",
				"employee_count",
				"working_days",
				"rate_per_day",
				"employees_detail",
				"person",
				"person_name",
			],
		)

	def chay_viec_930(self):
		"""Chạy đúng việc chạy nền 9:30 đang BẬT trên site (Server Script hoặc hàm của app)."""
		viec = self.viec_bep_an()
		for v in viec:
			if v["server_script"]:
				frappe.get_doc("Server Script", v["server_script"]).execute_scheduled_method()
			else:
				frappe.get_attr(v["method"])()
		return len(viec)

	@staticmethod
	def viec_bep_an():
		out = []
		for j in frappe.get_all(
			"Scheduled Job Type",
			filters={"stopped": 0},
			fields=["method", "server_script", "frequency", "cron_format"],
		):
			if (j.server_script or "") in SCRIPT_GOC or (j.method or "").startswith("miyano_erp.bep_an."):
				out.append(j)
		return out

	# ------------------------------------------------------------ kịch bản

	def chay(self):
		with (
			patch("frappe.sendmail", side_effect=self._gui_mail),
			patch("frappe.integrations.utils.make_post_request", side_effect=self._goi_zalo),
		):
			with luc(NGAY + " 07:00:00"):
				self.chuan_bi()
			self.bao_an()
			self.viec_chay_nen()
			self.quy()
			self.thong_bao_bep()
			self.api()
			self.bao_cao_va_the()
			self.quyen()
			self.trang_web()
		return self.chuan_hoa(self.ket_qua)

	def _gui_mail(self, *args, **kwargs):
		self.email.append(
			{
				"recipients": sorted(kwargs.get("recipients") or []),
				"subject": kwargs.get("subject"),
				"message": kwargs.get("message"),
				"template": kwargs.get("template"),
			}
		)

	def _goi_zalo(self, url, **kwargs):
		self.zalo.append({"url": url, "json": kwargs.get("json")})
		if self.zalo_loi:
			raise Exception(self.zalo_loi)
		return {"ok": True}

	def bao_an(self):
		nv1, nv2, hr, bep = (NGUOI_DUNG[k][0] for k in ("nv1", "nv2", "hr", "bep"))

		def la(ngay, loai, nhan=None, **them):
			d = self.tao(
				dict({"doctype": "Lunch Adjustment", "date": ngay, "adjustment_type": loai}, **them), nhan
			)
			return self.truong(
				"Lunch Adjustment",
				d.name,
				["date", "adjustment_type", "employee", "employee_name", "qty", "reason"],
			)

		with luc(NGAY + " 08:00:00"):
			self.buoc(
				"LA01 nhân viên báo không ăn, tự gắn theo tài khoản",
				lambda: la(NGAY, "Không ăn", "LA01", reason="Đi công tác"),
				nv1,
			)
			self.buoc("LA02 báo trùng loại cùng ngày bị chặn", lambda: la(NGAY, "Không ăn"), nv1)
			self.buoc(
				"LA03 ăn thêm cùng ngày (khác loại) được",
				lambda: la(NGAY, "Ăn thêm (nhân viên)", "LA03"),
				nv1,
			)
			self.buoc("LA04 khách số suất 0 bị chặn", lambda: la(NGAY, "Khách", qty=0), hr)
			self.buoc(
				"LA05 khách 3 suất, bỏ nhân viên đã chọn",
				lambda: la(NGAY, "Khách", "LA05", qty=3, employee=self.nv["E1"], reason="Đối tác"),
				hr,
			)
			self.buoc("LA06 tài khoản chưa gắn nhân viên bị chặn", lambda: la(NGAY, "Không ăn"), bep)
			self.buoc("LA07 báo cho ngày mai trước giờ chốt", lambda: la(NGAY_MAI, "Không ăn", "LA07"), nv2)
			self.buoc(
				"LA07b nhân viên nghỉ việc vẫn báo được khi HCNS chọn",
				lambda: la(NGAY_MAI, "Ăn thêm (nhân viên)", "LA07b", employee=self.nv["E4"]),
				hr,
			)
		with luc(NGAY + " 10:00:00"):
			self.buoc("LA08 báo sau giờ chốt: vẫn ghi, cảnh báo", lambda: la(NGAY, "Không ăn", "LA08"), nv2)

			def sua():
				name = next((k for k, v in self.nhan.items() if v == "<LA03>"), None)
				if not name:
					raise RuntimeError("Bước LA03 không tạo được phiếu báo để sửa")
				d = frappe.get_doc("Lunch Adjustment", name)
				d.reason = "Họp chiều"
				d.save()
				return self.truong("Lunch Adjustment", name, ["reason", "employee"])

			self.buoc("LA09 sửa báo cũ sau giờ chốt: không cảnh báo", sua, nv1)
			self.buoc(
				"LA10 HCNS báo ăn thêm cho nhân viên khác",
				lambda: la(NGAY, "Ăn thêm (nhân viên)", "LA10", employee=self.nv["E3"]),
				hr,
			)

	def viec_chay_nen(self):
		with luc(NGAY + " 09:30:00"):
			self.buoc(
				"JOB00 việc chạy nền Bếp ăn đang bật",
				lambda: sorted(j.cron_format for j in self.viec_bep_an()),
			)
			self.buoc(
				"JOB01 9:30 tạo phiếu suất ăn và gửi thông báo",
				lambda: (self.chay_viec_930(), self.dlc("SA-" + NGAY)),
			)
		with luc(NGAY + " 09:31:00"):
			self.buoc(
				"JOB02 chạy lại cùng ngày: lưu phiếu cũ, gửi lại",
				lambda: (self.chay_viec_930(), self.dlc("SA-" + NGAY)),
			)
		with luc(NGAY_LE + " 09:30:00"):
			self.buoc(
				"JOB03 ngày lễ: không tạo phiếu", lambda: (self.chay_viec_930(), self.dlc("SA-" + NGAY_LE))
			)
		with luc(CHU_NHAT + " 09:30:00"):
			self.buoc(
				"JOB04 chủ nhật (nghỉ tuần): không tạo phiếu",
				lambda: (self.chay_viec_930(), self.dlc("SA-" + CHU_NHAT)),
			)
		with luc(NGAY_MAI + " 09:30:00"):

			def tat():
				self.cai_dat(enabled=0)
				n = self.chay_viec_930()
				self.cai_dat(enabled=1)
				return n, self.dlc("SA-" + NGAY_MAI)

			self.buoc("JOB05 tắt tự động chốt: không tạo phiếu", tat)
		with luc(NGAY_LE + " 09:35:00"):

			def khong_bo_le():
				self.cai_dat(skip_holidays=0)
				n = self.chay_viec_930()
				self.cai_dat(skip_holidays=1)
				return n, self.dlc("SA-" + NGAY_LE)

			self.buoc("JOB06 không bỏ ngày nghỉ: ngày lễ vẫn tạo phiếu", khong_bo_le)

	def quy(self):
		hr, bep, kt, nv1 = (NGUOI_DUNG[k][0] for k in ("hr", "bep", "kt", "nv1"))

		def phieu(nhan, submit=True, **gia_tri):
			d = self.tao(dict({"doctype": "Lunch Fund Entry", "posting_date": NGAY}, **gia_tri), nhan, submit)
			return self.lfe(d.name), self.dlc("SA-" + NGAY)

		with luc(NGAY + " 11:00:00"):
			self.buoc(
				"LF01 bếp lập phiếu thu bị chặn",
				lambda: phieu(None, entry_type="Số dư đầu kỳ", amount=1000000, description="Đầu kỳ"),
				bep,
			)
			self.buoc(
				"LF02 HCNS ghi số dư đầu kỳ, bỏ hạng mục chi",
				lambda: phieu(
					"LF02",
					entry_type="Số dư đầu kỳ",
					amount=1000000,
					description="Đầu kỳ",
					category="Đi chợ thực phẩm",
				),
				hr,
			)
			self.buoc(
				"LF03 bếp chi đi chợ: cập nhật chi thực tế phiếu suất ăn",
				lambda: phieu(
					"LF03",
					entry_type="Chi",
					category="Đi chợ thực phẩm",
					amount=300000,
					description="Chợ sáng",
					person=self.nv["E1"],
				),
				bep,
			)
			self.buoc(
				"LF04 bếp chi hoa quả tráng miệng: cộng vào chi thực tế",
				lambda: phieu(
					"LF04",
					entry_type="Chi",
					category="Hoa quả tráng miệng",
					amount=100000,
					description="Hoa quả",
				),
				bep,
			)
			self.buoc(
				"LF05 chi hoa quả thắp hương: không tính vào chi thực tế",
				lambda: phieu(
					"LF05",
					entry_type="Chi",
					category="Hoa quả thắp hương",
					amount=50000,
					description="Thắp hương",
				),
				bep,
			)
			self.buoc(
				"LF06 chi vượt tồn quỹ bị chặn khi gửi",
				lambda: phieu(
					None, entry_type="Chi", category="Đi chợ thực phẩm", amount=5000000, description="Quá tồn"
				),
				bep,
			)
			self.buoc(
				"LF07 số tiền 0 bị chặn",
				lambda: phieu(None, entry_type="Chi", amount=0, description="Không"),
				bep,
			)
			self.buoc(
				"LF08 tháng sai định dạng bị chặn",
				lambda: phieu(None, False, entry_type="Thu bổ sung tháng", month="2026/11", description="x"),
				kt,
			)
			self.buoc(
				"LF09 kế toán lập thu bổ sung tháng, tự tính",
				lambda: phieu("LF09", False, entry_type="Thu bổ sung tháng"),
				kt,
			)
			self.buoc(
				"LF10 thu bổ sung trùng tháng bị chặn",
				lambda: phieu(None, False, entry_type="Thu bổ sung tháng", month="2026-11"),
				kt,
			)

			def huy():
				name = next((k for k, v in self.nhan.items() if v == "<LF03>"), None)
				if not name:
					raise RuntimeError("Bước LF03 không tạo được phiếu chi để hủy")
				frappe.get_doc("Lunch Fund Entry", name).cancel()
				return self.lfe(name), self.dlc("SA-" + NGAY)

			self.buoc("LF11 hủy phiếu chi đi chợ: tính lại chi thực tế", huy, hr)
			self.buoc(
				"LF12 nhân viên không có quyền lập phiếu quỹ",
				lambda: phieu(None, entry_type="Chi", amount=1000, description="x"),
				nv1,
			)
			self.buoc(
				"LF13 nhân viên nộp quỹ: tồn quỹ tăng",
				lambda: phieu(
					"LF13",
					entry_type="Nhân viên nộp quỹ",
					amount=50000,
					description="Nộp quỹ",
					person=self.nv["E2"],
				),
				hr,
			)
			self.buoc(
				"LF14 thu bổ sung tháng không tự tính, nhập tay",
				lambda: phieu(
					"LF14",
					False,
					entry_type="Thu bổ sung tháng",
					month="2026-10",
					auto_calculate=0,
					amount=777000,
					description="Tháng 10 nhập tay",
				),
				hr,
			)

	def thong_bao_bep(self):
		hr = NGUOI_DUNG["hr"][0]
		ten = "SA-" + NGAY

		def gui(**cai):
			if cai:
				self.cai_dat(**cai)
			d = frappe.get_doc("Daily Lunch Count", ten)
			d.send_notification = 1
			d.save()
			return self.dlc(ten)

		with luc(NGAY + " 13:00:00"):
			self.buoc(
				"DL01 bật Zalo nhưng thiếu token", lambda: gui(zalo_enabled=1, zalo_chat_ids="111\n222"), hr
			)
			self.buoc("DL02 Zalo đủ token và người nhận", lambda: gui(zalo_bot_token="tok-thu"), hr)
			self.zalo_loi = "mạng lỗi"
			self.buoc("DL03 Zalo lỗi mạng: ghi lỗi, vẫn lưu", lambda: gui(), hr)
			self.zalo_loi = None

			def chef_sai():
				frappe.db.set_single_value("Lunch Settings", "chef_user", "khong-ton-tai@example.com")
				return gui()

			self.buoc("DL04 tài khoản bếp không tồn tại: ghi lỗi ERP", chef_sai, hr)
			self.buoc(
				"DL05 chưa cấu hình người nhận nào",
				lambda: gui(chef_user=None, notify_emails="", raven_channel="", zalo_enabled=0),
				hr,
			)

			def khong_gui():
				d = frappe.get_doc("Daily Lunch Count", ten)
				d.actual_cost = 123000
				d.save()
				return self.dlc(ten)

			self.buoc("DL06 lưu không bật gửi: không thông báo", khong_gui, hr)

			def phieu_moi():
				self.cai_dat(chef_user=NGUOI_DUNG["bep"][0])
				d = frappe.get_doc(
					{"doctype": "Daily Lunch Count", "date": "2026-11-17", "auto_calculate": 1}
				).insert()
				return self.dlc(d.name)

			self.buoc("DL07 phiếu tạo tay: không tự tính suất (script tính đang tắt)", phieu_moi, hr)

	def api(self):
		def goi(**tham_so):
			"""Như trang /bep-an gọi: POST /api/method/bep_an_ngay.

			Hàm whitelist (site cài app) kiểm phương thức HTTP của request; Server Script kiểu API
			(site gốc) không đọc request. Gắn request POST thật để cả hai đi đúng đường của HTTP.
			"""
			from frappe.handler import execute_cmd
			from werkzeug.test import EnvironBuilder

			frappe.local.form_dict = frappe._dict(tham_so)
			request_truoc = getattr(frappe.local, "request", None)
			frappe.local.request = EnvironBuilder(method="POST", path="/api/method/bep_an_ngay").get_request()
			try:
				out = execute_cmd("bep_an_ngay")
			finally:
				if request_truoc is None:
					del frappe.local.request
				else:
					frappe.local.request = request_truoc
			if out is None:
				out = frappe.response.get("message")
			frappe.response.pop("message", None)
			return json.loads(json.dumps(out, default=str))

		with luc(NGAY + " 14:00:00"):
			self.buoc("AP01 khách (chưa đăng nhập) bị chặn", lambda: goi(date=NGAY), "Guest")
			self.buoc("AP02 nhân viên xem ngày có phiếu", lambda: goi(date=NGAY), NGUOI_DUNG["nv1"][0])
			self.buoc("AP03 không gửi ngày: lấy hôm nay", lambda: goi(), NGUOI_DUNG["bep"][0])
			self.buoc(
				"AP04 ngày chưa có phiếu: chỉ có báo ăn", lambda: goi(date=NGAY_MAI), NGUOI_DUNG["nv2"][0]
			)
		# Guest: thông báo lỗi khác nhau giữa script API và hàm whitelist, chỉ so loại lỗi.
		self.ket_qua["AP01 khách (chưa đăng nhập) bị chặn"].pop("thong_bao_loi", None)

	def bao_cao_va_the(self):
		from frappe.desk.query_report import run

		def bc(ten):
			r = run(ten, filters={})
			return {
				"cot": [c.get("label") if isinstance(c, dict) else str(c) for c in r.get("columns") or []],
				"dong": json.loads(json.dumps(r.get("result") or [], default=str)),
			}

		with luc(NGAY + " 15:00:00"):
			for ten in BAO_CAO:
				self.buoc(f"RP {ten} (quản trị)", lambda ten=ten: bc(ten))
			self.buoc("RP Sổ quỹ bếp ăn (bếp)", lambda: bc("Sổ quỹ bếp ăn"), NGUOI_DUNG["bep"][0])
			self.buoc(
				"RP Thống kê theo tháng (nhân viên không có quyền)",
				lambda: bc("Thống kê suất ăn trưa theo tháng"),
				NGUOI_DUNG["nv1"][0],
			)

			from frappe.desk.doctype.number_card.number_card import get_result

			for ten in THE_SO:
				self.buoc(
					f"NC {ten}",
					lambda ten=ten: get_result(
						frappe.get_doc("Number Card", ten).as_dict(),
						frappe.db.get_value("Number Card", ten, "filters_json"),
					),
				)

			from frappe.desk.doctype.dashboard_chart.dashboard_chart import get

			self.buoc(
				"CH Suất ăn theo ngày",
				lambda: json.loads(json.dumps(get(chart_name="Suất ăn theo ngày", refresh=1), default=str)),
			)

	def quyen(self):
		def bang():
			out = {}
			for key, (email, _roles) in sorted(NGUOI_DUNG.items()):
				for dt in DOCTYPES:
					out[f"{key} {dt}"] = "".join(
						p[0] if frappe.has_permission(dt, p, user=email) else "-" for p in QUYEN
					)
			return out

		self.buoc("PQ quyền trên 4 DocType theo vai trò", bang)

	def trang_web(self):
		from frappe.utils import set_request
		from frappe.website.serve import get_response

		def mo(duong_dan):
			set_request(method="GET", path=duong_dan)
			r = get_response()
			html = r.get_data(as_text=True)
			return {
				"status": r.status_code,
				"co_ung_dung_bep_an": 'id="ba-app"' in html,
				"goi_api_bep_an_ngay": "bep_an_ngay" in html,
				"co_form_bao_an": "Báo ăn trưa" in html,
			}

		with luc(NGAY + " 16:00:00"):
			self.buoc("WB01 trang /bep-an (khách)", lambda: mo("/bep-an"), "Guest")
			self.buoc("WB02 trang /bep-an (nhân viên)", lambda: mo("/bep-an"), NGUOI_DUNG["nv1"][0])
			self.buoc(
				"WB03 form /bao-an-trua/new (nhân viên)", lambda: mo("/bao-an-trua/new"), NGUOI_DUNG["nv1"][0]
			)

	# ------------------------------------------------------------ chuẩn hoá

	def chuan_hoa(self, obj):
		# Địa chỉ site trong email / thông báo: mọi dạng http(s)://<site>[:cổng] (get_url() đổi theo
		# request đang có, nên không so bằng một chuỗi cố định).
		url = re.compile(r"https?://" + re.escape(frappe.local.site) + r"(?::\d+)?")
		thay = sorted(self.nhan.items(), key=lambda kv: -len(kv[0]))

		def s(x):
			if isinstance(x, dict):
				return {k: s(v) for k, v in x.items()}
			if isinstance(x, list | tuple):
				return [s(v) for v in x]
			if isinstance(x, str):
				x = url.sub("<URL>", x)
				for that, nhan in thay:
					x = x.replace(that, nhan)
				return re.sub(r"\s+\n", "\n", x)
			return x

		return s(json.loads(json.dumps(obj, default=str)))


def chay():
	"""Chạy toàn bộ kịch bản rồi ROLLBACK; trả về kết quả từng bước."""
	frappe.set_user("Administrator")
	kb = KichBan()
	try:
		# Site gốc bật Server Script (`server_script_enabled` trong common_site_config). Bật trong
		# kịch bản cho cả hai loại site: site cài app mà script cũ còn chạy thì kết quả sẽ lệch.
		with patch("frappe.utils.safe_exec.is_safe_exec_enabled", return_value=True):
			return kb.chay()
	finally:
		frappe.db.rollback()
		frappe.set_user("Administrator")
		frappe.local.message_log = []
		for email, _roles in NGUOI_DUNG.values():
			frappe.clear_cache(user=email)
