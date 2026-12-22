# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Dựng trên ERPNext gốc những thứ mà nghiệp vụ Hợp đồng cần.

Trên site gốc, nghiệp vụ này KHÔNG nằm trong code: nó là trường tuỳ biến, Property Setter,
phân quyền, Server Script, Client Script và báo cáo lưu trong database, cộng với vài chỗ sửa
thẳng DocType `Contract` / `Blanket Order` trong bản erpnext đã sửa. Module này đưa tất cả
về code; file này lo phần CẤU TRÚC và DỮ LIỆU GIEO.

Nguồn của cấu trúc là `tuy_bien.json`, sinh bằng cách so metadata của site gốc với ERPNext
gốc v15.83.0 — không viết tay, để form trên site mới giống form trên site gốc.

Hai mức, theo quy ước của app (quyết định 10/11/2026 — không tạo bù dữ liệu nghiệp vụ mỗi
lần migrate):

- `dam_bao_cau_truc` (mọi lần migrate, và lúc cài): CHỈ TẠO CÁI CÒN THIẾU — vai trò, trường
  tuỳ biến, Property Setter, liên kết trên Connections. Cái đã có thì không ghi đè, kể cả
  khi người dùng đã chỉnh. Trường mà bản erpnext đã sửa còn khai trong DocType JSON thì bỏ
  qua; ngày bench chuyển sang ERPNext gốc, lần migrate kế tiếp tự tạo bù dưới dạng trường
  tuỳ biến và dữ liệu trong cột vẫn nguyên.
- `gieo_du_lieu` (MỘT lần, lúc cài trên site chưa từng có nghiệp vụ này): 10 Loại hợp đồng,
  phân quyền trên Contract / Blanket Order, hai khối HTML của workspace "Hợp đồng".
"""

import json
import os

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_field

MODULE = "Contract Management"
VAI_TRO_DUYET = "Duyệt hợp đồng khung"
# Trường đánh dấu: site đã có trường này tức là đã chạy nghiệp vụ hợp đồng từ trước.
TRUONG_DANH_DAU = ("Contract", "contract_category")
THU_MUC = os.path.dirname(__file__)


def _doc_json(*duong_dan):
	with open(os.path.join(THU_MUC, *duong_dan), encoding="utf-8") as f:
		return json.load(f)


def tuy_bien() -> dict:
	return _doc_json("tuy_bien.json")


def da_co_nghiep_vu() -> bool:
	doctype, fieldname = TRUONG_DANH_DAU
	return bool(frappe.db.exists("Custom Field", {"dt": doctype, "fieldname": fieldname}))


def before_install():
	"""`install-app` không chạy patch: làm ngay ở đây việc mà patch làm lúc migrate."""
	from miyano_erp.contract_management.patches.v1_0 import chuyen_doctype_tuy_bien

	frappe.flags.contract_management_moi = not da_co_nghiep_vu()
	# Site gốc có sẵn hai DocType tạo tay: bỏ cờ `custom` để bước đồng bộ nhận JSON của app.
	chuyen_doctype_tuy_bien.execute()


def after_install():
	from miyano_erp.contract_management.patches.v1_0 import tat_script_cu

	dam_bao_cau_truc()
	if frappe.flags.get("contract_management_moi"):
		gieo_du_lieu()
	# Site gốc: tắt Server Script / Client Script cũ, kẻo mỗi kiểm tra chạy hai lần.
	tat_script_cu.execute()


def after_migrate():
	dam_bao_cau_truc()


# ---------------------------------------------------------------- cấu trúc


def dam_bao_cau_truc():
	du_lieu = tuy_bien()
	_dam_bao_vai_tro()
	_dam_bao_truong(du_lieu["custom_fields"])
	_dam_bao_property_setter(du_lieu["property_setters"], du_lieu["field_order"])
	_dam_bao_lien_ket(du_lieu["links"])
	frappe.clear_cache()


def _module():
	"""Module ghi trên trường tuỳ biến / Property Setter; `None` nếu site chưa có Module Def
	(site đối chứng của bộ test không cài miyano_erp)."""
	return MODULE if frappe.db.exists("Module Def", MODULE) else None


def _dam_bao_vai_tro():
	if not frappe.db.exists("Role", VAI_TRO_DUYET):
		frappe.get_doc({"doctype": "Role", "role_name": VAI_TRO_DUYET, "desk_access": 1}).insert(
			ignore_permissions=True
		)


def _truong_chuan(doctype: str) -> set:
	"""Tên các trường khai trong DocType JSON (không phải trường tuỳ biến)."""
	return set(frappe.get_all("DocField", filters={"parent": doctype}, pluck="fieldname"))


def _dam_bao_truong(custom_fields: dict):
	for doctype, fields in custom_fields.items():
		chuan = _truong_chuan(doctype)
		da_co = set(frappe.get_all("Custom Field", filters={"dt": doctype}, pluck="fieldname"))
		for df in fields:
			if df["fieldname"] in chuan or df["fieldname"] in da_co:
				continue
			create_custom_field(doctype, dict(df, module=_module()), ignore_validate=True)


def _co_property_setter(doc_type, field_name, prop) -> bool:
	return bool(
		frappe.db.exists(
			"Property Setter",
			{"doc_type": doc_type, "field_name": field_name or ["is", "not set"], "property": prop},
		)
	)


def _them_property_setter(doc_type, field_name, prop, value, property_type):
	frappe.get_doc(
		{
			"doctype": "Property Setter",
			"doctype_or_field": "DocField" if field_name else "DocType",
			"doc_type": doc_type,
			"field_name": field_name,
			"property": prop,
			"value": value,
			"property_type": property_type,
			"module": _module(),
		}
	).insert(ignore_permissions=True)


def _dam_bao_property_setter(property_setters: list, field_order: dict):
	for ps in property_setters:
		if _co_property_setter(ps["doc_type"], ps["field_name"], ps["property"]):
			continue
		if not ps["field_name"] and _khai_san_trong_doctype(ps["doc_type"], ps["property"], ps["value"]):
			continue
		_them_property_setter(
			ps["doc_type"], ps["field_name"], ps["property"], ps["value"], ps["property_type"]
		)
	for doctype, thu_tu in field_order.items():
		if _co_property_setter(doctype, None, "field_order"):
			continue
		# Bản erpnext đã sửa xếp trường ngay trong DocType JSON: không cần Property Setter.
		if set(thu_tu) <= _truong_chuan(doctype):
			continue
		_them_property_setter(doctype, None, "field_order", json.dumps(thu_tu), "Data")


def _khai_san_trong_doctype(doctype, prop, value) -> bool:
	"""Thuộc tính mức DocType đã đúng giá trị ngay trong DocType JSON (bản erpnext đã sửa)."""
	if not frappe.get_meta("DocType").has_field(prop):
		return False
	return str(frappe.db.get_value("DocType", doctype, prop) or "") == str(value)


def _dam_bao_lien_ket(links: list):
	"""Nhóm trên Connections: Hợp đồng <-> Thỏa thuận khung."""
	for link in links:
		if frappe.db.exists(
			"DocType Link",
			{
				"parent": link["parent"],
				"link_doctype": link["link_doctype"],
				"link_fieldname": link["link_fieldname"],
			},
		):
			continue
		frappe.get_doc(
			{
				"doctype": "DocType Link",
				"parent": link["parent"],
				"parenttype": "DocType",
				"parentfield": "links",
				"group": link["group"],
				"link_doctype": link["link_doctype"],
				"link_fieldname": link["link_fieldname"],
				"custom": 1,
				"idx": 100,
			}
		).db_insert()


# ---------------------------------------------------------------- dữ liệu gieo một lần


def gieo_du_lieu():
	gieo_loai_hop_dong()
	gieo_phan_quyen()
	gieo_khoi_html()
	frappe.clear_cache()


def gieo_loai_hop_dong():
	"""10 Loại hợp đồng của site gốc. Loại đã có thì giữ nguyên."""
	for row in _doc_json("du_lieu", "contract_category.json"):
		if frappe.db.exists("Contract Category", row["category_name"]):
			continue
		frappe.get_doc(dict(row, doctype="Contract Category")).insert(ignore_permissions=True)


def gieo_phan_quyen():
	"""Bảng quyền của site gốc trên Contract và Blanket Order.

	ERPNext gốc chỉ cho System Manager đụng tới Blanket Order và không cho các vai trò
	"User" tạo hợp đồng. DocType đã có phân quyền tuỳ biến (Custom DocPerm) thì không đụng:
	đó là quyền người quản trị site đã tự đặt. Vai trò chưa có trên site thì bỏ qua dòng đó.
	"""
	_dam_bao_vai_tro()
	for doctype, perms in tuy_bien()["perms"].items():
		if frappe.db.exists("Custom DocPerm", {"parent": doctype}):
			continue
		for perm in perms:
			if not frappe.db.exists("Role", perm["role"]):
				continue
			frappe.get_doc(
				dict(
					{k: v for k, v in perm.items() if v is not None},
					doctype="Custom DocPerm",
					parent=doctype,
					parenttype="DocType",
					parentfield="permissions",
				)
			).insert(ignore_permissions=True)


# Khối "Dashboard quản trị hợp đồng" (`du_lieu/custom_html_block.json`) cộng tiền hoá đơn theo hợp đồng
# bằng `sum(...)` dạng chuỗi trong `fields`: frappe v16 chặn, workspace "Hợp đồng" hiện popup lỗi. Bản sửa
# chọn cú pháp theo bản frappe. `sua_script_khoi_html_v16` áp đúng các thay đổi này lên script đang có
# (patch `v1_0.sua_khoi_html_v16` cho site đã có khối); JSON trong `du_lieu/` đã mang sẵn bản sửa.
KHOI_HTML_TONG_HOA_DON = "Dashboard quản trị hợp đồng"
_SUA_KHOI_HTML_V16 = (
	(
		"  const call = (doctype, fields, filters, extra) =>\n",
		"  // frappe v16 chặn hàm SQL dạng chuỗi trong fields, chỉ nhận dạng dict; v15 chưa có dạng dict.\n"
		'  const v16 = parseInt(((frappe.boot.versions || {}).frappe || "15").split(".")[0]) >= 16;\n'
		"  const tongHoaDon = v16\n"
		'    ? [{ SUM: "base_grand_total", as: "g" }, { SUM: "outstanding_amount", as: "o" }]\n'
		'    : ["sum(base_grand_total) as g", "sum(outstanding_amount) as o"];\n'
		"  const call = (doctype, fields, filters, extra) =>\n",
		1,
	),
	(
		'["contract", "sum(base_grand_total) as g", "sum(outstanding_amount) as o"]',
		'["contract", ...tongHoaDon]',
		2,  # Purchase Invoice và Sales Invoice
	),
)


def _thay_dung_so_lan(script: str, cac_doan) -> str | None:
	"""Thay từng đoạn (cũ, mới, số lần); None nếu một đoạn cũ không xuất hiện đúng số lần."""
	for cu, moi, so_lan in cac_doan:
		if script.count(cu) != so_lan:
			return None
		script = script.replace(cu, moi)
	return script


def sua_script_khoi_html_v16(script: str) -> str | None:
	"""Script sau khi sửa; None nếu script không còn đúng các đoạn gốc (đã sửa, hoặc ai đó đã đổi)."""
	return _thay_dung_so_lan(script, _SUA_KHOI_HTML_V16)


# Cột "Hết hạn" trong bảng của hai khối là ngày hết hạn. "Hết hạn" không ngữ cảnh là trạng thái (Hợp đồng,
# Tài liệu pháp lý TBYT, Bot Miyano Log): tiếng Nhật 期限切れ, tiếng Anh Expired. Tiêu đề cột mang ngữ cảnh
# "expiry date" để có bản dịch riêng (有効期限 / Expiry Date); người dùng tiếng Việt vẫn thấy "Hết hạn".
# Tiêu đề cột "Blanket Order" qua __() như tên DocType ở chỗ khác. `sua_script_cot_het_han` áp lên script
# đang có (patch `v1_0.dich_cot_het_han`); JSON trong `du_lieu/` đã mang sẵn bản sửa.
KHOI_HTML_DANH_SACH = "Block list contract"
_COT_HET_HAN = '__("Hết hạn", null, "expiry date")'
_SUA_COT_HET_HAN = {
	KHOI_HTML_TONG_HOA_DON: (
		(
			'rowsTable([__("Hợp đồng"), "Blanket Order", __("Đã dùng"), __("Hết hạn")], fwRows)',
			f'rowsTable([__("Hợp đồng"), __("Blanket Order"), __("Đã dùng"), {_COT_HET_HAN}], fwRows)',
			1,
		),
		(
			'rowsTable([__("Hợp đồng"), __("Đối tác"), __("Hết hạn")], expRows)',
			f'rowsTable([__("Hợp đồng"), __("Đối tác"), {_COT_HET_HAN}], expRows)',
			1,
		),
		(
			'rowsTable([__("Hợp đồng"), __("Loại"), __("Hết hạn")], expO)',
			f'rowsTable([__("Hợp đồng"), __("Loại"), {_COT_HET_HAN}], expO)',
			1,
		),
	),
	KHOI_HTML_DANH_SACH: (
		(
			'__("Ngày ký"), __("Bắt đầu"), __("Hết hạn"), __("Giá trị")',
			f'__("Ngày ký"), __("Bắt đầu"), {_COT_HET_HAN}, __("Giá trị")',
			1,
		),
	),
}


def sua_script_cot_het_han(ten: str, script: str) -> str | None:
	"""Script của khối `ten` sau khi sửa; None nếu script không còn đúng các đoạn cũ (đã sửa, hoặc đã đổi)."""
	return _thay_dung_so_lan(script, _SUA_COT_HET_HAN[ten])


def gieo_khoi_html():
	"""Hai khối HTML mà workspace "Hợp đồng" hiển thị. Khối đã có thì giữ nguyên."""
	for block in _doc_json("du_lieu", "custom_html_block.json"):
		if frappe.db.exists("Custom HTML Block", block["name"]):
			continue
		doc = frappe.new_doc("Custom HTML Block")
		doc.name = block["name"]
		doc.private = block["private"]
		doc.html = block["html"]
		doc.script = block["script"]
		doc.style = block["style"]
		for role in block["roles"]:
			doc.append("roles", {"role": role})
		doc.insert(ignore_permissions=True, set_name=block["name"])
