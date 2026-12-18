# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Nghiệp vụ hợp đồng trong code của module phải cho ra ĐÚNG kết quả của site gốc.

`goc/ket_qua_goc.json` là kết quả của bộ kịch bản `kich_ban.py` chạy trên site đối chứng:
ERPNext gốc + 31 Server Script và 2 Script Report nguyên bản của site gốc (cách dựng và ghi
lại: `site_doi_chung.py`). Bài test chạy lại đúng bộ kịch bản đó trên site này và so từng
bước: lỗi ném ra, thông báo, giá trị trường, email gửi đi, nhật ký nhắc, kết quả báo cáo.
"""

import json
import os
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase

from miyano_erp.contract_management.tests import kich_ban

KET_QUA_GOC = os.path.join(os.path.dirname(__file__), "goc", "ket_qua_goc.json")


class TestDoiChieuSiteGoc(FrappeTestCase):
	def test_moi_kich_ban_cho_ket_qua_nhu_site_goc(self):
		if frappe.conf.get("mvl_rbac_enabled"):
			self.skipTest("Kết quả gốc ghi khi RBAC tắt; RBAC bật thì quyền hợp đồng do ma trận quyết.")
		if not frappe.db.get_value("Company", {"abbr": "M"}):
			self.skipTest(
				'Kịch bản cần công ty viết tắt "M" (kho "Kho văn phòng - M" viết cứng trong nghiệp vụ).'
			)

		with open(KET_QUA_GOC, encoding="utf-8") as f:
			goc = json.load(f)

		# Site vừa chuyển từ Server Script sang code có thể vẫn bật `server_script_enabled`:
		# bật hẳn trong bài test để chắc chắn không còn script cũ nào chạy song song.
		# Kết quả gốc ghi lúc chuỗi gốc còn là tiếng Việt, site chạy tiếng Anh. Nay chuỗi gốc là tiếng
		# Anh: chạy kịch bản bằng tiếng Việt nhưng CHỈ với bản dịch riêng của miyano_erp (vi.csv đưa về
		# đúng câu cũ; bỏ khối bản dịch ghi đè lõi ở đầu tệp), để chuỗi của Frappe/ERPNext vẫn ra tiếng
		# Anh như lúc ghi kết quả gốc.
		from miyano_erp.miyano_core.ban_dich_rieng import ban_dich_rieng

		chi_miyano_erp = ban_dich_rieng("vi")
		lang_cu = frappe.local.lang
		frappe.local.lang = "vi"
		try:
			with patch("frappe.translate.get_all_translations", return_value=chi_miyano_erp):
				with patch("frappe.utils.safe_exec.is_safe_exec_enabled", return_value=True):
					ket_qua = json.loads(json.dumps(kich_ban.chay(), ensure_ascii=False, sort_keys=True))
		finally:
			frappe.local.lang = lang_cu

		self.assertEqual(sorted(goc), sorted(ket_qua), "Danh sách kịch bản lệch với kết quả gốc.")
		lech = [ten for ten in sorted(goc) if goc[ten] != ket_qua[ten]]
		chi_tiet = "\n\n".join(
			f"{ten}\n  gốc: {json.dumps(goc[ten], ensure_ascii=False, sort_keys=True)}"
			f"\n  app: {json.dumps(ket_qua[ten], ensure_ascii=False, sort_keys=True)}"
			for ten in lech[:10]
		)
		self.assertFalse(lech, f"{len(lech)}/{len(goc)} kịch bản lệch với site gốc:\n\n{chi_tiet}")
