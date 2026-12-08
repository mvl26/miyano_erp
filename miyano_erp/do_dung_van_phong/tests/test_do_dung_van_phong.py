# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Đồ dùng văn phòng: file JS, workspace, khối HTML của module phải là bản của site gốc.

Workspace giữ module Stock như site gốc, nên ai thấy / ai bị chặn không đổi.

`goc/` chép từ site gốc (KIT_04 V1.1, 05/12/2026): 3 Client Script, workspace "Đồ dùng văn phòng",
khối HTML "Đồ dùng văn phòng - Bảng điều khiển".
"""

import json
import os
import re

import frappe
from frappe.tests.utils import FrappeTestCase

from miyano_erp.do_dung_van_phong import setup
from miyano_erp.do_dung_van_phong.patches.v1_0 import chuyen_sang_app, tat_script_cu

GOC = os.path.join(os.path.dirname(__file__), "goc")
MODULE = "Do Dung Van Phong"
# Workspace giữ module của site gốc (xem patches/v1_0/chuyen_sang_app.py).
MODULE_WORKSPACE = "Stock"
WORKSPACE = "Đồ dùng văn phòng"
KHOI = "Đồ dùng văn phòng - Bảng điều khiển"
# DocType -> file JS của module (đường dẫn trong hooks.doctype_js).
FILE_JS = {
	"Item": "do_dung_van_phong/js/item.js",
	"Stock Entry": "do_dung_van_phong/js/stock_entry.js",
	"Stock Reconciliation": "do_dung_van_phong/js/stock_reconciliation.js",
}
# Cột của bản ghi, không phải nội dung.
BO_QUA = {
	"name",
	"owner",
	"creation",
	"modified",
	"modified_by",
	"docstatus",
	"doctype",
	"idx",
	"module",
	"parent",
	"parentfield",
	"parenttype",
}
CHUOI = re.compile(r"'(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\"|`(?:[^`\\]|\\.)*`")
TU = re.compile(r"[A-Za-z_$À-ỹ][\w$À-ỹ]*|\d+(?:\.\d+)?")


def _goc(ten):
	with open(os.path.join(GOC, ten), encoding="utf-8") as f:
		return json.load(f)


def _dau_hieu(js):
	"""Chuỗi từ (tên, từ khoá, số) và giá trị chuỗi, đúng thứ tự xuất hiện.

	prettier chỉ đổi khoảng trắng, dấu nháy, dấu ; , ( ) — không đổi, không đảo hai thứ này. Nên
	file đã định dạng lại và script gốc phải cho ra cùng một dấu hiệu.
	"""
	out = []
	vi_tri = 0
	for m in CHUOI.finditer(js):
		out += TU.findall(js[vi_tri : m.start()])
		gia_tri = m.group(0)[1:-1].replace("\\'", "'").replace('\\"', '"')
		out.append(("chuoi", gia_tri))
		vi_tri = m.end()
	out += TU.findall(js[vi_tri:])
	return out


def _than_file(duong_dan):
	"""Thân file JS của module: bỏ chú thích đầu file và lớp bọc `(function () { ... })();`."""
	with open(frappe.get_app_path("miyano_erp", *duong_dan.split("/")), encoding="utf-8") as f:
		dong = f.read().split("\n")
	dau = dong.index("(function () {")
	cuoi = len(dong) - 1 - dong[::-1].index("})();")
	return "\n".join(dong[dau + 1 : cuoi])


def _lech(goc, that, duong=""):
	out = []
	for k, v in goc.items():
		if k in BO_QUA:
			continue
		w = that.get(k)
		if isinstance(v, list) and v and isinstance(v[0], dict):
			w = w or []
			if len(v) != len(w):
				out.append(f"{duong}{k}: {len(v)} dòng ở gốc, {len(w)} dòng ở đây")
				continue
			for i, (a, b) in enumerate(zip(v, w, strict=True)):
				out += _lech(a, b, f"{duong}{k}[{i}].")
		elif (v or None) != (w or None):
			out.append(f"{duong}{k}: gốc={str(v)[:80]!r} đây={str(w)[:80]!r}")
	return out


class TestDoDungVanPhong(FrappeTestCase):
	def test_moi_client_script_goc_co_file_js_thay_the(self):
		goc = _goc("client_scripts.json")
		self.assertEqual(set(goc), set(tat_script_cu.CLIENT_SCRIPTS))
		self.assertEqual({s["dt"] for s in goc.values()}, set(FILE_JS))
		hooks = frappe.get_hooks("doctype_js", app_name="miyano_erp")
		for doctype, duong_dan in FILE_JS.items():
			self.assertIn(duong_dan, hooks.get(doctype) or [], doctype)
			self.assertTrue(os.path.exists(frappe.get_app_path("miyano_erp", *duong_dan.split("/"))))

	def test_file_js_la_script_goc(self):
		for s in _goc("client_scripts.json").values():
			than = _than_file(FILE_JS[s["dt"]])
			self.assertEqual(_dau_hieu(s["script"]), _dau_hieu(than), f"{s['name']}: file JS khác script gốc")

	def test_dau_hieu_bat_duoc_sua_doi(self):
		"""Chứng minh phép so ở trên không bỏ lọt: đổi một tên nhóm hàng là khác."""
		s = next(iter(_goc("client_scripts.json").values()))
		self.assertNotEqual(_dau_hieu(s["script"]), _dau_hieu(s["script"].replace("KVP-04", "KVP-05")))

	def test_file_workspace_cua_module_nhu_site_goc(self):
		with open(
			os.path.join(os.path.dirname(setup.__file__), "du_lieu", "workspace.json"), encoding="utf-8"
		) as f:
			that = json.load(f)
		self.assertEqual(that["module"], MODULE_WORKSPACE)
		lech = _lech(_goc("workspace.json"), that)
		self.assertFalse(lech, "\n".join(lech))

	def test_khong_dong_bo_workspace_tu_thu_muc_module(self):
		"""Workspace trong thư mục `workspace/` của module sẽ được đồng bộ (và mang module của tệp)."""
		self.assertFalse(os.path.exists(os.path.join(frappe.get_module_path(MODULE), "workspace")))

	def test_workspace_tren_site(self):
		self.assertTrue(frappe.db.exists("Workspace", WORKSPACE))
		that = frappe.get_doc("Workspace", WORKSPACE).as_dict()
		self.assertEqual(that["module"], MODULE_WORKSPACE)
		lech = _lech(_goc("workspace.json"), that)
		self.assertFalse(lech, "\n".join(lech))

	def test_workspace_hien_voi_nguoi_dung_kho(self):
		"""Như site gốc: người dùng kho (không phải Workspace Manager) thấy workspace; chặn Stock thì không.

		Workspace mang module không có DocType / Page / Report (như Do Dung Van Phong) thì Frappe ẩn nó
		với mọi người trừ Workspace Manager — lý do workspace giữ module Stock.
		"""
		from frappe.desk.desktop import get_workspace_sidebar_items

		email = "ddvp.kho@example.com"
		if not frappe.db.exists("User", email):
			frappe.get_doc(
				{
					"doctype": "User",
					"email": email,
					"first_name": "Kho",
					"send_welcome_email": 0,
					"roles": [{"role": "Stock User"}],
				}
			).insert(ignore_permissions=True)
		frappe.db.delete("Block Module", {"parenttype": "User", "parent": email})

		def thay():
			frappe.clear_document_cache("User", email)
			frappe.clear_cache(user=email)
			frappe.set_user(email)
			try:
				return WORKSPACE in [p["name"] for p in get_workspace_sidebar_items()["pages"]]
			finally:
				frappe.set_user("Administrator")

		self.assertNotIn("Workspace Manager", frappe.get_roles(email))
		self.assertTrue(thay(), "Người dùng kho phải thấy workspace Đồ dùng văn phòng.")
		dong = frappe.new_doc("Block Module")
		dong.update(
			{"parenttype": "User", "parent": email, "parentfield": "block_modules", "module": "Stock"}
		)
		dong.idx = 1
		dong.db_insert()
		self.assertFalse(thay(), "Bị chặn Stock thì không thấy, như site gốc.")
		frappe.db.rollback()

	def test_gieo_workspace_khong_ghi_de(self):
		frappe.db.set_value("Workspace", WORKSPACE, "indicator_color", "red")
		setup.gieo_workspace()
		self.assertEqual(frappe.db.get_value("Workspace", WORKSPACE, "indicator_color"), "red")
		frappe.db.rollback()

	def test_chuyen_tra_workspace_ve_stock(self):
		"""Site đã cài bản đầu của module (workspace mang module Do Dung Van Phong)."""
		truoc = frappe.db.get_value("Workspace", WORKSPACE, "modified")
		frappe.db.set_value("Workspace", WORKSPACE, "module", MODULE, update_modified=False)
		chuyen_sang_app.chuyen()
		self.assertEqual(
			frappe.db.get_value("Workspace", WORKSPACE, ["module", "modified"]), (MODULE_WORKSPACE, truoc)
		)
		frappe.db.rollback()

	def test_khoi_html_tren_site_nhu_site_goc(self):
		(goc,) = _goc("custom_html_block.json")
		self.assertTrue(frappe.db.exists("Custom HTML Block", KHOI))
		that = frappe.get_doc("Custom HTML Block", KHOI)
		for k in ("html", "script", "style", "private"):
			self.assertEqual(goc.get(k) or None, that.get(k) or None, k)
		self.assertEqual(
			sorted(r["role"] for r in goc.get("roles") or []), sorted(r.role for r in that.roles)
		)

	def test_gieo_khoi_html_khong_ghi_de(self):
		frappe.db.set_value("Custom HTML Block", KHOI, "html", "<p>đã sửa trên site</p>")
		setup.gieo_khoi_html()
		self.assertEqual(frappe.db.get_value("Custom HTML Block", KHOI, "html"), "<p>đã sửa trên site</p>")
		frappe.db.rollback()

	def test_patch_tat_script_cu(self):
		ten = tat_script_cu.CLIENT_SCRIPTS[0]
		if not frappe.db.exists("Client Script", ten):
			frappe.get_doc(
				{"doctype": "Client Script", "name": ten, "dt": "Item", "enabled": 1, "script": "//"}
			).insert(set_name=ten)
		frappe.db.set_value("Client Script", ten, "enabled", 1)
		tat_script_cu.execute()
		self.assertEqual(frappe.db.get_value("Client Script", ten, "enabled"), 0)
		frappe.db.rollback()

	def test_chuyen_sang_app_chay_lai_khong_ghi_gi(self):
		truoc = frappe.db.get_value("Workspace", WORKSPACE, ["module", "modified"])
		chuyen_sang_app.chuyen()
		self.assertEqual(truoc, frappe.db.get_value("Workspace", WORKSPACE, ["module", "modified"]))

	def test_patch_va_hook_cai_dat(self):
		with open(frappe.get_app_path("miyano_erp", "patches.txt"), encoding="utf-8") as f:
			dong = [x.strip() for x in f]
		moc = dong.index("[post_model_sync]")
		dd = "miyano_erp.do_dung_van_phong."
		self.assertLess(dong.index(dd + "patches.v1_0.chuyen_sang_app"), moc)
		self.assertGreater(dong.index(dd + "patches.v1_0.tat_script_cu"), moc)
		self.assertGreater(dong.index(dd + "patches.v1_0.gieo_lan_dau"), moc)
		self.assertIn(dd + "setup.before_install", frappe.get_hooks("before_install", app_name="miyano_erp"))
		self.assertIn(dd + "setup.after_install", frappe.get_hooks("after_install", app_name="miyano_erp"))
