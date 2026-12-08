# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Cài module Truyền thông nội bộ.

Site gốc nhận module theo một trong hai đường:

- `install-app miyano_erp` (miyano_erp chưa cài): hook dưới đây làm việc của ba patch, vì
  install-app đánh dấu mọi patch là đã chạy mà không chạy;
- `migrate` (miyano_erp đã cài từ trước): ba patch trong patches.txt.

Site chưa từng có module: bước đồng bộ tạo đủ DocType, thẻ số, biểu đồ, web page, workspace từ
file của module; không có script cũ để tắt; khối HTML và 5 bản dịch tên DocType được gieo. Không
gieo dữ liệu nghiệp vụ.
"""

import json
import os

import frappe

from miyano_erp.miyano_truyen_thong_noi_bo.patches.v1_0 import chuyen_sang_app, tat_script_cu


def before_install():
	# Không tạo Module Def ở đây: install-app tạo ngay sau bước này (`add_module_defs`).
	chuyen_sang_app.chuyen()


def after_install():
	chuyen_sang_app.chep_chan_module()
	tat_script_cu.execute()
	gieo_khoi_html()
	gieo_ban_dich()


def gieo_khoi_html():
	"""Khối HTML mà workspace "Mạng nội bộ" hiển thị (chuyển sang /mang-noi-bo). Có rồi thì giữ nguyên."""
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


def gieo_ban_dich():
	"""Bản dịch tiếng Việt của tên DocType, là bản ghi Translation trên site gốc (tạo ngày 24 và 25/10/2026).

	Chép từ bản sao lưu cấu hình site gốc ngày 04/12/2026; site gốc không có bản dịch nào khác cho
	DocType của module. Đã có bản dịch cùng ngôn ngữ + câu gốc + ngữ cảnh thì giữ nguyên (người dùng
	có thể đã sửa). Bản ghi Translation thắng bản dịch trong file của app, nên gieo bản ghi để site mới
	giống hệt site gốc.
	"""
	with open(os.path.join(os.path.dirname(__file__), "du_lieu", "translation.json"), encoding="utf-8") as f:
		ban_dich = json.load(f)
	for r in ban_dich:
		if frappe.db.exists(
			"Translation",
			{
				"language": r["language"],
				"source_text": r["source_text"],
				"context": r["context"] or ["is", "not set"],
			},
		):
			continue
		frappe.get_doc({"doctype": "Translation", **r}).insert(ignore_permissions=True)
