# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Báo cáo gieo sẵn: nhãn do câu SQL sinh ra và tên dãy biểu đồ hiện qua __().

`du_lieu/reports.json` đã mang bản mới, nhưng gieo chỉ tạo báo cáo còn thiếu. Patch này cập nhật
`javascript` của báo cáo đã có trên site, CHỈ khi nó còn đúng bản gieo cũ (so sha1); báo cáo đã có
người sửa thì giữ nguyên.
"""

import hashlib

import frappe

from miyano_erp.miyano_reports.setup import bao_cao

# sha1 của javascript bản gieo trước khi sửa ("" = báo cáo không có javascript)
JS_CU = {
	"Helpdesk - Phân tích theo đội": "4289016552e1abef5aa028658d70dd589d356256",
	"Lead theo nguồn & trạng thái": "da39a3ee5e6b4b0d3255bfef95601890afd80709",
	"Mua hàng - Hóa đơn phải trả": "1bd80e5fb13dec502e271db0f85b74fa8d0e1aef",
	"Mua hàng - Tuổi nợ phải trả": "17ec9393304fe39fed631bffbccba6283c4f9829",
	"Khách hàng – lần mua cuối & nguy cơ rời bỏ": "da39a3ee5e6b4b0d3255bfef95601890afd80709",
	"Chu kỳ đơn hàng & giao hàng đúng hạn": "da39a3ee5e6b4b0d3255bfef95601890afd80709",
	"Tồn kho & tốc độ bán hàng": "da39a3ee5e6b4b0d3255bfef95601890afd80709",
	"Kho - Lô hàng sắp hết hạn": "8c4573df27eb2e70dded4f6b4781aa44c37397a2",
	"Kho - Lịch sử giao dịch vật tư": "2ff4ababf193c77b34490afc5cd80207b914658c",
	"Kho - Biến động giá vật tư": "2e386298be4e86b01e0d0146d52532bed02d4a31",
	"Kho - Đối soát đặt hàng theo vật tư": "992423022f4ddd952780758bb0d86c17e34ba656",
	"Kho - Nhập xuất theo tháng": "14e78c606bc71991590a0cbf3181c2bca57dd49c",
	"Kho - Tồn kho theo nhóm hàng": "6f592b49aec7638204f4061f8cd4aba35761c0a5",
	"Kho - Top vật tư xuất kho": "bf5c0c547ebe5cdde6f84c027d5dc638adf117ef",
}


def _sha1(s: str) -> str:
	return hashlib.sha1(s.encode("utf-8")).hexdigest()


def execute():
	moi = {r["name"]: r.get("javascript") or "" for r in bao_cao()}
	for ten, sha in JS_CU.items():
		if ten not in moi or not frappe.db.exists("Report", ten):
			continue
		hien = frappe.db.get_value("Report", ten, "javascript") or ""
		if hien == moi[ten] or _sha1(hien) != sha:
			continue
		frappe.db.set_value("Report", ten, "javascript", moi[ten], update_modified=False)
