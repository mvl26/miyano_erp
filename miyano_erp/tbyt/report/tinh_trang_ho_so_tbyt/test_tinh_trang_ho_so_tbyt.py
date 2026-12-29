# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Báo cáo tổng hợp — cơ chế kiểm soát chính vì hệ thống không chặn nghiệp vụ.

Cột "Hồ sơ cấp lô" tồn tại để bù cho việc trạng thái Item cố ý bỏ qua CQ và CO:
nếu không có cột này thì hai chứng từ BB ở cả bốn phân loại sẽ không ai theo dõi.
"""

import frappe
from frappe.tests.utils import FrappeTestCase

from miyano_erp.tbyt import constants
from miyano_erp.tbyt.doctype.tbyt_marketing_authorization.test_tbyt_marketing_authorization import (
	make_authorization,
)
from miyano_erp.tbyt.report.tinh_trang_ho_so_tbyt.tinh_trang_ho_so_tbyt import execute
from miyano_erp.tbyt.tests.test_expiry import make_regulatory_document
from miyano_erp.tbyt.tests.test_item_fields import make_item
from miyano_erp.tbyt.tests.test_status import upload_everything_required

AUTH_DOCTYPE = "TBYT Marketing Authorization"


def _make_batch(item_code, batch_id):
	doc = frappe.new_doc("Batch")
	doc.item = item_code
	doc.batch_id = batch_id
	doc.insert(ignore_permissions=True)
	return doc


class TestTinhTrangHoSoTBYT(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		from miyano_erp.tbyt.setup import setup_tbyt_masters

		setup_tbyt_masters()

	def setUp(self):
		self.suffix = frappe.generate_hash(length=6)
		self.auth = make_authorization(so_luu_hanh=f"_TEST-SLH-RPT-{self.suffix}", phan_loai="B")
		self.item = make_item(f"_TEST-TBYT-RPT-{self.suffix}", la_thiet_bi_y_te=1, so_luu_hanh=self.auth.name)

	def _row(self, rows):
		return next((r for r in rows if r["item_code"] == self.item.name), None)

	def test_report_lists_medical_items(self):
		_columns, rows = execute({})
		self.assertIsNotNone(self._row(rows))

	def test_report_counts_missing_required_documents(self):
		_columns, rows = execute({})
		row = self._row(rows)
		self.assertGreater(row["bb_thieu"], 0)

	def test_report_counts_drop_as_documents_arrive(self):
		_columns, before_rows = execute({})
		before = self._row(before_rows)["bb_thieu"]
		make_regulatory_document("hdsd_tieng_viet", AUTH_DOCTYPE, self.auth.name)
		_columns, after_rows = execute({})
		self.assertEqual(self._row(after_rows)["bb_thieu"], before - 1)

	def test_report_reports_batch_level_coverage_separately(self):
		"""CQ và CO không tính vào chỉ báo của Item, chỉ thống kê theo lô."""
		_columns, rows = execute({})
		row = self._row(rows)
		self.assertIn("ho_so_lo", row)
		self.assertEqual(row["ho_so_lo"], "No batches yet")

	def test_report_counts_batch_coverage_when_batches_exist(self):
		"""Site gần như không có Batch nào — phải tự dựng để chạm nhánh đếm thật.

		Một lô đủ cả CQ lẫn CO, một lô thiếu CO: kỳ vọng "1/2 lô", không phải
		nhánh rỗng "Chưa có lô".
		"""
		frappe.db.set_value("Item", self.item.name, "has_batch_no", 1)
		batch_ok = _make_batch(self.item.name, f"_TEST-LO-OK-{self.suffix}")
		batch_thieu = _make_batch(self.item.name, f"_TEST-LO-THIEU-{self.suffix}")
		make_regulatory_document("cq_chung_nhan_chat_luong", "Batch", batch_ok.name)
		make_regulatory_document("co_chung_nhan_xuat_xu", "Batch", batch_ok.name)
		make_regulatory_document("cq_chung_nhan_chat_luong", "Batch", batch_thieu.name)

		_columns, rows = execute({})
		row = self._row(rows)
		self.assertEqual(row["ho_so_lo"], "1/2 batches")

	def test_filter_only_incomplete_hides_complete_items(self):
		_columns, rows = execute({"chi_hien_thieu": 1})
		self.assertTrue(all(r["chi_bao_chung_tu"] != constants.CHUNG_TU_DU for r in rows))

	def test_batch_paperwork_does_not_keep_a_complete_item_in_the_filter(self):
		"""QĐ-05: CQ, CO xét ở Phiếu nhập, lô thiếu không làm mặt hàng thành thiếu hồ sơ."""
		upload_everything_required(self.item, self.auth)
		frappe.db.set_value("Item", self.item.name, "has_batch_no", 1)
		_make_batch(self.item.name, f"_TEST-LO-GAP-{self.suffix}")

		_columns, rows = execute({"chi_hien_thieu": 1})
		self.assertIsNone(self._row(rows))
		_columns, rows = execute({})
		self.assertEqual(self._row(rows)["ho_so_lo"], "0/1 batches")

	def test_filter_by_device_class(self):
		_columns, rows = execute({"phan_loai": "B"})
		self.assertTrue(all(r["phan_loai_tbyt"] == "B" for r in rows))
		self.assertIsNotNone(self._row(rows))

	def test_filter_by_device_class_uses_live_authorization_value_not_stale_fetch(self):
		"""`phan_loai_tbyt` là fetch_from, chỉ đồng bộ khi Item được lưu lại.

		Đổi phân loại thẳng dưới DB (bỏ qua việc lưu Item) để mô phỏng bản sao bị
		cũ, rồi kỳ vọng bộ lọc vẫn tìm thấy mặt hàng theo phân loại MỚI vì báo
		cáo phải đọc `phan_loai` sống từ số lưu hành, không tin bản fetch cũ.
		"""
		frappe.db.set_value(AUTH_DOCTYPE, self.auth.name, "phan_loai", "C")
		self.assertEqual(frappe.db.get_value("Item", self.item.name, "phan_loai_tbyt"), "B")

		_columns, rows = execute({"phan_loai": "C"})
		row = self._row(rows)
		self.assertIsNotNone(row, "Đổi phân loại trên số lưu hành phải phản ánh ngay trong bộ lọc")
		self.assertEqual(row["phan_loai_tbyt"], "C")

	def test_columns_expose_the_expiry_horizon(self):
		columns, _rows = execute({})
		fieldnames = {c["fieldname"] for c in columns}
		self.assertIn("ngay_het_han_gan_nhat", fieldnames)
		self.assertIn("chung_tu_het_han", fieldnames)

	def test_ngay_het_han_gan_nhat_bo_qua_loai_khong_tinh_han(self):
		for loai, han in (("giay_uy_quyen_csh", "2027-01-01"), ("mau_nhan_hang_hoa", "2030-01-01")):
			make_regulatory_document(loai, AUTH_DOCTYPE, self.auth.name, khong_thoi_han=0, ngay_het_han=han)
		_columns, rows = execute({})
		self.assertEqual(str(self._row(rows)["ngay_het_han_gan_nhat"]), "2030-01-01")

	def test_bb_and_nc_missing_counts_are_unaffected_by_th_rows_appearing(self):
		"""`_count_missing` không được đếm TH — dù resolver giờ luôn trả dòng đó.

		Trước khi resolver trả dòng TH ngay cả lúc chưa có giấy, `bb_thieu` và
		`nc_thieu` đã đúng. Bài test này canh rằng con số đó KHÔNG đổi vì có thêm
		dòng TH lọt vào danh sách chứng từ đã phân giải.
		"""
		from miyano_erp.tbyt.report.tinh_trang_ho_so_tbyt.tinh_trang_ho_so_tbyt import _count_missing
		from miyano_erp.tbyt.resolver import get_item_documents

		documents = get_item_documents(self.item.name)
		th_rows = [d for d in documents if d["level"] == constants.LEVEL_TH]
		self.assertTrue(th_rows, "Ca kiem tra vo nghia neu khong co dong TH nao trong danh muc")
		self.assertTrue(all(not r["document"] for r in th_rows))

		counts = _count_missing(documents)
		self.assertNotIn(constants.LEVEL_TH, counts)

		_columns, rows = execute({})
		row = self._row(rows)
		self.assertEqual(row["bb_thieu"], counts[constants.LEVEL_BB])
		self.assertEqual(row["nc_thieu"], counts[constants.LEVEL_NC])
