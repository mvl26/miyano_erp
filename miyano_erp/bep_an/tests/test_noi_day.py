# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Dây nối giữa code của module và Frappe, thay cho 10 Server Script của site gốc.

Mất một dòng nối thì form vẫn mở, chứng từ vẫn lưu, chỉ là một kiểm tra hay một thông báo âm thầm
biến mất. Bài test giữ bảng "script gốc -> chỗ thay thế" và kiểm từng dòng.
"""

import glob
import json
import os
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase

from miyano_erp.bep_an.patches.v1_0 import chuyen_sang_app, tat_script_cu

BA = "miyano_erp.bep_an."
GOC = os.path.join(os.path.dirname(__file__), "goc")

# Script sự kiện chứng từ đang BẬT trên site gốc -> (DocType, hàm của controller, hàm của module).
SU_KIEN_CHUNG_TU = {
	"Suất ăn trưa - Gửi thông báo bếp (After Save)": (
		"Daily Lunch Count",
		"on_update",
		"suat_an.gui_thong_bao_bep",
	),
	"Suất ăn trưa - Kiểm tra điều chỉnh": ("Lunch Adjustment", "validate", "suat_an.kiem_tra_dieu_chinh"),
	"Quỹ bếp ăn - Kiểm tra & tính thu tháng (Before Save)": (
		"Lunch Fund Entry",
		"validate",
		"quy.kiem_tra_va_tinh_thu_thang",
	),
	"Quỹ bếp ăn - Chặn chi vượt tồn (Before Submit)": (
		"Lunch Fund Entry",
		"before_submit",
		"quy.chan_chi_vuot_ton",
	),
	"Quỹ bếp ăn - Cập nhật chi thực tế (After Submit)": (
		"Lunch Fund Entry",
		"on_submit",
		"quy.cap_nhat_chi_thuc_te",
	),
	"Quỹ bếp ăn - Cập nhật chi thực tế (After Cancel)": (
		"Lunch Fund Entry",
		"on_cancel",
		"quy.cap_nhat_chi_thuc_te",
	),
}
# Script đang TẮT trên site gốc: code giữ lại nhưng KHÔNG nối (xem docs/bep_an/LUU_Y_QUAN_TRONG.md).
TAT_TREN_GOC = {
	"Suất ăn trưa - Tính suất & chi phí (Before Save)": "suat_an.tinh_suat_va_chi_phi",
	"Quỹ bếp ăn - Lập phiếu thu đầu tháng": "quy.lap_phieu_thu_dau_thang",
}
LICH = {"Suất ăn trưa - Chốt 9h30 hằng ngày": ("30 9 * * *", "suat_an.chot_suat_an_hang_ngay")}
API = {"Bếp ăn - API dữ liệu ngày (trang /bep-an)": ("bep_an_ngay", "api.bep_an_ngay")}
# Sự kiện của Server Script -> hàm của controller.
SU_KIEN = {
	"Before Save": "validate",
	"After Save": "on_update",
	"Before Submit": "before_submit",
	"After Submit": "on_submit",
	"After Cancel": "on_cancel",
}


def _script_goc():
	with open(os.path.join(GOC, "server_scripts.json"), encoding="utf-8") as f:
		return json.load(f)


def _tat_ca_hook():
	"""Mọi chuỗi đường dẫn hàm trong hooks của miyano_erp."""
	out = []

	def gom(v):
		if isinstance(v, str):
			out.append(v)
		elif isinstance(v, dict):
			for x in v.values():
				gom(x)
		elif isinstance(v, list | tuple):
			for x in v:
				gom(x)

	gom(frappe.get_hooks(app_name="miyano_erp"))
	return out


class TestNoiDay(FrappeTestCase):
	def test_moi_script_goc_deu_co_cho_thay_the(self):
		goc = _script_goc()
		bang = {**SU_KIEN_CHUNG_TU, **TAT_TREN_GOC, **LICH, **API}
		self.assertEqual(set(goc), set(bang), "Script gốc chưa được xếp chỗ thay thế (hoặc thừa).")
		self.assertEqual(set(goc), set(tat_script_cu.SERVER_SCRIPTS), "tat_script_cu phải tắt đủ 10 script.")
		self.assertEqual({t for t, s in goc.items() if s.get("disabled")}, set(TAT_TREN_GOC))
		for ten, (doctype, ham, _) in SU_KIEN_CHUNG_TU.items():
			s = goc[ten]
			self.assertEqual(s["script_type"], "DocType Event", ten)
			self.assertEqual((s["reference_doctype"], SU_KIEN[s["doctype_event"]]), (doctype, ham), ten)
		for ten, (cron, _) in LICH.items():
			self.assertEqual((goc[ten]["script_type"], goc[ten]["cron_format"]), ("Scheduler Event", cron))
		for ten, (api, _) in API.items():
			self.assertEqual((goc[ten]["script_type"], goc[ten]["api_method"]), ("API", api))

	def test_controller_goi_dung_ham_cua_module(self):
		for doctype, ham, dich in SU_KIEN_CHUNG_TU.values():
			doc = frappe.new_doc(doctype)
			with patch(BA + dich) as gia:
				getattr(doc, ham)()
			gia.assert_called_once_with(doc)

	def test_khong_noi_script_da_tat_tren_goc(self):
		from miyano_erp.bep_an.doctype.daily_lunch_count.daily_lunch_count import DailyLunchCount

		self.assertNotIn("validate", DailyLunchCount.__dict__, "Script tính suất gốc đang tắt: không nối.")
		hooks = _tat_ca_hook()
		for dich in TAT_TREN_GOC.values():
			self.assertNotIn(BA + dich, hooks)
			self.assertTrue(callable(frappe.get_attr(BA + dich)), dich)

	def test_khong_nap_doc_events_trung_controller(self):
		"""Logic nằm ở controller; thêm doc_events cho cùng DocType sẽ chạy hai lần."""
		doc_events = frappe.get_hooks("doc_events", app_name="miyano_erp")
		for doctype in {d for d, _, _ in SU_KIEN_CHUNG_TU.values()}:
			for h in [x for v in (doc_events.get(doctype) or {}).values() for x in v]:
				self.assertFalse(h.startswith(BA), f"{doctype}: {h}")

	def test_lich_chay_nen(self):
		cron = frappe.get_hooks("scheduler_events", app_name="miyano_erp").get("cron") or {}
		for _, (bieu_thuc, dich) in LICH.items():
			self.assertIn(BA + dich, cron.get(bieu_thuc) or [])
		cua_module = [h for v in cron.values() for h in v if h.startswith(BA)]
		self.assertEqual(sorted(cua_module), sorted(BA + d for _, d in LICH.values()))

	def test_api_giu_duong_dan_cu(self):
		ghi_de = frappe.get_hooks("override_whitelisted_methods", app_name="miyano_erp")
		for _, (api, dich) in API.items():
			self.assertEqual(ghi_de.get(api), [BA + dich])
			self.assertIn(frappe.get_attr(BA + dich), frappe.whitelisted)

	def test_api_chan_khach(self):
		from miyano_erp.bep_an import api

		frappe.set_user("Guest")
		try:
			self.assertRaises(frappe.PermissionError, api.bep_an_ngay)
		finally:
			frappe.set_user("Administrator")

	def test_patch_va_hook_cai_dat(self):
		with open(frappe.get_app_path("miyano_erp", "patches.txt"), encoding="utf-8") as f:
			dong = [x.strip() for x in f]
		truoc = dong.index("[post_model_sync]")
		self.assertLess(dong.index(BA + "patches.v1_0.chuyen_sang_app"), truoc)
		self.assertGreater(dong.index(BA + "patches.v1_0.tat_script_cu"), truoc)
		self.assertIn(BA + "setup.before_install", frappe.get_hooks("before_install", app_name="miyano_erp"))
		self.assertIn(BA + "setup.after_install", frappe.get_hooks("after_install", app_name="miyano_erp"))

	def test_script_cu_tren_site_da_tat(self):
		con = [t for t in tat_script_cu.SERVER_SCRIPTS if frappe.db.exists("Server Script", t)]
		if not con:
			self.skipTest("Site chưa từng có Server Script Bếp ăn (site mới).")
		for ten in con:
			self.assertEqual(frappe.db.get_value("Server Script", ten, "disabled"), 1, ten)
			for job in frappe.get_all(
				"Scheduled Job Type", filters={"server_script": ten}, fields=["name", "stopped"]
			):
				self.assertEqual(job.stopped, 1, job.name)

	def test_viec_chay_nen_cua_app_dang_bat(self):
		job = frappe.db.get_value(
			"Scheduled Job Type",
			{"method": BA + "suat_an.chot_suat_an_hang_ngay"},
			["stopped", "cron_format", "frequency"],
			as_dict=True,
		)
		self.assertTrue(job, "Chưa có Scheduled Job Type của việc chốt 9:30 (chạy bench migrate).")
		self.assertEqual((job.stopped, job.frequency, job.cron_format), (0, "Cron", "30 9 * * *"))

	def test_chep_chan_module(self):
		"""Ai bị chặn HR thì sau khi lên app vẫn không thấy workspace "Bếp ăn" trên thanh bên.

		Trên site gốc workspace thuộc module HR; chặn HR là ẩn nó. Người không bị chặn vẫn thấy.
		"""
		from frappe.desk.desktop import get_workspace_sidebar_items

		email = "bep-an.chan-module@example.com"
		if not frappe.db.exists("User", email):
			frappe.get_doc(
				{
					"doctype": "User",
					"email": email,
					"first_name": "Chặn module",
					"send_welcome_email": 0,
					# Không dùng Employee: ERPNext gỡ vai trò đó khỏi người dùng chưa gắn hồ sơ nhân viên.
					"roles": [{"role": "Bếp ăn"}],
				}
			).insert(ignore_permissions=True)
		frappe.db.delete("Block Module", {"parenttype": "User", "parent": email})

		def thay_bep_an():
			frappe.clear_cache(user=email)
			frappe.set_user(email)
			try:
				return "Bếp ăn" in [p["name"] for p in get_workspace_sidebar_items()["pages"]]
			finally:
				frappe.set_user("Administrator")

		def bi_chan():
			return frappe.get_all(
				"Block Module",
				filters={"parenttype": "User", "parent": email},
				order_by="idx",
				pluck="module",
			)

		self.assertTrue(thay_bep_an(), "Người dùng vai trò Bếp ăn không bị chặn phải thấy workspace.")
		dong = frappe.new_doc("Block Module")
		dong.update({"parenttype": "User", "parent": email, "parentfield": "block_modules", "module": "HR"})
		dong.idx = 1
		dong.db_insert()
		chuyen_sang_app.chep_chan_module()
		self.assertEqual(bi_chan(), ["HR", chuyen_sang_app.MODULE])
		chuyen_sang_app.chep_chan_module()
		self.assertEqual(len(bi_chan()), 2, "Chạy lại không được thêm dòng.")
		self.assertFalse(thay_bep_an(), "Bị chặn HR thì không thấy workspace Bếp ăn, như site gốc.")

	def test_doctype_co_trong_ma_tran_rbac(self):
		"""DocType của app nằm ngoài ma trận RBAC là lỗi 9.3.1: cả lượt đồng bộ quyền bị bỏ qua.

		Trên site gốc 6 DocType là DocType tạo tay (RBAC chỉ cảnh báo, giữ quyền đang có). Thành
		DocType của app thì phải có trong ma trận; `keep_standard` giữ đúng quyền trong JSON — chính là
		quyền của site gốc (site gốc không có Custom DocPerm nào cho chúng).
		"""
		from miyano_erp.access.permissions.matrix import load_matrix

		ma_tran = load_matrix().doctypes
		chinh = []
		for tep in glob.glob(os.path.join(os.path.dirname(__file__), "..", "doctype", "*", "*.json")):
			with open(tep, encoding="utf-8") as f:
				dt = json.load(f)
			if dt.get("doctype") == "DocType" and not dt.get("istable"):
				chinh.append(dt["name"])
		self.assertEqual(len(chinh), 4, chinh)
		for ten in chinh:
			self.assertIn(ten, ma_tran, f"{ten} chưa có trong miyano_erp/access/permissions/matrix/")
			self.assertEqual(ma_tran[ten].state, "keep_standard", ten)
