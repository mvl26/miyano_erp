# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""RBAC phải quét cả app miyano_erp.

Module tách khỏi erpnext sang miyano_erp (TBYT, …) giữ nguyên tên DocType và vẫn khai
trong ma trận. Nếu phạm vi app thiếu miyano_erp, DocType của module đó rơi khỏi đồng bộ
quyền và Module Profile thôi chặn module — quyền bị nới mà không có lỗi nào báo ra.
"""

import unittest

from miyano_erp.access.permissions import settings, site


class TestAppScope(unittest.TestCase):
	def test_site_snapshot_covers_miyano_erp(self):
		self.assertIn("miyano_erp", site.APPS)

	def test_module_profiles_cover_miyano_erp(self):
		self.assertIn("miyano_erp", settings.APPS)

	def test_both_scopes_match(self):
		self.assertEqual(set(site.APPS), set(settings.APPS))
