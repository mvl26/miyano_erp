# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Nghiệp vụ Bếp ăn trong code của module phải cho ra ĐÚNG kết quả của site gốc.

`goc/ket_qua_goc.json` là kết quả của bộ kịch bản `kich_ban.py` chạy trên site đối chứng:
ERPNext gốc + 10 Server Script, 3 Query Report, thẻ số, biểu đồ, web form, web page nguyên bản
của site gốc (cách dựng và ghi lại: `site_doi_chung.py`; ghi bằng Python 3.12 như máy ERP).
Bài test chạy lại đúng bộ kịch bản đó trên site này và so từng bước: lỗi ném ra, thông báo,
giá trị trường, email, thông báo trên chuông, lời gọi Zalo, kết quả API/báo cáo/thẻ số/biểu đồ,
quyền, trang web.
"""

import json
import os

import frappe
from frappe.tests.utils import FrappeTestCase

from miyano_erp.bep_an.tests import kich_ban

KET_QUA_GOC = os.path.join(os.path.dirname(__file__), "goc", "ket_qua_goc.json")


class TestDoiChieuSiteGoc(FrappeTestCase):
	def test_moi_kich_ban_cho_ket_qua_nhu_site_goc(self):
		if not frappe.db.exists("Company", kich_ban.CONG_TY):
			self.skipTest(f'Kịch bản cần công ty "{kich_ban.CONG_TY}" (nhân viên thử thuộc công ty này).')
		if not frappe.db.exists("Role", "Bếp ăn"):
			self.skipTest('Kịch bản cần vai trò "Bếp ăn" (có trên site gốc; Frappe tạo khi đồng bộ DocType).')

		with open(KET_QUA_GOC, encoding="utf-8") as f:
			goc = json.load(f)

		# `kich_ban.chay()` bật Server Script trong lúc chạy: script cũ nào còn bật sẽ chạy song song
		# với code của module và làm lệch kết quả (thông báo gửi hai lần...).
		ket_qua = json.loads(json.dumps(kich_ban.chay(), ensure_ascii=False, sort_keys=True, default=str))

		self.assertEqual(sorted(goc), sorted(ket_qua), "Danh sách kịch bản lệch với kết quả gốc.")
		lech = [ten for ten in sorted(goc) if goc[ten] != ket_qua[ten]]
		chi_tiet = "\n\n".join(
			f"{ten}\n  gốc: {json.dumps(goc[ten], ensure_ascii=False, sort_keys=True)}"
			f"\n  app: {json.dumps(ket_qua[ten], ensure_ascii=False, sort_keys=True)}"
			for ten in lech[:10]
		)
		self.assertFalse(lech, f"{len(lech)}/{len(goc)} kịch bản lệch với site gốc:\n\n{chi_tiet}")
