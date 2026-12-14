# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""DocType và field của bot Telegram dựng đúng như bản tạo trên giao diện site `miyano`."""

import frappe
from frappe.tests.utils import FrappeTestCase

from miyano_erp.miyano_telegram import setup

DOCTYPES = {
	"Bot Miyano Log": {},
	"Telegram Tai Lieu": {},
	"Telegram Bot Settings": {"issingle": 1},
	"Telegram Bot Nhom": {"istable": 1},
	"Telegram Bot Nhan Vien": {"istable": 1},
	"Telegram Bot Khach Hang": {"istable": 1},
	"Telegram Bot Ticket Mau": {"istable": 1},
	"Telegram Tai Lieu Hang": {"istable": 1},
}


class TestTelegramDocTypes(FrappeTestCase):
	def test_doctypes_are_standard(self):
		for doctype, flags in DOCTYPES.items():
			meta = frappe.get_meta(doctype)
			self.assertEqual(meta.module, setup.MODULE, doctype)
			self.assertFalse(meta.custom, doctype)
			for key, value in flags.items():
				self.assertEqual(meta.get(key), value, f"{doctype}.{key}")

	def test_custom_fields(self):
		setup.after_migrate()
		setup.after_migrate()  # chạy lại không lỗi, không nhân đôi
		for doctype, fields in setup.CUSTOM_FIELDS.items():
			for field in fields:
				name = f"{doctype}-{field['fieldname']}"
				self.assertEqual(frappe.db.count("Custom Field", {"name": name}), 1)
				cf = frappe.get_doc("Custom Field", name)
				self.assertEqual(cf.fieldtype, field["fieldtype"])
				self.assertEqual(cf.insert_after, field["insert_after"])
				self.assertEqual(cf.module, setup.MODULE)
		self.assertTrue(frappe.get_meta("Contact").has_field("custom_telegram_id"))
		self.assertTrue(frappe.get_meta("Item").get_field("custom_ten_hay_goi").in_global_search)

	def test_settings_defaults_and_tables(self):
		settings = frappe.get_doc("Telegram Bot Settings")
		settings.set("nhom", [])
		settings.set("nhan_vien", [])
		settings.append("nhom", {"chat_id": "-100123", "ten_nhom": "_Test nhóm"})
		settings.append("nhan_vien", {"telegram_id": "42", "ho_ten": "_Test"})
		settings.append("ticket_mau", {"noi_dung": "_Test yêu cầu chung"})
		settings.save()

		settings = frappe.get_doc("Telegram Bot Settings")
		self.assertEqual(settings.nhom[-1].loai, "Nội bộ")
		self.assertEqual(settings.nhan_vien[-1].xac_nhan_don, 1)
		self.assertEqual(settings.ticket_mau[-1].noi_dung, "_Test yêu cầu chung")
		frappe.db.rollback()

	def test_tai_lieu_and_log(self):
		doc = frappe.get_doc(
			{
				"doctype": "Telegram Tai Lieu",
				"nhom": "_Test nhóm",
				"chat_id": "-100123",
				"tom_tat": "_Test đơn",
				"hang_hoa": [{"ten_hang": "Cup", "so_luong": 2, "khop": "Chưa khớp"}],
			}
		).insert()
		self.assertEqual(doc.trang_thai, "Đã đọc")
		self.assertEqual(len(doc.hang_hoa), 1)

		log = frappe.get_doc(
			{"doctype": "Bot Miyano Log", "cau_hoi": "_Test hỏi", "loai": "Hỏi đáp", "ket_qua": "Thành công"}
		).insert()
		self.assertEqual(frappe.db.get_value("Bot Miyano Log", log.name, "cau_hoi"), "_Test hỏi")
		frappe.db.rollback()
