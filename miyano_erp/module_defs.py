# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Module Def của miyano_erp: một chỗ lo cho cả lúc cài lẫn lúc migrate, và kiểm tra site.

Module chuyển từ bản erpnext đã sửa sang app giữ nguyên tên, nên DB của site từng chạy bản đó
còn Module Def ghi `app_name = erpnext` (trên cloud 30/11/2026: TBYT, Warehouse Operations,
Supply Notification, Contract Management). Frappe không tự dọn các dòng này: bỏ module khỏi
`modules.txt` của erpnext rồi migrate thì Module Def vẫn còn. Chỉ `uninstall-app` mới xoá, và
xoá luôn bảng dữ liệu của mọi DocType trong module.

- `before_install` (hook ĐẦU TIÊN): `install_app` tạo Module Def cho mọi module của app bằng
  `insert` thường, gặp dòng có sẵn là DuplicateEntryError và hoàn tác cả lần cài. Hàm này ghi
  nhớ rồi xoá các dòng có sẵn để Frappe tạo lại cho miyano_erp. DocType, báo cáo và dữ liệu
  trỏ tới module bằng tên nên không bị đụng. Không để việc này cho patch được: `install-app`
  không chạy patch, chỉ đánh dấu là đã chạy.
- `ensure` (`before_migrate`, trước patch): tạo Module Def còn thiếu và chuyển Module Def đang
  ghi app khác về miyano_erp. Module không có DocType (Miyano Material Code, Miyano Buying
  Selling) thì migrate không tự tạo Module Def; thiếu thì lưu báo cáo của module lỗi
  LinkValidationError và Custom Field / Property Setter không gắn được module.
- Cả hai DỪNG nếu một app khác đã cài trên site vẫn khai cùng module: hai app cùng khai thì
  mọi hook của module chạy hai lần (thông báo gửi đôi, sổ vị trí ghi đôi).
- `kiem_tra` / `bao_cao`: liệt kê chỗ DB lệch code của các app đã cài. Chạy trên bản sao
  production trước khi go-live: `bench --site <site> execute miyano_erp.module_defs.bao_cao`.
"""

import glob
import os

import frappe
from frappe import _, scrub
from frappe.modules.import_file import read_doc_from_file

APP = "miyano_erp"

MO_TA = {
	"thieu": "Module được app khai nhưng site chưa có Module Def",
	"sai_app": "Module Def ghi app khác app đang khai module (install-app sẽ báo trùng)",
	"trung": "Module được hai app cùng khai (mọi hook của module chạy hai lần)",
	"mo_coi": "Module Def chuẩn mà không app nào đã cài khai (dòng thừa)",
	"tao_tay": "Module Def tạo tay trên site (custom): đưa vào code hoặc xoá",
	"doctype_mat_file": "DocType chuẩn không có file trong app: migrate xoá định nghĩa (bảng dữ liệu còn)",
	"report_mat_file": "Report chuẩn không có file trong app: migrate v16 xoá",
	"page_mat_file": "Page chuẩn không có file trong app: migrate v16 xoá",
	"cua_frappe": "Module Def do frappe v16 tạo hoặc bỏ lại khi nâng: không phải lỗi, không cần xử lý",
}

# Module Def không app nào khai mà KHÔNG phải tạo tay hay dòng thừa cần dọn (`cua_frappe`):
# - "Custom Workspaces", "Private" (custom = 1): frappe v16 tự tạo để chứa Workspace không có module
#   (`frappe/desk/doctype/workspace/workspace.py`, `ensure_module`; patch
#   `v16_0/backfill_workspace_module`). Workspace của site nằm trong đó, đừng xoá.
# - "Social": frappe v15 khai, v16 bỏ khỏi `modules.txt` nhưng migrate không xoá dòng Module Def.
MODULE_CUA_FRAPPE = {"Custom Workspaces", "Private", "Social"}


def app_cung_khai() -> dict[str, list[str]]:
	"""{module: [app khác]} cho module của miyano_erp mà app khác đã cài trên site cũng khai."""
	cua_app = set(frappe.get_module_list(APP))
	trung = {}
	for app in frappe.get_installed_apps(_ensure_on_bench=True):
		if app == APP:
			continue
		for module in frappe.get_module_list(app):
			if module in cua_app:
				trung.setdefault(module, []).append(app)
	return trung


def _dung_neu_app_khac_cung_khai():
	trung = app_cung_khai()
	if trung:
		ds = "; ".join(f'"{module}" ({", ".join(apps)})' for module, apps in trung.items())
		frappe.throw(
			_(
				"Modules of miyano_erp are still declared by another app in modules.txt: {0}. First update those apps to a version with the modules removed, then install or migrate miyano_erp. When two apps declare the same module, every hook of that module runs twice."
			).format(ds),
			title=_("Module Declared by Two Apps"),
		)


def before_install():
	_dung_neu_app_khac_cung_khai()
	co_san = dict(
		frappe.get_all(
			"Module Def",
			filters={"name": ["in", frappe.get_module_list(APP)]},
			fields=["name", "app_name"],
			as_list=True,
		)
	)
	frappe.flags.module_def_truoc_khi_cai = co_san
	if co_san:
		frappe.db.delete("Module Def", {"name": ["in", list(co_san)]})
		frappe.clear_cache()


def da_co_truoc_khi_cai(module: str) -> bool:
	"""Lúc cài: site đã có Module Def của module trước khi `before_install` xoá để Frappe tạo lại."""
	co_san = frappe.flags.module_def_truoc_khi_cai
	if co_san is None:
		return bool(frappe.db.exists("Module Def", module))
	return module in co_san


def ensure():
	_dung_neu_app_khac_cung_khai()
	for module in frappe.get_module_list(APP):
		hien_co = frappe.db.get_value("Module Def", module, ["app_name", "custom"], as_dict=True)
		if not hien_co:
			frappe.get_doc({"doctype": "Module Def", "module_name": module, "app_name": APP}).insert(
				ignore_permissions=True, ignore_if_duplicate=True
			)
		elif hien_co.app_name != APP or hien_co.custom:
			frappe.db.set_value("Module Def", module, {"app_name": APP, "custom": 0}, update_modified=False)


def kiem_tra() -> dict[str, list[dict]]:
	"""Chỗ Module Def, DocType, Report, Page trên site lệch code của các app đã cài (xem `MO_TA`)."""
	da_cai = frappe.get_installed_apps(_ensure_on_bench=True)
	khai = {}
	for app in da_cai:
		for module in frappe.get_module_list(app):
			khai.setdefault(module, []).append(app)
	defs = {d.name: d for d in frappe.get_all("Module Def", fields=["name", "app_name", "custom"])}
	ket_qua = {loai: [] for loai in MO_TA}
	_kiem_module_def(khai, defs, ket_qua)
	_kiem_file(khai, defs, da_cai, ket_qua)
	return ket_qua


def _kiem_module_def(khai, defs, ket_qua):
	for module, apps in khai.items():
		if len(apps) > 1:
			ket_qua["trung"].append({"module": module, "apps": apps})
		d = defs.get(module)
		if not d:
			ket_qua["thieu"].append({"module": module, "app_khai": apps[0]})
		elif d.app_name not in apps:
			ket_qua["sai_app"].append({"module": module, "app_name": d.app_name, "app_khai": apps[0]})
	for d in defs.values():
		if d.name in khai:
			continue
		if d.name in MODULE_CUA_FRAPPE:
			loai = "cua_frappe"
		else:
			loai = "tao_tay" if d.custom else "mo_coi"
		ket_qua[loai].append({"module": d.name, "app_name": d.app_name})


def _kiem_file(khai, defs, da_cai, ket_qua):
	# DocType: v15 tìm controller theo module (`<app của module>/<module>/doctype/<scrub(tên)>`),
	# không thấy là xoá. Đường đó có file thì v16 (dò theo tên) cũng thấy.
	for r in frappe.get_all("DocType", filters={"custom": 0}, fields=["name", "module"], order_by="name"):
		if not _co_controller(r.module, r.name, khai, defs, da_cai):
			ket_qua["doctype_mat_file"].append({"name": r.name, "module": r.module})
	# Report, Page: v16 dò theo tên trong file JSON, ở mọi module của mọi app đã cài.
	for loai, doctype, bo_loc in (
		("report_mat_file", "Report", {"is_standard": "Yes"}),
		("page_mat_file", "Page", {"standard": "Yes"}),
	):
		co_file = _ten_co_file(scrub(doctype), da_cai)
		for r in frappe.get_all(doctype, filters=bo_loc, fields=["name", "module"], order_by="name"):
			if r.name not in co_file:
				ket_qua[loai].append({"name": r.name, "module": r.module})


def _co_controller(module, doctype, khai, defs, da_cai) -> bool:
	"""Module thuộc app khai nó trong modules.txt, không có thì theo Module Def (như Frappe)."""
	app = (khai.get(module) or [None])[0] or (defs[module].app_name if module in defs else None)
	if not app or app not in da_cai:
		return False
	ten = scrub(doctype)
	return os.path.exists(frappe.get_app_path(app, scrub(module), "doctype", ten, f"{ten}.json"))


def _ten_co_file(thu_muc: str, da_cai) -> set[str]:
	"""Tên trong mọi file `<app>/**/<thu_muc>/**/*.json` của các app đã cài (như v16)."""
	ten = set()
	for app in da_cai:
		for duong_dan in glob.glob(f"{frappe.get_app_path(app)}/**/{thu_muc}/**/*.json", recursive=True):
			try:
				doc = read_doc_from_file(duong_dan)
			except (OSError, ValueError):
				continue
			if isinstance(doc, list):
				doc = doc[0] if doc else {}
			if isinstance(doc, dict) and doc.get("name"):
				ten.add(doc["name"])
	return ten


def bao_cao():
	"""In `kiem_tra` cho người đọc: `bench --site <site> execute miyano_erp.module_defs.bao_cao`."""
	ket_qua = kiem_tra()
	tong = sum(len(v) for loai, v in ket_qua.items() if loai != "cua_frappe")
	print(f"Kiểm tra Module Def trên site {frappe.local.site}: {tong} mục cần xem")
	for loai, mo_ta in MO_TA.items():
		if not ket_qua[loai]:
			continue
		print(f"\n[{loai}] {mo_ta}: {len(ket_qua[loai])}")
		for d in ket_qua[loai]:
			print("  - " + ", ".join(f"{k}={v}" for k, v in d.items()))
