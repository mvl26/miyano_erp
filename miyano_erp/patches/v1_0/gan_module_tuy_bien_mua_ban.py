# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Gắn module "Miyano Buying Selling" cho Custom Field / Property Setter mà module này đã dựng
khi site còn thiếu Module Def (`_module()` trả None nên bản ghi không có module).

Chỉ gắn cho bản ghi KHÔNG có module và trùng khoá với dữ liệu của module (`du_lieu/form.json`,
`du_lieu/lam_tron.json`, `KIEU_TRUONG`). Bản ghi của app/module khác hoặc người dùng tự gắn
module thì không đụng.
"""

import frappe

from miyano_erp.miyano_buying_selling import setup


def execute():
	module = setup._module()
	if not module:
		return
	form = setup._doc_json("form.json")
	lam_tron = setup._doc_json("lam_tron.json")

	for dt, fields in form["custom_fields"].items():
		for df in fields:
			_gan("Custom Field", {"dt": dt, "fieldname": df["fieldname"]}, module)

	khoa = [(ps["doc_type"], ps["field_name"], ps["property"]) for ps in form["property_setters"]]
	khoa += [(ps["doc_type"], ps["field_name"], ps["property"]) for ps in setup.KIEU_TRUONG]
	for prop in ("precision", "length"):
		for doctype, truong in lam_tron[prop].items():
			khoa += [(doctype, fieldname, prop) for fieldname in truong]
	for doc_type, field_name, prop in khoa:
		_gan(
			"Property Setter",
			{"doc_type": doc_type, "field_name": field_name or ["is", "not set"], "property": prop},
			module,
		)


def _gan(doctype, filters, module):
	frappe.db.set_value(
		doctype, dict(filters, module=["is", "not set"]), "module", module, update_modified=False
	)
