# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Vá hàm lõi ERPNext còn sót của bản erpnext đã sửa — bậc 3 của thang thay sửa lõi.

Hiện có một việc: chuỗi địa chỉ trên chứng từ bán (lỗi trang Lấy hàng PDA, xem
`dia_chi.py`). Bản erpnext đã sửa sửa thẳng 3 hàm (commit 573a16a):

- `erpnext.accounts.party._get_party_details` nhận thêm tham số `chuoi_dia_chi_co_san`
  và chuyển xuống `set_address_details`;
- `erpnext.accounts.party.set_address_details` dùng lại chuỗi địa chỉ chứng từ đang giữ
  thay vì dựng lại bằng `render_address` (đọc `Address` kèm kiểm quyền);
- `SellingController.set_missing_lead_customer_details` gom các chuỗi đó từ chứng từ.

Bậc 1 (Custom Field, Property Setter) và bậc 2 (hook) không làm được: lỗi quyền xảy ra
giữa hàm, trước khi bất kỳ hook nào của chứng từ chạy, và bọc hàm từ ngoài không bỏ được
lần gọi `render_address` bên trong. Vì vậy bản vá CHÈN đúng các dòng đó vào mã nguồn hàm gốc,
cùng cách với `miyano_erp/access/core_patches.py`:

1. lấy mã nguồn hàm gốc (`inspect.getsource`) và so sha256 với các mã băm đã xem lại trên ERPNext
   v15.83.0 (bản của công ty), v15.127.0, v15.128.0 (production từ 10/12/2026), v16.63.0. Khác mã
   băm (nâng ERPNext, ai đó sửa lõi) thì KHÔNG vá và ghi lỗi: người nâng cấp phải đọc lại hàm gốc,
   sửa đoạn neo rồi thêm mã băm. Đoạn neo chọn sao cho khớp mọi bản đã xem lại;
2. thay từng đoạn neo — mỗi đoạn phải có đúng một lần trong hàm — bằng đoạn có thêm dòng;
3. biên dịch lại trong không gian tên của module gốc rồi gắn đè lên module hoặc lớp.

Ba hàm phải vá cùng nhau: thiếu một hàm thì hai hàm kia truyền/nhận một tham số không tồn
tại. Vì vậy hoặc vá đủ cả ba, hoặc không vá hàm nào (`apply`).

Nơi gọi `_get_party_details` / `set_address_details` trong ERPNext đều import trong thân hàm
(`from erpnext.accounts.party import ...`) nên lấy bản đã vá lúc chạy.

`apply()` chạy lại nhiều lần không sao. Hook `before_request` và `before_job` của app gọi
nó. Lệnh chạy tay (`bench execute`, `bench console`) không qua hai hook đó: gọi
`miyano_erp.miyano_core.core_patches.apply()` trước.
"""

import ast
import hashlib
import importlib
import inspect
import sys
import textwrap
from dataclasses import dataclass

GHI_CHU = "# Miyano: dùng lại chuỗi địa chỉ chứng từ đang giữ — xem miyano_erp/miyano_core/dia_chi.py"


@dataclass(frozen=True)
class CorePatch:
	key: str
	module: str
	attr: str  # "ham" hoặc "Lop.phuong_thuc"
	sha256: tuple[str, ...]  # mã nguồn hàm gốc đã xem lại
	edits: tuple[tuple[str, str], ...]  # (đoạn neo, đoạn thay) — đoạn neo có đúng một lần


PATCHES = (
	CorePatch(
		key="dia_chi_get_party_details",
		module="erpnext.accounts.party",
		attr="_get_party_details",
		sha256=(
			"1642d7552c64411a5ebbc16c2f6c4eae4124b58b8325e5a408c2fe38ea11e2d7",  # v15.83.0
			# v15.127.0 = v15.128.0: chỉ thêm `doctype` cho set_price_list, không đụng đoạn neo.
			"5ba37f39a003e966f26bdee89c439eece5af709aed8ffc1bbd372948c5599681",
			# v16.63.0: thêm tham số cuối `contact_person`, `validate_party_company`, bỏ `supplier_tds`.
			# Lời gọi set_address_details không đổi.
			"eaac3af06d2d5dc5c2bd50ad5a0ab89a6f53188a5be05a4020fe60ed76d343ab",
		),
		edits=(
			(
				# Cuối danh sách tham số (v15 là `pos_profile`, v16 là `contact_person`): dòng `):` ở cột 0
				# chỉ có một lần trong hàm.
				"\n):\n",
				"\n\t*,\n\tchuoi_dia_chi_co_san=None,\n):\n",
			),
			(
				"\t\tignore_permissions=ignore_permissions,\n\t)\n\tset_contact_details(",
				"\t\tignore_permissions=ignore_permissions,\n"
				"\t\tchuoi_dia_chi_co_san=chuoi_dia_chi_co_san,\n"
				"\t)\n\tset_contact_details(",
			),
		),
	),
	CorePatch(
		key="dia_chi_set_address_details",
		module="erpnext.accounts.party",
		attr="set_address_details",
		sha256=(
			"35881c8dfec187433db05d329c32606af6fe46841156d57e32d23505e85a83d1",  # v15.83 = v15.127
			# v15.128.0 = v16.63.0: dòng dựng `company_address_display` kiểm quyền theo
			# `is_company_address`. Dòng đó nằm ngoài ba đoạn neo; bản vá chỉ thay hai chuỗi địa chỉ
			# của đối tác.
			"a6bb41bd174daaebfca45e06504cb315a689c189b7b9d7fdf1cad3137501ba33",
		),
		edits=(
			(
				"\t*,\n\tignore_permissions=False,\n):\n",
				"\t*,\n\tignore_permissions=False,\n\tchuoi_dia_chi_co_san=None,\n):\n"
				f"\t{GHI_CHU}\n"
				"\tfrom miyano_erp.miyano_core.dia_chi import chuoi_dia_chi\n\n",
			),
			(
				"\tparty_details.address_display = render_address(\n"
				"\t\tparty_details[party_billing_field], check_permissions=not ignore_permissions\n"
				"\t)\n",
				"\tparty_details.address_display = chuoi_dia_chi(\n"
				"\t\tchuoi_dia_chi_co_san,\n"
				'\t\t"address_display",\n'
				"\t\tparty_details[party_billing_field],\n"
				"\t\tignore_permissions=ignore_permissions,\n"
				"\t)\n",
			),
			(
				"\tparty_details[party_shipping_display] = render_address(\n"
				"\t\tparty_details[party_shipping_field], check_permissions=not ignore_permissions\n"
				"\t)\n",
				"\tparty_details[party_shipping_display] = chuoi_dia_chi(\n"
				"\t\tchuoi_dia_chi_co_san,\n"
				"\t\tparty_shipping_display,\n"
				"\t\tparty_details[party_shipping_field],\n"
				"\t\tignore_permissions=ignore_permissions,\n"
				"\t)\n",
			),
		),
	),
	CorePatch(
		key="dia_chi_selling_controller",
		module="erpnext.controllers.selling_controller",
		attr="SellingController.set_missing_lead_customer_details",
		sha256=(
			"8d241ca68cf81d50454cf0085fa53a1d5f38742c4296a20c7c8437d4a67cc24c",  # v15.83.0
			# v15.127.0 = v15.128.0: thêm commission_rate / doctype / _get_taxes_and_charges, không đụng đoạn neo.
			"95ed271d7973a5fa8c975f713f9a8be778e3cca4f829291f9ba9f1b601c15095",
			# v16.63.0: lời gọi _get_party_details thêm `contact_person=...` sau `company_address=...`,
			# rồi gọi `self.set_contact_details()`.
			"410414f0c1e94f271a8ff17edcd418232b86be0a48c14a1d9651b7286612dccb",
		),
		edits=(
			(
				"\t\t\tfrom erpnext.accounts.party import _get_party_details\n\n",
				"\t\t\tfrom erpnext.accounts.party import _get_party_details\n\n"
				f"\t\t\t{GHI_CHU}\n"
				"\t\t\t# Chỉ đưa những khoá `is not None`: đó ĐÚNG là điều kiện `update_if_missing`\n"
				"\t\t\t# dùng để bỏ qua, nên dùng lại không đổi hành vi.\n"
				"\t\t\tchuoi_dia_chi_co_san = {\n"
				"\t\t\t\tk: v\n"
				"\t\t\t\tfor k, v in (\n"
				'\t\t\t\t\t("address_display", self.get("address_display")),\n'
				'\t\t\t\t\t("shipping_address", self.get("shipping_address")),\n'
				"\t\t\t\t)\n"
				"\t\t\t\tif v is not None\n"
				"\t\t\t}\n\n",
			),
			(
				# Không kèm `)` sau: từ v16 dòng sau là `contact_person=...`.
				'\t\t\t\tcompany_address=self.get("company_address"),\n',
				'\t\t\t\tcompany_address=self.get("company_address"),\n'
				"\t\t\t\tchuoi_dia_chi_co_san=chuoi_dia_chi_co_san,\n",
			),
		),
	),
)

APPLIED: dict[str, bool] = {}
FAILED: dict[str, str] = {}


def source_hash(func) -> str:
	return hashlib.sha256(inspect.getsource(func).encode()).hexdigest()


def patched_source(source: str, edits) -> str:
	"""Mã nguồn sau khi chèn. Đoạn neo thiếu hoặc lặp thì báo lỗi, không đoán."""
	for old, new in edits:
		count = source.count(old)
		if count != 1:
			raise ValueError(f"đoạn neo có {count} lần (cần đúng 1): {old!r}")
		source = source.replace(old, new)
	return source


def apply():
	"""Vá đủ cả ba hàm, hoặc không hàm nào."""
	if FAILED or all(p.key in APPLIED for p in PATCHES):
		return
	try:
		chuan_bi = [_prepare(patch) for patch in PATCHES]
	except Exception as e:
		FAILED["dia_chi"] = repr(e)
		print(f"miyano_erp.miyano_core.core_patches: KHÔNG vá địa chỉ chứng từ bán: {e}", file=sys.stderr)
		return
	for patch, owner, name, replacement in chuan_bi:
		if replacement is not None:
			setattr(owner, name, replacement)
		APPLIED[patch.key] = True


def _resolve(patch: CorePatch):
	module = importlib.import_module(patch.module)
	*cls, name = patch.attr.split(".")
	owner = getattr(module, cls[0]) if cls else module
	return module, owner, name


def _prepare(patch: CorePatch):
	module, owner, name = _resolve(patch)
	original = getattr(owner, name)
	if getattr(original, "_miyano_core_patch", None) == patch.key:
		return patch, owner, name, None

	actual = source_hash(original)
	if actual not in patch.sha256:
		raise RuntimeError(
			f"hàm gốc {patch.module}.{patch.attr} đã đổi (sha256 {actual}), bản vá chưa được xem lại"
		)
	replacement = _compile(original, module, patched_source(inspect.getsource(original), patch.edits))
	replacement._miyano_core_patch = patch.key
	replacement._miyano_original = original
	return patch, owner, name, replacement


def _compile(original, module, source: str):
	"""Biên dịch `source` (một `def`, có thể kèm decorator) với globals của module gốc."""
	tree = ast.parse(textwrap.dedent(source))
	# Số dòng trong traceback trỏ về tệp gốc (lệch vài dòng sau các dòng chèn).
	ast.increment_lineno(tree, original.__code__.co_firstlineno - 1)
	namespace: dict = {}
	exec(compile(tree, inspect.getsourcefile(original), "exec"), vars(module), namespace)
	func = namespace[original.__name__]
	func.__qualname__ = original.__qualname__
	return func
