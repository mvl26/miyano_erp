# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""`khuyen_mai.danh_dau_hang_khuyen_mai` phải cho kết quả GIỐNG HỆT Server Script gốc "HĐĐT - Hàng
khuyến mại đơn giá 0" của site chính: cùng một chứng từ đưa qua script gốc (chạy trong sandbox
của Frappe) và qua hàm của module, rồi so mọi dòng."""

import json
import os
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils.safe_exec import safe_exec

from miyano_erp.miyano_einvoice import khuyen_mai
from miyano_erp.patches.v1_0 import tat_script_hddt_khuyen_mai

GOC = os.path.join(os.path.dirname(__file__), "goc", "server_scripts.json")
COT = (
	"item_name",
	"qty",
	"price",
	"discount_rate",
	"discount_amount",
	"amount",
	"tax_amount",
	"is_promotion",
	"process_type",
	"note",
)
DONG = [
	{"item_name": "Bán thường", "qty": 2, "price": 100000, "amount": 200000, "tax_amount": 16000},
	{"item_name": "Tặng, đơn giá 0", "qty": 1, "price": 0},
	{"item_name": "Chiết khấu hết tiền", "qty": 3, "price": 50000, "discount_amount": 150000, "amount": 0},
	{"item_name": "Chiết khấu 100%", "qty": 1, "price": 70000, "discount_rate": 100, "tax_amount": 5600},
	{"item_name": "Còn lệch dưới 1 đồng", "qty": 3, "price": 33333.4, "discount_amount": 100000},
	{"item_name": "Còn đúng 1 đồng", "qty": 1, "price": 1},
	{"item_name": "Số lượng 0", "qty": 0, "price": 0},
	{"item_name": "Dòng ghi chú (tính chất 4)", "qty": 1, "price": 0, "process_type": "4"},
	{"item_name": "Đã là khuyến mại", "qty": 1, "price": 0, "process_type": "2"},
	{"item_name": "Đã có ghi chú (Hàng khuyến mại không thu tiền)", "qty": 1, "price": 0},
	{"item_name": "Tên rất dài " * 13, "qty": 1, "price": 0},
	{"item_name": None, "qty": 5, "price": 0, "process_type": None},
]
# (loại hóa đơn, trạng thái, khoá sửa) → có áp dụng không
CHUNG_TU = [
	("Hóa đơn gốc", "01 - Nháp", 0),
	("Hóa đơn gốc", "02 - Đã xem nháp", 0),
	("Hóa đơn thay thế", None, 0),
	("Hóa đơn gốc", "03 - Đã phát hành", 0),
	("Hóa đơn gốc", "01 - Nháp", 1),
	("Hóa đơn điều chỉnh", "01 - Nháp", 0),
]


def _script_goc():
	with open(GOC, encoding="utf-8") as f:
		return json.load(f)[0]


def _chung_tu(loai, trang_thai, khoa):
	return frappe.get_doc(
		{
			"doctype": "Fast EInvoice Document",
			"invoice_type": loai,
			"status": trang_thai,
			"is_edit_locked": khoa,
			"lines": [dict(d) for d in DONG],
		}
	)


def _dong(doc):
	return [{k: line.get(k) for k in COT} for line in doc.lines]


class TestKhuyenMai(FrappeTestCase):
	def test_moi_chung_tu_nhu_script_goc(self):
		script = _script_goc()["script"]
		so_dong_doi = []
		for loai, trang_thai, khoa in CHUNG_TU:
			goc, moi, nguyen = (_chung_tu(loai, trang_thai, khoa) for _ in range(3))
			with patch("frappe.utils.safe_exec.is_safe_exec_enabled", return_value=True):
				safe_exec(script, None, {"doc": goc})
			khuyen_mai.danh_dau_hang_khuyen_mai(moi)
			self.assertEqual(_dong(goc), _dong(moi), (loai, trang_thai, khoa))
			so_dong_doi.append(sum(a != b for a, b in zip(_dong(moi), _dong(nguyen), strict=True)))
		# Ba chứng từ đầu được áp dụng (có dòng đổi), ba chứng từ sau thì không.
		self.assertEqual([bool(n) for n in so_dong_doi], [True, True, True, False, False, False])
		self.assertEqual(len(set(so_dong_doi[:3])), 1)

	def test_dong_hang_tang(self):
		doc = _chung_tu("Hóa đơn gốc", "01 - Nháp", 0)
		khuyen_mai.danh_dau_hang_khuyen_mai(doc)
		tang, thuong = doc.lines[3], doc.lines[0]
		self.assertEqual(
			(
				tang.price,
				tang.discount_rate,
				tang.tax_amount,
				tang.is_promotion,
				tang.process_type,
				tang.note,
			),
			(0, 0, 0, 1, "2", khuyen_mai.NOTE),
		)
		self.assertEqual(tang.item_name, "Chiết khấu 100% (Hàng khuyến mại không thu tiền)")
		self.assertEqual(
			(thuong.price, thuong.is_promotion or 0, thuong.item_name), (100000, 0, "Bán thường")
		)
		self.assertEqual(len(doc.lines[10].item_name), 140)

	def test_noi_dung_su_kien_va_patch(self):
		goc = _script_goc()
		self.assertEqual(
			(goc["reference_doctype"], goc["doctype_event"]), ("Fast EInvoice Document", "Before Validate")
		)
		self.assertEqual(
			frappe.get_hooks("doc_events")["Fast EInvoice Document"]["before_validate"],
			["miyano_erp.miyano_einvoice.khuyen_mai.danh_dau_hang_khuyen_mai"],
		)
		self.assertEqual(tat_script_hddt_khuyen_mai.SERVER_SCRIPTS, (goc["name"],))
