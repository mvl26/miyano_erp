# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Bộ kịch bản nghiệp vụ Truyền thông nội bộ — chạy được trên CẢ HAI loại site:

- site đối chứng (`site_doi_chung.py`): logic là 3 Server Script nguyên bản của site gốc;
- site cài miyano_erp: logic là code của module.

Mỗi bước đi qua đúng đường người dùng đi, dưới tài khoản có vai trò thật (nhân viên, HCNS, quản
trị hệ thống): soạn / phát hành / huỷ / sửa đổi Thông báo nội bộ, mọi thao tác của API Mạng nội bộ
(POST /api/method/mnb_api như trang /mang-noi-bo gọi), thẻ số, biểu đồ, workspace, quyền, trang
web. Kết quả mỗi bước: lỗi ném ra, thông báo, giá trị trường, người nhận, chia sẻ, email, thông báo
trên chuông. Đồng hồ bị "đóng băng" (mỗi bước một phút) để kết quả không phụ thuộc ngày chạy.

Mọi thay đổi nằm trong một giao dịch và bị ROLLBACK ở cuối: chạy trên site thử nhiều lần được,
không để lại dữ liệu. Dữ liệu Truyền thông nội bộ có sẵn trên site (và nhân viên khác) được gỡ /
cho nghỉ TẠM trong giao dịch đó để kết quả chỉ phụ thuộc kịch bản. Không tạo vai trò: dùng vai trò
có sẵn (Employee, HR Manager, System Manager).
"""

import json
import re
from contextlib import contextmanager
from datetime import timedelta
from unittest.mock import patch

import frappe
import frappe.utils
import frappe.utils.data
from frappe.desk.doctype.dashboard_chart import dashboard_chart as bieu_do
from frappe.utils import strip_html

NGAY = "2026-11-18"  # thứ Tư
CONG_TY = "Miyano"
HOLIDAY_LIST = "TTNB Thu 2026"
NGUOI_DUNG = {
	"hr": ("ttnb.hr@example.com", ["HR Manager", "Employee"]),
	"nv1": ("ttnb.nv1@example.com", ["Employee"]),
	"nv2": ("ttnb.nv2@example.com", ["Employee"]),
	"nv3": ("ttnb.nv3@example.com", ["Employee"]),
	"lac": ("ttnb.lac@example.com", ["Employee"]),  # không có hồ sơ nhân viên
	"qt": ("ttnb.qt@example.com", ["System Manager"]),  # quản trị, không có hồ sơ nhân viên
}
DOCTYPES = (
	"Internal Announcement",
	"Intranet Post",
	"Intranet Reaction",
	"Intranet Poll Vote",
	"Intranet Bookmark",
)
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
THE_SO = ("Thông báo khẩn", "Phát hành trong tháng này", "Tổng thông báo đã phát hành")
BIEU_DO = ("Thông báo theo loại", "Thông báo phát hành theo tháng")
WORKSPACES = ("Mạng nội bộ", "Truyền thông nội bộ")
COT_HE_THONG = {"name", "owner", "creation", "modified", "modified_by", "parent", "parentfield", "parenttype"}
# Bảng của module (và bảng hệ thống trỏ vào chúng) được dọn tạm khi bắt đầu kịch bản.
BANG_MODULE = (
	"Intranet Reaction",
	"Intranet Poll Vote",
	"Intranet Bookmark",
	"Intranet Post",
	"Internal Announcement Department",
	"Internal Announcement Employee",
	"Internal Announcement Recipient",
	"Internal Announcement",
)


@contextmanager
def luc(gio):
	"""Đóng băng đồng hồ của Frappe (today, nowtime, now_datetime, mốc creation/modified).

	Phần micro giây khác 0: cột `modified` đọc từ DB ra "11:00:00" còn chứng từ trong bộ nhớ giữ
	"11:00:00.000000" thì Frappe báo TimestampMismatchError khi Gửi. Mô-đun Dashboard Chart chép
	`now_datetime` vào tên của nó lúc import, nên vá cả tên đó.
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
		self.nhan = {}  # tên thật (số chứng từ, mã NV, tên tệp...) -> nhãn cố định giữa các site
		self.email = []
		self.nv = {}
		self.bai = {}  # nhãn bài -> tên thật
		self.tb = {}  # nhãn thông báo -> tên thật
		self.dem = 0
		self.gio = frappe.utils.get_datetime(NGAY + " 08:00:00")

	# ------------------------------------------------------------ khung bước

	def buoc(self, ten, ham, user="Administrator"):
		"""Chạy một bước như một request, ở một phút riêng: lỗi thì hoàn tác phần của bước (savepoint)."""
		self.dem += 1
		self.gio += timedelta(minutes=1)
		sp = f"ttnb_{self.dem}"
		frappe.local.message_log = []
		self.email = []
		thong_bao_truoc = set(frappe.get_all("Notification Log", pluck="name"))
		frappe.db.savepoint(sp)
		frappe.set_user(user)
		kq = {}
		try:
			with luc(self.gio):
				kq["ket_qua"] = ham()
			kq["ok"] = True
		except Exception as e:
			frappe.db.rollback(save_point=sp)
			kq["ok"] = False
			kq["loi"] = type(e).__name__
			kq["thong_bao_loi"] = strip_html(str(e))
		finally:
			frappe.set_user("Administrator")
			frappe.local.form_dict = frappe._dict()
			frappe.response.pop("message", None)
		kq["msgprint"] = [
			{k: strip_html(str(m.get(k) or "")) for k in ("message", "title", "indicator")}
			for m in (json.loads(x) if isinstance(x, str) else x for x in frappe.local.message_log)
			if not m.get("raise_exception")
		]
		kq["email"] = list(self.email)
		kq["chuong"] = sorted(
			(
				{k: str(v or "") for k, v in n.items()}
				for n in frappe.get_all(
					"Notification Log",
					filters={"name": ["not in", list(thong_bao_truoc) or [""]]},
					fields=[
						"for_user",
						"from_user",
						"type",
						"document_type",
						"document_name",
						"subject",
						"email_content",
						"link",
					],
				)
			),
			key=lambda n: json.dumps(n, sort_keys=True),
		)
		self.ket_qua[ten] = kq
		return kq

	def gan_nhan(self, ten_that, nhan):
		self.nhan[ten_that] = nhan

	def _gui_mail(self, *args, **kwargs):
		self.email.append(
			{
				"recipients": sorted(kwargs.get("recipients") or []),
				"sender": kwargs.get("sender"),
				"subject": kwargs.get("subject"),
				"message": kwargs.get("message"),
				"template": kwargs.get("template"),
				"args": kwargs.get("args"),
				"reference": [kwargs.get("reference_doctype"), kwargs.get("reference_name")],
				"attachments": kwargs.get("attachments"),
				"add_unsubscribe_link": kwargs.get("add_unsubscribe_link"),
			}
		)

	# ------------------------------------------------------------ chuẩn bị

	def chuan_bi(self):
		# Dữ liệu Truyền thông nội bộ có sẵn trên site: gỡ tạm (rollback cuối kịch bản trả lại).
		for bang in BANG_MODULE:
			frappe.db.delete(bang)
		frappe.db.delete("Comment", {"reference_doctype": "Intranet Post"})
		frappe.db.delete("File", {"attached_to_doctype": ["in", ["Intranet Post", "Internal Announcement"]]})
		frappe.db.delete("DocShare", {"share_doctype": "Internal Announcement"})
		frappe.db.delete(
			"Notification Log", {"document_type": ["in", ["Intranet Post", "Internal Announcement"]]}
		)
		frappe.db.delete(
			"Leave Application", {"docstatus": 1, "from_date": ["<=", NGAY], "to_date": [">=", NGAY]}
		)

		for _key, (email, roles) in NGUOI_DUNG.items():
			if not frappe.db.exists("User", email):
				frappe.get_doc(
					{
						"doctype": "User",
						"email": email,
						"first_name": "TTNB " + email.split("@")[0].split(".")[1],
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
				"to_date": "2027-12-31",
				"holidays": [
					{"holiday_date": "2026-11-15", "description": "Đã qua", "weekly_off": 0},
					{"holiday_date": "2026-11-22", "description": "Chủ nhật", "weekly_off": 1},
					{"holiday_date": "2026-12-24", "description": "<b>Tất niên</b>", "weekly_off": 0},
					{"holiday_date": "2027-01-01", "description": "Tết Dương lịch", "weekly_off": 0},
				],
			}
		).insert(ignore_permissions=True)
		frappe.db.set_single_value("Global Defaults", "default_company", CONG_TY)
		frappe.db.set_value("Company", CONG_TY, "default_holiday_list", hl.name)

		def phong(ten, cha=None, nhom=0):
			d = frappe.get_doc(
				{
					"doctype": "Department",
					"department_name": ten,
					"company": CONG_TY,
					"parent_department": cha or "All Departments",
					"is_group": nhom,
				}
			).insert(ignore_permissions=True)
			return d.name

		self.khoi = phong("TTNB Khối văn phòng", nhom=1)
		self.phong_a = phong("TTNB Phòng A", self.khoi)
		self.phong_b = phong("TTNB Phòng B", self.khoi)
		self.phong_c = phong("TTNB Phòng C")
		if not frappe.db.exists("Designation", "TTNB Chuyên viên"):
			frappe.get_doc({"doctype": "Designation", "designation_name": "TTNB Chuyên viên"}).insert(
				ignore_permissions=True
			)

		nv = [
			# nhãn, tên, user, phòng, trạng thái, ngày sinh, ngày vào, email công ty, điện thoại
			(
				"E1",
				"NGUYỄN VĂN MỘT",
				"nv1",
				self.phong_a,
				"Active",
				"1990-11-25",
				"2020-03-01",
				"mot@miyano.test",
				"0901000001",
			),
			(
				"E2",
				"Trần  Thị Hai",
				"nv2",
				self.phong_b,
				"Active",
				"1992-11-10",
				"2026-10-29",
				"",
				"0901000002",
			),
			("E3", "Lê Văn Ba", "nv3", self.phong_b, "Active", "1988-12-15", "2026-09-01", "", ""),
			(
				"E4",
				"Phạm Văn Bốn",
				None,
				self.phong_a,
				"Inactive",
				"1985-11-20",
				"2019-01-02",
				"bon@miyano.test",
				"",
			),
			("E5", "Hoàng Thị Năm", "hr", None, "Active", "1991-03-01", "2018-05-05", "nam@miyano.test", ""),
			("E6", "Vũ Văn Sáu", None, self.phong_a, "Active", "1990-11-18", "2021-01-04", "", ""),
		]
		for nhan, ten, user, dept, status, sinh, vao, email_cty, dt in nv:
			e = frappe.get_doc(
				{
					"doctype": "Employee",
					"first_name": ten,
					"gender": "Male",
					"date_of_birth": sinh,
					"date_of_joining": vao,
					"company": CONG_TY,
					"status": status,
					"user_id": NGUOI_DUNG[user][0] if user else None,
					"department": dept,
					"designation": "TTNB Chuyên viên" if nhan in ("E1", "E3") else None,
					"company_email": email_cty or None,
					"cell_number": dt or None,
					"create_user_permission": 0,
				}
			)
			if status == "Inactive":
				e.relieving_date = "2026-06-30"
			e.insert(ignore_permissions=True)
			self.nv[nhan] = e.name
			self.gan_nhan(e.name, f"<{nhan}>")
		# Nhân viên khác có sẵn trên site: cho nghỉ tạm (rollback cuối kịch bản trả lại).
		frappe.db.sql(
			"""update `tabEmployee` set status = 'Inactive'
			where status = 'Active' and name not in %(nv)s""",
			{"nv": tuple(self.nv.values())},
		)
		# Đơn nghỉ đã duyệt đang hiệu lực hôm nay (chỉ để API đọc; ghi thẳng, không qua kiểm tra của hrms).
		la = frappe.get_doc(
			{
				"doctype": "Leave Application",
				"employee": self.nv["E3"],
				"employee_name": "Lê  Văn Ba",
				"leave_type": "TTNB",
				"from_date": NGAY,
				"to_date": "2026-11-19",
				"half_day": 0,
				"status": "Approved",
				"company": CONG_TY,
				"posting_date": NGAY,
				"docstatus": 1,
			}
		)
		la.db_insert()
		self.gan_nhan(la.name, "<LA1>")

	# ------------------------------------------------------------ tiện ích

	def u(self, key):
		return NGUOI_DUNG[key][0]

	def tep(self, ten, owner):
		"""Tệp ngoài (không ghi đĩa) do `owner` tải lên, chưa gắn chứng từ nào."""
		f = frappe.get_doc(
			{
				"doctype": "File",
				"file_name": ten,
				"file_url": f"https://tep.example.com/{ten}",
				"is_private": 0,
			}
		)
		f.insert(ignore_permissions=True)
		frappe.db.set_value("File", f.name, "owner", owner, update_modified=False)
		self.gan_nhan(f.name, f"<TEP {ten}>")
		return f.name

	def thong_bao(self, name):
		doc = frappe.get_doc("Internal Announcement", name)
		return {
			"docstatus": doc.docstatus,
			"amended_from": doc.amended_from,
			"tieu_de": doc.tieu_de,
			"loai_thong_bao": doc.loai_thong_bao,
			"pham_vi": doc.pham_vi,
			"so_nguoi_nhan": doc.so_nguoi_nhan,
			"trang_thai_gui": doc.trang_thai_gui,
			"nguoi_nhan": [
				{k: r.get(k) for k in ("employee", "employee_name", "department", "email", "user")}
				for r in doc.nguoi_nhan
			],
			"chia_se": sorted(
				(
					{k: str(v or "") for k, v in s.items()}
					for s in frappe.get_all(
						"DocShare",
						filters={"share_doctype": "Internal Announcement", "share_name": name},
						fields=["user", "everyone", "read", "write", "share"],
					)
				),
				key=lambda s: json.dumps(s, sort_keys=True),
			),
		}

	def soan(self, nhan, **gia_tri):
		d = frappe.get_doc(
			dict({"doctype": "Internal Announcement", "noi_dung": "<p>Nội dung " + nhan + "</p>"}, **gia_tri)
		)
		d.insert()
		self.tb[nhan] = d.name
		self.gan_nhan(d.name, f"<{nhan}>")
		return self.thong_bao(d.name)

	def gui(self, nhan):
		d = frappe.get_doc("Internal Announcement", self.tb[nhan])
		d.submit()
		return self.thong_bao(d.name)

	def goi(self, action, **tham_so):
		"""Như trang /mang-noi-bo gọi: POST /api/method/mnb_api, đối tượng gửi dạng chuỗi JSON.

		Hàm whitelist (site cài app) kiểm phương thức HTTP của request; Server Script kiểu API (site
		gốc) không đọc request. Gắn request POST thật để cả hai đi đúng đường của HTTP.
		"""
		from frappe.handler import execute_cmd
		from werkzeug.test import EnvironBuilder

		form = {"action": action}
		for k, v in tham_so.items():
			form[k] = json.dumps(v) if isinstance(v, list | dict) else v
		frappe.local.form_dict = frappe._dict(form)
		request_truoc = getattr(frappe.local, "request", None)
		frappe.local.request = EnvironBuilder(method="POST", path="/api/method/mnb_api").get_request()
		frappe.response.pop("message", None)
		try:
			out = execute_cmd("mnb_api")
		finally:
			if request_truoc is None:
				del frappe.local.request
			else:
				frappe.local.request = request_truoc
		if out is None:
			out = frappe.response.get("message")
		frappe.response.pop("message", None)
		out = json.loads(json.dumps(out, default=str))
		if action == "post_create" and isinstance(out, dict) and out.get("name"):
			nhan = f"P{len(self.bai) + 1}"
			self.bai[nhan] = out["name"]
			self.gan_nhan(out["name"], f"<{nhan}>")
		if action == "comment" and isinstance(out, dict) and out.get("name"):
			self.gan_nhan(
				out["name"], f"<BL{len([n for n in self.nhan.values() if n.startswith('<BL')]) + 1}>"
			)
		if action == "notifications":
			for x in out["items"]:
				x.pop("name", None)  # tên Notification Log là chuỗi ngẫu nhiên
		return out

	def so_dong(self, post):
		ten = self.bai[post]
		return {
			"Intranet Post": frappe.db.count("Intranet Post", {"name": ten}),
			"Intranet Reaction": frappe.db.count("Intranet Reaction", {"post": ten}),
			"Intranet Poll Vote": frappe.db.count("Intranet Poll Vote", {"post": ten}),
			"Intranet Bookmark": frappe.db.count("Intranet Bookmark", {"post": ten}),
			"Comment": frappe.db.count(
				"Comment", {"reference_doctype": "Intranet Post", "reference_name": ten}
			),
			"File": frappe.db.count(
				"File", {"attached_to_doctype": "Intranet Post", "attached_to_name": ten}
			),
			"Notification Log": frappe.db.count(
				"Notification Log", {"document_type": "Intranet Post", "document_name": ten}
			),
		}

	def bai_dang(self, post):
		v = frappe.db.get_value(
			"Intranet Post",
			self.bai[post],
			[
				"owner",
				"category",
				"pinned",
				"tom_tat",
				"content",
				"mentions",
				"kudos_to",
				"kudos_badge",
				"event_start",
				"event_location",
				"poll_options",
				"poll_multi",
				"edited_on",
			],
			as_dict=True,
		)
		return {k: (str(x) if x is not None else None) for k, x in v.items()}

	# ------------------------------------------------------------ kịch bản

	def chay(self):
		with patch("frappe.sendmail", side_effect=self._gui_mail):
			with luc(NGAY + " 07:00:00"):
				self.chuan_bi()
			self.thong_bao_noi_bo()
			self.api_bai_dang()
			self.api_tuong_tac()
			self.api_doc()
			self.api_xoa()
			self.the_so_bieu_do_workspace()
			self.quyen()
			self.trang_web()
		return self.chuan_hoa(self.ket_qua)

	def thong_bao_noi_bo(self):
		hr, nv1 = self.u("hr"), self.u("nv1")
		self.buoc(
			"IA01 HCNS soạn thông báo toàn công ty (nháp): tính người nhận",
			lambda: self.soan("TB1", tieu_de="Lịch nghỉ <Tết>", pham_vi="Toàn công ty", gui_email=1),
			hr,
		)
		self.buoc(
			"IA02 theo phòng ban, chưa chọn phòng: chặn",
			lambda: self.soan("TBx", tieu_de="Thiếu phòng", pham_vi="Theo phòng ban"),
			hr,
		)
		self.buoc(
			"IA03 theo phòng ban chọn khối: lấy cả phòng con",
			lambda: self.soan(
				"TB3",
				tieu_de="Họp khối",
				loai_thong_bao="Sự kiện - Đào tạo",
				pham_vi="Theo phòng ban",
				phong_ban=[{"department": self.khoi}],
				gui_email=0,
			),
			hr,
		)
		self.buoc(
			"IA04 phòng không có ai đang làm: chặn",
			lambda: self.soan(
				"TBx",
				tieu_de="Phòng trống",
				pham_vi="Theo phòng ban",
				phong_ban=[{"department": self.phong_c}],
			),
			hr,
		)
		self.buoc(
			"IA05 nhân viên cụ thể, chưa chọn ai: chặn",
			lambda: self.soan("TBx", tieu_de="Thiếu người", pham_vi="Nhân viên cụ thể"),
			hr,
		)
		self.buoc(
			"IA06 nhân viên cụ thể: lấy cả người đã nghỉ việc",
			lambda: self.soan(
				"TB6",
				tieu_de="Gửi riêng",
				loai_thong_bao="Nhân sự",
				pham_vi="Nhân viên cụ thể",
				nhan_vien=[{"employee": self.nv["E4"]}, {"employee": self.nv["E2"]}],
			),
			hr,
		)
		self.buoc("IA07 phát hành TB1 (toàn công ty, gửi email)", lambda: self.gui("TB1"), hr)
		self.buoc("IA08 phát hành TB3 (theo phòng ban, không gửi email)", lambda: self.gui("TB3"), hr)

		def khan_co_tep():
			r = self.soan(
				"TB9",
				tieu_de="Khẩn: mất điện",
				loai_thong_bao="Khẩn",
				pham_vi="Nhân viên cụ thể",
				nhan_vien=[
					{"employee": self.nv["E1"]},
					{"employee": self.nv["E6"]},
					{"employee": self.nv["E5"]},
				],
				gui_email=1,
			)
			ten_tep = self.tep("lich-cat-dien.pdf", self.u("hr"))
			url = frappe.db.get_value("File", ten_tep, "file_url")
			# Như tải lên ô "Đính kèm" trên form: tệp gắn đúng chứng từ và đúng trường, nên lúc lưu
			# Frappe không tạo thêm bản File sao chép (hai bản trùng giờ tạo sẽ khiến kết quả ngẫu nhiên).
			frappe.db.set_value(
				"File",
				ten_tep,
				{
					"attached_to_doctype": "Internal Announcement",
					"attached_to_name": self.tb["TB9"],
					"attached_to_field": "dinh_kem",
				},
			)
			d = frappe.get_doc("Internal Announcement", self.tb["TB9"])
			d.dinh_kem = url
			d.save()
			d.submit()
			return {"nhap": r, "phat_hanh": self.thong_bao(d.name)}

		self.buoc("IA09 thông báo khẩn có tệp đính kèm, phát hành", khan_co_tep, hr)
		self.buoc(
			"IA10 nhân viên soạn thông báo của mình",
			lambda: self.soan("TB10", tieu_de="Nhân viên soạn", pham_vi="Toàn công ty", gui_email=0),
			nv1,
		)
		self.buoc("IA11 nhân viên phát hành: không có quyền", lambda: self.gui("TB10"), nv1)

		def nv_xem():
			return {
				nhan: frappe.has_permission("Internal Announcement", "read", doc=self.tb[nhan], user=nv1)
				for nhan in ("TB1", "TB3", "TB6", "TB9", "TB10")
			}

		self.buoc("IA12 nhân viên xem được thông báo nào", nv_xem, nv1)

		def huy():
			d = frappe.get_doc("Internal Announcement", self.tb["TB3"])
			d.cancel()
			return self.thong_bao(d.name)

		self.buoc("IA13 HCNS huỷ TB3", huy, hr)

		def sua_doi():
			cu = frappe.get_doc("Internal Announcement", self.tb["TB3"])
			moi = frappe.copy_doc(cu)
			# Như nút "Sửa đổi" trên form. `frappe.copy_doc` chỉ xoá docstatus khi KHÔNG chạy test:
			# trong `bench run-tests` bản sao giữ docstatus 2 của bản đã huỷ.
			moi.docstatus = 0
			moi.amended_from = cu.name
			moi.pham_vi = "Toàn công ty"
			moi.insert()
			self.tb["TB3-1"] = moi.name
			self.gan_nhan(moi.name, "<TB3-1>")
			return self.thong_bao(moi.name)

		self.buoc("IA14 sửa đổi TB3 thành toàn công ty: tính lại người nhận", sua_doi, hr)

	def api_bai_dang(self):
		hr, nv1, nv2, nv3, lac, qt = (self.u(k) for k in ("hr", "nv1", "nv2", "nv3", "lac", "qt"))
		g = self.goi
		self.buoc("AP01 khách (chưa đăng nhập)", lambda: g("boot"), "Guest")
		self.buoc("AP02 tài khoản chưa gắn nhân viên", lambda: g("boot"), lac)
		self.buoc("AP03 quản trị không có hồ sơ nhân viên vẫn dùng được", lambda: g("feed"), qt)
		self.buoc(
			"AP04 nhân viên đăng bài thảo luận, nhắc tên",
			lambda: g(
				"post_create",
				category="Thảo luận",
				content="<p>Chiều nay <b>họp</b> giao ban lúc 15h, mọi người nhớ mang laptop và tài liệu quý III nhé. Ai bận thì báo trước trong nhóm để sắp xếp lại lịch cho hợp lý.</p>",
				mentions=[nv2, lac, "khong-co@example.com"],
			),
			nv1,
		)
		self.buoc(
			"AP05 nhân viên đăng Tin công ty: chặn",
			lambda: g("post_create", category="Tin công ty", content="<p>Tin</p>"),
			nv1,
		)
		self.buoc(
			"AP06 HCNS đăng Tin công ty, ghim: báo mọi người",
			lambda: g(
				"post_create", category="Tin công ty", content="<p>Chào mừng nhân viên mới</p>", pinned=1
			),
			hr,
		)
		self.buoc(
			"AP07 khen ngợi chưa chọn người: chặn",
			lambda: g("post_create", category="Khen ngợi", content="<p>Giỏi</p>"),
			nv2,
		)
		self.buoc(
			"AP08 khen ngợi hai người, nhắc tên một người đã được khen",
			lambda: g(
				"post_create",
				category="Khen ngợi",
				content="<p>Cảm ơn đã hỗ trợ</p>",
				kudos_to=[nv1, nv3],
				kudos_badge="Đồng đội",
				mentions=[nv1, hr],
			),
			nv2,
		)
		self.buoc(
			"AP09 thăm dò một lựa chọn: chặn",
			lambda: g("post_create", category="Thăm dò ý kiến", content="<p>Chọn?</p>", poll_options="A\n\n"),
			nv3,
		)
		self.buoc(
			"AP10 thăm dò ba lựa chọn",
			lambda: g(
				"post_create",
				category="Thăm dò ý kiến",
				content="<p>Ăn trưa ở đâu?</p>",
				poll_options=" Quán A \nQuán B\n\nQuán C",
				poll_multi=0,
			),
			nv3,
		)
		self.buoc(
			"AP11 thăm dò nhiều lựa chọn",
			lambda: g(
				"post_create", category="Thăm dò ý kiến", content="", poll_options="Sáng\nChiều", poll_multi=1
			),
			hr,
		)
		self.buoc(
			"AP12 sự kiện chưa có giờ: chặn",
			lambda: g("post_create", category="Sự kiện", content="<p>Dã ngoại</p>"),
			nv1,
		)
		self.buoc(
			"AP13 sự kiện có giờ, địa điểm",
			lambda: g(
				"post_create",
				category="Sự kiện",
				content="<p>Dã ngoại cuối năm</p>",
				event_start="2026-11-20 08:00:00",
				event_location="Ba Vì",
			),
			hr,
		)
		self.buoc("AP14 bài trống: chặn", lambda: g("post_create", content="<p> </p>"), nv1)

		def chi_co_tep():
			cua_minh = self.tep("anh-1.png", nv1)
			cua_nguoi_khac = self.tep("anh-2.png", nv2)
			return g(
				"post_create", category="Chia sẻ kiến thức", content="", files=[cua_minh, cua_nguoi_khac]
			)

		self.buoc("AP15 bài chỉ có tệp: gắn tệp của mình, bỏ tệp người khác", chi_co_tep, nv1)
		self.buoc(
			"AP16 loại bài không có trong danh mục: thành Thảo luận",
			lambda: g(
				"post_create", category="Linh tinh", content="<p>Hỏi chút</p>", event_start="2026-11-30"
			),
			nv2,
		)
		self.buoc("AP17 bài vừa đăng (P1) trong cơ sở dữ liệu", lambda: self.bai_dang("P1"))
		self.buoc("AP18 bài P2 (Tin công ty)", lambda: self.bai_dang("P2"))
		self.buoc("AP19 bài P3 (khen ngợi)", lambda: self.bai_dang("P3"))
		self.buoc("AP20 bài P8 (loại lạ)", lambda: self.bai_dang("P8"))

	def api_tuong_tac(self):
		hr, nv1, nv2, nv3 = (self.u(k) for k in ("hr", "nv1", "nv2", "nv3"))
		g = self.goi
		p = self.bai
		self.buoc("RX01 thả like", lambda: g("react", post=p["P1"], reaction="like"), nv2)
		self.buoc("RX02 đổi sang love", lambda: g("react", post=p["P1"], reaction="love"), nv2)
		self.buoc("RX03 bấm lại love: bỏ", lambda: g("react", post=p["P1"], reaction="love"), nv2)
		self.buoc("RX04 cảm xúc lạ: không ghi", lambda: g("react", post=p["P1"], reaction="angry"), nv3)
		self.buoc("RX05 tự thả cảm xúc bài mình", lambda: g("react", post=p["P1"], reaction="clap"), nv1)
		self.buoc("RX06 người khác thả wow", lambda: g("react", post=p["P1"], reaction="wow"), nv3)
		self.buoc("RX07 bài không tồn tại", lambda: g("react", post="MNB-0000-00000", reaction="like"), nv2)

		self.buoc(
			"CM01 bình luận bài người khác: báo chủ bài",
			lambda: g("comment", post=p["P1"], content="<p>Đã nhận</p>"),
			nv2,
		)
		self.buoc("CM02 bình luận trống", lambda: g("comment", post=p["P1"], content="<p> </p>"), nv2)
		self.buoc(
			"CM03 bình luận có nhắc chủ bài: không báo bình luận",
			lambda: g("comment", post=p["P1"], content="<p>Nhắc anh Một</p>", mentions=[nv1]),
			nv3,
		)
		self.buoc("CM04 tự bình luận bài mình", lambda: g("comment", post=p["P1"], content="<p>OK</p>"), nv1)
		self.buoc(
			"CM05 bình luận bài không tồn tại", lambda: g("comment", post="MNB-0000-00000", content="x"), nv1
		)

		def ten_bl(nhan):
			return next(k for k, v in self.nhan.items() if v == nhan)

		self.buoc(
			"CM06 xoá bình luận của người khác: chặn", lambda: g("comment_delete", name=ten_bl("<BL1>")), nv3
		)
		self.buoc("CM07 xoá bình luận của mình", lambda: g("comment_delete", name=ten_bl("<BL1>")), nv2)
		self.buoc("CM08 HCNS xoá bình luận người khác", lambda: g("comment_delete", name=ten_bl("<BL2>")), hr)
		self.buoc("CM09 xoá bình luận không tồn tại", lambda: g("comment_delete", name="khong-co"), hr)

		self.buoc("VT01 bình chọn lựa chọn 0", lambda: g("vote", post=p["P4"], option=0), nv1)
		self.buoc("VT02 đổi sang lựa chọn 1", lambda: g("vote", post=p["P4"], option=1), nv1)
		self.buoc("VT03 người khác chọn 1", lambda: g("vote", post=p["P4"], option=1), nv2)
		self.buoc("VT04 bấm lại lựa chọn 1: bỏ", lambda: g("vote", post=p["P4"], option=1), nv1)
		self.buoc("VT05 lựa chọn ngoài danh sách", lambda: g("vote", post=p["P4"], option=7), nv3)
		self.buoc("VT06 nhiều lựa chọn: chọn 0", lambda: g("vote", post=p["P5"], option=0), nv1)
		self.buoc("VT07 nhiều lựa chọn: chọn thêm 1", lambda: g("vote", post=p["P5"], option=1), nv1)
		self.buoc("VT08 nhiều lựa chọn: bỏ 0", lambda: g("vote", post=p["P5"], option=0), nv1)
		self.buoc("VT09 bình chọn bài không có thăm dò", lambda: g("vote", post=p["P1"], option=0), nv1)

		self.buoc("BM01 lưu bài", lambda: g("bookmark", post=p["P1"]), nv2)
		self.buoc("BM02 bỏ lưu", lambda: g("bookmark", post=p["P1"]), nv2)
		self.buoc("BM03 lưu lại", lambda: g("bookmark", post=p["P1"]), nv2)
		self.buoc("BM04 lưu bài khác", lambda: g("bookmark", post=p["P3"]), nv2)

		self.buoc(
			"UP01 sửa bài người khác: chặn",
			lambda: g("post_update", name=p["P1"], category="Thảo luận", content="<p>Sửa</p>"),
			nv3,
		)
		self.buoc(
			"UP02 chủ bài sửa, nhắc thêm người: chỉ báo người mới",
			lambda: g(
				"post_update",
				name=p["P1"],
				category="Hỏi đáp",
				content="<p>Họp dời sang 16h</p>",
				mentions=[nv2, nv3],
			),
			nv1,
		)
		self.buoc("UP03 bài P1 sau khi sửa", lambda: self.bai_dang("P1"))

		def bo_tep():
			tep = frappe.get_all(
				"File",
				filters={"attached_to_doctype": "Intranet Post", "attached_to_name": p["P7"]},
				pluck="name",
			)
			return g(
				"post_update",
				name=p["P7"],
				category="Chia sẻ kiến thức",
				content="<p>Ảnh cũ đã gỡ</p>",
				remove_files=[*tep, "khong-co"],
			)

		self.buoc("UP04 HCNS sửa bài nhân viên, gỡ tệp", bo_tep, hr)
		self.buoc("UP05 tệp còn gắn với P7", lambda: self.so_dong("P7"))
		self.buoc(
			"UP06 sửa Thăm dò còn một lựa chọn: chặn",
			lambda: g("post_update", name=p["P4"], category="Thăm dò ý kiến", poll_options="Một"),
			nv3,
		)

		self.buoc("PN01 nhân viên ghim: chặn", lambda: g("pin", name=p["P1"]), nv1)
		self.buoc("PN02 HCNS ghim P1", lambda: g("pin", name=p["P1"]), hr)
		self.buoc("PN03 HCNS bỏ ghim P2", lambda: g("pin", name=p["P2"]), hr)

	def api_doc(self):
		hr, nv1, nv2, nv3, qt = (self.u(k) for k in ("hr", "nv1", "nv2", "nv3", "qt"))
		g = self.goi
		self.buoc("FD01 bảng tin (nhân viên)", lambda: g("feed"), nv2)
		self.buoc("FD02 bảng tin trang 1 (2 bài)", lambda: g("feed", start=0, limit=2), nv2)
		self.buoc("FD03 bảng tin trang 2", lambda: g("feed", start=2, limit=2), nv2)
		self.buoc("FD04 lọc loại Khen ngợi", lambda: g("feed", category="Khen ngợi"), nv3)
		self.buoc("FD05 bài của một người", lambda: g("feed", author=nv1), nv3)
		self.buoc("FD06 tìm chữ", lambda: g("feed", q="họp"), nv3)
		self.buoc("FD07 bài đã lưu", lambda: g("feed", saved=1), nv2)
		self.buoc("FD08 chưa lưu bài nào", lambda: g("feed", saved=1), nv3)
		self.buoc("FD09 sự kiện", lambda: g("feed", events=1), nv1)
		self.buoc("FD10 một bài", lambda: g("post", name=self.bai["P4"]), nv1)
		self.buoc("FD11 bảng tin (HCNS)", lambda: g("feed", limit=3), hr)

		self.buoc("BT01 khởi động trang (nhân viên)", lambda: g("boot"), nv1)
		self.buoc("BT02 khởi động trang (HCNS)", lambda: g("boot"), hr)
		self.buoc("BT03 khởi động trang (quản trị)", lambda: g("boot"), qt)

		tb = self.tb
		self.buoc("AN01 thông báo toàn công ty", lambda: g("announcement", name=tb["TB1"]), nv3)
		self.buoc("AN02 thông báo gửi riêng người khác", lambda: g("announcement", name=tb["TB9"]), nv3)
		self.buoc("AN03 thông báo gửi riêng mình", lambda: g("announcement", name=tb["TB9"]), nv1)
		self.buoc("AN04 thông báo đã huỷ", lambda: g("announcement", name=tb["TB3"]), hr)
		self.buoc("AN05 thông báo nháp (quản trị)", lambda: g("announcement", name=tb["TB6"]), qt)
		self.buoc("AN06 thông báo không tồn tại", lambda: g("announcement", name="TBNB-0000-0000"), nv1)

		self.buoc("NT01 thông báo của nhân viên", lambda: g("notifications"), nv1)
		self.buoc("NT02 số bài mới từ một mốc", lambda: g("new_count", since=NGAY + " 08:20:00"), nv1)
		self.buoc("NT03 không gửi mốc", lambda: g("new_count"), nv1)
		self.buoc("NT04 đánh dấu đã đọc", lambda: g("mark_read"), nv1)
		self.buoc("NT05 sau khi đọc", lambda: g("notifications"), nv1)
		self.buoc("NT06 người chưa có thông báo", lambda: g("notifications"), nv2)

	def api_xoa(self):
		hr, nv1, nv2 = (self.u(k) for k in ("hr", "nv1", "nv2"))
		g = self.goi
		self.buoc("DL01 xoá bài người khác: chặn", lambda: g("post_delete", name=self.bai["P1"]), nv2)
		self.buoc("DL02 trước khi xoá P1", lambda: self.so_dong("P1"))
		self.buoc(
			"DL03 chủ bài xoá P1: xoá cả cảm xúc, bình luận, lưu, tệp, thông báo",
			lambda: g("post_delete", name=self.bai["P1"]),
			nv1,
		)
		self.buoc("DL04 sau khi xoá P1", lambda: self.so_dong("P1"))
		self.buoc(
			"DL05 HCNS xoá bài thăm dò của nhân viên", lambda: g("post_delete", name=self.bai["P4"]), hr
		)
		self.buoc("DL06 xoá bài không tồn tại", lambda: g("post_delete", name="MNB-0000-00000"), hr)
		self.buoc("DL07 thao tác lạ", lambda: g("xyz"), nv1)
		self.buoc("DL08 không gửi thao tác", lambda: g(""), nv1)

	def the_so_bieu_do_workspace(self):
		from frappe.desk.desktop import get_desktop_page, get_workspace_sidebar_items
		from frappe.desk.doctype.dashboard_chart.dashboard_chart import get
		from frappe.desk.doctype.number_card.number_card import get_result

		# Biểu đồ "Thông báo theo loại" xếp nhóm theo số lượng; hai nhóm bằng nhau thì MariaDB trả thứ tự
		# tuỳ ý. Thêm một thông báo chung để các nhóm khác số lượng, thứ tự mới so được giữa hai site.
		def them_thong_bao_chung():
			self.soan("TB11", tieu_de="Lịch họp giao ban", pham_vi="Toàn công ty", gui_email=0)
			return self.gui("TB11")

		self.buoc("NC00 phát hành thêm một thông báo chung", them_thong_bao_chung, self.u("hr"))
		for ten in THE_SO:
			self.buoc(
				f"NC {ten}",
				lambda ten=ten: get_result(
					frappe.get_doc("Number Card", ten).as_dict(),
					frappe.db.get_value("Number Card", ten, "filters_json"),
				),
			)
		for ten in BIEU_DO:
			self.buoc(
				f"CH {ten}",
				lambda ten=ten: json.loads(json.dumps(get(chart_name=ten, refresh=1), default=str)),
			)

		def thay(key):
			return {
				"the_so": frappe.get_list(
					"Number Card", filters={"name": ["in", THE_SO]}, pluck="name", order_by="name"
				),
				"bieu_do": frappe.get_list(
					"Dashboard Chart", filters={"name": ["in", BIEU_DO]}, pluck="name", order_by="name"
				),
			}

		for key in ("hr", "nv1"):
			self.buoc(f"WS thẻ số, biểu đồ thấy được ({key})", lambda key=key: thay(key), self.u(key))

		def thanh_ben():
			trang = get_workspace_sidebar_items()["pages"]
			return [
				{
					k: p.get(k)
					for k in (
						"name",
						"title",
						"public",
						"is_hidden",
						"icon",
						"parent_page",
						"indicator_color",
					)
				}
				for p in trang
				if p.get("name") in WORKSPACES
			]

		def bo_cot_he_thong(x):
			"""Tên dòng con của workspace là chuỗi ngẫu nhiên, đổi khi site đồng bộ workspace từ file.

			Dòng con thẻ số, biểu đồ, khối HTML về dạng đối tượng: chuyển sang dict trước (in `str` của
			đối tượng sẽ ra tên dòng).
			"""
			if isinstance(x, dict):
				return {k: bo_cot_he_thong(v) for k, v in x.items() if k not in COT_HE_THONG}
			if isinstance(x, list):
				return [bo_cot_he_thong(v) for v in x]
			return x

		def trang(ten):
			w = frappe.db.get_value("Workspace", ten, ["name", "title", "public"], as_dict=True)
			out = get_desktop_page(json.dumps(w))
			return bo_cot_he_thong(
				json.loads(
					json.dumps(out, default=lambda o: o.as_dict() if hasattr(o, "as_dict") else str(o))
				)
			)

		for key in ("hr", "nv1"):
			self.buoc(f"WS thanh bên ({key})", thanh_ben, self.u(key))
			for ten in WORKSPACES:
				self.buoc(f"WS trang {ten} ({key})", lambda ten=ten: trang(ten), self.u(key))

	def quyen(self):
		def bang():
			out = {}
			for key, (email, _roles) in sorted(NGUOI_DUNG.items()):
				for dt in DOCTYPES:
					out[f"{key} {dt}"] = "".join(
						p[0] if frappe.has_permission(dt, p, user=email) else "-" for p in QUYEN
					)
			return out

		self.buoc("PQ quyền trên 5 DocType theo vai trò", bang)

	def trang_web(self):
		from frappe.utils import set_request
		from frappe.website.serve import get_response

		def mo(duong_dan):
			set_request(method="GET", path=duong_dan)
			r = get_response()
			html = r.get_data(as_text=True)
			return {
				"status": r.status_code,
				"co_ung_dung": 'id="mnb"' in html,
				"goi_api": "var API = 'mnb_api'" in html,
				"tieu_de": "<title>Mạng nội bộ Miyano" in html,
			}

		self.buoc("WB01 trang /mang-noi-bo (khách)", lambda: mo("/mang-noi-bo"), "Guest")
		self.buoc("WB02 trang /mang-noi-bo (nhân viên)", lambda: mo("/mang-noi-bo"), self.u("nv1"))

	# ------------------------------------------------------------ chuẩn hoá

	def chuan_hoa(self, obj):
		# Địa chỉ site trong email / thông báo: mọi dạng http(s)://<site>[:cổng].
		url = re.compile(r"https?://" + re.escape(frappe.local.site) + r"(?::\d+)?")
		thay = sorted(self.nhan.items(), key=lambda kv: -len(kv[0]))

		def s(x):
			if isinstance(x, dict):
				return {s(k): s(v) for k, v in x.items()}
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
		# Site gốc bật Server Script (`server_script_enabled`). Bật trong kịch bản cho cả hai loại
		# site: site cài app mà script cũ còn chạy thì kết quả sẽ lệch (gửi hai lần...).
		with patch("frappe.utils.safe_exec.is_safe_exec_enabled", return_value=True):
			return kb.chay()
	finally:
		frappe.db.rollback()
		frappe.set_user("Administrator")
		frappe.local.message_log = []
		frappe.local.form_dict = frappe._dict()
		for email, _roles in NGUOI_DUNG.values():
			frappe.clear_cache(user=email)
