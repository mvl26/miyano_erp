# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""`bao_cao_dinh_ky.nhac_bao_cao_dinh_ky` phải làm GIỐNG HỆT Server Script lịch "Nhắc báo cáo định
kỳ - Lao động & ATVSLĐ" của site chính.

Một chuỗi ngày chạy (có đóng việc giữa chừng) được thực hiện hai lần trên cùng dữ liệu: một lần
bằng script gốc trong sandbox của Frappe, một lần bằng hàm của module; sau mỗi ngày so email,
việc cần làm, chuông và ghi chú đã sinh ra.
"""

import datetime
import json
import os
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils.safe_exec import safe_exec

from miyano_erp.miyano_office import bao_cao_dinh_ky

GOC = os.path.join(os.path.dirname(__file__), "goc", "server_scripts.json")
TEN_SCRIPT = "Nhắc báo cáo định kỳ - Lao động & ATVSLĐ"
# (ngày chạy, việc làm thêm sau khi chạy)
CHUOI_NGAY = [
	("2026-11-19", None),  # chưa tới ngày nhắc của kỳ nào
	("2026-11-20", None),  # lần 1 của BC-LD-02 (hạn 05/12, nộp chậm nhất thứ Sáu 04/12)
	("2026-11-23", None),  # đã nhắc lần 1: không nhắc lại
	("2026-11-27", None),  # lần 2: còn 7 ngày
	("2026-12-03", None),  # lần 3: còn 1 ngày
	("2026-12-04", "dong"),  # ngày nộp chậm nhất: không có lần nhắc mới; sau đó đóng việc
	("2026-12-07", None),  # quá hạn: ngoài cửa sổ nhắc
	(
		"2026-12-24",
		None,
	),  # lần 1 các báo cáo hạn 10/01/2027 (ngày nhắc 26/12 là thứ Bảy, lùi về 25/12 là ngày nghỉ, lùi tiếp)
	("2026-12-31", "dong_mot"),  # lần 1 của báo cáo hạn 15/01 và của việc một lần năm 2027; đóng một việc
	("2027-01-04", None),  # lỡ nhiều ngày: gửi bù lần gần nhất, việc đã đóng không nhắc
	("2027-01-07", None),  # lần 3 của các báo cáo hạn 10/01 (nộp chậm nhất thứ Sáu 08/01)
	("2027-01-13", None),  # lần 3 của báo cáo hạn 15/01
	("2027-01-29", None),  # lần 3 của việc một lần (hạn 31/01 là Chủ nhật, lùi về thứ Sáu 29/01)
]
NGAY_NGHI = {"VN Miyano 2026": ["2026-12-25"], "VN Miyano 2027": ["2027-01-01"]}


def _script_goc():
	with open(GOC, encoding="utf-8") as f:
		return next(s for s in json.load(f) if s["name"] == TEN_SCRIPT)


class TestBaoCaoDinhKy(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		for email in {bc["nguoi"] for bc in bao_cao_dinh_ky.DANH_MUC}:
			if not frappe.db.exists("User", email):
				d = frappe.get_doc(
					{
						"doctype": "User",
						"email": email,
						"first_name": email.split("@")[0],
						"send_welcome_email": 0,
					}
				)
				d.flags.no_welcome_mail = True
				d.insert(ignore_permissions=True)
		for ten, ngay in NGAY_NGHI.items():
			if not frappe.db.exists("Holiday List", ten):
				frappe.get_doc(
					{
						"doctype": "Holiday List",
						"holiday_list_name": ten,
						"from_date": ten[-4:] + "-01-01",
						"to_date": ten[-4:] + "-12-31",
						"holidays": [{"holiday_date": d, "description": "Nghỉ"} for d in ngay],
					}
				).insert()

	def _chay_chuoi(self, chay) -> list:
		"""Chạy cả chuỗi ngày bằng `chay`, trả về những gì sinh ra sau từng ngày; xong thì hoàn tác."""
		thu, ket_qua, bi_danh = [], [], {}

		def ghi_thu(**kw):
			thu.append(
				{k: kw.get(k) for k in ("recipients", "cc", "subject", "message", "reference_doctype")}
			)

		def chuan(x):
			x = json.dumps(x, ensure_ascii=False, default=str, sort_keys=True)
			for ten in sorted(bi_danh, key=len, reverse=True):
				x = x.replace(ten, bi_danh[ten])
			return json.loads(x.replace(frappe.utils.get_url(), "<URL>"))

		frappe.db.savepoint("chuoi_ngay")
		try:
			for ngay, viec_them in CHUOI_NGAY:
				luc = datetime.datetime.strptime(ngay + " 08:00:00", "%Y-%m-%d %H:%M:%S")
				thu.clear()
				with (
					patch("frappe.utils.data.now_datetime", return_value=luc),
					patch("frappe.utils.now_datetime", return_value=luc),
					patch("frappe.sendmail", side_effect=ghi_thu),
				):
					chay()
				viec = frappe.get_all(
					"ToDo",
					filters={"assigned_by": "Administrator", "allocated_to": ["like", "%@miyano.com.vn"]},
					fields=["name", "allocated_to", "priority", "date", "status", "description"],
					order_by="description",
				)
				for v in viec:
					bi_danh.setdefault(v.name, "<VIEC " + v.description.split("[")[1].split("]")[0] + ">")
					v["ghi_chu"] = frappe.get_all(
						"Comment",
						filters={
							"reference_doctype": "ToDo",
							"reference_name": v.name,
							"comment_type": "Info",
						},
						pluck="content",
						order_by="creation",
					)
				chuong = frappe.get_all(
					"Notification Log",
					filters={
						"document_type": "ToDo",
						"document_name": ["in", [v.name for v in viec] or [""]],
					},
					fields=["for_user", "from_user", "type", "subject", "email_content", "document_name"],
					order_by="subject, document_name",
				)
				ket_qua.append(
					chuan(
						{
							"ngay": ngay,
							"thu": sorted(thu, key=lambda t: t["subject"]),
							"viec": viec,
							"chuong": chuong,
						}
					)
				)
				mo = [v.name for v in viec if v.status == "Open"]
				if viec_them == "dong":
					for ten in mo:
						frappe.db.set_value("ToDo", ten, "status", "Closed")
				elif viec_them == "dong_mot" and mo:
					frappe.db.set_value("ToDo", mo[0], "status", "Closed")
		finally:
			frappe.db.rollback(save_point="chuoi_ngay")
		return ket_qua

	def test_ca_chuoi_ngay_nhu_script_goc(self):
		# Script gốc tách bộ giá trị bằng phép gán (`a, b, c = …`), thứ sandbox Server Script của
		# Frappe không hỗ trợ ("name '_unpack_sequence_' is not defined"): trên site chính job này
		# lỗi ngay từ báo cáo đầu tiên. Để đối chứng được PHẦN LOGIC, đổi đúng dòng đó sang ba phép
		# gán theo chỉ số (cùng kết quả), phần còn lại giữ nguyên văn.
		goc_nguyen_van = _script_goc()["script"]
		dong_loi = 'ngay, thang, cong_nam = bc["han"]'
		self.assertEqual(goc_nguyen_van.count(dong_loi), 1)
		script = goc_nguyen_van.replace(
			dong_loi, 'ngay = bc["han"][0]; thang = bc["han"][1]; cong_nam = bc["han"][2]'
		)
		with patch("frappe.utils.safe_exec.is_safe_exec_enabled", return_value=True):
			self.assertRaises(NameError, safe_exec, goc_nguyen_van)

		def chay_goc():
			with patch("frappe.utils.safe_exec.is_safe_exec_enabled", return_value=True):
				safe_exec(script, script_filename=TEN_SCRIPT)

		goc = self._chay_chuoi(chay_goc)
		moi = self._chay_chuoi(bao_cao_dinh_ky.nhac_bao_cao_dinh_ky)
		for a, b in zip(goc, moi, strict=True):
			self.assertEqual(a, b, a["ngay"])
		# Chuỗi ngày phải thật sự sinh ra việc: có ngày không gửi gì, có ngày gửi nhiều thư.
		so_thu = [len(k["thu"]) for k in moi]
		self.assertEqual(so_thu[0], 0)
		self.assertEqual(so_thu[1:5], [1, 0, 1, 1])
		self.assertGreater(max(so_thu), 3)
		self.assertEqual({k["ngay"]: len(k["thu"]) for k in moi}["2026-12-07"], 0)

	def test_lich_va_patch(self):
		from miyano_erp.miyano_office.patches.v1_0 import tat_script_cu

		goc = _script_goc()
		self.assertEqual(goc["cron_format"], "0 8 * * 1-5")
		# Chưa nối lịch: script gốc chưa từng chạy được trên site chính, bật là việc mới (chờ quyết định).
		da_noi = [h for ds in frappe.get_hooks("scheduler_events")["cron"].values() for h in ds]
		self.assertNotIn("miyano_erp.miyano_office.bao_cao_dinh_ky.nhac_bao_cao_dinh_ky", da_noi)
		self.assertIn(goc["name"], tat_script_cu.SERVER_SCRIPTS)
