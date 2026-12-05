# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Cấu trúc Bếp ăn của module phải giống bản tạo tay trên site gốc.

`goc/doctypes.json` (6 DocType) và `goc/ban_ghi.json` (báo cáo, thẻ số, biểu đồ, web form, web page,
workspace) chép từ site gốc (KIT_04, 05/12/2026). So hai chỗ:

- file JSON trong module (đúng cái sẽ lên site mới) — không phụ thuộc site chạy test;
- bản đang có hiệu lực trên site chạy test (`frappe.get_meta`, bản ghi trong database).

Chỉ khác được các cột "ai giữ bản ghi": module (HR -> Bep An), custom, is_standard.
"""

import json
import os

import frappe
from frappe.tests.utils import FrappeTestCase

from miyano_erp.bep_an.patches.v1_0 import chuyen_sang_app

GOC = os.path.join(os.path.dirname(__file__), "goc")
MODULE = "Bep An"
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
# Trường do app khác thêm vào DocType của Frappe trên site gốc, không thuộc Bếp ăn: Web Form của
# Frappe 15.120 không còn cột thanh toán, site gốc có chúng nhờ app `payments` (accept_payment = 0).
NGOAI_PHAM_VI = {"Web Form": {"currency", "payment_button_label"}}
THU_MUC = {
	"Report": "report",
	"Number Card": "number_card",
	"Dashboard Chart": "dashboard_chart",
	"Web Form": "web_form",
	"Web Page": "web_page",
	"Workspace": "workspace",
}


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


def _trong_pham_vi(doctype, goc):
	return {k: v for k, v in goc.items() if k not in NGOAI_PHAM_VI.get(doctype, ())}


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
			# Quyền: so tập (vai trò, mức, chỉ của mình, từng quyền) — không phụ thuộc thứ tự dòng.
			quyen = (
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

			def bo(ds):
				return sorted(
					(
						p.get("role"),
						p.get("permlevel") or 0,
						p.get("if_owner") or 0,
						*(p.get(q) or 0 for q in quyen),
					)
					for p in ds
				)

			self.assertEqual(bo(goc["permissions"]), bo(meta.permissions), f"{ten}: quyền lệch site gốc")

	def test_file_ban_ghi_cua_module_nhu_site_goc(self):
		for doctype, ban_ghi in _doc("ban_ghi.json").items():
			for ten, goc in ban_ghi.items():
				that = _file_module(THU_MUC[doctype], ten)
				self.assertEqual(that.get("module"), MODULE, f"{doctype} {ten}")
				lech = _lech(_trong_pham_vi(doctype, goc), that)
				self.assertFalse(lech, f"{doctype} {ten}: file JSON lệch site gốc:\n" + "\n".join(lech))

	def test_ban_ghi_tren_site_nhu_site_goc(self):
		for doctype, ban_ghi in _doc("ban_ghi.json").items():
			for ten, goc in ban_ghi.items():
				self.assertTrue(frappe.db.exists(doctype, ten), f"Thiếu {doctype} {ten}")
				that = frappe.get_doc(doctype, ten).as_dict()
				self.assertEqual(that.get("module"), MODULE, f"{doctype} {ten}")
				lech = _lech(_trong_pham_vi(doctype, goc), that)
				self.assertFalse(lech, f"{doctype} {ten}: lệch site gốc:\n" + "\n".join(lech))

	def test_ban_ghi_chuan_cua_module(self):
		"""Báo cáo, thẻ số, biểu đồ, web form là bản ghi chuẩn: Frappe đồng bộ từ file khi migrate."""
		for doctype, gia_tri in (
			("Report", "Yes"),
			("Number Card", 1),
			("Dashboard Chart", 1),
			("Web Form", 1),
		):
			for ten in _doc("ban_ghi.json")[doctype]:
				self.assertEqual(
					frappe.db.get_value(doctype, ten, "is_standard"), gia_tri, f"{doctype} {ten}"
				)

	def test_patch_chuyen_du_moi_thu_cua_site_goc(self):
		"""Không bản ghi nào của site gốc bị bỏ sót trong patch chuyển sang app."""
		self.assertEqual(set(chuyen_sang_app.DOCTYPES), set(_doc("doctypes.json")))
		ban_ghi = _doc("ban_ghi.json")
		for doctype, hang in (
			("Report", chuyen_sang_app.REPORTS),
			("Number Card", chuyen_sang_app.NUMBER_CARDS),
			("Dashboard Chart", chuyen_sang_app.DASHBOARD_CHARTS),
			("Web Form", chuyen_sang_app.WEB_FORMS),
			("Web Page", chuyen_sang_app.WEB_PAGES),
			("Workspace", chuyen_sang_app.WORKSPACES),
		):
			self.assertEqual(set(hang), set(ban_ghi[doctype]), doctype)

	def test_chuyen_chay_lai_khong_ghi_gi(self):
		def dem():
			return [
				frappe.db.get_value(dt, {"module": MODULE}, "max(modified)")
				for dt in (
					"DocType",
					"Report",
					"Number Card",
					"Dashboard Chart",
					"Web Form",
					"Web Page",
					"Workspace",
				)
			]

		truoc = dem()
		chuyen_sang_app.chuyen()
		self.assertEqual(truoc, dem())
