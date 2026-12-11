# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Workspace của site chính: nội dung như bản xuất, quy tắc tạo / thay / không đụng, và mở được."""

import json
import os
import re
from unittest.mock import patch

import frappe
from frappe.desk.desktop import get_desktop_page
from frappe.modules.import_file import import_file_by_path
from frappe.tests.utils import FrappeTestCase

from miyano_erp.miyano_workspace import setup

LOAI = {
	"number_cards": "Number Card",
	"dashboard_charts": "Dashboard Chart",
	"dashboards": "Dashboard",
	"custom_html_blocks": "Custom HTML Block",
}


# Khối HTML mà "Home" và "Calendar" dùng nhưng do `miyano_hrm` gieo (spec mục 5.9 của repo miyano_hrm): site không
# cài `miyano_hrm` (CI của repo này) không có chúng.
KHOI_CUA_MIYANO_HRM = (
	"Attendance",
	"Biểu đồ chấm công của tôi",
	"Chưa chấm công hôm nay + nghỉ hôm nay + công tác tuần + sinh nhật tháng",
	"Phần dưới module nhân sự",
	"Lịch tháng dạng lưới",
)


def _ap_dung(row) -> bool:
	"""Workspace này có được gieo trên site đang test không (app của nó đã cài chưa)."""
	return not row.get("module") or bool(frappe.db.exists("Module Def", row["module"]))


class TestWorkspace(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.workspaces = setup.du_lieu("workspaces")
		cls.ap_dung = [w for w in cls.workspaces if _ap_dung(w)]

	def setUp(self):
		# FrappeTestCase chỉ hoàn lại database sau cả lớp: mỗi test tự hoàn lại phần mình sửa.
		frappe.db.savepoint("ws_test")
		self.addCleanup(frappe.clear_cache)
		self.addCleanup(frappe.db.rollback, save_point="ws_test")

	def test_du_lieu_dung_pham_vi(self):
		self.assertEqual(len(self.workspaces), 25)
		self.assertGreaterEqual(len(self.ap_dung), 21)  # site chỉ có erpnext
		for w in self.workspaces:
			self.assertEqual((w["public"], w.get("for_user")), (1, None), w["name"])
		# Không chép thông tin cá nhân (bộ lọc theo email một người) vào app.
		for ten in ("workspaces", *LOAI):
			van_ban = json.dumps(setup.du_lieu(ten), ensure_ascii=False)
			self.assertFalse(re.findall(r"[\w.+-]+@[\w-]+\.(?:com|vn|net|org)\b", van_ban), ten)

	def test_workspace_tren_site_nhu_site_chinh(self):
		for w in self.ap_dung:
			doc = frappe.get_doc("Workspace", w["name"])
			w = {**w, **{b: [r for r in w.get(b) or [] if setup.dong_song(b, r)] for b in setup.BANG_CON}}
			self.assertEqual(setup._dau_van_tay(doc.as_dict()), setup._dau_van_tay(w), w["name"])
			for k in ("title", "label", "icon", "parent_page", "is_hidden", "public", "sequence_id"):
				self.assertEqual(doc.get(k) or None, w.get(k) or None, f"{w['name']}.{k}")
			# Đủ từng dòng của mọi bảng con, kể cả các cột không nằm trong dấu vân tay; trừ dòng trỏ tới
			# DocType / Report / Page site không có (frappe, erpnext v16 bỏ, app chưa cài).
			for bang in setup.BANG_CON:
				goc = [r for r in w.get(bang) or [] if setup.dong_song(bang, r)]
				self.assertEqual(len(doc.get(bang)), len(goc), f"{w['name']}.{bang}")
				for dong, dong_goc in zip(doc.get(bang), goc, strict=True):
					for k, v in dong_goc.items():
						if k != "report_ref_doctype":
							self.assertEqual(dong.get(k) or None, v or None, f"{w['name']}.{bang}.{k}")
			vai_tro = {r["role"] for r in w.get("roles") or [] if frappe.db.exists("Role", r["role"])}
			self.assertEqual({r.role for r in doc.roles}, vai_tro, w["name"])

	def test_thu_workspace_hien_thi_da_co_du(self):
		"""Thẻ số, biểu đồ, khối HTML mà workspace đã gieo trỏ tới đều tồn tại và giống bản xuất."""
		for w in self.ap_dung:
			for bang, cot, doctype in (
				("number_cards", "number_card_name", "Number Card"),
				("charts", "chart_name", "Dashboard Chart"),
				("custom_blocks", "custom_block_name", "Custom HTML Block"),
			):
				for r in w.get(bang) or []:
					if r[cot] in KHOI_CUA_MIYANO_HRM and "miyano_hrm" not in frappe.get_installed_apps():
						continue
					self.assertTrue(frappe.db.exists(doctype, r[cot]), f"{w['name']}: {doctype} {r[cot]}")
		for ten, doctype in LOAI.items():
			for row in setup.du_lieu(ten):
				if ten in ("number_cards", "dashboard_charts") and not setup._nguon_co_san(row):
					continue
				if not frappe.db.exists(doctype, row["name"]):
					self.assertEqual(ten, "dashboards", row["name"])  # bảng điều khiển chờ đủ biểu đồ
					continue
				doc = frappe.get_doc(doctype, row["name"])
				for k, v in row.items():
					if k in ("name", "module", "roles", "charts", "cards"):
						continue
					co = doc.get(k)
					if isinstance(v, list):  # bảng con (trục Y của biểu đồ)
						co = [{c: d.get(c) for c in dong} for d, dong in zip(co, v, strict=True)]
					self.assertEqual(co or None, v or None, f"{doctype} {row['name']}.{k}")

	def test_gieo_lai_khong_doi_gi(self):
		dem = lambda: [frappe.db.count(d) for d in ("Workspace", *LOAI.values(), "Workspace Link")]  # noqa: E731
		truoc = dem()
		ket_qua = setup.gieo()
		self.assertFalse(any(ket_qua.values()), ket_qua)
		self.assertEqual(dem(), truoc)

	def test_workspace_nguoi_dung_da_chinh_khong_bi_thay(self):
		doc = frappe.get_doc("Workspace", "Buying")
		doc.content = json.dumps([{"id": "x", "type": "header", "data": {"text": "Đã chỉnh", "col": 12}}])
		doc.set("number_cards", [])
		doc.flags.ignore_validate = True
		doc.save(ignore_permissions=True)
		self.assertFalse(setup.con_la_ban_goc("Buying"))
		self.assertEqual(setup.gieo_workspace(), {"workspaces_tao": [], "workspaces_thay": []})
		con_lai = json.loads(frappe.db.get_value("Workspace", "Buying", "content"))
		self.assertEqual(con_lai[0]["data"]["text"], "Đã chỉnh")

	def test_workspace_con_la_ban_goc_cua_app_thi_duoc_thay(self):
		"""Như site vừa cài erpnext: database mang đúng nội dung file JSON của erpnext."""
		goc = setup.ban_goc_cua_app("Buying", "Buying")
		self.assertTrue(goc)
		self.assertNotEqual(setup._dau_van_tay(goc), setup._dau_van_tay(self._du_lieu("Buying")))
		doc = frappe.get_doc("Workspace", "Buying")
		doc.content = goc["content"]
		for bang in setup.BANG_CON:
			doc.set(bang, [{k: v for k, v in r.items() if k != "name"} for r in goc.get(bang) or []])
		doc.flags.ignore_validate = doc.flags.ignore_links = True
		doc.save(ignore_permissions=True)
		self.assertTrue(setup.con_la_ban_goc("Buying"))
		self.assertEqual(setup.gieo_workspace(), {"workspaces_tao": [], "workspaces_thay": ["Buying"]})
		sau = frappe.get_doc("Workspace", "Buying").as_dict()
		self.assertEqual(setup._dau_van_tay(sau), setup._dau_van_tay(self._du_lieu("Buying")))
		self.assertFalse(setup.con_la_ban_goc("Buying"))

	def test_workspace_va_the_so_con_thieu_duoc_tao_lai(self):
		frappe.delete_doc("Workspace", "Quản trị Kho", force=True)
		frappe.delete_doc("Number Card", "Kho: Giá trị tồn kho", force=True)
		frappe.delete_doc("Custom HTML Block", "Block báo cáo công việc", force=True)
		ket_qua = setup.gieo()
		self.assertEqual(ket_qua["workspaces_tao"], ["Quản trị Kho"])
		self.assertEqual(ket_qua["number_cards"], ["Kho: Giá trị tồn kho"])
		self.assertEqual(ket_qua["custom_html_blocks"], ["Block báo cáo công việc"])
		self.assertEqual(ket_qua["workspaces_thay"], [])

	def test_workspace_tao_tay_da_co_khong_bi_ghi_de(self):
		"""Workspace không thuộc app nào (không có bản gốc để so) thì chỉ tạo khi thiếu."""
		frappe.db.set_value("Workspace", "Quản trị Kho", "content", "[]")
		self.assertFalse(setup.con_la_ban_goc("Quản trị Kho"))
		setup.gieo_workspace()
		self.assertEqual(frappe.db.get_value("Workspace", "Quản trị Kho", "content"), "[]")

	def test_bo_qua_khi_app_hoac_nguon_chua_co(self):
		self.assertTrue(setup._nguon_co_san({"document_type": "Sales Order"}))
		self.assertFalse(setup._nguon_co_san({"document_type": "DocType Không Có"}))
		self.assertFalse(setup._nguon_co_san({"report_name": "Báo cáo không có"}))
		self.assertIsNone(setup.ban_goc_cua_app("Quản trị Kho", "Stock"))
		self.assertIsNone(setup.ban_goc_cua_app("Buying", "Module Không Có"))
		for w in self.workspaces:
			if not _ap_dung(w):
				self.assertFalse(frappe.db.exists("Workspace", w["name"]), w["name"])

	def test_khong_con_dong_tro_toi_thu_site_khong_co(self):
		"""v16 bỏ Lead Source, Blog Post, BOM Stock Report…: workspace đã gieo không còn dòng trỏ tới chúng."""
		for w in self.ap_dung:
			doc = frappe.get_doc("Workspace", w["name"])
			for bang in ("links", "shortcuts", "quick_lists"):
				chet = [setup._dich_cua(bang, d) for d in doc.get(bang) if not setup.dong_song(bang, d)]
				self.assertFalse(chet, f"{w['name']}.{bang}")

	def test_go_dong_app_gieo_khi_dich_mat_giu_dong_nguoi_dung_them(self):
		"""Site đã có workspace (nâng v15 lên v16): dòng app gieo mà đích mất thì gỡ, dòng tự thêm thì giữ."""
		w = next(w for w in self.ap_dung if w["name"] == "Buying")
		mat = next(
			r["link_to"] for r in w["links"] if r.get("type") == "Link" and r["link_type"] == "DocType"
		)
		doc = frappe.get_doc("Workspace", "Buying")
		doc.append("links", {"type": "Link", "label": "Tự thêm", "link_type": "DocType", "link_to": "ToDo"})
		doc.flags.ignore_validate = True
		doc.save(ignore_permissions=True)
		truoc = len(doc.links)
		so_dong_mat = len([d for d in doc.links if d.link_to == mat])
		self.assertTrue(so_dong_mat)

		that = setup._dich_co
		with patch.object(
			setup, "_dich_co", side_effect=lambda loai, ten: ten not in (mat, "ToDo") and that(loai, ten)
		):
			self.assertIn(
				"Buying", setup.bo_link_chet()
			)  # workspace khác cũng trỏ tới `mat` thì cũng được sửa
			self.assertEqual(setup.bo_link_chet(), [])  # chạy lại không làm gì
		doc.reload()
		self.assertEqual(len(doc.links), truoc - so_dong_mat)
		self.assertFalse([d for d in doc.links if d.link_to == mat])
		self.assertTrue([d for d in doc.links if d.link_to == "ToDo"])  # không do app gieo: giữ

	def test_moi_workspace_da_gieo_mo_duoc(self):
		for w in self.ap_dung:
			trang = get_desktop_page(json.dumps({"name": w["name"], "title": w["title"], "public": 1}))
			self.assertIn("cards", trang, w["name"])
			# Một dòng trỏ tới DocType không có làm `get_links` trả rỗng cả phần liên kết (v16).
			if any(
				r.get("type") == "Link" and not r.get("country") and setup.dong_song("links", r)
				for r in w.get("links") or []
			):
				self.assertTrue(trang["cards"]["items"], w["name"])

	def test_selling_hien_ban_hang_khong_gieo(self):
		"""Site chính: "Selling" đang hiện, "Bán hàng" (bản erpnext đã sửa) ẩn; Support ẩn."""
		ten = {w["name"]: w for w in self.workspaces}
		self.assertEqual(ten["Selling"]["is_hidden"], 0)
		self.assertEqual(ten["Support"]["is_hidden"], 1)
		self.assertNotIn("Bán hàng", ten)
		for bo in setup.WORKSPACE_BO:
			self.assertNotIn(bo, ten)

	def test_xoa_lai_workspace_thua_khi_migrate_tao_lai(self):
		"""Mỗi lần migrate, erpnext gốc nhập lại "ERPNext Settings" (chưa có trong database)."""
		tep = frappe.get_app_path(
			"erpnext", "setup", "workspace", "erpnext_settings", "erpnext_settings.json"
		)
		if not os.path.isfile(tep):
			self.skipTest("erpnext đang cài không có workspace ERPNext Settings")
		import_file_by_path(tep, force=True)
		self.assertTrue(frappe.db.exists("Workspace", "ERPNext Settings"))
		self.assertIn("ERPNext Settings", setup.gieo()["workspaces_xoa"])
		self.assertFalse(frappe.db.exists("Workspace", "ERPNext Settings"))
		self.assertTrue(frappe.db.exists("Workspace", "Selling"))
		# Không đụng tệp của app erpnext.
		self.assertTrue(os.path.isfile(tep))

	def test_khong_xoa_ngoai_luc_cai_hay_migrate(self):
		"""Ngoài cài / migrate / test, xoá workspace công khai ở chế độ developer sẽ xoá cả thư mục
		workspace trong app erpnext: `bo_workspace_thua` khi đó không làm gì."""
		co_cu = frappe.flags.in_test
		frappe.flags.in_test = False
		try:
			self.assertEqual(setup.bo_workspace_thua(), [])
		finally:
			frappe.flags.in_test = co_cu

	def _du_lieu(self, ten):
		return next(w for w in self.workspaces if w["name"] == ten)
