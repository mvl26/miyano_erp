# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Cài và migrate miyano_erp trên site đã có Module Def trùng tên module của app.

Tình huống thật (kiểm kê DB cloud 30/11/2026): Module Def "TBYT", "Warehouse Operations",
"Supply Notification", "Contract Management" ghi `app_name = erpnext`, do bản erpnext đã sửa
tạo ra. ERPNext gốc không khai các module này, nhưng các dòng vẫn còn trong DB.

`frappe.installer.install_app` chạy các hook `before_install` rồi `add_module_defs`, tức là
`insert` thường: gặp dòng trùng thì DuplicateEntryError và hoàn tác cả lần cài. Site trắng
không có các dòng này nên không bao giờ thấy lỗi. Test ở đây dựng lại đúng trạng thái đó.
"""

from unittest.mock import patch

import frappe
from frappe.installer import add_module_defs
from frappe.tests.utils import FrappeTestCase

from miyano_erp import module_defs

APP = "miyano_erp"
# Module Def thuộc erpnext trên DB cloud, trùng tên module của app (kiểm kê 30/11/2026).
TREN_CLOUD = ("TBYT", "Warehouse Operations", "Supply Notification", "Contract Management")
CO = ("supply_notification_moi", "contract_management_moi", "buying_selling_moi", "module_def_truoc_khi_cai")


def _chay_before_install():
	"""Như `install_app`: mọi hook `before_install` của app, đúng thứ tự trong hooks.py."""
	for hook in frappe.get_hooks("before_install", app_name=APP):
		frappe.get_attr(hook)()


def _dung_module_def(dang_co: dict[str, str]):
	"""Trong các module của app, site chỉ có Module Def của `dang_co` ({module: app_name})."""
	frappe.db.delete("Module Def", {"name": ["in", frappe.get_module_list(APP)]})
	for module, app in dang_co.items():
		frappe.get_doc({"doctype": "Module Def", "module_name": module, "app_name": app}).db_insert()
	frappe.clear_cache()


def _erpnext_van_khai(*modules):
	"""Giả lập bản erpnext trên bench vẫn còn khai các module cho trước."""
	goc = frappe.get_module_list

	def get_module_list(app_name):
		ds = list(goc(app_name))
		return [*ds, *modules] if app_name == "erpnext" else ds

	return patch("frappe.get_module_list", side_effect=get_module_list)


class _Khung(FrappeTestCase):
	def tearDown(self):
		frappe.db.rollback()
		for co in CO:
			frappe.flags.pop(co, None)
		frappe.clear_cache()


class TestCaiDatModuleDef(_Khung):
	def test_cai_duoc_tren_db_cloud(self):
		"""Lỗi thật: `install-app` dừng ở DuplicateEntryError ('Module Def', 'TBYT')."""
		_dung_module_def({m: "erpnext" for m in TREN_CLOUD})
		_chay_before_install()
		try:
			add_module_defs(APP)
		except frappe.DuplicateEntryError as e:
			self.fail(f"install-app dừng ở bước tạo Module Def: {e}")
		for module in frappe.get_module_list(APP):
			with self.subTest(module):
				self.assertEqual(frappe.db.get_value("Module Def", module, "app_name"), APP)

	def test_cai_duoc_khi_moi_module_da_co_module_def(self):
		"""Module thêm sau này cũng được lo, kể cả dòng cũ đã ghi đúng app (lần cài hỏng trước)."""
		modules = frappe.get_module_list(APP)
		_dung_module_def({m: ("erpnext" if i % 2 else APP) for i, m in enumerate(modules)})
		_chay_before_install()
		try:
			add_module_defs(APP)
		except frappe.DuplicateEntryError as e:
			self.fail(f"install-app dừng ở bước tạo Module Def: {e}")

	def test_dung_khi_app_khac_van_khai_module(self):
		"""Hai app cùng khai một module thì mọi hook của module chạy hai lần."""
		_dung_module_def({"TBYT": "erpnext"})
		with _erpnext_van_khai("TBYT"):
			with self.assertRaises(frappe.ValidationError):
				_chay_before_install()
			with self.assertRaises(frappe.ValidationError):
				module_defs.ensure()

	def test_thong_bao_khong_gieo_lai_tren_site_da_co_module(self):
		"""Hàm chung xoá dòng cũ trước; `supply_notification` vẫn phải biết module đã có."""
		_dung_module_def({"Supply Notification": "erpnext"})
		_chay_before_install()
		self.assertIs(frappe.flags.supply_notification_moi, False)

	def test_thong_bao_gieo_tren_site_chua_co_module(self):
		_dung_module_def({})
		_chay_before_install()
		self.assertIs(frappe.flags.supply_notification_moi, True)


class TestMigrateModuleDef(_Khung):
	def test_migrate_chuyen_module_def_ve_app(self):
		"""Site đã cài app mà Module Def còn ghi app khác (Contract Management không có patch chuyển)."""
		_dung_module_def({m: "erpnext" for m in TREN_CLOUD})
		module_defs.ensure()
		for module in frappe.get_module_list(APP):
			with self.subTest(module):
				self.assertEqual(frappe.db.get_value("Module Def", module, "app_name"), APP)

	def test_ensure_chay_truoc_patch_khi_migrate(self):
		self.assertIn("miyano_erp.module_defs.ensure", frappe.get_hooks("before_migrate", app_name=APP))


class TestKiemTraModuleDef(_Khung):
	"""`bench --site <bản sao production> execute miyano_erp.module_defs.kiem_tra`."""

	def _modules(self, loai):
		return [d["module"] for d in module_defs.kiem_tra()[loai]]

	def _ten(self, loai):
		return [d["name"] for d in module_defs.kiem_tra()[loai]]

	def test_site_da_cai_khong_co_loi_cua_app(self):
		module_defs.ensure()
		ket_qua = module_defs.kiem_tra()
		cua_app = set(frappe.get_module_list(APP))
		for loai in (
			"thieu",
			"sai_app",
			"trung",
			"mo_coi",
			"doctype_mat_file",
			"report_mat_file",
			"page_mat_file",
		):
			with self.subTest(loai):
				self.assertFalse([d for d in ket_qua[loai] if d["module"] in cua_app])

	def test_bao_module_def_sai_app(self):
		module_defs.ensure()
		frappe.db.set_value("Module Def", "TBYT", "app_name", "erpnext", update_modified=False)
		self.assertIn("TBYT", self._modules("sai_app"))

	def test_bao_module_def_cua_app_khong_khai(self):
		"""Như "Einvoice" của erpnext trên cloud: ERPNext gốc không còn khai."""
		frappe.get_doc(
			{"doctype": "Module Def", "module_name": "Mo Coi Thu", "app_name": "erpnext"}
		).db_insert()
		self.assertIn("Mo Coi Thu", self._modules("mo_coi"))

	def test_bao_module_def_tao_tay(self):
		frappe.get_doc(
			{"doctype": "Module Def", "module_name": "Tao Tay Thu", "app_name": "frappe", "custom": 1}
		).db_insert()
		self.assertIn("Tao Tay Thu", self._modules("tao_tay"))

	def test_module_def_frappe_v16_tao_hoac_bo_lai_khong_tinh_la_loi(self):
		"""Sau khi nâng v16: "Custom Workspaces" (custom) do frappe tạo, "Social" frappe bỏ mà còn dòng."""
		for ten, app, custom in (("Custom Workspaces", None, 1), ("Social", "frappe", 0)):
			if ten in frappe.get_module_list("frappe"):
				continue  # frappe v15 còn khai "Social"
			if not frappe.db.exists("Module Def", ten):
				frappe.get_doc(
					{"doctype": "Module Def", "module_name": ten, "app_name": app, "custom": custom}
				).db_insert()
			with self.subTest(ten):
				self.assertIn(ten, self._modules("cua_frappe"))
				self.assertNotIn(ten, self._modules("tao_tay"))
				self.assertNotIn(ten, self._modules("mo_coi"))

	def test_bao_trung_khi_hai_app_cung_khai(self):
		with _erpnext_van_khai("TBYT"):
			self.assertIn("TBYT", self._modules("trung"))

	def test_bao_doctype_se_bi_migrate_xoa(self):
		"""v15 tìm controller theo module của DocType: app của module không có file thì migrate xoá."""
		frappe.db.set_value("DocType", "Location Allocation", "module", "Accounts", update_modified=False)
		self.assertIn("Location Allocation", self._ten("doctype_mat_file"))

	def test_bao_report_va_page_se_bi_migrate_xoa(self):
		"""v16 xoá Report / Page chuẩn mà không app đã cài nào có file JSON mang tên đó."""
		frappe.get_doc(
			{"doctype": "Report", "report_name": "Bao Cao Khong File", "is_standard": "Yes", "module": "TBYT"}
		).db_insert()
		frappe.get_doc(
			{"doctype": "Page", "page_name": "trang-khong-file", "standard": "Yes", "module": "TBYT"}
		).db_insert()
		self.assertIn("Bao Cao Khong File", self._ten("report_mat_file"))
		self.assertIn("trang-khong-file", self._ten("page_mat_file"))

	def test_khong_bao_nham_report_co_file_o_cho_khac(self):
		"""Lỗi thật trên site dev: thư mục không theo `scrub(tên)` ("Trial Balance (Simple)" nằm ở
		`trial_balance_simple/`), hoặc DB ghi module khác thư mục ("Maintenance Schedules")."""
		co_file = ("Trial Balance (Simple)", "Item Balance (Simple)", "Maintenance Schedules")
		tren_site = frappe.get_all("Report", filters={"name": ["in", co_file]}, pluck="name")
		if not tren_site:
			self.skipTest("site không có các báo cáo này")
		bao = set(self._ten("report_mat_file"))
		self.assertFalse(bao.intersection(tren_site))
