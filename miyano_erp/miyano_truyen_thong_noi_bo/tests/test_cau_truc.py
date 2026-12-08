# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Cấu trúc Truyền thông nội bộ của module phải giống bản tạo tay trên site gốc.

`goc/doctypes.json` (8 DocType), `goc/ban_ghi.json` (thẻ số, biểu đồ, web page, workspace) và
`goc/custom_html_block.json` chép từ site gốc (KIT_04 V1.2, 07/12/2026). So hai chỗ:

- file JSON trong module (đúng cái sẽ lên site mới) — không phụ thuộc site chạy test;
- bản đang có hiệu lực trên site chạy test (`frappe.get_meta`, bản ghi trong database).

Chỉ khác được các cột "ai giữ bản ghi": module ("Truyền thông nội bộ" -> "Miyano Truyen Thong Noi Bo"),
custom, is_standard.
"""

import json
import os

import frappe
from frappe.tests.utils import FrappeTestCase

from miyano_erp.miyano_truyen_thong_noi_bo.patches.v1_0 import chuyen_sang_app

GOC = os.path.join(os.path.dirname(__file__), "goc")
MODULE = "Miyano Truyen Thong Noi Bo"
# Cột của bản ghi, không phải nội dung: không so.
BO_QUA = {
	"name",
	"owner",
	"creation",
	"modified",
	"modified_by",
	"docstatus",
	"doctype",
	"idx",
	"parent",
	"parentfield",
	"parenttype",
	"module",
	"custom",
	"is_standard",
	"last_synced_on",
	"migration_hash",
}
THU_MUC = {
	"Number Card": "number_card",
	"Dashboard Chart": "dashboard_chart",
	"Web Page": "web_page",
	"Workspace": "workspace",
}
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
	"import",
	"print",
	"email",
	"share",
	"select",
)


def _doc(ten):
	with open(os.path.join(GOC, ten), encoding="utf-8") as f:
		return json.load(f)


def _chuan(v):
	"""0 / "" / None / [] là một (Frappe bỏ giá trị mặc định khi xuất JSON)."""
	if v in (None, "", 0, 0.0, [], "0"):
		return None
	if isinstance(v, float) and v.is_integer():
		return int(v)
	return str(v) if not isinstance(v, int | list | dict) else v


def _lech(goc, that, duong=""):
	"""Các chỗ `that` khác `goc`, chỉ xét khoá có trong `goc` (bản xuất bỏ giá trị mặc định)."""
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
				out += _lech(a, b if isinstance(b, dict) else dict(b), f"{duong}{k}[{i}].")
		elif _chuan(v) != _chuan(w):
			out.append(f"{duong}{k}: gốc={str(v)[:80]!r} đây={str(w)[:80]!r}")
	return out


def _bo_quyen(ds):
	"""Tập (vai trò, mức, chỉ của mình, từng quyền): không phụ thuộc thứ tự dòng."""
	return sorted(
		(p.get("role"), p.get("permlevel") or 0, p.get("if_owner") or 0, *(p.get(q) or 0 for q in QUYEN))
		for p in ds
	)


def _file_module(thu_muc, ten):
	p = os.path.join(frappe.get_module_path(MODULE), thu_muc, frappe.scrub(ten), frappe.scrub(ten) + ".json")
	with open(p, encoding="utf-8") as f:
		return json.load(f)


class TestCauTruc(FrappeTestCase):
	def test_file_doctype_cua_module_nhu_site_goc(self):
		for ten, goc in _doc("doctypes.json").items():
			that = _file_module("doctype", ten)
			self.assertEqual((that["module"], that.get("custom") or 0), (MODULE, 0), ten)
			self.assertEqual(
				[f["fieldname"] for f in goc["fields"]], [f["fieldname"] for f in that["fields"]], ten
			)
			lech = _lech(goc, that)
			self.assertFalse(lech, f"{ten}: file JSON lệch site gốc:\n" + "\n".join(lech))

	def test_doctype_tren_site_nhu_site_goc(self):
		for ten, goc in _doc("doctypes.json").items():
			meta = frappe.get_meta(ten)
			self.assertEqual((meta.module, meta.custom or 0), (MODULE, 0), ten)
			self.assertEqual(
				[f["fieldname"] for f in goc["fields"]],
				[f.fieldname for f in meta.fields],
				f"{ten}: danh sách / thứ tự trường lệch site gốc",
			)
			that = meta.as_dict()
			lech = _lech({k: v for k, v in goc.items() if k != "permissions"}, that)
			self.assertFalse(lech, f"{ten}: lệch site gốc:\n" + "\n".join(lech))
			self.assertEqual(
				_bo_quyen(goc.get("permissions") or []),
				_bo_quyen(meta.permissions),
				f"{ten}: quyền lệch site gốc",
			)

	def test_file_ban_ghi_cua_module_nhu_site_goc(self):
		for doctype, ban_ghi in _doc("ban_ghi.json").items():
			for ten, goc in ban_ghi.items():
				that = _file_module(THU_MUC[doctype], ten)
				self.assertEqual(that.get("module"), MODULE, f"{doctype} {ten}")
				lech = _lech(goc, that)
				self.assertFalse(lech, f"{doctype} {ten}: file JSON lệch site gốc:\n" + "\n".join(lech))

	def test_ban_ghi_tren_site_nhu_site_goc(self):
		for doctype, ban_ghi in _doc("ban_ghi.json").items():
			for ten, goc in ban_ghi.items():
				self.assertTrue(frappe.db.exists(doctype, ten), f"Thiếu {doctype} {ten}")
				that = frappe.get_doc(doctype, ten).as_dict()
				self.assertEqual(that.get("module"), MODULE, f"{doctype} {ten}")
				lech = _lech(goc, that)
				self.assertFalse(lech, f"{doctype} {ten}: lệch site gốc:\n" + "\n".join(lech))

	def test_ban_ghi_chuan_cua_module(self):
		"""Thẻ số, biểu đồ là bản ghi chuẩn: Frappe đồng bộ từ file khi migrate."""
		ban_ghi = _doc("ban_ghi.json")
		for doctype in ("Number Card", "Dashboard Chart"):
			for ten in ban_ghi[doctype]:
				self.assertEqual(frappe.db.get_value(doctype, ten, "is_standard"), 1, f"{doctype} {ten}")

	def test_khoi_html_nhu_site_goc(self):
		"""Khối HTML không đồng bộ theo module: module gieo từ `du_lieu/custom_html_block.json`."""
		with open(
			os.path.join(frappe.get_module_path(MODULE), "du_lieu", "custom_html_block.json"),
			encoding="utf-8",
		) as f:
			gieo = {b["name"]: b for b in json.load(f)}
		for goc in _doc("custom_html_block.json"):
			ten = goc["name"]
			vai_tro = sorted(r["role"] for r in goc.get("roles") or [])
			self.assertIn(ten, gieo)
			self.assertEqual(sorted(gieo[ten]["roles"]), vai_tro, ten)
			self.assertFalse(_lech(goc, {**gieo[ten], "roles": goc.get("roles")}), ten)
			self.assertTrue(frappe.db.exists("Custom HTML Block", ten), f"Thiếu Custom HTML Block {ten}")
			that = frappe.get_doc("Custom HTML Block", ten).as_dict()
			self.assertEqual(sorted(r.role for r in that.roles), vai_tro, ten)
			lech = _lech({k: v for k, v in goc.items() if k != "roles"}, that)
			self.assertFalse(lech, f"Custom HTML Block {ten}: lệch site gốc:\n" + "\n".join(lech))

	def test_ban_dich_nhu_site_goc(self):
		"""5 bản ghi Translation (tên DocType) của site gốc có trên site và có hiệu lực."""
		from miyano_erp.miyano_truyen_thong_noi_bo import setup

		with open(
			os.path.join(frappe.get_module_path(MODULE), "du_lieu", "translation.json"), encoding="utf-8"
		) as f:
			ban_dich = json.load(f)
		self.assertEqual(len(ban_dich), 5)
		self.assertIn("Internal Announcement", {r["source_text"] for r in ban_dich})
		for r in ban_dich:
			that = frappe.db.get_value(
				"Translation",
				{"language": r["language"], "source_text": r["source_text"], "context": ["is", "not set"]},
				"translated_text",
			)
			self.assertEqual(that, r["translated_text"], r["source_text"])
			self.assertEqual(frappe._(r["source_text"], lang=r["language"]), r["translated_text"])
		# Gieo lại không ghi đè bản người dùng đã sửa.
		ten = frappe.db.get_value("Translation", {"source_text": ban_dich[0]["source_text"]})
		frappe.db.set_value("Translation", ten, "translated_text", "đã sửa trên site")
		setup.gieo_ban_dich()
		self.assertEqual(frappe.db.get_value("Translation", ten, "translated_text"), "đã sửa trên site")
		self.assertEqual(frappe.db.count("Translation", {"source_text": ban_dich[0]["source_text"]}), 1)
		frappe.db.rollback()

	def test_patch_chuyen_du_moi_thu_cua_site_goc(self):
		"""Không bản ghi nào của site gốc bị bỏ sót trong patch chuyển sang app."""
		self.assertEqual(set(chuyen_sang_app.DOCTYPES), set(_doc("doctypes.json")))
		ban_ghi = _doc("ban_ghi.json")
		for doctype, hang in (
			("Number Card", chuyen_sang_app.NUMBER_CARDS),
			("Dashboard Chart", chuyen_sang_app.DASHBOARD_CHARTS),
			("Web Page", chuyen_sang_app.WEB_PAGES),
			("Workspace", chuyen_sang_app.WORKSPACES),
		):
			self.assertEqual(set(hang), set(ban_ghi[doctype]), doctype)
		self.assertEqual([m["name"] for m in _doc("module_def.json")], [chuyen_sang_app.MODULE_CU])

	def test_chuyen_chay_lai_khong_ghi_gi(self):
		def dem():
			return [
				frappe.db.get_value(dt, {"module": MODULE}, "max(modified)")
				for dt in ("DocType", "Number Card", "Dashboard Chart", "Web Page", "Workspace")
			]

		truoc = dem()
		chuyen_sang_app.chuyen()
		self.assertEqual(truoc, dem())
