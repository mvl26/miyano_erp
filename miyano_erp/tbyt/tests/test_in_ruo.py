# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Dòng "Chỉ dùng cho nghiên cứu (RUO)" trên mẫu in Phiếu giao hàng, Hóa đơn bán hàng (FR-20, TC-56)."""

from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import today

from miyano_erp.tbyt import core_patches
from miyano_erp.tbyt.tests.test_item_fields import make_item

CONG_TY = "Miyano"
LOAI_PHIEU = ("Delivery Note", "Sales Invoice")
NHAN = "Chỉ dùng cho nghiên cứu (RUO)"
DONG = f"<br><i>{NHAN}</i>"
MAU_MIYANO = {
	"Delivery Note": "Miyano - Phiếu xuất kho kiêm BBBG (V4)",
	"Sales Invoice": "Miyano - Hoá đơn",
}


class TestInRuo(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		core_patches.apply()

	def setUp(self):
		self.addCleanup(frappe.db.rollback)
		cam_commit = patch.object(frappe.db, "commit", side_effect=AssertionError("test không được commit"))
		cam_commit.start()
		self.addCleanup(cam_commit.stop)
		self.addCleanup(frappe.clear_messages)

		self.suffix = frappe.generate_hash(length=6)
		khach = frappe.new_doc("Customer")
		khach.customer_name = f"_Test TBYT RUO {self.suffix}"
		khach.customer_group = frappe.db.get_value("Customer Group", {"is_group": 0})
		self.khach = khach.insert(ignore_permissions=True).name
		self.ruo = self._mat_hang("RUO", tbyt_ruo=1)
		self.thuong = self._mat_hang("THUONG")

	def _mat_hang(self, ma, tbyt_ruo=0):
		# Tên khác mã: mẫu chỉ in mã hàng thì không được coi là đã in tên.
		ma_hang = f"_TEST-TBYT-IN-{ma}-{self.suffix}"
		item = make_item(ma_hang, item_name=self._ten(ma)).name
		frappe.db.set_value("Item", item, "tbyt_ruo", tbyt_ruo)
		return item

	def _ten(self, ma):
		return f"Ten hang {ma} {self.suffix}"

	def _phieu(self, doctype, *hang):
		doc = frappe.new_doc(doctype)
		doc.update({"company": CONG_TY, "customer": self.khach, "currency": "VND", "posting_date": today()})
		for item in hang:
			doc.append("items", {"item_code": item, "qty": 1, "rate": 1000})
		return doc.insert(ignore_permissions=True)

	def _ten_trong_db(self, doc):
		return frappe.get_all(
			f"{doc.doctype} Item", filters={"parent": doc.name}, pluck="item_name", order_by="idx"
		)

	def _mau_in(self, doctype):
		"""Mọi mẫu in đang bật dựng được ở máy chủ, cộng mẫu "Standard"."""
		return [
			"Standard",
			*frappe.get_all(
				"Print Format",
				filters={"doc_type": doctype, "disabled": 0, "print_format_type": "Jinja"},
				pluck="name",
			),
		]

	def _in(self, doctype, ten, mau):
		"""HTML bản in; None nếu mẫu chuẩn của ERPNext trỏ tới tệp không còn (Sales Invoice Print trên v16)."""
		try:
			return frappe.get_print(doctype, ten, print_format=mau)
		except frappe.TemplateNotFoundError:
			return None

	def test_hai_mau_in(self):  # TC-56
		for doctype in LOAI_PHIEU:
			phieu = self._phieu(doctype, self.ruo, self.thuong)
			co_ten_hang = []
			for mau in self._mau_in(doctype):
				with self.subTest(doctype=doctype, mau=mau):
					if (html := self._in(doctype, phieu.name, mau)) is None:
						continue
					# Mẫu không in tên hàng (chứng từ thuế, sổ đối chiếu...) thì không có chỗ cho dòng RUO.
					in_ten = self._ten("THUONG") in html and mau != "Standard"
					if in_ten:
						co_ten_hang.append(mau)
						self.assertEqual(html.count(NHAN), 1)
					else:
						self.assertLessEqual(html.count(NHAN), 1)
					self.assertNotIn("&lt;br&gt;", html)
					self.assertNotIn("&lt;i&gt;", html)
					self.assertNotIn(f"{self._ten('RUO')}{NHAN}", html)  # không dính liền vào tên hàng
			self.assertTrue(co_ten_hang, f"{doctype}: không mẫu nào in tên hàng")

	def test_mau_miyano_mac_dinh_giu_the(self):
		"""Hai mẫu đang dùng: dòng RUO xuống dòng, in nghiêng, nằm trong ô tên hàng."""
		for doctype, mau in MAU_MIYANO.items():
			with self.subTest(mau=mau):
				phieu = self._phieu(doctype, self.ruo, self.thuong)
				html = frappe.get_print(doctype, phieu.name, print_format=mau)
				self.assertIn(f"<td>{self._ten('RUO')} {DONG}</td>", html)
				self.assertIn(f"<td>{self._ten('THUONG')}</td>", html)
				self.assertEqual(html.count(NHAN), 1)

	def test_hang_thuong(self):
		for doctype in LOAI_PHIEU:
			phieu = self._phieu(doctype, self.thuong)
			for mau in self._mau_in(doctype):
				with self.subTest(doctype=doctype, mau=mau):
					self.assertNotIn(NHAN, self._in(doctype, phieu.name, mau) or "")

	def test_goi_hai_lan_khong_them_hai_dong(self):
		phieu = self._phieu("Delivery Note", self.ruo, self.thuong)
		phieu.run_method("before_print", frappe._dict())
		phieu.run_method("before_print", frappe._dict())
		self.assertEqual(phieu.items[0].item_name.count(NHAN), 1)
		self.assertTrue(phieu.items[0].item_name.endswith(DONG))
		self.assertEqual(phieu.items[1].item_name, self._ten("THUONG"))

	def test_doc_co_item_name_rong(self):
		phieu = self._phieu("Delivery Note", self.ruo)
		phieu.items[0].item_name = None
		phieu.run_method("before_print", frappe._dict())
		self.assertIn(NHAN, phieu.items[0].item_name)

	def test_khong_ghi_vao_db(self):
		for doctype in LOAI_PHIEU:
			with self.subTest(doctype=doctype):
				phieu = self._phieu(doctype, self.ruo)
				frappe.get_print(doctype, phieu.name)
				self.assertEqual(self._ten_trong_db(phieu), [self._ten("RUO")])

	def test_luu_sau_khi_in_khong_mang_dong_ruo(self):
		"""Người gọi đưa chính đối tượng đang giữ vào `get_print` rồi lưu, duyệt, sửa sau duyệt, hủy."""
		phieu = self._phieu("Delivery Note", self.ruo)
		for thao_tac in ("save", "submit", "save", "cancel"):
			with self.subTest(thao_tac=thao_tac, docstatus=phieu.docstatus):
				phieu.run_method("before_print", frappe._dict())
				getattr(phieu, thao_tac)()
				self.assertEqual(self._ten_trong_db(phieu), [self._ten("RUO")])

	def test_hoa_don_dien_tu_khong_mang_dong_ruo(self):
		from miyano_erp.miyano_einvoice.builder import create_from_sales_invoice
		from miyano_erp.miyano_einvoice.tests import test_fixtures

		hoa_don = test_fixtures.make_sales_invoice(
			items=[{"item_code": self.ruo, "item_name": self._ten("RUO"), "qty": 1, "rate": 100000}]
		)
		frappe.get_print("Sales Invoice", hoa_don.name, doc=hoa_don)
		chung_tu = frappe.get_doc("Fast EInvoice Document", create_from_sales_invoice(hoa_don.name))
		self.assertEqual([d.item_name for d in chung_tu.lines], [self._ten("RUO")])
