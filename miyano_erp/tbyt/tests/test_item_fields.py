# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Các trường TBYT trên mặt hàng.

Thiếu số lưu hành hay chứng từ đều không chặn lưu: chưa có số thì mặt hàng ở trạng
thái "TBYT, chờ NCC bổ sung" và không mua bán được (xem `test_trang_thai`).
"""

import re

import frappe
from frappe.tests.utils import FrappeTestCase

from miyano_erp.tbyt import trang_thai
from miyano_erp.tbyt.constants import ITEM_STATUS_AUTH_PENDING, TT_CHO_NCC
from miyano_erp.tbyt.doctype.tbyt_marketing_authorization.test_tbyt_marketing_authorization import (
	make_authorization,
)

MEDICAL_GROUP = "_Test Nhom TBYT"


def make_item_group(name=MEDICAL_GROUP, la_tbyt=1):
	if frappe.db.exists("Item Group", name):
		doc = frappe.get_doc("Item Group", name)
		if doc.la_tbyt != la_tbyt:
			doc.la_tbyt = la_tbyt
			doc.save(ignore_permissions=True)
		return name
	doc = frappe.new_doc("Item Group")
	doc.item_group_name = name
	doc.parent_item_group = "All Item Groups"
	doc.is_group = 0
	doc.la_tbyt = la_tbyt
	doc.insert(ignore_permissions=True)
	return doc.name


def make_item(item_code, **kwargs):
	doc = frappe.new_doc("Item")
	doc.item_code = item_code
	doc.item_name = kwargs.get("item_name", item_code)
	doc.item_group = kwargs.get("item_group", make_item_group())
	doc.stock_uom = kwargs.get("stock_uom", "Nos")
	doc.is_stock_item = 0
	if "la_thiet_bi_y_te" in kwargs:
		doc.la_thiet_bi_y_te = kwargs["la_thiet_bi_y_te"]
	if "so_luu_hanh" in kwargs:
		doc.so_luu_hanh = kwargs["so_luu_hanh"]
	doc.insert(ignore_permissions=True)
	return doc


class TestItemTBYTFields(FrappeTestCase):
	def setUp(self):
		self.suffix = frappe.generate_hash(length=6)
		self.auth = make_authorization(so_luu_hanh=f"_TEST-SLH-ITEM-{self.suffix}", phan_loai="C")

	def test_server_never_infers_the_medical_flag(self):
		"""Server cố ý KHÔNG suy cờ từ nhóm hàng — gợi ý là việc của form.

		Trường Check không phân biệt được "chưa khai" với "cố ý bỏ tích", nên mọi
		suy đoán phía server đều có nguy cơ ghi đè lựa chọn của người dùng. Nhập
		hàng loạt vào nhóm y tế mà tự bật cờ thì mọi dòng sẽ hỏng vì thiếu số lưu
		hành — cùng một cái bẫy, ở quy mô lớn hơn.
		"""
		item = make_item(f"_TEST-TBYT-NOINFER-{self.suffix}", item_group=make_item_group())
		self.assertEqual(item.la_thiet_bi_y_te, 0)

	def test_medical_group_without_the_flag_warns_but_never_sets_it(self):
		"""Không suy cờ, nhưng cũng không im lặng: lỗ hổng nhập hàng loạt phải kêu lên.

		Một lần Data Import 500 dòng thiếu cột `la_thiet_bi_y_te` sinh ra 500 mặt
		hàng vắng mặt khỏi cả báo cáo lẫn job đêm. Cảnh báo là cách duy nhất phơi
		bày chuyện đó mà không ghi đè lựa chọn của người dùng.
		"""
		group = make_item_group()
		frappe.clear_messages()
		item = make_item(f"_TEST-TBYT-GRPWARN-{self.suffix}", item_group=group)

		self.assertEqual(item.la_thiet_bi_y_te, 0)
		self.assertEqual(frappe.db.get_value("Item", item.name, "la_thiet_bi_y_te"), 0)
		messages = frappe.get_message_log()
		self.assertTrue(
			any(group in str(m) and "NOT tracked" in str(m) for m in messages),
			f"Phải cảnh báo mặt hàng nằm ngoài diện theo dõi, message log: {messages}",
		)

	def test_non_medical_group_leaves_the_flag_off(self):
		group = make_item_group("_Test Nhom Thuong", la_tbyt=0)
		item = make_item(f"_TEST-TBYT-PLAIN-{self.suffix}", item_group=group)
		self.assertEqual(item.la_thiet_bi_y_te, 0)

	def test_medical_item_without_authorization_waits_for_the_supplier(self):
		"""SRS mục 3.1: chưa có số vẫn lưu được, nhưng chờ NCC bổ sung và chưa mua bán."""
		item = make_item(f"_TEST-TBYT-NOAUTH-{self.suffix}", la_thiet_bi_y_te=1)
		self.assertEqual(frappe.db.get_value("Item", item.name, "tbyt_trang_thai"), TT_CHO_NCC)
		self.assertEqual(item.tinh_trang_ho_so, ITEM_STATUS_AUTH_PENDING)

	def test_device_class_is_fetched_from_the_authorization(self):
		"""Suy ra, không nhập tay — hai item cùng số lưu hành không thể khai lệch loại."""
		item = make_item(f"_TEST-TBYT-CLASS-{self.suffix}", so_luu_hanh=self.auth.name)
		self.assertEqual(item.phan_loai_tbyt, "C")

	def test_device_class_field_is_read_only(self):
		meta = frappe.get_meta("Item")
		self.assertEqual(meta.get_field("phan_loai_tbyt").read_only, 1)

	def test_lua_chon_chi_doc_sau_khi_da_phan_loai(self):
		"""FR-01 điểm 3: cùng điều kiện với `trang_thai._giu_truong_he_thong`, mặt hàng mới thì chọn được."""
		self.assertEqual(
			frappe.get_meta("Item").get_field("tbyt_lua_chon").read_only_depends_on,
			'eval:!doc.__islocal && doc.tbyt_trang_thai && doc.tbyt_trang_thai!="Chưa phân loại"',
		)

	def test_form_hoi_dung_cac_truong_then_chot(self):
		"""item.js chép danh sách trường then chốt để hỏi trước khi lưu."""
		with open(
			frappe.get_app_path("miyano_erp", "public", "js", "tbyt", "item.js"), encoding="utf-8"
		) as f:
			khoi = re.search(r"const TBYT_THEN_CHOT_PHAN_LOAI = \[(.*?)\];", f.read(), re.S)[1]
		self.assertEqual(tuple(re.findall(r'"(\w+)"', khoi)), trang_thai.THEN_CHOT_PHAN_LOAI)
		self.assertEqual(
			trang_thai.THEN_CHOT,
			(*trang_thai.THEN_CHOT_PHAN_LOAI, "so_luu_hanh", trang_thai.NCC_MAC_DINH),
			"tbyt_sap_tat_mua_ban trong item.js xét riêng số lưu hành và NCC mặc định",
		)

	def test_authorization_is_only_mandatory_for_medical_items(self):
		group = make_item_group("_Test Nhom Thuong", la_tbyt=0)
		item = make_item(f"_TEST-TBYT-OPTIONAL-{self.suffix}", item_group=group)
		self.assertFalse(item.so_luu_hanh)

	def test_explicit_untick_in_a_medical_group_is_respected(self):
		"""Phụ kiện trong nhóm y tế: bỏ tích là thao tác chính đáng, không được ghi đè.

		Đây là ca mà bản đầu bỏ lọt — nhóm hàng bật cờ, người dùng tắt đi, và hệ thống
		phải nghe theo người dùng chứ không phải nhóm hàng.
		"""
		item = make_item(
			f"_TEST-TBYT-UNTICK-{self.suffix}",
			item_group=make_item_group(),
			la_thiet_bi_y_te=0,
		)
		self.assertEqual(item.la_thiet_bi_y_te, 0)
		self.assertFalse(item.so_luu_hanh)

	def test_explicit_tick_in_a_non_medical_group_is_respected(self):
		group = make_item_group("_Test Nhom Thuong", la_tbyt=0)
		item = make_item(
			f"_TEST-TBYT-TICK-{self.suffix}",
			item_group=group,
			la_thiet_bi_y_te=1,
			so_luu_hanh=self.auth.name,
		)
		item.reload()
		item.item_name = "Doi ten"
		item.save(ignore_permissions=True)
		self.assertEqual(item.la_thiet_bi_y_te, 1)
