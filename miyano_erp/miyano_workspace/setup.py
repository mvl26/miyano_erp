# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Workspace của site chính và những thứ chúng hiển thị (thẻ số, biểu đồ, bảng điều khiển, khối HTML).

`du_lieu/*.json` chép từ bản xuất site chính ngày 04/12/2026. Có hai loại workspace:

- workspace CHUẨN của erpnext / frappe / hrms / helpdesk đã được chỉnh trên site chính (Buying,
  Selling, Stock, HR…): site cài mới đang mang bản gốc của app đó;
- workspace tạo tay (Quản trị Kho, Tổng quan, Calendar, Công việc của tôi…).

Quy tắc gieo, chạy ở lúc cài và mọi lần migrate:

- workspace chưa có trên site → tạo;
- workspace đang ĐÚNG là bản gốc của app (nội dung trong database trùng file JSON của app đó, tức
  chưa ai chỉnh) → thay bằng bản site chính;
- workspace đã khác bản gốc (site chính, hoặc người dùng đã chỉnh) → KHÔNG đụng tới;
- workspace thuộc module của app chưa cài (hrms, helpdesk, education, raven) → bỏ qua, lần migrate
  sau khi cài app đó sẽ gieo.

Thẻ số, biểu đồ, bảng điều khiển, khối HTML: chỉ tạo cái còn thiếu; cái nào đọc DocType / báo cáo
chưa có trên site thì bỏ qua cho tới khi có.

Vai trò trên workspace chép theo site chính (bỏ vai trò chưa có trên site). Khi bật RBAC, module
Access đặt lại vai trò workspace theo ma trận phân quyền.
"""

import json
import os

import frappe

MODULE = "Miyano Workspace"
BANG_CON = ("links", "shortcuts", "charts", "number_cards", "custom_blocks", "quick_lists")
# Các cột xác định một dòng của từng bảng con khi so workspace với bản gốc của app.
COT_SO_SANH = {
	# Không tính `link_type`: dòng "Card Break" để trống trong file JSON nhưng database điền mặc định.
	"links": ("type", "label", "link_to"),
	"shortcuts": ("label", "type", "link_to", "url"),
	"charts": ("chart_name",),
	"number_cards": ("number_card_name",),
	"custom_blocks": ("custom_block_name",),
	"quick_lists": ("document_type", "label"),
}
TRUONG_CO_THE_TRONG = ("parent_page", "icon", "indicator_color", "restrict_to_domain")


def du_lieu(ten) -> list:
	with open(os.path.join(os.path.dirname(__file__), "du_lieu", ten + ".json"), encoding="utf-8") as f:
		return json.load(f)


def _module(ten):
	for m in (ten, MODULE, "Miyano ERP"):
		if m and frappe.db.exists("Module Def", m):
			return m
	return "Core"


def after_install():
	gieo()


def after_migrate():
	gieo()


def gieo() -> dict:
	"""Trả về tên những gì vừa tạo / thay, theo loại."""
	# Ở chế độ developer, lưu workspace công khai ngoài lúc cài / migrate sẽ ghi file JSON vào thư mục
	# app (kể cả app erpnext). Cờ này chặn việc đó, như chính Frappe làm lúc migrate.
	co_cu = frappe.flags.in_migrate
	frappe.flags.in_migrate = True
	try:
		ket_qua = {
			"custom_html_blocks": gieo_khoi_html(),
			"number_cards": gieo_the_so(),
			"dashboard_charts": gieo_bieu_do(),
			"dashboards": gieo_bang_dieu_khien(),
		}
		ket_qua.update(gieo_workspace())
	finally:
		frappe.flags.in_migrate = co_cu
	if any(ket_qua.values()):
		frappe.clear_cache()
	return ket_qua


# ---------------------------------------------------------------- thứ workspace hiển thị


def _tao(doctype, row, **them):
	doc = frappe.get_doc({"doctype": doctype, **{k: v for k, v in row.items() if k != "name"}, **them})
	doc.flags.ignore_validate = True
	doc.flags.ignore_links = True
	doc.flags.ignore_mandatory = True
	doc.insert(ignore_permissions=True, set_name=row["name"])
	return row["name"]


def _vai_tro(rows):
	return [{"role": r["role"]} for r in rows or [] if frappe.db.exists("Role", r["role"])]


def _nguon_co_san(row) -> bool:
	"""DocType và báo cáo mà thẻ số / biểu đồ đọc đã có trên site chưa."""
	for doctype in (row.get("document_type"), row.get("parent_document_type")):
		if doctype and not frappe.db.exists("DocType", doctype):
			return False
	return not row.get("report_name") or bool(frappe.db.exists("Report", row["report_name"]))


def gieo_khoi_html() -> list:
	da_tao = []
	for row in du_lieu("custom_html_blocks"):
		if not frappe.db.exists("Custom HTML Block", row["name"]):
			da_tao.append(_tao("Custom HTML Block", row, roles=_vai_tro(row.get("roles"))))
	return da_tao


def gieo_the_so() -> list:
	da_tao = []
	for row in du_lieu("number_cards"):
		if not frappe.db.exists("Number Card", row["name"]) and _nguon_co_san(row):
			da_tao.append(_tao("Number Card", row, module=_module(row.get("module"))))
	return da_tao


def gieo_bieu_do() -> list:
	da_tao = []
	for row in du_lieu("dashboard_charts"):
		if not frappe.db.exists("Dashboard Chart", row["name"]) and _nguon_co_san(row):
			da_tao.append(
				_tao(
					"Dashboard Chart",
					row,
					module=_module(row.get("module")),
					roles=_vai_tro(row.get("roles")),
				)
			)
	return da_tao


def gieo_bang_dieu_khien() -> list:
	"""Bảng điều khiển chỉ được tạo khi đủ mọi biểu đồ và thẻ số của nó."""
	da_tao = []
	for row in du_lieu("dashboards"):
		if frappe.db.exists("Dashboard", row["name"]):
			continue
		du = all(frappe.db.exists("Dashboard Chart", r["chart"]) for r in row.get("charts") or [])
		du = du and all(frappe.db.exists("Number Card", r["card"]) for r in row.get("cards") or [])
		if du:
			da_tao.append(_tao("Dashboard", row, module=_module(row.get("module"))))
	return da_tao


# ---------------------------------------------------------------- workspace


def _dau_van_tay(ws: dict) -> dict:
	"""Phần nội dung của workspace dùng để so với bản gốc của app (không tính vai trò)."""
	dau = {"content": json.loads(ws.get("content") or "[]")}
	for bang, cot in COT_SO_SANH.items():
		dau[bang] = sorted(tuple(str(r.get(c) or "") for c in cot) for r in ws.get(bang) or [])
	return dau


def ban_goc_cua_app(ten, module):
	"""File JSON workspace của app sở hữu module đó; None nếu app không mang workspace này."""
	if not module or not frappe.db.exists("Module Def", module):
		return None
	try:
		thu_muc = frappe.get_module_path(module, "workspace", frappe.scrub(ten))
	except Exception:
		return None
	duong_dan = os.path.join(thu_muc, frappe.scrub(ten) + ".json")
	if not os.path.exists(duong_dan):
		return None
	with open(duong_dan, encoding="utf-8") as f:
		return json.load(f)


def con_la_ban_goc(ten) -> bool:
	"""Workspace trên site còn đúng là bản app cài ra, chưa ai chỉnh."""
	doc = frappe.get_doc("Workspace", ten)
	goc = ban_goc_cua_app(ten, doc.module)
	return bool(goc) and _dau_van_tay(doc.as_dict()) == _dau_van_tay(goc)


def _ghi(row, doc=None):
	# Dữ liệu không ghi giá trị trống: khi thay bản gốc phải xoá cả những gì bản gốc có mà site chính không có
	# (ví dụ `parent_page` của các workspace hrms).
	gia_tri = dict.fromkeys(TRUONG_CO_THE_TRONG)
	gia_tri.update({k: v for k, v in row.items() if k not in ("name", "roles", "module", *BANG_CON)})
	gia_tri["module"] = row.get("module") if frappe.db.exists("Module Def", row.get("module")) else None
	gia_tri["for_user"] = ""
	if doc is None:
		doc = frappe.new_doc("Workspace")
	doc.update(gia_tri)
	for bang in BANG_CON:
		doc.set(bang, row.get(bang) or [])
	doc.set("roles", _vai_tro(row.get("roles")))
	doc.flags.ignore_validate = True
	doc.flags.ignore_links = True
	doc.flags.ignore_mandatory = True
	if doc.is_new():
		doc.insert(ignore_permissions=True, set_name=row["name"])
	else:
		doc.save(ignore_permissions=True)


def gieo_workspace() -> dict:
	tao, thay = [], []
	for row in du_lieu("workspaces"):
		ten = row["name"]
		if row.get("module") and not frappe.db.exists("Module Def", row["module"]):
			continue  # app của workspace này chưa cài
		if not frappe.db.exists("Workspace", ten):
			_ghi(row)
			tao.append(ten)
		elif con_la_ban_goc(ten):
			_ghi(row, frappe.get_doc("Workspace", ten))
			thay.append(ten)
	return {"workspaces_tao": tao, "workspaces_thay": thay}
