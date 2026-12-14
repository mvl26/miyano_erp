# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Vá hàm lõi ERPNext để các luồng mua hàng đọc NCC mặc định từ bảng Supplier Items.

Bên fork mvl26 (PR #30, V1.7) các hàm dưới đây được sửa thẳng trong erpnext để đọc dòng
tích `is_default` của Supplier Items thay cho cột `Item Default.default_supplier`. Patch
`move_default_supplier_to_item_supplier` đã xoá trống cột cũ trên site, nên chạy erpnext
gốc mà không vá thì PO không tự điền NCC, Yêu cầu vật tư không lọc được theo NCC, Kế
hoạch sản xuất không điền NCC gia công.

Hook không làm được (các hàm này được gọi thẳng, không qua sự kiện), nên vá theo cùng
cách `miyano_erp/access/core_patches.py`:

- so sha256 mã nguồn hàm gốc (`inspect.getsource`) với các bản đã xem lại — ERPNext
  v15.83.0 (bản của công ty), v15.127.0, v15.128.0 (production từ 10/12/2026), v16.63.0.
  Khác hết thì KHÔNG vá và ghi lỗi: người nâng cấp phải đọc lại hàm gốc rồi cập nhật bản vá
  và mã băm;
- `edits`: thay đoạn neo (có đúng một lần) trong mã nguồn hàm gốc, biên dịch lại trong
  không gian tên của module gốc — giữ nguyên decorator (`frappe.whitelist`...) và phần còn
  lại của hàm; hoặc `factory`: nhận hàm gốc, trả hàm thay thế. Bản hàm gốc mà đoạn neo khác
  hẳn thì khai ở `bien_the` (mã băm của bản đó và `edits` riêng);
- hàm gốc bị xoá từ một bản erpnext (`bo_tu_erpnext`) thì từ bản đó không vá, không báo lỗi,
  chỉ ghi vào `BO_QUA`;
- gắn đè lên module hoặc lớp, và lên các module đã import thẳng tên hàm (`also_bound_in`).

Site còn chạy erpnext của fork (`erpnext_has_rule`) thì erpnext đã tự làm việc này: không vá.

`apply()` chạy lại nhiều lần không sao; hook `before_request`, `before_job`, `before_tests`
gọi nó. Lệnh chạy tay (`bench execute`, `bench console`) phải gọi `apply()` trước.
"""

import ast
import hashlib
import importlib
import inspect
import sys
import textwrap
from dataclasses import dataclass, field

import frappe

from miyano_erp.miyano_material_code import is_active

_DEFAULTS = "miyano_erp.miyano_material_code.default_supplier"


@dataclass(frozen=True)
class CorePatch:
	key: str
	module: str
	attr: str  # "ham" hoặc "Lop.phuong_thuc"
	sha256: tuple[str, ...]  # các bản hàm gốc đã xem lại
	reason: str
	edits: tuple[tuple[str, str], ...] = ()  # (đoạn neo, đoạn thay)
	factory: str | None = None  # hàm trong tệp này: nhận hàm gốc, trả hàm thay thế
	also_bound_in: tuple[str, ...] = field(default_factory=tuple)
	# Bản hàm gốc có đoạn neo khác: ((các mã băm), edits). Dùng thay `edits` cho đúng các mã băm đó.
	bien_the: tuple[tuple[tuple[str, ...], tuple[tuple[str, str], ...]], ...] = ()
	# erpnext từ bản chính này không còn hàm gốc: không vá, không báo lỗi.
	bo_tu_erpnext: int | None = None


PATCHES = (
	CorePatch(
		key="ncc_get_item_defaults",
		module="erpnext.stock.doctype.item.item",
		attr="get_item_defaults",
		sha256=("b1f9fde1c49ed6cdcbffeff3227fdb80f9b0fce9f2628c7730595731ce3ee2a0",),
		factory="_wrap_get_item_defaults",
		reason="get_item_details điền NCC của dòng chứng từ mua từ `default_supplier` ở đây.",
		also_bound_in=(
			"erpnext.stock.get_item_details",
			"erpnext.stock.doctype.material_request.material_request",
			"erpnext.buying.doctype.purchase_order.purchase_order",
			"erpnext.selling.doctype.sales_order.sales_order",
			"erpnext.manufacturing.doctype.production_plan.production_plan",
			"erpnext.manufacturing.doctype.work_order.work_order",
			"erpnext.manufacturing.doctype.blanket_order.blanket_order",
			"erpnext.stock.doctype.stock_entry.stock_entry",
			"erpnext.subcontracting.doctype.subcontracting_receipt.subcontracting_receipt",
			"erpnext.accounts.doctype.subscription.subscription",
			"erpnext.assets.doctype.asset_capitalization.asset_capitalization",
		),
	),
	CorePatch(
		key="ncc_buying_controller",
		module="erpnext.controllers.buying_controller",
		attr="BuyingController.set_supplier_from_item_default",
		sha256=(
			"9883e443a9578247cc29c91c04ac9b0aaa7bf3cc5b8a4af52aae82274b1d5ba6",  # v15.83.0
			"ddf96839a80b827e42a13d4b64b32695268676437a4f00b189a3d1bd0c012273",  # v15.127 = v15.128 = v16.63
		),
		edits=(
			(
				"""				supplier = frappe.db.get_value(
					"Item Default", {"parent": d.item_code, "company": self.company}, "default_supplier"
				)
""",
				f"""				from {_DEFAULTS} import get_default_supplier

				supplier = get_default_supplier(d.item_code)
""",
			),
		),
		reason="Chứng từ mua chưa có NCC thì lấy NCC mặc định của vật tư đầu tiên.",
	),
	CorePatch(
		key="ncc_production_plan",
		module="erpnext.manufacturing.doctype.production_plan.production_plan",
		attr="ProductionPlan.set_default_supplier_for_subcontracting_order",
		sha256=("47a310d45bc54edbe0db09f7432e557c355075e14a3dde8713d1c6007cc30fb2",),
		edits=(
			(
				"""		default_supplier = frappe._dict(
			frappe.get_all(
				"Item Default",
				fields=["parent", "default_supplier"],
				filters={"parent": ("in", items), "default_supplier": ("is", "set")},
				as_list=1,
			)
		)
""",
				f"""		from {_DEFAULTS} import get_default_suppliers

		default_supplier = get_default_suppliers(items)
""",
			),
		),
		reason="Kế hoạch sản xuất điền NCC gia công từ NCC mặc định của bán thành phẩm.",
	),
	CorePatch(
		key="ncc_mr_items_of_supplier",
		module="erpnext.stock.doctype.material_request.material_request",
		attr="get_items_based_on_default_supplier",
		sha256=("fea6a5f0000bc5c1d48676aff75f92f4ccbf810f40568875d8a16e2d986d3e81",),  # v15.83 = v15.128
		edits=(
			(
				"""	supplier_items = [
		d.parent
		for d in frappe.db.get_all(
			"Item Default", {"default_supplier": supplier, "parenttype": "Item"}, "parent"
		)
	]

	return supplier_items
""",
				f"""	from {_DEFAULTS} import get_items_with_default_supplier

	return get_items_with_default_supplier(supplier)
""",
			),
		),
		# v16.63.0: kiểm quyền "select" trên Item, lấy ứng viên từ Item Default rồi chỉ giữ vật tư
		# người dùng được xem. Chỉ thay nguồn ứng viên, giữ hai bước kiểm quyền.
		bien_the=(
			(
				("466b4b9967b59dc713494b3f036fea584255acc97ff3657d9ca310f72bfc973b",),  # v16.63.0
				(
					(
						"""	supplier_items = frappe.get_all(
		"Item Default", {"default_supplier": supplier, "parenttype": "Item"}, pluck="parent"
	)
""",
						f"""	from {_DEFAULTS} import get_items_with_default_supplier

	supplier_items = get_items_with_default_supplier(supplier)
""",
					),
				),
			),
		),
		reason="Yêu cầu vật tư → PO theo NCC: danh sách vật tư nhận NCC đó làm mặc định.",
	),
	CorePatch(
		key="ncc_mr_supplier_query",
		module="erpnext.stock.doctype.material_request.material_request",
		attr="get_default_supplier_query",
		sha256=("4b1b9a8b023a4a8d6320a5f4317b1db30ff213a511891c11104e0518aa08faf2",),  # v15.83 = v15.128
		# erpnext v16 xoá hàm này và hộp chọn NCC gọi nó: nút tạo PO từ Yêu cầu vật tư tự chia vật
		# tư theo NCC mặc định (`get_item_default_suppliers` → `get_item_defaults`, đã vá ở
		# `ncc_get_item_defaults`).
		bo_tu_erpnext=16,
		edits=(
			(
				"""	item_list = []
	for d in doc.items:
		item_list.append(d.item_code)

	supplier = frappe.qb.DocType("Supplier")
	item_default = frappe.qb.DocType("Item Default")
	query = (
		frappe.qb.from_(supplier)
		.left_join(item_default)
		.on(supplier.name == item_default.default_supplier)
		.select(item_default.default_supplier)
		.where(
			(item_default.parent.isin(item_list))
			& (item_default.default_supplier.notnull())
			& (supplier[searchfield].like(f"%{txt}%"))
		)
		.offset(start)
		.limit(page_len)
	)
""",
				f"""	from {_DEFAULTS} import get_default_suppliers

	default_suppliers = set(get_default_suppliers([d.item_code for d in doc.items]).values())
	if not default_suppliers:
		return []

	supplier = frappe.qb.DocType("Supplier")
	query = (
		frappe.qb.from_(supplier)
		.select(supplier.name)
		.where((supplier.name.isin(default_suppliers)) & (supplier[searchfield].like(f"%{{txt}}%")))
		.offset(start)
		.limit(page_len)
	)
""",
			),
		),
		reason="Yêu cầu vật tư → PO theo NCC: hộp chọn NCC chỉ gợi ý NCC mặc định của các dòng.",
	),
	CorePatch(
		key="ncc_quotation_comparison",
		module="erpnext.buying.report.supplier_quotation_comparison.supplier_quotation_comparison",
		attr="set_default_supplier",
		sha256=(
			"1bb1ad6a6516be092f02ba7e84aaf5c3f782d8c6188ffc82b2ac258102597184",  # v15.83.0
			"d25a2606fa47daaa4eb049ba5f974771b281242d54b81550823cb39a4b01cfa2",  # v15.127 = v15.128 = v16.63
		),
		factory="_replace_quotation_set_default_supplier",
		reason=(
			'Nút "Set Default Supplier" của báo cáo so sánh báo giá ghi vào vật tư (cần quyền '
			"sửa vật tư), không ghi thẳng vào Item Default nữa."
		),
	),
)

APPLIED: dict[str, bool] = {}
FAILED: dict[str, str] = {}
BO_QUA: dict[str, str] = {}  # bản vá không áp dụng cho bản erpnext đang chạy (`bo_tu_erpnext`)


def source_hash(func) -> str:
	return hashlib.sha256(inspect.getsource(func).encode()).hexdigest()


def patched_source(source: str, edits) -> str:
	for old, new in edits:
		count = source.count(old)
		if count != 1:
			raise ValueError(f"đoạn neo có {count} lần (cần đúng 1): {old!r}")
		source = source.replace(old, new)
	return source


def apply():
	if not is_active():
		return
	for patch in PATCHES:
		if patch.key in APPLIED or patch.key in FAILED or patch.key in BO_QUA:
			continue
		try:
			_apply(patch)
		except Exception as e:
			_fail(patch, f"lỗi khi vá: {e!r}")


def _resolve(patch: CorePatch):
	module = importlib.import_module(patch.module)
	*cls, name = patch.attr.split(".")
	owner = getattr(module, cls[0]) if cls else module
	return module, owner, name


def _erpnext_major() -> int:
	import erpnext

	return int(erpnext.__version__.split(".")[0])


def edits_for(patch: CorePatch, actual: str):
	"""`edits` cho bản hàm gốc có mã băm `actual`; None nếu bản đó chưa được xem lại."""
	if actual in patch.sha256:
		return patch.edits
	return next((edits for hashes, edits in patch.bien_the if actual in hashes), None)


def _apply(patch: CorePatch):
	if patch.bo_tu_erpnext and _erpnext_major() >= patch.bo_tu_erpnext:
		BO_QUA[patch.key] = f"erpnext {_erpnext_major()} không còn {patch.module}.{patch.attr}"
		return

	module, owner, name = _resolve(patch)
	original = getattr(owner, name)
	if getattr(original, "_miyano_core_patch", None) == patch.key:
		APPLIED[patch.key] = True
		return

	actual = source_hash(original)
	edits = edits_for(patch, actual)
	if edits is None:
		_fail(
			patch, f"hàm gốc {patch.module}.{patch.attr} đã đổi (sha256 {actual}), bản vá chưa được xem lại"
		)
		return

	if patch.factory:
		replacement = globals()[patch.factory](original)
	else:
		replacement = _compile(original, module, patched_source(inspect.getsource(original), edits))
	replacement._miyano_core_patch = patch.key
	replacement._miyano_original = original
	setattr(owner, name, replacement)
	for other in patch.also_bound_in:
		other_module = importlib.import_module(other)
		if getattr(other_module, name, None) is original:
			setattr(other_module, name, replacement)
	APPLIED[patch.key] = True


def _compile(original, module, source: str):
	"""Biên dịch `source` (một `def`, có thể kèm decorator) với globals của module gốc."""
	tree = ast.parse(textwrap.dedent(source))
	ast.increment_lineno(tree, original.__code__.co_firstlineno - 1)
	namespace: dict = {}
	exec(compile(tree, inspect.getsourcefile(original), "exec"), vars(module), namespace)
	func = namespace[original.__name__]
	func.__qualname__ = original.__qualname__
	return func


def _fail(patch: CorePatch, message: str):
	FAILED[patch.key] = message
	print(f"miyano_erp.miyano_material_code.core_patches: KHÔNG vá {patch.key}: {message}", file=sys.stderr)


# --- Hàm thay thế ------------------------------------------------------------------------


def _wrap_get_item_defaults(original):
	def get_item_defaults(item_code, company):
		from frappe.utils import cint

		out = original(item_code, company)
		# NCC mặc định khai ở bảng Supplier Items (tab Purchasing), không còn ở Item Defaults.
		item = frappe.get_cached_doc("Item", item_code)
		out["default_supplier"] = next(
			(row.supplier for row in item.get("supplier_items") or [] if cint(row.is_default)), None
		)
		return out

	return get_item_defaults


def _replace_quotation_set_default_supplier(original):
	@frappe.whitelist()
	def set_default_supplier(item_code, supplier, company=None):
		# NCC mặc định khai ở bảng Supplier Items của vật tư, không còn theo từng công ty.
		from miyano_erp.miyano_material_code.default_supplier import set_default_supplier

		return set_default_supplier(item_code, supplier)

	return set_default_supplier
