# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Vá hàm lõi ERPNext cho RBAC (module Access) — bậc 3 của thang thay sửa lõi.

Trên bản erpnext đã sửa, RBAC sửa thẳng 5 hàm lõi (commit d7a0bdc, đánh dấu "Miyano RBAC"):

- 4 hàm tạo bút toán hệ thống (chênh lệch tỷ giá, đối trừ công nợ, phân bổ tạm ứng, ghi nhận
  doanh thu phân bổ) đặt ``flags.ignore_permissions`` lên JE trước khi lưu, để workflow WF-JE
  và quyền JE của người đang thao tác không chặn bút toán do hệ thống tự sinh;
- ``update_child_qty_rate`` ("Update Items" trên SO/PO đã duyệt) kiểm giá H2 ngay trong vòng
  lặp, trước khi ghi từng dòng, vì ``parent.save()`` ở cuối không còn thấy giá cũ.

Bậc 1 (Custom Field, Property Setter) và bậc 2 (hook) không làm được: cờ phải gắn lên chính
JE được tạo bên trong hàm, trước lần kiểm quyền đầu tiên của ``save()`` (hook chạy sau đó), và
kiểm giá phải chạy giữa vòng lặp. Bọc hàm từ ngoài cũng không làm được. Vì vậy bản vá CHÈN
đúng các dòng đó vào mã nguồn hàm gốc:

1. lấy mã nguồn hàm gốc (``inspect.getsource``) và so sha256 với các mã băm đã xem lại: ERPNext
   v15.83.0 (bản erpnext của công ty sau khi gỡ RBAC giống hệt), v15.128.0 (production từ
   10/12/2026), v16.63.0. Khác mã băm (nâng ERPNext, ai đó sửa lõi) thì KHÔNG vá và ghi lỗi:
   người nâng cấp phải đọc lại hàm gốc, sửa đoạn neo rồi thêm mã băm. Đoạn neo chọn sao cho
   khớp mọi bản đã xem lại;
2. thay từng đoạn neo — mỗi đoạn phải có đúng một lần trong hàm — bằng đoạn có thêm dòng RBAC;
3. biên dịch lại trong không gian tên của module gốc (cùng import, cùng hằng) rồi gắn đè lên
   module hoặc lớp, và lên các module đã import thẳng tên hàm (``also_bound_in``).

Trên v15.83.0, hàm thu được giống từng ký tự với hàm trong bản erpnext đã sửa, chỉ khác đường
dẫn ``miyano_erp.access``. ``tests/test_core_patches.py`` khoá kết quả vá của từng bản bằng mã băm. Bản vá có hiệu lực cho
cả tiến trình (mọi site tiến trình đó phục vụ), như code của bản erpnext đã sửa.

``apply()`` chạy lại nhiều lần không sao. Hook ``before_request`` và ``before_job`` của app gọi
nó, nên mọi request và mọi job nền đều chạy hàm đã vá. Lệnh chạy tay (``bench execute``,
``bench console``) không qua hai hook đó: gọi ``miyano_erp.access.core_patches.apply()`` trước.
"""

import ast
import hashlib
import importlib
import inspect
import sys
import textwrap
from dataclasses import dataclass, field

JE_FLAG_NOTE = "# Miyano RBAC: JE hệ thống, không qua WF-JE — xem miyano_erp/access/workflow_guard.py"


@dataclass(frozen=True)
class CorePatch:
	key: str
	module: str
	attr: str  # "ham" hoặc "Lop.phuong_thuc"
	sha256: tuple[str, ...]  # mã nguồn hàm gốc đã xem lại
	edits: tuple[tuple[str, str], ...]  # (đoạn neo, đoạn thay) — đoạn neo có đúng một lần
	reason: str
	also_bound_in: tuple[str, ...] = field(default_factory=tuple)


PATCHES = (
	CorePatch(
		key="je_he_thong_doanh_thu_phan_bo",
		module="erpnext.accounts.deferred_revenue",
		attr="book_revenue_via_journal_entry",
		sha256=(
			"c66da74eabaab4f3492869691b1e127292c24e28003056691556dcee12677e83",  # v15.83.0 = v15.128.0
			# v16.63.0: chỉ đổi `frappe.db.commit()` thành `if not frappe.in_test`, ngoài đoạn neo.
			"da11297ed40f73e713f6e0ab16245a943c34699262054089b5ef77919e0ccb9d",
		),
		edits=(
			(
				"\ttry:\n\t\tjournal_entry.save()\n",
				f"\ttry:\n\t\t{JE_FLAG_NOTE}\n\t\tjournal_entry.flags.ignore_permissions = True\n"
				"\t\tjournal_entry.save()\n",
			),
		),
		reason="JE ghi nhận doanh thu / chi phí phân bổ do hệ thống tạo, không qua WF-JE.",
	),
	CorePatch(
		key="je_he_thong_doi_tru_cong_no",
		module="erpnext.accounts.doctype.payment_reconciliation.payment_reconciliation",
		attr="reconcile_dr_cr_note",
		sha256=(
			"a8dc5bc49a965fef0608e046e245dc4eb5fb8c192ab7a4b403bcac780a9bb72b",  # v15.83.0
			# v15.128.0 = v16.63.0: thêm kiểm `outstanding_amount` đầu vòng lặp, tham chiếu của JE
			# chênh lệch tỷ giá đổi sang `jv.doctype, jv.name`. Không đụng đoạn neo.
			"c86d15615aa8af0aa3f6fbb811bc981a4cd932f62d5bee96e0a03e6dddff3bfc",
		),
		edits=(
			(
				"\t\tjv.is_system_generated = True\n\t\tjv.submit()\n",
				f"\t\tjv.is_system_generated = True\n\t\t{JE_FLAG_NOTE}\n"
				"\t\tjv.flags.ignore_permissions = True\n\t\tjv.submit()\n",
			),
		),
		reason="JE đối trừ Credit/Debit Note khi đối soát công nợ do hệ thống tạo, không qua WF-JE.",
	),
	CorePatch(
		key="je_he_thong_chenh_lech_ty_gia",
		module="erpnext.accounts.utils",
		attr="create_gain_loss_journal",
		sha256=(
			"b795a325655128d3f1c16679953270abf51a0bb6d2144c89cf0b7447f6df3d75",  # v15.83.0
			# v15.128.0 = v16.63.0: thêm tham số `project`, ghi vào hai dòng JE. Không đụng đoạn neo.
			"9d6d5f60235d3f495f9b1d1d7b18d29337f30d5c1fc46a717a5cafe8db23ac7e",
		),
		edits=(
			(
				'\tjournal_entry.append("accounts", journal_account)\n\n\tjournal_entry.save()\n',
				'\tjournal_entry.append("accounts", journal_account)\n\n'
				f"\t{JE_FLAG_NOTE}\n\tjournal_entry.flags.ignore_permissions = True\n"
				"\tjournal_entry.save()\n",
			),
		),
		reason="JE chênh lệch tỷ giá do hệ thống tạo, không qua WF-JE.",
		# Hai module này import thẳng tên hàm ở đầu tệp.
		also_bound_in=(
			"erpnext.controllers.accounts_controller",
			"erpnext.accounts.doctype.payment_reconciliation.payment_reconciliation",
		),
	),
	CorePatch(
		key="je_he_thong_phan_bo_tam_ung",
		module="erpnext.controllers.accounts_controller",
		attr="AccountsController.create_advance_and_reconcile",
		sha256=(
			"5062b084cd2b89d06210d3d563440c1dc768b07c719e38d6c2406938f19659d3",  # v15.83.0 = v15.128.0
			# v16.63.0: tính bút toán cho cả hoá đơn trả hàng (`_set_je_amounts`). Không đụng đoạn neo.
			"fa1c55dc0bcfb4c3acc78c8ed60c96537f49a9fc8acf12b16f20f64bca3ef437",
		),
		edits=(
			(
				'\t\tjv.append("accounts", advance_entry)\n\n\t\tjv.save()\n',
				'\t\tjv.append("accounts", advance_entry)\n\n'
				f"\t\t{JE_FLAG_NOTE}\n\t\tjv.flags.ignore_permissions = True\n\t\tjv.save()\n",
			),
		),
		reason="JE phân bổ tạm ứng khi bên đối tác có Party Link do hệ thống tạo, không qua WF-JE.",
	),
	CorePatch(
		key="h2_kiem_gia_update_items",
		module="erpnext.controllers.accounts_controller",
		attr="update_child_qty_rate",
		sha256=(
			"44ed404b6c5dd6305c9f672dd289dc098db9af88f0eadffdc138158cd03f1b64",  # v15.83.0
			# v15.128.0, v16.63.0: thêm kiểm trạng thái, mô tả dòng, `had_mapped_discount` ngay sau
			# `parent = ...`; giảm giá tính lại theo `rate_with_margin`. Vòng lặp vẫn lấy dòng cũ rồi
			# tính giá, đặt `ignore_validate_update_after_submit`, ghi dòng: ba đoạn neo sau còn đúng
			# chỗ. `check_update_item` không so giảm giá nên cách tính giảm giá mới không ảnh hưởng.
			"e04987d10c87be79771865f943b8d76f9f7c1ef34ea9aa037793ab64760727f0",  # v15.128.0
			"3b8acf416730669235f95cec7c524313b6bc7ac5e4b6f18c19bb1b205d606d84",  # v16.63.0
		),
		edits=(
			(
				# Không kèm dòng trống sau: từ v15.128 dòng sau là `had_mapped_discount = ...`.
				"\tparent = frappe.get_doc(parent_doctype, parent_doctype_name)\n",
				"\tparent = frappe.get_doc(parent_doctype, parent_doctype_name)\n\n"
				"\t# Miyano RBAC H2 — xem miyano_erp/access/pricing_guard.py: giá dòng sửa/thêm ở đây phải được kiểm TRƯỚC khi\n"
				"\t# dòng được ghi, vì `parent.save()` ở cuối đọc lại các dòng đã ghi nên không còn thấy giá cũ.\n"
				"\tfrom miyano_erp.access.pricing_guard import REPRICE_FIELDS, check_update_item\n",
			),
			(
				"\t\t\tchild_item = get_new_child_item(d)\n",
				"\t\t\tchild_item = get_new_child_item(d)\n\t\t\told_price = None  # Miyano RBAC H2\n",
			),
			(
				'\t\t\tchild_item = frappe.get_doc(parent_doctype + " Item", d.get("docname"))\n',
				'\t\t\tchild_item = frappe.get_doc(parent_doctype + " Item", d.get("docname"))\n'
				"\t\t\t# Miyano RBAC H2 — giá trị dòng trước khi vòng lặp sửa (xem miyano_erp/access/pricing_guard.py)\n"
				"\t\t\told_price = frappe._dict({f: child_item.get(f) for f in REPRICE_FIELDS})\n",
			),
			(
				"\t\tchild_item.flags.ignore_validate_update_after_submit = True\n",
				"\t\t# Miyano RBAC H2 — xem miyano_erp/access/pricing_guard.py: kiểm giá trước khi ghi dòng\n"
				"\t\tcheck_update_item(parent, child_item, old_price)\n\n"
				"\t\tchild_item.flags.ignore_validate_update_after_submit = True\n",
			),
		),
		reason=(
			'H2: "Update Items" trên SO/PO đã duyệt không chạy validate; giá dòng sửa/thêm phải '
			"được kiểm trước khi ghi dòng."
		),
	),
)

APPLIED: dict[str, bool] = {}
FAILED: dict[str, str] = {}


def source_hash(func) -> str:
	return hashlib.sha256(inspect.getsource(func).encode()).hexdigest()


def patched_source(source: str, edits) -> str:
	"""Mã nguồn sau khi chèn các dòng RBAC. Đoạn neo thiếu hoặc lặp thì báo lỗi, không đoán."""
	for old, new in edits:
		count = source.count(old)
		if count != 1:
			raise ValueError(f"đoạn neo có {count} lần (cần đúng 1): {old!r}")
		source = source.replace(old, new)
	return source


def apply():
	for patch in PATCHES:
		if patch.key in APPLIED or patch.key in FAILED:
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


def _apply(patch: CorePatch):
	module, owner, name = _resolve(patch)
	original = getattr(owner, name)
	if getattr(original, "_miyano_core_patch", None) == patch.key:
		APPLIED[patch.key] = True
		return

	actual = source_hash(original)
	if actual not in patch.sha256:
		_fail(
			patch, f"hàm gốc {patch.module}.{patch.attr} đã đổi (sha256 {actual}), bản vá chưa được xem lại"
		)
		return

	replacement = _compile(original, module, patched_source(inspect.getsource(original), patch.edits))
	replacement._miyano_core_patch = patch.key
	replacement._miyano_original = original
	setattr(owner, name, replacement)
	for other in patch.also_bound_in:
		other_module = importlib.import_module(other)
		if getattr(other_module, name, None) is original:
			setattr(other_module, name, replacement)
	APPLIED[patch.key] = True


def _compile(original, module, source: str):
	"""Biên dịch ``source`` (một ``def``, có thể kèm decorator) với globals của module gốc."""
	tree = ast.parse(textwrap.dedent(source))
	# Số dòng trong traceback trỏ về tệp gốc (lệch vài dòng sau các dòng chèn).
	ast.increment_lineno(tree, original.__code__.co_firstlineno - 1)
	namespace: dict = {}
	exec(compile(tree, inspect.getsourcefile(original), "exec"), vars(module), namespace)
	func = namespace[original.__name__]
	func.__qualname__ = original.__qualname__
	return func


def _fail(patch: CorePatch, message: str):
	FAILED[patch.key] = message
	print(f"miyano_erp.access.core_patches: KHÔNG vá {patch.key}: {message}", file=sys.stderr)
