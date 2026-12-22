# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Script Report "Báo giá chưa chốt" cho đúng kết quả của Query Report gốc (câu SQL của bản xuất
site chính, `SQL_GOC`), và chạy được cả trên site không có Workflow cho Quotation: khi đó chỉ
thiếu cột "Bước duyệt".

Báo giá của kịch bản được ghi thẳng vào bảng (không qua nghiệp vụ ERPNext): báo cáo chỉ đọc.
"""

import importlib
from unittest.mock import patch

import frappe
from frappe.desk.query_report import run
from frappe.tests.utils import FrappeTestCase

from miyano_erp.miyano_reports.patches.v1_0 import chuyen_bao_cao

TEN = "Báo giá chưa chốt"
CONG_TY = "BGCC Công ty thử"

# Câu SQL của Query Report gốc, chép từ bản xuất site chính (trước đây ở `du_lieu/reports.json`).
SQL_GOC = (
	'select q.name as "Báo giá:Link/Quotation:140", q.customer_name as "Khách hàng:Data:220", '
	'q.quotation_to as "Đối tượng:Data:90", q.transaction_date as "Ngày báo giá:Date:100", '
	'q.valid_till as "Hiệu lực đến:Date:100", datediff(curdate(), q.transaction_date) as '
	'"Số ngày chờ:Int:90", q.status as "Trạng thái:Data:110", q.workflow_state as '
	'"Bước duyệt:Data:140", q.base_grand_total as "Giá trị:Currency:140", q.owner as '
	'"Người lập:Link/User:160" from `tabQuotation` q where q.docstatus in (0,1) and q.company = '
	"%(company)s and q.status not in ('Ordered','Lost','Cancelled','Expired') order by "
	"q.transaction_date desc"
)
COT_GOC = [
	"Báo giá:Link/Quotation:140",
	"Khách hàng:Data:220",
	"Đối tượng:Data:90",
	"Ngày báo giá:Date:100",
	"Hiệu lực đến:Date:100",
	"Số ngày chờ:Int:90",
	"Trạng thái:Data:110",
	"Bước duyệt:Data:140",
	"Giá trị:Currency:140",
	"Người lập:Link/User:160",
]
# Script Report trả cột dạng dict: nhãn là chuỗi gốc tiếng Anh dịch lúc chạy (site test lang=en),
# `fieldname` vẫn là scrub(nhãn tiếng Việt) của COT_GOC để cột đã lưu của người dùng còn khớp.
NHAN_COT = [
	"Quotation",
	"Customer",
	"Counterparty",
	"Quotation Date",
	"Valid Till",
	"Days Waiting",
	"Status",
	"Approval Step",
	"Value",
	"Prepared By",
]


def _cot_moi(goc, nhan):
	ten, kieu, rong = goc.split(":")
	kieu, _gach, tuy_chon = kieu.partition("/")
	cot = {"label": nhan, "fieldtype": kieu, "width": int(rong), "fieldname": frappe.scrub(ten)}
	if tuy_chon:
		cot["options"] = tuy_chon
	return cot


COT_MOI = [_cot_moi(goc, nhan) for goc, nhan in zip(COT_GOC, NHAN_COT, strict=True)]


def _bao_cao():
	duong_dan = frappe.scrub(TEN)
	return importlib.import_module(f"miyano_erp.miyano_reports.report.{duong_dan}.{duong_dan}")


def _chen(ten, **gia_tri):
	d = frappe.get_doc(
		{
			"doctype": "Quotation",
			"company": CONG_TY,
			"quotation_to": "Customer",
			"owner": "Administrator",
			**gia_tri,
		}
	)
	d.name = ten
	d.db_insert()


class TestBaoGiaChuaChot(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		_chen("BGCC-1", customer_name="KH nháp", transaction_date="2026-12-01", docstatus=0, status="Draft")
		_chen(
			"BGCC-2",
			customer_name="KH mở",
			transaction_date="2026-12-05",
			valid_till="2026-12-31",
			docstatus=1,
			status="Open",
			base_grand_total=1500000,
		)
		_chen(
			"BGCC-3",
			customer_name="KH đặt một phần",
			transaction_date="2026-11-20",
			docstatus=1,
			status="Partially Ordered",
			base_grand_total=200,
		)
		for ten, docstatus, status in (
			("BGCC-4", 1, "Ordered"),
			("BGCC-5", 1, "Lost"),
			("BGCC-6", 2, "Cancelled"),
			("BGCC-7", 1, "Expired"),
		):
			_chen(
				ten,
				customer_name="KH loại",
				transaction_date="2026-12-02",
				docstatus=docstatus,
				status=status,
			)
		_chen(
			"BGCC-8",
			company="BGCC Công ty khác",
			customer_name="KH công ty khác",
			transaction_date="2026-12-03",
			docstatus=1,
			status="Open",
		)

	def _ngay_cho(self, ngay):
		return frappe.db.sql("select datediff(curdate(), %s)", ngay)[0][0]

	def test_la_script_report_chuan_cua_module(self):
		bc = frappe.get_doc("Report", TEN)
		self.assertEqual(
			(bc.is_standard, bc.report_type, bc.module, bc.ref_doctype),
			("Yes", "Script Report", "Miyano Reports", "Quotation"),
		)
		self.assertFalse(bc.query)
		self.assertEqual(
			[(f.fieldname, f.fieldtype, f.options, f.default, f.mandatory) for f in bc.filters],
			[("company", "Link", "Company", "Miyano", 1)],
		)
		self.assertEqual(
			sorted(r.role for r in bc.roles),
			sorted(["Sales Manager", "Sales User", "Accounts Manager", "Accounts User", "System Manager"]),
		)

	def test_khong_co_workflow_thi_bo_cot_buoc_duyet(self):
		with patch.object(_bao_cao(), "co_buoc_duyet", return_value=False):
			cot, du_lieu = _bao_cao().execute({"company": CONG_TY})
		self.assertEqual(cot, [c for c in COT_MOI if c["fieldname"] != frappe.scrub("Bước duyệt")])
		self.assertEqual(
			du_lieu,
			[
				[
					"BGCC-2",
					"KH mở",
					"Customer",
					frappe.utils.getdate("2026-12-05"),
					frappe.utils.getdate("2026-12-31"),
					self._ngay_cho("2026-12-05"),
					"Open",
					1500000,
					"Administrator",
				],
				[
					"BGCC-1",
					"KH nháp",
					"Customer",
					frappe.utils.getdate("2026-12-01"),
					None,
					self._ngay_cho("2026-12-01"),
					"Draft",
					0,
					"Administrator",
				],
				[
					"BGCC-3",
					"KH đặt một phần",
					"Customer",
					frappe.utils.getdate("2026-11-20"),
					None,
					self._ngay_cho("2026-11-20"),
					"Partially Ordered",
					200,
					"Administrator",
				],
			],
		)

	def test_co_workflow_thi_lay_cot_buoc_duyet_dung_cho_cu(self):
		cau_sql = []
		that = frappe.db.sql

		def ghi_lai(sql, *a, **kw):
			cau_sql.append(sql)
			return that(sql.replace("q.workflow_state", "null"), *a, **kw)

		with (
			patch.object(_bao_cao(), "co_buoc_duyet", return_value=True),
			patch.object(frappe.db, "sql", side_effect=ghi_lai),
		):
			cot, du_lieu = _bao_cao().execute({"company": CONG_TY})
		self.assertEqual(cot, COT_MOI)
		self.assertIn("q.workflow_state", cau_sql[0])
		self.assertEqual([r[0] for r in du_lieu], ["BGCC-2", "BGCC-1", "BGCC-3"])
		self.assertTrue(all(len(r) == len(COT_GOC) and r[7] is None for r in du_lieu))

	def test_giong_query_report_goc_khi_site_co_workflow(self):
		if not frappe.get_meta("Quotation").has_field("workflow_state"):
			self.skipTest("Quotation không có workflow_state: câu SQL gốc không chạy được trên site này")
		cot, du_lieu = _bao_cao().execute({"company": CONG_TY})
		self.assertEqual(cot, COT_MOI)
		self.assertEqual(du_lieu, frappe.db.sql(SQL_GOC, {"company": CONG_TY}, as_list=True))

	def test_chay_qua_man_hinh_bao_cao(self):
		kq = run(TEN, filters={"company": CONG_TY}, ignore_prepared_report=True)
		self.assertEqual(
			[c["fieldname"] for c in kq["columns"]][:3],
			[frappe.scrub("Báo giá"), frappe.scrub("Khách hàng"), frappe.scrub("Đối tượng")],
		)
		self.assertEqual([r[0] for r in kq["result"]], ["BGCC-2", "BGCC-1", "BGCC-3"])

	def test_patch_chuyen_query_report_cua_site_thanh_bao_cao_cua_module(self):
		frappe.db.set_value(
			"Report",
			TEN,
			{"is_standard": "No", "report_type": "Query Report", "module": "Selling", "query": SQL_GOC},
		)
		chuyen_bao_cao.execute()
		self.assertEqual(
			frappe.db.get_value(
				"Report", TEN, ["is_standard", "report_type", "module", "query", "modified"], as_dict=True
			),
			{
				"is_standard": "Yes",
				"report_type": "Script Report",
				"module": "Miyano Reports",
				"query": None,
				"modified": frappe.utils.get_datetime("2000-01-01"),
			},
		)
		# Bước đồng bộ của migrate nạp lại bản trong file vì mốc `modified` của database đã cũ hơn.
		frappe.reload_doc("miyano_reports", "report", frappe.scrub(TEN))
		self.assertGreater(
			frappe.db.get_value("Report", TEN, "modified"), frappe.utils.get_datetime("2000-01-01")
		)
		self.test_la_script_report_chuan_cua_module()

	def test_patch_khong_dung_bao_cao_da_chuan(self):
		truoc = frappe.db.get_value("Report", TEN, "modified")
		chuyen_bao_cao.execute()
		self.assertEqual(frappe.db.get_value("Report", TEN, "modified"), truoc)

	def test_cai_dat_va_migrate_deu_chuyen(self):
		self.assertIn("miyano_erp.miyano_reports.setup.before_install", frappe.get_hooks("before_install"))
		with open(frappe.get_app_path("miyano_erp", "patches.txt"), encoding="utf-8") as f:
			dong = [x.strip() for x in f]
		self.assertLess(
			dong.index("miyano_erp.miyano_reports.patches.v1_0.chuyen_bao_cao"),
			dong.index("[post_model_sync]"),
		)
