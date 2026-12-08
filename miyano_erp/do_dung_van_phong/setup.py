# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Cài module Đồ dùng văn phòng.

Site gốc nhận module theo một trong hai đường:

- `install-app miyano_erp` (miyano_erp chưa cài): hook dưới đây làm việc của ba patch, vì
  install-app đánh dấu mọi patch là đã chạy mà không chạy;
- `migrate` (miyano_erp đã cài từ trước): ba patch trong patches.txt.

Workspace "Đồ dùng văn phòng" và khối HTML của nó là bản ghi trong database (module Stock, như site
gốc), không đồng bộ từ thư mục module: site chưa có thì gieo, có rồi thì giữ nguyên. Lý do giữ module
Stock: `patches/v1_0/chuyen_sang_app.py`.

Module không gieo dữ liệu danh mục: nhóm hàng KVP-01..04, "Kho văn phòng - M", nhà cung cấp
SUP-2026-00001, tài khoản 6423 / 6427 là dữ liệu có sẵn của site gốc mà file JS nhắc tên.
"""

import json
import os

import frappe

from miyano_erp.do_dung_van_phong.patches.v1_0 import chuyen_sang_app, tat_script_cu


def before_install():
	# Không tạo Module Def ở đây: install-app tạo ngay sau bước này (`add_module_defs`).
	chuyen_sang_app.chuyen()


def after_install():
	tat_script_cu.execute()
	gieo_khoi_html()
	gieo_workspace()


def gieo_khoi_html():
	"""Khối HTML mà workspace "Đồ dùng văn phòng" hiển thị. Khối đã có thì giữ nguyên."""
	with open(
		os.path.join(os.path.dirname(__file__), "du_lieu", "custom_html_block.json"), encoding="utf-8"
	) as f:
		khoi = json.load(f)
	for block in khoi:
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


def gieo_workspace():
	"""Workspace "Đồ dùng văn phòng" (module Stock). Có rồi thì giữ nguyên. Gieo sau khối HTML: workspace
	liên kết tới khối."""
	with open(os.path.join(os.path.dirname(__file__), "du_lieu", "workspace.json"), encoding="utf-8") as f:
		ws = json.load(f)
	if frappe.db.exists("Workspace", ws["name"]):
		return
	doc = frappe.get_doc(
		{k: v for k, v in ws.items() if k not in ("creation", "modified", "modified_by", "owner", "idx")}
	)
	doc.insert(ignore_permissions=True, set_name=ws["name"])
