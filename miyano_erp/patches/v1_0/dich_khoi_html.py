# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Chữ hiển thị trong các Custom HTML Block của miyano_erp đi qua __() để có bản tiếng Anh / tiếng Nhật.

`gieo_khoi_html` chỉ tạo khối còn thiếu, nên khối đã có trên site giữ script cũ. Patch này thay script
bằng bản trong `du_lieu/` khi script trên site còn đúng bản gốc (so sha1 bên dưới; khối "Dashboard quản
trị hợp đồng" nhận cả bản trước sửa lỗi frappe v16, áp `sua_script_khoi_html_v16` trước). Script đã bị
sửa trên site thì để nguyên và in ra để người triển khai xem. `html` không đổi: chữ tĩnh được script dịch
lúc chạy. Người dùng tiếng Việt thấy y như cũ (msgid là chữ tiếng Việt).
"""

import hashlib

import frappe

from miyano_erp.contract_management import setup as hop_dong
from miyano_erp.miyano_workspace import setup as workspace

# sha1 script của từng khối trước khi bọc __() (bản du_lieu/ ở develop 7daff15)
SCRIPT_GOC = {
	"Dashboard quản trị hợp đồng": "dda32c24d3d12c74ea5389b347a35a409b000205",
	"Block list contract": "4a002dcd92cf75a55a770c17b75235d7ffd2e30b",
	"Biểu đồ - Số liệu làm tròn triệu": "a817ede41d61043e576a8ed1ccd1b447e295707d",
	"Block báo cáo công việc": "e237895a9e529ea7906d528b162b85ca2c21fc39",
	"Block công việc của nhân viên": "937b21b083086b203137e8d5123552319ff919cb",
	"Block công việc và dự án": "315be824e77d3452376831b3e3c232afb499488a",
	"Công việc quá hạn + công việc cần làm": "d355976e3c8c406887f6789b919a2f34bdb10f33",
	"Helpdesk Redirect": "3b2535a6727094417e717a1913890f47b8bf95d2",
	"Phần dưới module Project": "c7e0e69562c46a280504774a607bcfa90ed99329",
	"Raven Redirect": "1cdfd4842a5231fdf0d9253cd20177cd36936c08",
}


def _sha1(s):
	return hashlib.sha1((s or "").encode("utf-8")).hexdigest()


def _khoi_moi():
	yield from hop_dong._doc_json("du_lieu", "custom_html_block.json")
	yield from workspace.du_lieu("custom_html_blocks")


def execute():
	for khoi in _khoi_moi():
		ten = khoi["name"]
		if ten not in SCRIPT_GOC or not frappe.db.exists("Custom HTML Block", ten):
			continue
		script = frappe.db.get_value("Custom HTML Block", ten, "script") or ""
		if script == khoi["script"]:
			continue
		if _sha1(script) != SCRIPT_GOC[ten] and ten == hop_dong.KHOI_HTML_TONG_HOA_DON:
			da_sua = hop_dong.sua_script_khoi_html_v16(script)
			if da_sua is not None:
				script = da_sua
		if _sha1(script) == SCRIPT_GOC[ten]:
			frappe.db.set_value("Custom HTML Block", ten, "script", khoi["script"], update_modified=False)
		else:
			print(
				f"dich_khoi_html: khối {ten!r} khác bản gốc nên KHÔNG sửa. "
				"Đối chiếu với du_lieu/ của miyano_erp (custom_html_block.json / custom_html_blocks.json)."
			)
