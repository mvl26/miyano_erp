# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Nghiệp vụ Truyền thông nội bộ trong code của module phải cho ra ĐÚNG kết quả của site gốc.

`goc/ket_qua_goc.json` là kết quả của bộ kịch bản `kich_ban.py` chạy trên site đối chứng:
ERPNext + hrms + 3 Server Script, 1 Client Script, 8 DocType tạo tay, thẻ số, biểu đồ, web page,
workspace nguyên bản của site gốc (cách dựng và ghi lại: `site_doi_chung.py`; ghi bằng Python 3.12
như máy ERP). Bài test chạy lại đúng bộ kịch bản đó trên site này và so từng bước: lỗi ném ra, thông
báo, giá trị trường, người nhận, chia sẻ, email, thông báo trên chuông, kết quả từng thao tác của
API `mnb_api`, thẻ số, biểu đồ, workspace, quyền, trang /mang-noi-bo.

Một khác biệt đã biết, được loại ra có chủ ý (docs/miyano_truyen_thong_noi_bo/LUU_Y_QUAN_TRONG.md):
workspace của module tạo tay có thêm thẻ "Custom Documents" do Frappe tự sinh, liệt kê DocType TẠO TAY
của module (`frappe.desk.desktop.get_custom_reports_and_doctypes`, khi workspace không bật
`hide_custom`). DocType thành DocType chuẩn của app thì thẻ đó không còn. Khác biệt này chỉ có trong
dữ liệu `get_desktop_page` trả về: desk chỉ chèn thẻ tự sinh sau khối thẻ cuối cùng trong nội dung
workspace (`add_custom_cards_in_content` trong workspace.js), mà hai workspace này không có khối thẻ
nào, nên người dùng chưa từng thấy thẻ đó.
"""

import json
import os

import frappe
from frappe.tests.utils import FrappeTestCase

from miyano_erp.miyano_truyen_thong_noi_bo.tests import kich_ban

KET_QUA_GOC = os.path.join(os.path.dirname(__file__), "goc", "ket_qua_goc.json")
THE_TU_SINH = "Custom Documents"


def bo_the_tu_sinh(ket_qua):
	"""Bỏ thẻ "Custom Documents" khỏi kết quả trang workspace; trả về số thẻ đã bỏ."""
	so = 0
	for ten, buoc in ket_qua.items():
		if not ten.startswith("WS trang ") or not buoc.get("ok"):
			continue
		the = buoc["ket_qua"]["cards"]["items"]
		giu = [c for c in the if c.get("label") != THE_TU_SINH]
		so += len(the) - len(giu)
		buoc["ket_qua"]["cards"]["items"] = giu
	return so


class TestDoiChieuSiteGoc(FrappeTestCase):
	def test_moi_kich_ban_cho_ket_qua_nhu_site_goc(self):
		if not frappe.db.exists("Company", kich_ban.CONG_TY):
			self.skipTest(f'Kịch bản cần công ty "{kich_ban.CONG_TY}" (nhân viên thử thuộc công ty này).')

		with open(KET_QUA_GOC, encoding="utf-8") as f:
			goc = json.load(f)

		# `kich_ban.chay()` bật Server Script trong lúc chạy: script cũ nào còn bật sẽ chạy song song
		# với code của module và làm lệch kết quả (email, chuông gửi hai lần...).
		ket_qua = json.loads(json.dumps(kich_ban.chay(), ensure_ascii=False, sort_keys=True, default=str))

		self.assertEqual(sorted(goc), sorted(ket_qua), "Danh sách kịch bản lệch với kết quả gốc.")
		# Site gốc: 4 trang workspace (2 workspace x 2 người) đều có thẻ tự sinh. Site cài app: không có.
		self.assertEqual(bo_the_tu_sinh(goc), 4)
		self.assertEqual(bo_the_tu_sinh(ket_qua), 0)
		lech = [ten for ten in sorted(goc) if goc[ten] != ket_qua[ten]]
		chi_tiet = "\n\n".join(
			f"{ten}\n  gốc: {json.dumps(goc[ten], ensure_ascii=False, sort_keys=True)}"
			f"\n  app: {json.dumps(ket_qua[ten], ensure_ascii=False, sort_keys=True)}"
			for ten in lech[:10]
		)
		self.assertFalse(lech, f"{len(lech)}/{len(goc)} kịch bản lệch với site gốc:\n\n{chi_tiet}")
