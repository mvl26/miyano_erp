# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Cột "Hết hạn" trong bảng của hai khối HTML hợp đồng là ngày hết hạn, không phải trạng thái.

"Hết hạn" không ngữ cảnh là trạng thái (Hợp đồng, Tài liệu pháp lý TBYT, Bot Miyano Log): 期限切れ / Expired.
Tiêu đề cột mang ngữ cảnh "expiry date": 有効期限 / Expiry Date. Tiêu đề cột "Blanket Order" đi qua __()."""

import hashlib
import io
from contextlib import redirect_stdout
from unittest.mock import patch

import frappe
from babel.messages.pofile import read_po
from frappe.tests.utils import FrappeTestCase
from frappe.translate import read_csv_file

from miyano_erp.contract_management import setup
from miyano_erp.contract_management.patches.v1_0 import dich_cot_het_han

COT_HET_HAN = '__("Hết hạn", null, "expiry date")'

# sha1 script của hai khối trong du_lieu/ ở develop b4f33d6: bản patch dich_khoi_html đã đặt lên site
SCRIPT_TRUOC_SUA = {
	setup.KHOI_HTML_TONG_HOA_DON: "4271a21c61be49d8c6255b261db4c6f8f522c396",
	setup.KHOI_HTML_DANH_SACH: "e11ea94c54da29bc1ea720c141fabba9ba6f2f88",
}


def _script_json(ten):
	return next(b["script"] for b in setup._doc_json("du_lieu", "custom_html_block.json") if b["name"] == ten)


def _script_truoc_sua(ten):
	"""Script như trên site trước bản sửa: đảo ngược đúng các đoạn đã thay."""
	script = _script_json(ten)
	for cu, moi, _so_lan in reversed(setup._SUA_COT_HET_HAN[ten]):
		script = script.replace(moi, cu)
	return script


def _ban_dich_ja():
	with open(frappe.get_app_path("miyano_erp", "locale", "ja.po"), "rb") as f:
		return {(m.id, m.context): m.string for m in read_po(f) if m.id}


def _ban_dich_en():
	# Dòng sau đè dòng trước, như frappe nạp tệp csv
	return {
		(r[0], r[2] if len(r) == 3 and r[2] else None): r[1]
		for r in read_csv_file(frappe.get_app_path("miyano_erp", "translations", "en.csv"))
		if len(r) in (2, 3)
	}


def _chay_patch(tren_site):
	"""Chạy patch với script trên site giả lập; trả về (script đã ghi theo tên khối, chữ in ra)."""
	da_ghi = {}
	with (
		patch.object(frappe.db, "exists", side_effect=lambda _dt, ten: ten in tren_site),
		patch.object(frappe.db, "get_value", side_effect=lambda _dt, ten, _truong: tren_site[ten]),
		patch.object(
			frappe.db,
			"set_value",
			side_effect=lambda _dt, ten, _truong, gia_tri, **_kw: da_ghi.__setitem__(ten, gia_tri),
		),
		redirect_stdout(io.StringIO()) as in_ra,
	):
		dich_cot_het_han.execute()
	return da_ghi, in_ra.getvalue()


class TestCotHetHan(FrappeTestCase):
	def test_tieu_de_cot_het_han_mang_ngu_canh_ngay_het_han(self):
		dashboard = _script_json(setup.KHOI_HTML_TONG_HOA_DON)
		danh_sach = _script_json(setup.KHOI_HTML_DANH_SACH)
		self.assertEqual(dashboard.count(COT_HET_HAN), 3)
		self.assertEqual(danh_sach.count(COT_HET_HAN), 1)
		for script in (dashboard, danh_sach):
			self.assertNotIn('__("Hết hạn")', script)

	def test_tieu_de_cot_blanket_order_qua_ham_dich(self):
		dashboard = _script_json(setup.KHOI_HTML_TONG_HOA_DON)
		self.assertIn('__("Hợp đồng"), __("Blanket Order"), __("Đã dùng")', dashboard)

	def test_dao_nguoc_ra_dung_script_dang_co_tren_site(self):
		for ten, sha1 in SCRIPT_TRUOC_SUA.items():
			with self.subTest(ten):
				self.assertEqual(hashlib.sha1(_script_truoc_sua(ten).encode("utf-8")).hexdigest(), sha1)

	def test_sua_script_truoc_sua_ra_dung_json(self):
		for ten in setup._SUA_COT_HET_HAN:
			with self.subTest(ten):
				self.assertEqual(setup.sua_script_cot_het_han(ten, _script_truoc_sua(ten)), _script_json(ten))

	def test_script_da_sua_hoac_da_doi_thi_de_nguyen(self):
		for ten in setup._SUA_COT_HET_HAN:
			with self.subTest(ten):
				self.assertIsNone(setup.sua_script_cot_het_han(ten, _script_json(ten)))
				self.assertIsNone(setup.sua_script_cot_het_han(ten, "const x = 1;"))

	def test_patch_thay_script_truoc_sua_va_bao_script_da_doi(self):
		da_ghi, in_ra = _chay_patch(
			{
				setup.KHOI_HTML_TONG_HOA_DON: _script_truoc_sua(setup.KHOI_HTML_TONG_HOA_DON),
				setup.KHOI_HTML_DANH_SACH: "const x = 1;",
			}
		)
		self.assertEqual(da_ghi, {setup.KHOI_HTML_TONG_HOA_DON: _script_json(setup.KHOI_HTML_TONG_HOA_DON)})
		self.assertIn(repr(setup.KHOI_HTML_DANH_SACH), in_ra)
		self.assertNotIn(repr(setup.KHOI_HTML_TONG_HOA_DON), in_ra)

	def test_patch_khong_dong_khoi_da_sua_hoac_chua_co(self):
		da_ghi, in_ra = _chay_patch({setup.KHOI_HTML_DANH_SACH: _script_json(setup.KHOI_HTML_DANH_SACH)})
		self.assertEqual((da_ghi, in_ra), ({}, ""))

	def test_ban_dich_tieng_nhat(self):
		ja = _ban_dich_ja()
		self.assertEqual(ja[("Hết hạn", "expiry date")], "有効期限")
		self.assertEqual(ja[("Hết hạn", None)], "期限切れ")
		self.assertEqual(ja[("Hết hạn", "status")], "期限切れ")

	def test_ban_dich_tieng_anh(self):
		en = _ban_dich_en()
		self.assertEqual(en[("Hết hạn", "expiry date")], "Expiry Date")
		self.assertEqual(en[("Hết hạn", None)], "Expired")
		self.assertEqual(en[("Hết hạn", "status")], "Expired")
