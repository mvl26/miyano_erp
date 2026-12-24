# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Ô mã hàng của báo giá, phiếu nhập, phiếu giao, hóa đơn khi đang kiểm soát (FR-15 điểm 5, 6)."""

import json

import frappe
from frappe.desk.search import search_widget
from frappe.tests.utils import FrappeTestCase

from miyano_erp.tbyt.tests.test_item_fields import make_item
from miyano_erp.tbyt.tests.tien_ich import (
	bat_kiem_soat,
	chup_cai_dat,
	tao_nguoi,
	tat_kiem_soat,
	tra_cai_dat,
)

GOC = "erpnext.controllers.queries.item_query"
TIM = "miyano_erp.tbyt.tim_mat_hang.tim_mat_hang"


class TestTimMatHang(FrappeTestCase):
	def setUp(self):
		self.addCleanup(tra_cai_dat, chup_cai_dat())
		self.addCleanup(frappe.db.rollback)
		self.addCleanup(frappe.set_user, "Administrator")
		bat_kiem_soat()
		self.suffix = frappe.generate_hash(length=6)
		self.thuong = self._mat_hang("A", co=1, da_khai=1)
		self.bi_tat = self._mat_hang("B", co=0, da_khai=1)
		self.co_tay = self._mat_hang("C", co=1, da_khai=0)
		self.khong_dung = self._mat_hang("D", co=0, da_khai=0)

	def _mat_hang(self, ma, co, da_khai):
		item = make_item(f"_TEST-TBYT-TIM-{ma}-{self.suffix}").name
		frappe.db.set_value(
			"Item",
			item,
			{
				"is_purchase_item": co,
				"is_sales_item": co,
				"tbyt_dung_de_mua": da_khai,
				"tbyt_dung_de_ban": da_khai,
			},
		)
		return item

	def _tim(self, txt=None, query=TIM, start=0, page_length=20, **loc):
		loc = loc or {"is_purchase_item": 1}
		# Như ô Link: bộ lọc đi qua HTTP thành chuỗi JSON.
		dong = search_widget(
			"Item", txt or self.suffix, query, start=start, page_length=page_length, filters=json.dumps(loc)
		)
		return [d[0] for d in dong]

	def test_co_bat_hoac_da_khai(self):
		mong_doi = sorted([self.thuong, self.bi_tat, self.co_tay])
		for co in ("is_purchase_item", "is_sales_item"):
			self.assertEqual(sorted(self._tim(**{co: 1, "has_variants": 0, "supplier": None})), mong_doi)

	def test_giu_dieu_kien_loc_khac(self):
		khac = frappe.db.get_value("Item Group", {"is_group": 0, "name": ["!=", "_"]}, "name")
		frappe.db.set_value("Item", self.bi_tat, "item_group", khac)
		frappe.db.set_value("Item", [self.thuong, self.co_tay], "item_group", "All Item Groups")
		self.assertEqual(self._tim(is_purchase_item=1, item_group=["in", [khac]]), [self.bi_tat])
		frappe.db.set_value("Item", self.bi_tat, "disabled", 1)
		self.assertEqual(self._tim(is_purchase_item=1, item_group=["in", [khac]]), [])

	def test_khong_co_loc_co_thi_nhu_goc(self):
		loc = {"has_variants": 0}
		self.assertEqual(self._tim(**loc), self._tim(query=GOC, **loc))

	def test_chua_kich_hoat_thi_nhu_goc(self):
		tat_kiem_soat()
		self.assertEqual(self._tim(), self._tim(query=GOC))
		self.assertNotIn(self.bi_tat, self._tim())

	def test_phan_trang(self):
		ca = self._tim()
		self.assertEqual([self._tim(start=i, page_length=1) for i in range(4)], [[ma] for ma in ca] + [[]])
		self.assertEqual(self._tim(page_length=2) + self._tim(start=2, page_length=2), ca)

	def test_go_thang_ma(self):
		"""v16 kiểm lại mã vừa gõ bằng chính query của ô."""
		try:
			from frappe.client import validate_link_and_fetch
		except ImportError:
			self.skipTest("frappe v15 không kiểm link theo bộ lọc")

		def kiem(ma):
			return validate_link_and_fetch("Item", ma, query=TIM, filters={"is_sales_item": 1}).get("name")

		for ma in (self.thuong, self.bi_tat, self.co_tay):
			self.assertEqual(kiem(ma), ma)
		self.assertIsNone(kiem(self.khong_dung))

	def test_quyen_item(self):
		mua = tao_nguoi(f"tbyt-tim-{self.suffix}@example.com", "Purchase User")
		frappe.get_doc(
			{"doctype": "User Permission", "user": mua, "allow": "Item", "for_value": self.bi_tat}
		).insert(ignore_permissions=True)
		frappe.set_user(mua)
		self.assertEqual(self._tim(), [self.bi_tat])
