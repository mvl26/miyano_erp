# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Workspace của site chính: nội dung như bản xuất, quy tắc tạo / thay / không đụng, và mở được."""

import json
import re

import frappe
from frappe.desk.desktop import get_desktop_page
from frappe.tests.utils import FrappeTestCase

from miyano_erp.miyano_workspace import setup

LOAI = {
	"number_cards": "Number Card",
	"dashboard_charts": "Dashboard Chart",
	"dashboards": "Dashboard",
	"custom_html_blocks": "Custom HTML Block",
}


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
		self.assertEqual(len(self.workspaces), 35)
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
			self.assertEqual(setup._dau_van_tay(doc.as_dict()), setup._dau_van_tay(w), w["name"])
			for k in ("title", "label", "icon", "parent_page", "is_hidden", "public", "sequence_id"):
				self.assertEqual(doc.get(k) or None, w.get(k) or None, f"{w['name']}.{k}")
			# Đủ từng dòng của mọi bảng con, kể cả các cột không nằm trong dấu vân tay.
			for bang in setup.BANG_CON:
				goc = w.get(bang) or []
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

	def test_moi_workspace_da_gieo_mo_duoc(self):
		for w in self.ap_dung:
			trang = get_desktop_page(json.dumps({"name": w["name"], "title": w["title"], "public": 1}))
			self.assertIn("cards", trang, w["name"])

	def _du_lieu(self, ten):
		return next(w for w in self.workspaces if w["name"] == ten)
