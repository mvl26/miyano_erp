# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Khách hàng mặc định, thời gian xử lý, email giao việc, Task và đồng bộ khách hàng phải GIỐNG HỆT
kết quả của Server Script gốc: `goc/ket_qua_goc.json` là kết quả của `kich_ban.py` trên site đối chứng
(cách ghi lại: `site_doi_chung.py`)."""

import json
import os
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase

from miyano_erp.miyano_helpdesk.tests import kich_ban

KET_QUA_GOC = os.path.join(os.path.dirname(__file__), "goc", "ket_qua_goc.json")


class TestDoiChieuSiteGoc(FrappeTestCase):
	def test_moi_kich_ban_cho_ket_qua_nhu_site_goc(self):
		if "helpdesk" not in frappe.get_installed_apps():
			self.skipTest("Kịch bản cần app helpdesk trên site.")
		if not frappe.db.get_value("Company", {"abbr": "M"}):
			self.skipTest('Kịch bản cần công ty viết tắt "M".')
		with open(KET_QUA_GOC, encoding="utf-8") as f:
			goc = json.load(f)
		# Bật Server Script trong bài test: script cũ mà còn chạy thì email sẽ ra hai lần.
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
		self.assertEqual(sorted(goc), sorted(ket_qua))
		for ten in sorted(goc):
			self.assertEqual(goc[ten], ket_qua[ten], ten)
