# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Hợp đồng trên chứng từ mua/bán: Purchase Order, Sales Order, Purchase Receipt,
Delivery Note, Purchase Invoice, Sales Invoice.

Chuyển NGUYÊN logic từ 14 Server Script của site gốc. Trên site gốc mỗi cặp mua/bán là hai
script gần giống hệt nhau; ở đây mỗi cặp là một hàm, phần khác nhau nằm trong `CAU_HINH`.

| Hàm                       | Server Script gốc ("Hợp đồng - …")                    | Sự kiện |
|---------------------------|--------------------------------------------------------|---------|
| `bat_buoc_tren_don`       | Bắt buộc trên Purchase Order / Sales Order             | before_validate |
| `khoa_gia_khung_tren_don` | Khóa giá khung trên Purchase Order / Sales Order       | validate |
| `kiem_tra_tren_don`       | Kiểm tra trên Purchase Order / Sales Order             | validate |
| `ke_thua_tu_don`          | Kế thừa trên Purchase Receipt / Delivery Note / Purchase Invoice / Sales Invoice | before_validate |
| `kiem_tra_tren_hoa_don`   | Kiểm tra trên Purchase Invoice / Sales Invoice         | validate |

Các hằng `HIEU_LUC`, `KHO_VAN_PHONG`, `LOAI_HANG_HOA` là giá trị viết cứng trong script gốc
và được giữ đúng như thế.
"""

import frappe
from frappe import _
from frappe.utils import flt

from miyano_erp.dich import N_

# Áp dụng cho chứng từ tạo từ 02/11/2026.
HIEU_LUC = "2026-11-02"
# Đơn/phiếu chỉ nhập kho này thì không bắt buộc hợp đồng.
KHO_VAN_PHONG = "Kho văn phòng - M"
# Loại hợp đồng hàng hóa: phải có thỏa thuận khung và đơn giá theo khung.
LOAI_HANG_HOA = [
	"Hợp đồng mua bán (mua vào)",
	"Hợp đồng mua bán (bán ra)",
	"Hợp đồng khung mua hàng",
	"Hợp đồng khung bán hàng",
]

CAU_HINH = {
	"Purchase Order": {
		"doi_tac": "supplier",
		"loai_doi_tac": "Supplier",
		"thieu_hop_dong": N_(
			"A purchase order must have a purchase contract with the supplier (except orders received into the office warehouse)."
		),
		"sai_huong": N_("Contract {0} is not a purchase contract."),
	},
	"Sales Order": {
		"doi_tac": "customer",
		"loai_doi_tac": "Customer",
		"thieu_hop_dong": N_(
			"A sales order must have a sales contract with the customer (except Mua lẻ, Theo bảng giá and Theo báo giá orders and orders from the Client Portal)."
		),
		"sai_huong": N_("Contract {0} is not a sales contract."),
	},
	"Purchase Receipt": {
		"doi_tac": "supplier",
		"don": "Purchase Order",
		"truong_don": "purchase_order",
		"thieu_hop_dong": N_(
			"A purchase receipt not created from a purchase order must have a purchase contract (except goods received into the office warehouse)."
		),
		"kiem_doi_tac": True,
	},
	"Purchase Invoice": {
		"doi_tac": "supplier",
		"don": "Purchase Order",
		"truong_don": "purchase_order",
		"thieu_hop_dong": N_(
			"A purchase invoice not created from a purchase order must have a purchase contract (except goods received into the office warehouse)."
		),
		"kiem_doi_tac": False,
	},
	"Delivery Note": {
		"doi_tac": "customer",
		"don": "Sales Order",
		"truong_don": "against_sales_order",
		"thieu_hop_dong": N_("A delivery note not created from a sales order must have a sales contract."),
		"kiem_doi_tac": True,
	},
	"Sales Invoice": {
		"doi_tac": "customer",
		"don": "Sales Order",
		"truong_don": "sales_order",
		"thieu_hop_dong": N_("A sales invoice not created from a sales order must have a sales contract."),
		"kiem_doi_tac": False,
	},
}


def _tu_ngay_hieu_luc(d) -> bool:
	"""Chứng từ tạo từ ngày hiệu lực mới bắt buộc hợp đồng.

	Trong bộ test, quy định này mặc định TẮT (coi như mọi chứng từ tạo trước ngày hiệu lực):
	test của các module khác (kho, thông báo, HĐĐT…) lập đơn và phiếu không gắn hợp đồng và
	không kiểm tra nghiệp vụ hợp đồng. Test của module này bật lại bằng
	`frappe.flags.bat_buoc_hop_dong = True` (`tests/kich_ban.py`). Ngoài bộ test, cờ không có
	tác dụng gì.
	"""
	if frappe.flags.in_test and not frappe.flags.bat_buoc_hop_dong:
		return False
	return frappe.utils.getdate(d.creation or frappe.utils.nowdate()) >= frappe.utils.getdate(HIEU_LUC)


def _chi_nhap_kho_van_phong(d) -> bool:
	whs = set([(it.get("warehouse") or d.get("set_warehouse") or "") for it in d.items])
	return len(d.items) > 0 and whs == set([KHO_VAN_PHONG])


def _duoc_mien(d) -> bool:
	"""Chứng từ không bắt buộc hợp đồng — mỗi DocType một quy tắc, đúng như script gốc."""
	if d.doctype in ("Purchase Order", "Purchase Receipt", "Purchase Invoice"):
		return _chi_nhap_kho_van_phong(d)
	if d.doctype == "Sales Order":
		return (d.get("custom_loai_don") in ["Mua lẻ", "Theo bảng giá", "Theo báo giá"]) or d.get(
			"custom_nguon_don"
		) == "Client Portal"
	if d.doctype == "Sales Invoice":
		# hóa đơn học phí
		return bool(d.get("student") or d.get("fee_schedule"))
	return False


def bat_buoc_tren_don(doc, method=None):
	"""Bắt buộc có hợp đồng; hợp đồng hàng hóa phải có thỏa thuận khung đã duyệt; tự gắn thỏa
	thuận khung cho từng dòng và áp đơn giá theo khung."""
	d = doc
	ch = CAU_HINH[d.doctype]
	if not (_tu_ngay_hieu_luc(d) and not _duoc_mien(d) and not d.get("is_return")):
		return
	if not d.contract:
		for it in d.items:
			if it.blanket_order:
				cbo = frappe.db.get_value("Blanket Order", it.blanket_order, "contract")
				if cbo:
					d.contract = cbo
					break
	if not d.contract:
		frappe.throw(_(ch["thieu_hop_dong"]))
	c = frappe.db.get_value(
		"Contract",
		d.contract,
		["party_type", "party_name", "contract_category", "blanket_order"],
		as_dict=True,
	)
	if not c:
		frappe.throw(_("Contract {0} does not exist.").format(d.contract))
	if c.party_type != ch["loai_doi_tac"]:
		frappe.throw(_(ch["sai_huong"]).format(d.contract))
	if c.contract_category not in LOAI_HANG_HOA:
		return
	bos = frappe.get_all("Blanket Order", filters={"contract": d.contract, "docstatus": 1}, pluck="name")
	if (
		c.blanket_order
		and c.blanket_order not in bos
		and frappe.db.get_value("Blanket Order", c.blanket_order, "docstatus") == 1
	):
		bos.append(c.blanket_order)
	if not bos:
		frappe.throw(
			_(
				"Contract {0} has no approved Blanket Order. Please create and approve a Blanket Order for the contract before placing orders."
			).format(d.contract)
		)
	if c.blanket_order in bos:
		bos.remove(c.blanket_order)
		bos.insert(0, c.blanket_order)
	price = {}
	for bo in bos:
		for b in frappe.get_all(
			"Blanket Order Item",
			filters={"parent": bo, "parenttype": "Blanket Order"},
			fields=["item_code", "rate"],
		):
			price.setdefault((bo, b.item_code), b.rate)
	missing = []
	applied = []
	for it in d.items:
		use = None
		if it.blanket_order and (it.blanket_order, it.item_code) in price:
			use = it.blanket_order
		else:
			for bo in bos:
				if (bo, it.item_code) in price:
					use = bo
					break
		if not use:
			missing.append(it.item_code)
			continue
		r = flt(price[(use, it.item_code)]) * flt(it.conversion_factor or 1)
		it.blanket_order = use
		it.blanket_order_rate = flt(price[(use, it.item_code)])
		if abs(flt(it.rate) - r) > 0.0001:
			applied.append(it.item_code)
			it.discount_percentage = 0
			it.discount_amount = 0
			it.margin_rate_or_amount = 0
			it.price_list_rate = r
			it.rate = r
	if missing:
		frappe.throw(
			_(
				"Items not yet in the Blanket Order of contract {0}: {1}. Please ask Management or the Head of Purchasing to add them to the Blanket Order first."
			).format(d.contract, ", ".join(missing))
		)
	# Ô "HĐNT" của cổng khách hàng (miyano_portal) trên đơn bán: có thì điền theo dòng đầu.
	if d.doctype == "Sales Order" and d.meta.has_field("custom_hdnt"):
		d.custom_hdnt = d.items[0].blanket_order if d.items else d.custom_hdnt
	if applied:
		frappe.msgprint(
			_("Applied Blanket Order rates to: {0}").format(", ".join(applied)), indicator="blue", alert=True
		)


def khoa_gia_khung_tren_don(doc, method=None):
	"""Sau khi hệ thống tính lại giá, đơn giá từng dòng vẫn phải đúng giá thỏa thuận khung
	(giá chỉ thay đổi qua điều chỉnh thỏa thuận khung)."""
	d = doc
	if not (_tu_ngay_hieu_luc(d) and d.contract and not d.get("is_return")):
		return
	wrong = []
	for it in d.items:
		if it.blanket_order:
			bo_contract = frappe.db.get_value("Blanket Order", it.blanket_order, "contract")
			if bo_contract != d.contract:
				continue
			r = frappe.db.get_value(
				"Blanket Order Item",
				{"parent": it.blanket_order, "parenttype": "Blanket Order", "item_code": it.item_code},
				"rate",
			)
			if r is not None:
				exp = flt(r) * flt(it.conversion_factor or 1)
				if abs(flt(it.rate) - exp) > 0.5:
					wrong.append(
						_("{0} (currently {1}, Blanket Order rate {2})").format(
							it.item_code, frappe.utils.fmt_money(it.rate), frappe.utils.fmt_money(exp)
						)
					)
	if wrong:
		frappe.throw(
			_(
				"Rates must follow the Blanket Order: {0}. To change prices, please ask Management or the Head of Purchasing to adjust the Blanket Order."
			).format("; ".join(wrong))
		)


def kiem_tra_tren_don(doc, method=None):
	"""Đơn theo thỏa thuận khung: cùng một hợp đồng (R5), chưa hết hạn (R6), tự điền Hợp đồng;
	hợp đồng phải đúng đối tác và chưa thanh lý."""
	d = doc
	bos = set()
	for it in d.items:
		if it.get("blanket_order"):
			bos.add(it.blanket_order)
	if len(bos) > 1:
		frappe.throw(
			_(
				"The item rows reference several different Blanket Orders ({0}). Each order can follow only one Blanket Order / one contract."
			).format(", ".join(sorted(bos)))
		)
	if len(bos) == 1:
		bo_name = next(iter(bos))
		bo = frappe.db.get_value(
			"Blanket Order", bo_name, ["contract", "to_date", "from_date", "docstatus"], as_dict=True
		)
		if bo:
			if bo.docstatus != 1:
				frappe.throw(_("Blanket Order {0} has not been approved.").format(bo_name))
			if bo.to_date and frappe.utils.getdate(d.transaction_date) > frappe.utils.getdate(bo.to_date):
				frappe.throw(
					_(
						"Blanket Order {0} expired on {1}. No more orders can be placed under this Blanket Order."
					).format(bo_name, frappe.utils.formatdate(bo.to_date))
				)
			if bo.contract:
				if d.contract and d.contract != bo.contract:
					frappe.throw(
						_(
							"Blanket Order {0} belongs to contract {1}, which differs from the contract selected on the order."
						).format(bo_name, bo.contract)
					)
				d.contract = bo.contract
	_kiem_hop_dong(d, la_don=True)


def kiem_tra_tren_hoa_don(doc, method=None):
	"""Trường Hợp đồng: đúng đối tác, còn hiệu lực, chưa thanh lý."""
	_kiem_hop_dong(doc, la_don=False)


def _kiem_hop_dong(d, la_don: bool):
	if not d.contract:
		return
	c = frappe.db.get_value(
		"Contract", d.contract, ["party_name", "status", "termination_date", "docstatus"], as_dict=True
	)
	if not c or c.docstatus == 2:
		frappe.throw(_("Contract {0} does not exist or has been cancelled.").format(d.contract))
	if c.party_name != d.get(CAU_HINH[d.doctype]["doi_tac"]):
		cau = (
			_("Contract {0} belongs to party {1}, which does not match this order.")
			if la_don
			else _("Contract {0} belongs to party {1}, which does not match this document.")
		)
		frappe.throw(cau.format(d.contract, c.party_name or ""))
	if c.termination_date and frappe.utils.getdate(c.termination_date) <= frappe.utils.getdate(
		frappe.utils.today()
	):
		cau = (
			_("Contract {0} has been terminated and cannot be linked to new orders.")
			if la_don
			else _("Contract {0} has been terminated and cannot be linked to new documents.")
		)
		frappe.throw(cau.format(d.contract))
	if c.status != "Active":
		frappe.msgprint(
			_("Contract {0} has status {1}.").format(d.contract, c.status), indicator="orange", alert=True
		)


def ke_thua_tu_don(doc, method=None):
	"""Chứng từ tạo từ đơn: tự lấy hợp đồng của đơn (mỗi chứng từ một hợp đồng; đơn được miễn
	thì chứng từ này cũng miễn). Chứng từ tạo trực tiếp: bắt buộc chọn hợp đồng."""
	d = doc
	ch = CAU_HINH[d.doctype]
	if _tu_ngay_hieu_luc(d) and not d.get("is_return"):
		orders = set()
		for it in d.items:
			if it.get(ch["truong_don"]):
				orders.add(it.get(ch["truong_don"]))
		if orders:
			cs = set()
			for o in orders:
				oc = frappe.db.get_value(ch["don"], o, "contract")
				if oc:
					cs.add(oc)
			if len(cs) > 1:
				frappe.throw(
					_(
						"The rows belong to several different contracts ({0}). Each document can follow only one contract; please split the document."
					).format(", ".join(sorted(cs)))
				)
			if len(cs) == 1:
				oc = next(iter(cs))
				if d.contract and d.contract != oc:
					frappe.throw(
						_("Contract {0} differs from contract {1} of the original order.").format(
							d.contract, oc
						)
					)
				d.contract = oc
		else:
			if not _duoc_mien(d) and not d.contract:
				frappe.throw(_(ch["thieu_hop_dong"]))
	if ch["kiem_doi_tac"] and d.contract:
		cp = frappe.db.get_value("Contract", d.contract, "party_name")
		if cp and cp != d.get(ch["doi_tac"]):
			frappe.throw(
				_("Contract {0} belongs to party {1}, which does not match this document.").format(
					d.contract, cp
				)
			)
