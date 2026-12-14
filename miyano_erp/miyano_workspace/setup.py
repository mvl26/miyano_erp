# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Workspace của site chính và những thứ chúng hiển thị (thẻ số, biểu đồ, bảng điều khiển, khối HTML).

`du_lieu/*.json` chép từ bản xuất site chính ngày 04/12/2026. Có hai loại workspace:

- workspace CHUẨN của erpnext / frappe / hrms / helpdesk đã được chỉnh trên site chính (Buying,
  Selling, Stock, HR…): site cài mới đang mang bản gốc của app đó;
- workspace tạo tay (Quản trị Kho, Tổng quan, Calendar, Công việc của tôi…).

Workspace nhân sự (HR, Employee Lifecycle, Expense Claims, Leaves, Performance, Recruitment, Shift &
Attendance, Payroll, Salary Payout, Tax & Benefits, Tổng quan) và sáu khối HTML của chúng do `miyano_hrm` gieo
(`miyano_hrm.miyano_hrm.hr_workspaces`, spec mục 5.9), không còn ở `du_lieu/` của app này. "Home" và "Calendar"
vẫn ở đây và dùng các khối đó.

Quy tắc gieo, chạy ở lúc cài và mọi lần migrate:

- workspace chưa có trên site → tạo;
- workspace đang ĐÚNG là bản gốc của app (nội dung trong database trùng file JSON của app đó, tức
  chưa ai chỉnh) → thay bằng bản site chính;
- workspace đã khác bản gốc (site chính, hoặc người dùng đã chỉnh) → KHÔNG đụng tới;
- workspace thuộc module của app chưa cài (hrms, helpdesk, education, raven) → bỏ qua, lần migrate
  sau khi cài app đó sẽ gieo.

Thẻ số, biểu đồ, bảng điều khiển, khối HTML: chỉ tạo cái còn thiếu; cái nào đọc DocType / báo cáo
chưa có trên site thì bỏ qua cho tới khi có.

Liên kết, lối tắt, danh sách nhanh trỏ tới DocType / Report / Page mà site không có (frappe, erpnext v16
bỏ Lead Source, Newsletter, Blog Post, BOM Stock Report, trang user-profile…; app education chưa cài):
không gieo, và gỡ khỏi workspace đã có trên site (`bo_link_chet`), chỉ gỡ dòng do app gieo. Bản xuất site
chính là v15, nơi các đích đó còn, nên dữ liệu giữ nguyên các dòng này. Trên v16, Administrator mở
workspace còn dòng trỏ tới DocType không có thì mất cả phần liên kết (`get_links` gặp
DoesNotExistError, trả danh sách rỗng).

Workspace chuẩn của erpnext mà site chính KHÔNG có ("ERPNext Settings", "ERPNext Integrations" — bản
erpnext đã sửa bỏ tệp của chúng): erpnext gốc tạo lại ở mỗi lần migrate, nên xoá lại mỗi lần
(`bo_workspace_thua`). Riêng "Selling" thì site chính CÓ và đang hiện ("Bán hàng" của bản đã sửa
đang ẩn), nên được gieo như các workspace chuẩn khác.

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
# Workspace chuẩn của erpnext không có trên site chính (bản xuất 04/12/2026): xoá sau mỗi lần migrate.
WORKSPACE_BO = ("ERPNext Settings", "ERPNext Integrations")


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
		ket_qua["workspaces_bo_link_chet"] = bo_link_chet()
		ket_qua["workspaces_xoa"] = bo_workspace_thua()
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


# Loại đích của dòng bảng con -> DocType chứa đích đó. Loại khác (URL, Dashboard, Workspace…) giữ nguyên.
LOAI_DICH = {"doctype": "DocType", "report": "Report", "page": "Page"}


def _dich_co(loai, ten) -> bool:
	doctype = LOAI_DICH.get((loai or "").lower())
	return not doctype or not ten or bool(frappe.db.exists(doctype, ten))


def _dich_cua(bang, dong) -> tuple | None:
	"""(loại, tên) của đích một dòng bảng con, None nếu dòng không trỏ tới DocType / Report / Page."""
	if bang == "links":
		return (dong.get("link_type"), dong.get("link_to")) if dong.get("type") == "Link" else None
	if bang == "shortcuts":
		return dong.get("type"), dong.get("link_to")
	if bang == "quick_lists":
		return "DocType", dong.get("document_type")
	return None


def dong_song(bang, dong) -> bool:
	"""Dòng bảng con không trỏ tới DocType / Report / Page mà site không có."""
	dich = _dich_cua(bang, dong)
	return dich is None or _dich_co(*dich)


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
		doc.set(bang, [r for r in row.get(bang) or [] if dong_song(bang, r)])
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


def bo_link_chet() -> list:
	"""Gỡ khỏi workspace đã có trên site các dòng do app gieo mà đích không còn trên site.

	Chỉ gỡ dòng có đích (loại, tên) nằm trong `du_lieu/workspaces.json` của chính workspace đó: dòng
	người dùng tự thêm thì không đụng. Trả về tên các workspace đã sửa; chạy lại không làm gì.
	"""
	da_sua = []
	for row in du_lieu("workspaces"):
		if not frappe.db.exists("Workspace", row["name"]):
			continue
		cua_app = {
			bang: {_dich_cua(bang, r) for r in row.get(bang) or [] if not dong_song(bang, r)}
			for bang in ("links", "shortcuts", "quick_lists")
		}
		if not any(cua_app.values()):
			continue
		doc = frappe.get_doc("Workspace", row["name"])
		sua = False
		for bang, chet in cua_app.items():
			giu = [d for d in doc.get(bang) if _dich_cua(bang, d) not in chet]
			if len(giu) != len(doc.get(bang)):
				doc.set(bang, giu)
				sua = True
		if sua:
			doc.flags.ignore_validate = True
			doc.flags.ignore_links = True
			doc.flags.ignore_mandatory = True
			doc.save(ignore_permissions=True)
			da_sua.append(row["name"])
	return da_sua


def bo_workspace_thua() -> list:
	"""Xoá workspace trong `WORKSPACE_BO` mà migrate vừa tạo lại từ tệp của erpnext gốc.

	Chỉ chạy trong lúc cài / migrate / test (`gieo` bật cờ `in_migrate`): ngoài các lúc đó, ở chế độ
	developer Frappe xoá luôn thư mục workspace trong app erpnext (`Workspace.after_delete`).
	"""
	from frappe.desk.doctype.workspace.workspace import disable_saving_as_public

	if not disable_saving_as_public():
		return []
	da_xoa = []
	for ten in WORKSPACE_BO:
		if frappe.db.exists("Workspace", {"name": ten, "public": 1}):
			frappe.delete_doc("Workspace", ten, ignore_permissions=True, force=True)
			da_xoa.append(ten)
	return da_xoa
