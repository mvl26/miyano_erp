# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Khối "Dashboard quản trị hợp đồng" không còn `sum(...)` dạng chuỗi mà frappe v16 chặn (ERP-07)."""

from frappe.tests.utils import FrappeTestCase

from miyano_erp.contract_management import setup


def _script_json():
	return next(
		b["script"]
		for b in setup._doc_json("du_lieu", "custom_html_block.json")
		if b["name"] == setup.KHOI_HTML_TONG_HOA_DON
	)


def _script_goc():
	"""Script như trên site chính trước khi sửa: đảo ngược đúng các đoạn đã thay."""
	script = _script_json()
	for cu, moi, _so_lan in reversed(setup._SUA_KHOI_HTML_V16):
		script = script.replace(moi, cu)
	return script


class TestKhoiHtmlV16(FrappeTestCase):
	def test_json_khong_con_ham_sql_dang_chuoi_khi_chay_v16(self):
		script = _script_json()
		self.assertIn('{ SUM: "base_grand_total", as: "g" }', script)
		self.assertIn('call("Purchase Invoice", ["contract", ...tongHoaDon]', script)
		self.assertIn('call("Sales Invoice", ["contract", ...tongHoaDon]', script)

	def test_sua_script_goc_ra_dung_json(self):
		self.assertEqual(setup.sua_script_khoi_html_v16(_script_goc()), _script_json())

	def test_script_da_sua_hoac_da_doi_thi_de_nguyen(self):
		self.assertIsNone(setup.sua_script_khoi_html_v16(_script_json()))
		self.assertIsNone(setup.sua_script_khoi_html_v16("const x = 1;"))
