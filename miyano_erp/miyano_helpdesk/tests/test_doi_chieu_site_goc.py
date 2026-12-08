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
		with patch("frappe.utils.safe_exec.is_safe_exec_enabled", return_value=True):
			ket_qua = json.loads(json.dumps(kich_ban.chay(), ensure_ascii=False, sort_keys=True))
		self.assertEqual(sorted(goc), sorted(ket_qua))
		for ten in sorted(goc):
			self.assertEqual(goc[ten], ket_qua[ten], ten)
