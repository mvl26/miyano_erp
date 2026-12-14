# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Dựng trên ERPNext gốc phần chỉnh sửa của Miyano trên các chứng từ mua/bán.

Ba nguồn, đều lấy từ site gốc và bản erpnext đã sửa, không viết tay:

- `du_lieu/lam_tron.json` — hai thay đổi bản erpnext đã sửa ghi thẳng vào DocType JSON:
  `precision = 0` trên 530 trường tiền của 136 DocType (thành tiền về đồng nguyên để khớp
  hóa đơn điện tử; đơn giá giữ số lẻ) và `item_name` dài 500 ký tự trên 58 DocType. Ở đây
  chúng là Property Setter. Hai thay đổi này áp cho CẢ bộ DocType chứ không riêng chứng từ
  mua/bán: tiền và tên hàng chảy từ đơn sang phiếu, hóa đơn, sổ cái; làm tròn một nửa thì
  lệch 1 đồng giữa các chứng từ, nới tên hàng một nửa thì lỗi cắt chuỗi khi tạo chứng từ kế.
- `du_lieu/form.json` — trường tuỳ biến và Property Setter còn lại của các form mua/bán
  (cột trên lưới, thứ tự sắp xếp danh sách, mẫu in mặc định).
- `du_lieu/print_format.json` — 17 mẫu in: 16 mẫu tạo trên site gốc (12 mẫu đợt đầu; đợt mẫu in
  thêm "Phiếu mua hàng Miyano", "PHIẾU NHẬP KHO", "Biên bản kiểm kê MVL", "Print barcode") và
  "Miyano - Phiếu xuất kho kiêm BBBG (02-VT)" — bản của site thử, giữ song song với bản site chính.
  Hai mẫu "Miyano - Xác nhận đơn
  hàng" và "Miyano - Yêu cầu báo giá" gọi hàm Jinja `la_dong_giu_cho` của miyano_portal nên
  thuộc về app đó, không nằm ở đây.

`dam_bao_cau_truc` chạy ở mọi lần migrate và CHỈ TẠO CÁI CÒN THIẾU; cái đã có (kể cả do
người dùng chỉnh) thì không ghi đè. Thuộc tính đã đúng ngay trong DocType JSON (bench còn
chạy bản erpnext đã sửa) thì không tạo Property Setter thừa.

`gieo_du_lieu` chạy MỘT lần trên site chưa có các tuỳ biến này: mẫu in, mẫu in mặc định,
hai cấu hình làm tròn (như patch `set_vnd_rounding_settings` của bản erpnext đã sửa).
"""

import json
import os

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_field

MODULE = "Miyano Buying Selling"
# Trường đánh dấu: site đã có trường này tức là đã mang các tuỳ biến mua/bán từ trước.
TRUONG_DANH_DAU = ("Purchase Receipt", "custom_loại_phiếu")
THU_MUC = os.path.dirname(__file__)
# Thuộc tính trỏ tới bản ghi khác: chỉ đặt khi bản ghi đó có trên site.
THUOC_TINH_GIEO_MOT_LAN = {"default_print_format"}


def _doc_json(ten):
	with open(os.path.join(THU_MUC, "du_lieu", ten), encoding="utf-8") as f:
		return json.load(f)


def _form() -> dict:
	"""`form.json` (đợt 1, từ site thử) cộng `form_dot_2.json` (đợt 2, từ bản xuất site chính
	04/12/2026: phản hồi NCC và giá gồm VAT trên đơn mua, tên viết tắt khách hàng, cột danh sách)."""
	form = _doc_json("form.json")
	for dot_2 in (_doc_json("form_dot_2.json"),):
		for doctype, fields in dot_2["custom_fields"].items():
			form["custom_fields"].setdefault(doctype, []).extend(fields)
		form["property_setters"].extend(dot_2["property_setters"])
	return form


def _module():
	return MODULE if frappe.db.exists("Module Def", MODULE) else None


def da_co_tuy_bien() -> bool:
	doctype, fieldname = TRUONG_DANH_DAU
	return bool(frappe.db.exists("Custom Field", {"dt": doctype, "fieldname": fieldname}))


def before_install():
	from miyano_erp.miyano_buying_selling.patches.v1_0 import chuyen_bao_cao

	frappe.flags.buying_selling_moi = not da_co_tuy_bien()
	# `install-app` không chạy patch: Script Report của site chính nhường chỗ cho báo cáo của module.
	chuyen_bao_cao.execute()


def after_install():
	from miyano_erp.miyano_buying_selling.patches.v1_0 import (
		tat_script_cu,
		tat_script_cu_dot_2,
		tat_script_cu_dot_3,
	)

	moi = frappe.flags.get("buying_selling_moi")
	dam_bao_cau_truc()
	if moi:
		gieo_du_lieu()
	tat_script_cu.execute()
	tat_script_cu_dot_2.execute()
	tat_script_cu_dot_3.execute()


def after_migrate():
	dam_bao_cau_truc()


# ---------------------------------------------------------------- cấu trúc


def dam_bao_cau_truc():
	form = _form()
	lam_tron = _doc_json("lam_tron.json")
	_dam_bao_truong(form["custom_fields"])
	can_doi_cot = _dam_bao_thuoc_tinh_truong(lam_tron)
	_dam_bao_property_setter(form["property_setters"])
	# Nới cột `item_name` trong database cho khớp độ dài mới.
	for doctype in can_doi_cot:
		if not frappe.get_meta(doctype).issingle:
			frappe.db.updatedb(doctype)
	frappe.clear_cache()


def _dam_bao_truong(custom_fields: dict):
	for doctype, fields in custom_fields.items():
		meta = frappe.get_meta(doctype)
		for df in fields:
			if meta.has_field(df["fieldname"]):
				continue
			create_custom_field(doctype, dict(df, module=_module()), ignore_validate=True)


def _them(doc_type, field_name, prop, value, property_type):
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


# DocType, trường erpnext v16 đổi tên: lấy đúng từ patch của erpnext (`v16_0/co_by_product_patch`,
# `v15_0/rename_gross_purchase_amount_to_net_purchase_amount`, chỉ có từ v16). Site không còn tên cũ
# thì áp thuộc tính của `lam_tron.json` cho tên mới. Trường không còn và không có tên mới (v16 bỏ
# `Advance Tax`, `party_balance`...) thì bỏ qua như mọi trường không có trên site.
DOCTYPE_DOI_TEN = {
	"BOM Scrap Item": "BOM Secondary Item",
	"Job Card Scrap Item": "Job Card Secondary Item",
}
TRUONG_DOI_TEN = {
	("BOM", "scrap_material_cost"): "secondary_items_cost",
	("BOM", "base_scrap_material_cost"): "base_secondary_items_cost",
	("BOM Scrap Item", "amount"): "cost",
	("BOM Scrap Item", "base_amount"): "base_cost",
	("Asset", "gross_purchase_amount"): "net_purchase_amount",
	("Asset Depreciation Schedule", "gross_purchase_amount"): "net_purchase_amount",
}


def _ten_tren_site(doctype: str) -> str:
	moi = DOCTYPE_DOI_TEN.get(doctype)
	if moi and not frappe.db.exists("DocType", doctype) and frappe.db.exists("DocType", moi):
		return moi
	return doctype


def _truong_tren_site(doctype: str, fieldname: str, co_tren_site) -> str:
	"""Tên trường trên site: tên trong `lam_tron.json`, hoặc tên mới nếu site chỉ có tên mới.

	`doctype` là tên trong `lam_tron.json` (trước khi đổi tên DocType); `co_tren_site` nhận tên trường."""
	moi = TRUONG_DOI_TEN.get((doctype, fieldname))
	if moi and not co_tren_site(fieldname) and co_tren_site(moi):
		return moi
	return fieldname


def _dam_bao_thuoc_tinh_truong(lam_tron: dict) -> list:
	"""`precision` và `length` hàng loạt. Trả về các DocType vừa đổi `length`.

	DocType, trường mà erpnext trên site không có (v16 bỏ `Advance Tax`, `party_balance`...) thì bỏ
	qua, không báo lỗi: `lam_tron.json` là bản xuất site chính v15, dùng chung cho cả hai bản."""
	da_co = set(
		frappe.get_all(
			"Property Setter",
			filters={"property": ["in", ["precision", "length"]]},
			fields=["doc_type", "field_name", "property"],
			as_list=True,
		)
	)
	doi_cot = []
	for prop, kieu in (("precision", "Select"), ("length", "Int")):
		for doctype_json, truong in lam_tron[prop].items():
			doctype = _ten_tren_site(doctype_json)
			chuan = {
				r.fieldname: r.get(prop)
				for r in frappe.get_all("DocField", filters={"parent": doctype}, fields=["fieldname", prop])
			}
			for fieldname_json, gia_tri in truong.items():
				fieldname = _truong_tren_site(doctype_json, fieldname_json, chuan.__contains__)
				if (doctype, fieldname, prop) in da_co or fieldname not in chuan:
					continue
				if str(chuan[fieldname] or "") == str(gia_tri):
					continue  # đã đúng ngay trong DocType JSON
				_them(doctype, fieldname, prop, str(gia_tri), kieu)
				if prop == "length" and doctype not in doi_cot:
					doi_cot.append(doctype)
	return doi_cot


def _da_co(doc_type, field_name, prop) -> bool:
	return bool(
		frappe.db.exists(
			"Property Setter",
			{"doc_type": doc_type, "field_name": field_name or ["is", "not set"], "property": prop},
		)
	)


def _dam_bao_property_setter(property_setters: list, mot_lan=False):
	for ps in property_setters:
		if (ps["property"] in THUOC_TINH_GIEO_MOT_LAN) != mot_lan:
			continue
		if _da_co(ps["doc_type"], ps["field_name"], ps["property"]):
			continue
		if ps["field_name"]:
			hien_tai = frappe.db.get_value(
				"DocField", {"parent": ps["doc_type"], "fieldname": ps["field_name"]}, ps["property"]
			)
		else:
			hien_tai = frappe.db.get_value("DocType", ps["doc_type"], ps["property"])
		# `precision` để trống nghĩa là "theo cấu hình hệ thống", khác với "0".
		rong = "" if ps["property"] == "precision" else 0
		if str(hien_tai or rong) == str(ps["value"] or rong):
			continue
		if ps["property"] == "default_print_format" and not frappe.db.exists("Print Format", ps["value"]):
			continue
		_them(ps["doc_type"], ps["field_name"], ps["property"], ps["value"], ps["property_type"])


# ---------------------------------------------------------------- dữ liệu gieo một lần


def gieo_du_lieu():
	gieo_mau_in()
	_dam_bao_property_setter(_form()["property_setters"], mot_lan=True)
	gieo_cau_hinh_lam_tron()
	frappe.clear_cache()


def gieo_mau_in():
	"""Mẫu in của site gốc. Mẫu đã có thì giữ nguyên (người dùng có thể đã sửa).

	Trả về tên các mẫu vừa tạo."""
	da_tao = []
	for row in _doc_json("print_format.json"):
		if frappe.db.exists("Print Format", row["name"]):
			continue
		doc = frappe.get_doc(dict(row, doctype="Print Format"))
		if not frappe.db.exists("Module Def", doc.module):
			doc.module = _module()
		doc.flags.ignore_validate = True
		doc.insert(ignore_permissions=True, set_name=row["name"])
		da_tao.append(row["name"])
	return da_tao


def gieo_cau_hinh_lam_tron():
	"""Như patch `erpnext.patches.v15_0.set_vnd_rounding_settings` của bản erpnext đã sửa:
	làm tròn nửa lên (12,5 → 13) như HĐĐT và Excel, và làm tròn thuế theo từng dòng hàng."""
	frappe.db.set_single_value("System Settings", "rounding_method", "Commercial Rounding")
	frappe.db.set_single_value("Accounts Settings", "round_row_wise_tax", 1)
