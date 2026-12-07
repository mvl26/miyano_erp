# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Dây nối giữa code của module và Frappe, thay cho 3 Server Script + 1 Client Script của site gốc.

Mất một dòng nối thì form vẫn mở, chứng từ vẫn lưu, chỉ là danh sách người nhận, email, chuông hay
trang /mang-noi-bo âm thầm hỏng. Bài test giữ bảng "script gốc -> chỗ thay thế" và kiểm từng dòng.
"""

import glob
import json
import os
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase

from miyano_erp.miyano_truyen_thong_noi_bo.patches.v1_0 import chuyen_sang_app, tat_script_cu

TT = "miyano_erp.miyano_truyen_thong_noi_bo."
GOC = os.path.join(os.path.dirname(__file__), "goc")

# Script sự kiện chứng từ của site gốc -> (DocType, hàm của controller, hàm của module).
SU_KIEN_CHUNG_TU = {
	"Thông báo nội bộ - Tính người nhận": ("Internal Announcement", "validate", "thong_bao.tinh_nguoi_nhan"),
	"Thông báo nội bộ - Phát hành & gửi email": ("Internal Announcement", "on_submit", "thong_bao.phat_hanh"),
}
API = {"Mạng nội bộ - API": ("mnb_api", "api.mnb_api")}
# Client Script của site gốc -> (DocType, file form script của DocType trong module).
CLIENT = {
	"Mạng nội bộ - mở bài trên giao diện web": ("Intranet Post", "doctype/intranet_post/intranet_post.js")
}
# Sự kiện của Server Script -> hàm của controller.
SU_KIEN = {"Before Save": "validate", "After Submit": "on_submit"}


def _goc(ten):
	with open(os.path.join(GOC, ten), encoding="utf-8") as f:
		return json.load(f)


class TestNoiDay(FrappeTestCase):
	def test_moi_script_goc_deu_co_cho_thay_the(self):
		goc = _goc("server_scripts.json")
		self.assertEqual(set(goc), set(SU_KIEN_CHUNG_TU) | set(API), "Script gốc chưa được xếp chỗ thay thế.")
		self.assertEqual(set(goc), set(tat_script_cu.SERVER_SCRIPTS), "tat_script_cu phải tắt đủ 3 script.")
		self.assertFalse(
			[t for t, s in goc.items() if s.get("disabled")], "Cả 3 script đang bật trên site gốc."
		)
		for ten, (doctype, ham, _) in SU_KIEN_CHUNG_TU.items():
			s = goc[ten]
			self.assertEqual(s["script_type"], "DocType Event", ten)
			self.assertEqual((s["reference_doctype"], SU_KIEN[s["doctype_event"]]), (doctype, ham), ten)
		for ten, (api, _) in API.items():
			self.assertEqual((goc[ten]["script_type"], goc[ten]["api_method"]), ("API", api), ten)
			self.assertFalse(goc[ten].get("allow_guest"), ten)

		client = _goc("client_scripts.json")
		self.assertEqual(set(client), set(CLIENT))
		self.assertEqual(set(client), set(tat_script_cu.CLIENT_SCRIPTS))
		for ten, (doctype, _) in CLIENT.items():
			self.assertEqual(
				(client[ten]["dt"], client[ten]["view"], client[ten]["enabled"]), (doctype, "Form", 1)
			)

	def test_controller_goi_dung_ham_cua_module(self):
		for doctype, ham, dich in SU_KIEN_CHUNG_TU.values():
			doc = frappe.new_doc(doctype)
			with patch(TT + dich) as gia:
				getattr(doc, ham)()
			gia.assert_called_once_with(doc)

	def test_khong_nap_doc_events_trung_controller(self):
		"""Logic nằm ở controller; thêm doc_events cho cùng DocType sẽ chạy hai lần."""
		doc_events = frappe.get_hooks("doc_events", app_name="miyano_erp")
		for doctype in {d for d, _, _ in SU_KIEN_CHUNG_TU.values()}:
			for h in [x for v in (doc_events.get(doctype) or {}).values() for x in v]:
				self.assertFalse(h.startswith(TT), f"{doctype}: {h}")

	def test_api_giu_duong_dan_cu(self):
		ghi_de = frappe.get_hooks("override_whitelisted_methods", app_name="miyano_erp")
		for _, (api, dich) in API.items():
			self.assertEqual(ghi_de.get(api), [TT + dich])
			ham = frappe.get_attr(TT + dich)
			self.assertIn(ham, frappe.whitelisted)
			# Cho khách gọi tới hàm để hàm tự trả 403 trần như đường Server Script (trang web đọc mã lỗi),
			# rồi chặn ngay dòng đầu: xem test_api_chan_khach.
			self.assertIn(ham, frappe.guest_methods)

	def test_api_chan_khach(self):
		from miyano_erp.miyano_truyen_thong_noi_bo import api

		frappe.set_user("Guest")
		try:
			for action in ("feed", "delete_post", ""):
				frappe.local.form_dict = frappe._dict(action=action)
				with patch("frappe.get_all") as doc_db:
					self.assertRaises(frappe.PermissionError, api.mnb_api, action=action)
				doc_db.assert_not_called()
		finally:
			frappe.set_user("Administrator")
			frappe.local.form_dict = frappe._dict()

	def test_form_script_thay_client_script(self):
		"""Form script của Intranet Post là Client Script gốc (nguyên văn, chỉ định dạng lại)."""
		for ten, (doctype, tep) in CLIENT.items():
			duong = os.path.join(frappe.get_module_path(chuyen_sang_app.MODULE), tep)
			with open(duong, encoding="utf-8") as f:
				js = f.read()
			self.assertIn(f'frappe.ui.form.on("{doctype}"', js, ten)
			self.assertIn('"/mang-noi-bo?p=" + encodeURIComponent(frm.doc.name)', js, ten)
			self.assertIn('frappe.user.has_role("HR Manager")', js, ten)
			self.assertEqual(frappe.get_meta(doctype).module, chuyen_sang_app.MODULE)

	def test_patch_va_hook_cai_dat(self):
		with open(frappe.get_app_path("miyano_erp", "patches.txt"), encoding="utf-8") as f:
			dong = [x.strip() for x in f]
		truoc = dong.index("[post_model_sync]")
		self.assertLess(dong.index(TT + "patches.v1_0.chuyen_sang_app"), truoc)
		self.assertGreater(dong.index(TT + "patches.v1_0.tat_script_cu"), truoc)
		self.assertGreater(dong.index(TT + "patches.v1_0.gieo_lan_dau"), truoc)
		self.assertIn(TT + "setup.before_install", frappe.get_hooks("before_install", app_name="miyano_erp"))
		self.assertIn(TT + "setup.after_install", frappe.get_hooks("after_install", app_name="miyano_erp"))

	def test_ten_module_khong_trung_module_cu_trong_database(self):
		"""Collation của database (`utf8mb4_unicode_ci`) không phân biệt dấu, hoa/thường.

		Tên module mà "bằng" tên module tạo tay của site gốc thì install-app báo trùng Module Def và
		migrate nhận nhầm Module Def cũ (xem chuyen_sang_app).
		"""
		bang = frappe.db.sql("select %s = %s", (chuyen_sang_app.MODULE, chuyen_sang_app.MODULE_CU))[0][0]
		self.assertEqual(bang, 0)

	def test_module_def_cua_app(self):
		self.assertEqual(frappe.db.get_value("Module Def", chuyen_sang_app.MODULE, "app_name"), "miyano_erp")
		self.assertIn(chuyen_sang_app.MODULE, frappe.get_module_list("miyano_erp"))
		if frappe.db.exists("Module Def", chuyen_sang_app.MODULE_CU):
			# Module cũ giữ lại nhưng rỗng: không còn gì của Truyền thông nội bộ nằm trong nó.
			for dt in ("DocType", "Number Card", "Dashboard Chart", "Web Page", "Workspace"):
				self.assertFalse(
					frappe.get_all(dt, filters={"module": chuyen_sang_app.MODULE_CU}, pluck="name"),
					f"{dt} còn thuộc module cũ",
				)

	def test_script_cu_tren_site_da_tat(self):
		con = [t for t in tat_script_cu.SERVER_SCRIPTS if frappe.db.exists("Server Script", t)]
		con_client = [t for t in tat_script_cu.CLIENT_SCRIPTS if frappe.db.exists("Client Script", t)]
		if not con and not con_client:
			self.skipTest("Site chưa từng có script Truyền thông nội bộ (site mới).")
		for ten in con:
			self.assertEqual(frappe.db.get_value("Server Script", ten, "disabled"), 1, ten)
		for ten in con_client:
			self.assertEqual(frappe.db.get_value("Client Script", ten, "enabled"), 0, ten)

	def test_chep_chan_module(self):
		"""Ai bị chặn module cũ thì sau khi lên app vẫn không thấy workspace, thẻ số, biểu đồ."""
		from frappe.config import get_modules_from_all_apps_for_user

		email = "ttnb.chan-module@example.com"
		if not frappe.db.exists("User", email):
			frappe.get_doc(
				{
					"doctype": "User",
					"email": email,
					"first_name": "Chặn module",
					"send_welcome_email": 0,
					"roles": [{"role": "Employee"}],
				}
			).insert(ignore_permissions=True)
		# Ghi thẳng: trên site mới không có Module Def cũ để qua kiểm tra liên kết.
		dong = frappe.new_doc("Block Module")
		dong.update(
			{
				"parenttype": "User",
				"parent": email,
				"parentfield": "block_modules",
				"module": chuyen_sang_app.MODULE_CU,
			}
		)
		dong.idx = 1
		dong.db_insert()
		frappe.clear_cache(user=email)

		def bi_chan():
			return frappe.get_all(
				"Block Module",
				filters={"parenttype": "User", "parent": email},
				order_by="idx",
				pluck="module",
			)

		chuyen_sang_app.chep_chan_module()
		self.assertEqual(bi_chan(), [chuyen_sang_app.MODULE_CU, chuyen_sang_app.MODULE])
		chuyen_sang_app.chep_chan_module()
		self.assertEqual(len(bi_chan()), 2, "Chạy lại không được thêm dòng.")
		frappe.set_user(email)
		try:
			self.assertNotIn(
				chuyen_sang_app.MODULE, [m["module_name"] for m in get_modules_from_all_apps_for_user(email)]
			)
		finally:
			frappe.set_user("Administrator")

	def test_doctype_co_trong_ma_tran_rbac(self):
		"""DocType của app nằm ngoài ma trận RBAC là lỗi 9.3.1: cả lượt đồng bộ quyền bị bỏ qua.

		Trên site gốc 5 DocType chính là DocType tạo tay (RBAC chỉ cảnh báo, giữ quyền đang có). Thành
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
		self.assertEqual(len(chinh), 5, chinh)
		for ten in chinh:
			self.assertIn(ten, ma_tran, f"{ten} chưa có trong miyano_erp/access/permissions/matrix/")
			self.assertEqual(ma_tran[ten].state, "keep_standard", ten)
