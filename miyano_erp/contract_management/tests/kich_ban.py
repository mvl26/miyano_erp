# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Bộ kịch bản nghiệp vụ hợp đồng — chạy được trên CẢ HAI loại site:

- site đối chứng (ERPNext gốc + Server Script nguyên bản của site gốc, xem `site_doi_chung.py`);
- site cài miyano_erp (logic nằm trong code của module).

Mỗi bước đi qua đúng đường người dùng đi (tạo / lưu / duyệt / hủy chứng từ, chạy việc theo
lịch, chạy báo cáo) rồi ghi lại: lỗi ném ra, thông báo hiện lên, giá trị các trường, email
gửi đi, dòng nhật ký nhắc. `chay()` trả về toàn bộ kết quả dưới dạng dict JSON. Hai site cho
ra hai dict GIỐNG HỆT thì nghiệp vụ tương đương.

Tên chứng từ (số hợp đồng, số đơn…) được thay bằng bí danh (`<HD_DV_MUA>`, `<PO_3>`…) để kết
quả không phụ thuộc bộ đếm số của từng site. Thời gian bị đóng băng ở `HOM_NAY`.
"""

import datetime
import json
from unittest.mock import patch

import frappe
from frappe.utils import add_days, getdate

from miyano_erp.testing import nguoi_duyet_bat_buoc

# Thứ Hai 07/12/2026 — sau ngày hiệu lực 02/11/2026 của quy định bắt buộc hợp đồng.
HOM_NAY = datetime.datetime(2026, 12, 7, 9, 0, 0)
KHO_VPP = "Kho văn phòng - M"

NCC_A, NCC_B = "_HD NCC A", "_HD NCC B"
KH_A, KH_B = "_HD KH A", "_HD KH B"
VT1, VT2, VT3, DV1 = "_HD-VT-1", "_HD-VT-2", "_HD-VT-3", "_HD-DV-1"

U_MUA = "_hd_mua@example.com"  # Purchase User
U_BAN = "_hd_ban@example.com"  # Sales User
U_NS = "_hd_ns@example.com"  # HR User
U_KT = "_hd_kt@example.com"  # Accounts User
U_TP_MUA = "_hd_tpmua@example.com"  # Purchase Manager + Duyệt hợp đồng khung
U_TP_BAN = "_hd_tpban@example.com"  # Sales Manager
U_PHU_TRACH = "_hd_phutrach@example.com"  # chỉ là người phụ trách hợp đồng (Employee)
NGUOI_DUNG = {
	U_MUA: ["Purchase User"],
	U_BAN: ["Sales User"],
	U_NS: ["HR User"],
	U_KT: ["Accounts User"],
	U_TP_MUA: ["Purchase Manager", "Duyệt hợp đồng khung"],
	U_TP_BAN: ["Sales Manager"],
	U_PHU_TRACH: ["Purchase User"],
}

DV_MUA = "Hợp đồng dịch vụ mua vào"
DV_BAN = "Hợp đồng dịch vụ bán ra"
MB_MUA = "Hợp đồng mua bán (mua vào)"
MB_BAN = "Hợp đồng mua bán (bán ra)"
KHUNG_MUA = "Hợp đồng khung mua hàng"
THUE_NHA = "Hợp đồng thuê nhà / văn phòng"

SCRIPT_THEO_LICH = {
	"nhac_het_han": "Hợp đồng - Nhắc hết hạn hằng ngày",
	"canh_bao_khung": "Hợp đồng khung - Cảnh báo 80% / 100%",
	"nhac_ky_thanh_toan": "Hợp đồng định kỳ - Nhắc kỳ thanh toán",
	"tinh_lai_hang_dem": "Hợp đồng - Tài chính - tính lại hằng đêm",
}


def la_site_doi_chung() -> bool:
	return "miyano_erp" not in frappe.get_installed_apps()


class KichBan:
	def __init__(self):
		self.ket_qua = {}
		self.bi_danh = {}
		self.bay_gio = HOM_NAY
		self.dem = 0
		self.thu = []
		self.doi_chung = la_site_doi_chung()
		self.cong_ty = frappe.db.get_value("Company", {"abbr": "M"}, "name")

	def dong_ho(self):
		"""Giờ đóng băng, nhích một micro giây mỗi lần hỏi để dấu thời gian không trùng nhau."""
		self.dem += 1
		return self.bay_gio + datetime.timedelta(microseconds=self.dem)

	# ------------------------------------------------------------ hạ tầng ghi kết quả

	def dat_ten(self, ten, bi_danh):
		self.bi_danh[ten] = "<" + bi_danh + ">"
		return ten

	def chuan(self, x):
		if isinstance(x, dict):
			return {str(k): self.chuan(v) for k, v in x.items()}
		if isinstance(x, list | tuple | set):
			return [self.chuan(v) for v in x]
		if isinstance(x, datetime.date | datetime.datetime | datetime.timedelta):
			x = str(x)
		if isinstance(x, str):
			for ten in sorted(self.bi_danh, key=len, reverse=True):
				x = x.replace(ten, self.bi_danh[ten])
			return x
		if isinstance(x, float):
			return round(x, 4)
		return x

	def _thong_bao(self):
		out = []
		for m in frappe.get_message_log():
			if isinstance(m, str):
				m = json.loads(m)
			out.append({k: m.get(k) for k in ("message", "indicator", "alert") if m.get(k)})
		return out

	def buoc(self, ten, ham, user="Administrator"):
		"""Chạy một bước dưới quyền `user`; lỗi thì hoàn tác riêng bước đó."""
		assert ten not in self.ket_qua, ten
		frappe.clear_messages()
		self.thu = []
		frappe.db.savepoint("kich_ban")
		frappe.set_user(user)
		try:
			kq = {"ok": ham()}
		except Exception as e:
			frappe.db.rollback(save_point="kich_ban")
			kq = {"loi": type(e).__name__ + ": " + str(e)}
		finally:
			frappe.set_user("Administrator")
		kq["thong_bao"] = self._thong_bao()
		if self.thu:
			kq["thu"] = self.thu
		self.ket_qua[ten] = self.chuan(kq)
		frappe.clear_messages()
		return kq.get("ok")

	def _ghi_thu(self, **kw):
		"""Thay cho `frappe.sendmail`: ghi lại thư thay vì xếp hàng gửi."""
		if kw.get("reference_doctype") != "Contract":
			return  # thư của module khác (vd hóa đơn mua đến hạn) không thuộc kịch bản này
		self.thu.append(
			{
				"nguoi_nhan": sorted(r for r in (kw.get("recipients") or []) if r.startswith("_hd_")),
				"tieu_de": kw.get("subject"),
				"noi_dung": kw.get("message"),
				"chung_tu": [kw.get("reference_doctype"), kw.get("reference_name")],
			}
		)

	def viec_theo_lich(self, ten):
		if self.doi_chung:
			frappe.get_doc("Server Script", SCRIPT_THEO_LICH[ten]).execute_scheduled_method()
		elif ten == "tinh_lai_hang_dem":
			from miyano_erp.contract_management import tai_chinh

			tai_chinh.tinh_lai_hang_dem()
		else:
			from miyano_erp.contract_management import nhac_viec

			getattr(nhac_viec, ten)()
		return self.nhat_ky_nhac()

	def nhat_ky_nhac(self):
		rows = frappe.get_all(
			"Contract Reminder Log",
			filters={"contract": ["in", list(self.bi_danh)]},
			fields=["key", "contract", "reminder_type", "recipient_user", "end_date"],
		)
		out = []
		for r in rows:
			# Nhắc hết hạn ghi một dòng cho MỖI người nhận; hai loại còn lại ghi một dòng với
			# "người nhận đầu tiên" của một `set` (thứ tự không xác định ngay trên site gốc).
			moi_nguoi = r.reminder_type in ("REMIND", "7D", "DUE")
			if moi_nguoi and not (r.recipient_user or "").startswith("_hd_"):
				continue
			out.append(
				[r.key, r.contract, r.reminder_type, r.recipient_user if moi_nguoi else "*", str(r.end_date)]
			)
		return sorted(out)

	# ------------------------------------------------------------ dữ liệu nền

	def nen(self):
		nhom_ncc = frappe.db.get_value("Supplier Group", {"is_group": 0}, "name")
		nhom_kh = frappe.db.get_value("Customer Group", {"is_group": 0}, "name")
		vung = frappe.db.get_value("Territory", {"is_group": 0}, "name")
		nhom_hang = frappe.db.get_value("Item Group", {"is_group": 0}, "name")
		for ten in (NCC_A, NCC_B):
			if not frappe.db.exists("Supplier", ten):
				frappe.get_doc(
					{"doctype": "Supplier", "supplier_name": ten, "supplier_group": nhom_ncc}
				).insert()
		for ten in (KH_A, KH_B):
			if not frappe.db.exists("Customer", ten):
				frappe.get_doc(
					{
						"doctype": "Customer",
						"customer_name": ten,
						"customer_group": nhom_kh,
						"territory": vung,
					}
				).insert()
		for ma in (VT1, VT2, VT3, DV1):
			if not frappe.db.exists("Item", ma):
				frappe.get_doc(
					{
						"doctype": "Item",
						"item_code": ma,
						"item_name": "Tên " + ma,
						"item_group": nhom_hang,
						"stock_uom": "Nos",
						"is_stock_item": 0 if ma == DV1 else 1,
					}
				).insert()
		if not frappe.db.exists("Warehouse", KHO_VPP):
			frappe.get_doc(
				{"doctype": "Warehouse", "warehouse_name": "Kho văn phòng", "company": self.cong_ty}
			).insert()
		self.kho = frappe.db.get_value(
			"Warehouse", {"company": self.cong_ty, "is_group": 0, "name": ["!=", KHO_VPP]}, "name"
		)
		self.dat_ten(self.kho, "KHO")
		for email, roles in NGUOI_DUNG.items():
			if not frappe.db.exists("User", email):
				u = frappe.get_doc(
					{
						"doctype": "User",
						"email": email,
						"first_name": email.split("@")[0],
						"send_welcome_email": 0,
						"enabled": 1,
					}
				)
				u.insert()
				u.add_roles(*roles)
		self.nhan_vien = frappe.db.get_value("Employee", {"user_id": U_PHU_TRACH}, "name")
		if not self.nhan_vien:
			self.nhan_vien = (
				frappe.get_doc(
					{
						**nguoi_duyet_bat_buoc(),
						"doctype": "Employee",
						"first_name": "_HD Phụ trách",
						"company": self.cong_ty,
						"gender": frappe.db.get_value("Gender", {}, "name"),
						"date_of_birth": "1990-01-01",
						"date_of_joining": "2020-01-01",
						"user_id": U_PHU_TRACH,
					}
				)
				.insert()
				.name
			)
		self.dat_ten(self.nhan_vien, "NHAN_VIEN")
		self.dat_ten(self.cong_ty, "CONG_TY")
		self.tien_mat = frappe.db.get_value(
			"Account", {"company": self.cong_ty, "account_type": "Cash", "is_group": 0}, "name"
		)

	# ------------------------------------------------------------ tạo chứng từ

	def hop_dong(self, bi_danh, loai, doi_tac, loai_doi_tac="Supplier", **kw):
		d = frappe.get_doc(
			{
				"doctype": "Contract",
				"party_type": loai_doi_tac,
				"party_name": doi_tac,
				"contract_category": loai,
				"contract_terms": "Điều khoản",
				"contract_title": "HĐ " + bi_danh,
				"start_date": "2026-01-01",
				"end_date": "2027-12-31",
				**kw,
			}
		)
		d.insert()
		self.dat_ten(d.name, bi_danh)
		return d

	def hop_dong_hieu_luc(self, bi_danh, loai, doi_tac, loai_doi_tac="Supplier", **kw):
		"""Hợp đồng đã ký, trạng thái Active (dùng cờ nhập dữ liệu cũ để khỏi cần bản scan)."""
		return self.hop_dong(bi_danh, loai, doi_tac, loai_doi_tac, is_signed=1, legacy_import=1, **kw)

	def xem_hop_dong(self, ten):
		f = [
			"name",
			"category_prefix",
			"contract_group",
			"contract_type",
			"document_kind",
			"reminder_days",
			"status",
			"is_group",
			"blanket_order",
			"contract_manager",
			"parent_contract",
			"billed_amount",
			"paid_amount",
			"outstanding_amount",
			"remaining_value",
		]
		return frappe.db.get_value("Contract", ten, f, as_dict=True)

	def khung(self, bi_danh, hop_dong=None, loai="Purchasing", doi_tac=NCC_A, hang=None, duyet=True, **kw):
		d = frappe.get_doc(
			{
				"doctype": "Blanket Order",
				"blanket_order_type": loai,
				"supplier" if loai == "Purchasing" else "customer": doi_tac,
				"company": self.cong_ty,
				"from_date": "2026-01-01",
				"to_date": "2027-12-31",
				"contract": hop_dong,
				"items": [
					{"item_code": ma, "qty": sl, "rate": gia}
					for ma, sl, gia in (hang or [(VT1, 100, 1000), (VT2, 50, 2000)])
				],
				**kw,
			}
		)
		d.insert()
		self.dat_ten(d.name, bi_danh)
		if duyet:
			d.submit()
		return d

	def don(self, doctype, bi_danh, doi_tac, hang, hop_dong=None, duyet=False, **kw):
		mua = doctype == "Purchase Order"
		ngay = str(self.bay_gio.date())
		d = frappe.get_doc(
			{
				"doctype": doctype,
				"supplier" if mua else "customer": doi_tac,
				"company": self.cong_ty,
				"transaction_date": ngay,
				"schedule_date" if mua else "delivery_date": ngay,
				"contract": hop_dong,
				"items": [
					dict(
						{
							"item_code": h[0],
							"qty": h[1],
							"rate": h[2],
							"warehouse": self.kho,
							"schedule_date" if mua else "delivery_date": ngay,
						},
						**(h[3] if len(h) > 3 else {}),
					)
					for h in hang
				],
				**kw,
			}
		)
		d.insert()
		self.dat_ten(d.name, bi_danh)
		if duyet:
			d.submit()
		return d

	def xem_dong(self, d):
		return {
			"contract": d.get("contract"),
			"tong": d.get("grand_total"),
			"dong": [
				{
					k: it.get(k)
					for k in (
						"item_code",
						"rate",
						"price_list_rate",
						"discount_percentage",
						"blanket_order",
						"blanket_order_rate",
					)
				}
				for it in d.items
			],
		}

	# ------------------------------------------------------------ kịch bản

	def kb_hop_dong(self):
		b = self.buoc
		b("HD01 thiếu loại hợp đồng", lambda: self.hop_dong("HD_X1", None, NCC_A).name)

		def loai_ngung():
			frappe.db.set_value("Contract Category", "Hợp đồng khác", "disabled", 1)
			try:
				return self.hop_dong("HD_X2", "Hợp đồng khác", NCC_A).name
			finally:
				frappe.db.set_value("Contract Category", "Hợp đồng khác", "disabled", 0)

		b("HD02 loại hợp đồng đã ngừng", loai_ngung)
		b(
			"HD03 tạo hợp đồng dịch vụ mua vào",
			lambda: self.xem_hop_dong(self.hop_dong("HD_DV_MUA", DV_MUA, NCC_A).name),
		)
		b(
			"HD04 số hợp đồng kế tiếp cùng tiền tố",
			lambda: self.xem_hop_dong(self.hop_dong("HD_DV_MUA_2", DV_MUA, NCC_B).name),
		)
		b(
			"HD05 hợp đồng bán ra: hướng và người phụ trách",
			lambda: self.xem_hop_dong(
				self.hop_dong(
					"HD_DV_BAN", DV_BAN, KH_A, "Customer", contract_manager=self.nhan_vien, reminder_days=45
				).name
			),
		)
		b(
			"HD06 loại hợp đồng lệch loại đối tác thường dùng",
			lambda: self.xem_hop_dong(self.hop_dong("HD_LECH", DV_MUA, KH_B, "Customer").name),
		)
		b(
			"HD07 phụ lục thiếu hợp đồng cha",
			lambda: self.hop_dong("HD_X3", DV_MUA, NCC_A, document_kind="Phụ lục").name,
		)
		goc = frappe.db.get_value("Contract", {"contract_title": "HĐ HD_DV_MUA"}, "name")
		b(
			"HD08 phụ lục khác đối tác với hợp đồng cha",
			lambda: self.hop_dong("HD_X4", DV_MUA, NCC_B, document_kind="Phụ lục", parent_contract=goc).name,
		)

		def phu_luc():
			pl = self.hop_dong("HD_PHU_LUC", DV_MUA, NCC_A, document_kind="Phụ lục", parent_contract=goc)
			return [self.xem_hop_dong(pl.name), self.xem_hop_dong(goc)]

		b("HD09 phụ lục hợp lệ: hợp đồng cha thành nhóm", phu_luc)
		b("HD10 đã ký nhưng thiếu bản scan", lambda: self.hop_dong("HD_X5", DV_MUA, NCC_A, is_signed=1).name)
		b(
			"HD11 đã ký có bản scan",
			lambda: self.xem_hop_dong(
				self.hop_dong("HD_KY", DV_MUA, NCC_A, is_signed=1, signed_file="/files/hd.pdf").name
			),
		)
		b(
			"HD12 hợp đồng khung ký khi chưa có thỏa thuận khung",
			lambda: self.hop_dong("HD_X6", KHUNG_MUA, NCC_A, is_signed=1, signed_file="/files/hd.pdf").name,
		)
		b(
			"HD13 ngày kết thúc trước ngày bắt đầu",
			lambda: (
				self.hop_dong("HD_X7", DV_MUA, NCC_A, start_date="2026-06-01", end_date="2026-05-01").name
			),
		)
		b(
			"HD14 đã thanh lý thì thành Inactive",
			lambda: self.xem_hop_dong(
				self.hop_dong_hieu_luc("HD_THANH_LY", DV_MUA, NCC_A, termination_date="2026-12-01").name
			),
		)

		def tick_ky_sau():
			d = frappe.get_doc("Contract", goc)
			d.is_signed = 1
			d.save()

		b("HD15 sửa: tick Đã ký thiếu bản scan", tick_ky_sau)

	def kb_quyen(self):
		b = self.buoc
		self.hop_dong_hieu_luc("Q_MUA", DV_MUA, NCC_A)
		self.hop_dong_hieu_luc("Q_BAN", DV_BAN, KH_A, "Customer")
		self.hop_dong_hieu_luc("Q_THUE", THUE_NHA, NCC_B)
		self.hop_dong_hieu_luc("Q_PHU_TRACH", DV_BAN, KH_B, "Customer", contract_manager=self.nhan_vien)
		ten = {v: k for k, v in self.bi_danh.items()}

		def sua(bi_danh):
			def _sua():
				d = frappe.get_doc("Contract", ten["<" + bi_danh + ">"])
				d.note = "sửa bởi " + frappe.session.user
				d.save()
				return d.note

			return _sua

		for user in (U_MUA, U_BAN, U_NS, U_KT, U_TP_BAN, U_PHU_TRACH):
			for hd in ("Q_MUA", "Q_BAN", "Q_THUE", "Q_PHU_TRACH"):
				b(f"QUYEN sửa {hd} bởi {user}", sua(hd), user=user)

		b(
			"QUYEN người mua tự tạo hợp đồng bán ra của mình",
			lambda: self.xem_hop_dong(self.hop_dong("Q_TU_TAO", DV_BAN, KH_A, "Customer").name),
			user=U_MUA,
		)
		cua_minh = [n for n, a in self.bi_danh.items() if a.startswith("<Q_")]

		def xem():
			return sorted(
				frappe.get_list("Contract", filters={"name": ["in", cua_minh]}, pluck="name", limit=0)
			)

		for user in ("Administrator", *NGUOI_DUNG):
			b(f"QUYEN danh sách hợp đồng của {user}", xem, user=user)

		def dieu_kien():
			if self.doi_chung:
				script = frappe.get_doc("Server Script", "Hợp đồng - Lọc theo nhóm và vai trò")
				return script.get_permission_query_conditions(frappe.session.user) or None
			from miyano_erp.contract_management.hop_dong import loc_theo_nhom_va_vai_tro

			return loc_theo_nhom_va_vai_tro(frappe.session.user) or None

		for user in ("Administrator", *NGUOI_DUNG):
			b(f"QUYEN điều kiện lọc của {user}", dieu_kien, user=user)

	def kb_thoa_thuan_khung(self):
		b = self.buoc
		hd = self.hop_dong_hieu_luc("K_HD", KHUNG_MUA, NCC_A, start_date="2026-02-01", end_date="2027-06-30")
		dv = self.hop_dong_hieu_luc("K_HD_DV", DV_MUA, NCC_A)
		ban = self.hop_dong_hieu_luc("K_HD_BAN", MB_BAN, KH_A, "Customer")
		tl = self.hop_dong_hieu_luc("K_HD_TL", KHUNG_MUA, NCC_A, termination_date="2027-01-01")
		trong = {"from_date": "2026-02-01", "to_date": "2027-06-30"}

		b("TTK01 hợp đồng khác đối tác", lambda: self.khung("K_X1", hd.name, doi_tac=NCC_B, **trong).name)
		b(
			"TTK02 lệch hướng mua/bán",
			lambda: self.khung("K_X2", hd.name, loai="Selling", doi_tac=NCC_A, **trong).name,
		)
		b("TTK03 hợp đồng đã có ngày thanh lý", lambda: self.khung("K_X3", tl.name).name)
		b("TTK04 bắt đầu trước hiệu lực hợp đồng", lambda: self.khung("K_X4", hd.name).name)
		b(
			"TTK05 kết thúc sau hạn hợp đồng",
			lambda: self.khung("K_X5", hd.name, from_date="2026-02-01", to_date="2027-12-31").name,
		)
		b(
			"TTK06 hợp đồng không phải loại khung (chỉ cảnh báo)",
			lambda: [
				self.khung("K_BO_DV", dv.name, duyet=False).name,
				frappe.db.get_value("Contract", dv.name, "blanket_order"),
			],
		)

		def duyet():
			bo = self.khung("K_BO", hd.name, **trong)
			return [bo.docstatus, self.xem_hop_dong(hd.name)]

		b("TTK07 duyệt: gắn ngược vào hợp đồng", duyet)
		bo = frappe.db.get_value("Blanket Order", {"contract": hd.name, "docstatus": 1}, "name")
		b("TTK08 hợp đồng đã có thỏa thuận khung khác", lambda: self.khung("K_X6", hd.name, **trong).name)

		def ky_khung():
			d = self.hop_dong("K_HD_KY", KHUNG_MUA, NCC_A)
			self.khung("K_BO_KY", d.name)
			d.reload()
			d.is_signed = 1
			d.signed_file = "/files/khung.pdf"
			d.save()
			return self.xem_hop_dong(d.name)

		b("TTK09 hợp đồng khung ký sau khi có thỏa thuận khung đã duyệt", ky_khung)

		# --- điều chỉnh thỏa thuận khung đã duyệt
		def dieu_chinh(thay_doi, ly_do=None):
			def _chay():
				d = frappe.get_doc("Blanket Order", bo)
				thay_doi(d)
				if ly_do is not None:
					d.ly_do_dieu_chinh = ly_do
				d.save()
				d.reload()
				binh_luan = frappe.get_all(
					"Comment",
					filters={
						"reference_doctype": "Blanket Order",
						"reference_name": bo,
						"comment_type": "Comment",
					},
					pluck="content",
					order_by="creation",
				)
				return {
					"hang": [[i.item_code, i.qty, i.rate] for i in d.items],
					"to_date": d.to_date,
					"ly_do": d.ly_do_dieu_chinh,
					"binh_luan": binh_luan,
				}

			return _chay

		def doi_gia(d):
			d.items[0].rate = 1100

		def them_dong(d):
			d.append("items", {"item_code": VT3, "qty": 10, "rate": 500})

		def lap_ma(d):
			d.append("items", {"item_code": VT1, "qty": 10, "rate": 500})

		def gia_khong(d):
			d.items[1].rate = 0

		def bo_dong(d):
			d.remove(d.items[1])

		def doi_han(d):
			d.to_date = "2027-05-31"

		def giam_sl(d):
			d.items[0].qty = 5

		def doi_ma(d):
			d.items[0].item_code = VT3

		b("TTK10 không đổi gì thì lưu được", dieu_chinh(lambda d: None), user=U_TP_BAN)
		b("TTK11 đổi giá khi không có vai trò duyệt", dieu_chinh(doi_gia, "tăng giá"), user=U_TP_BAN)
		b("TTK12 đổi giá thiếu lý do", dieu_chinh(doi_gia), user=U_TP_MUA)
		b("TTK13 đổi giá có lý do", dieu_chinh(doi_gia, "NCC tăng giá <b>10%</b>"), user=U_TP_MUA)
		b("TTK14 thêm mặt hàng và đổi hạn", dieu_chinh(lambda d: (them_dong(d), doi_han(d)), "bổ sung"))
		b("TTK15 mặt hàng lặp", dieu_chinh(lap_ma, "lặp"))
		b("TTK16 đơn giá bằng 0", dieu_chinh(gia_khong, "giá 0"))

		def da_dat(thay_doi):
			def _chay():
				dong = frappe.db.get_value("Blanket Order Item", {"parent": bo, "item_code": VT1}, "name")
				frappe.db.set_value("Blanket Order Item", dong, "ordered_qty", 20)
				dong2 = frappe.db.get_value("Blanket Order Item", {"parent": bo, "item_code": VT2}, "name")
				frappe.db.set_value("Blanket Order Item", dong2, "ordered_qty", 5)
				return dieu_chinh(thay_doi, "sau khi đã đặt")()

			return _chay

		b("TTK17 giảm số lượng dưới mức đã đặt", da_dat(giam_sl))
		b("TTK18 đổi mã dòng đã có đơn đặt", da_dat(doi_ma))
		b("TTK19 bỏ dòng đã có đơn đặt", da_dat(bo_dong))
		b("TTK20 bỏ dòng chưa có đơn đặt", dieu_chinh(lambda d: d.remove(d.items[2]), "bỏ VT3"))

		# --- chọn thỏa thuận khung trực tiếp trên hợp đồng
		def chon_tren_hop_dong(ten_bo, **kw):
			def _chay():
				d = self.hop_dong(
					"K_CHON_" + str(len(self.ket_qua)), MB_MUA, NCC_A, blanket_order=ten_bo, **kw
				)
				return [self.xem_hop_dong(d.name), frappe.db.get_value("Blanket Order", ten_bo, "contract")]

			return _chay

		nhap = self.khung("K_BO_NHAP", duyet=False).name
		ban_bo = self.khung("K_BO_BAN", ban.name, loai="Selling", doi_tac=KH_A).name
		tu_do = self.khung("K_BO_TU_DO").name
		tu_do_2 = self.khung("K_BO_TU_DO_2").name
		b("TTK21 chọn thỏa thuận khung chưa duyệt trên hợp đồng", chon_tren_hop_dong(nhap))
		b("TTK22 chọn thỏa thuận khung bán cho hợp đồng mua", chon_tren_hop_dong(ban_bo))
		b("TTK23 chọn thỏa thuận khung đã thuộc hợp đồng khác", chon_tren_hop_dong(bo))
		b("TTK24 chọn thỏa thuận khung hợp lệ: ghi ngược hợp đồng", chon_tren_hop_dong(tu_do))

		def doi_khung():
			hd_ten = frappe.db.get_value("Blanket Order", tu_do, "contract")
			d = frappe.get_doc("Contract", hd_ten)
			d.blanket_order = tu_do_2
			d.save()
			return [
				frappe.db.get_value("Blanket Order", tu_do, "contract"),
				frappe.db.get_value("Blanket Order", tu_do_2, "contract"),
			]

		b("TTK25 đổi thỏa thuận khung trên hợp đồng: gỡ cái cũ", doi_khung)

		def huy():
			d = frappe.get_doc("Blanket Order", bo)
			d.cancel()
			return self.xem_hop_dong(hd.name)

		b("TTK26 hủy thỏa thuận khung: gỡ khỏi hợp đồng", huy)

	def kb_don_mua(self):
		b = self.buoc
		PO = "Purchase Order"
		dv = self.hop_dong_hieu_luc("M_HD_DV", DV_MUA, NCC_A)
		ban = self.hop_dong_hieu_luc("M_HD_BAN", DV_BAN, KH_A, "Customer")
		ncc_b = self.hop_dong_hieu_luc("M_HD_NCC_B", DV_MUA, NCC_B)
		tl = self.hop_dong_hieu_luc("M_HD_TL", DV_MUA, NCC_A, termination_date="2026-12-01")
		chua_ky = self.hop_dong("M_HD_CHUA_KY", DV_MUA, NCC_A)
		mb = self.hop_dong_hieu_luc("M_HD_MB", MB_MUA, NCC_A)
		mb_trong = self.hop_dong_hieu_luc("M_HD_MB_TRONG", MB_MUA, NCC_A)
		bo = self.khung("M_BO", mb.name).name
		mb2 = self.hop_dong_hieu_luc("M_HD_MB2", MB_MUA, NCC_A)
		bo2 = self.khung("M_BO2", mb2.name, hang=[(VT3, 10, 300)]).name
		het_han = self.khung("M_BO_HET_HAN", from_date="2026-01-01", to_date="2026-11-30").name
		self.dv, self.mb, self.bo = dv, mb, bo
		hang = [(VT1, 2, 900)]

		def tao(bi_danh, hop_dong=None, hang=hang, **kw):
			return lambda: self.xem_dong(self.don(PO, bi_danh, NCC_A, hang, hop_dong, **kw))

		b("PO01 không có hợp đồng", tao("PO_X1"))
		b(
			"PO02 chỉ nhập kho văn phòng thì được miễn",
			tao("PO_VPP", hang=[(VT1, 2, 900, {"warehouse": KHO_VPP})]),
		)
		b(
			"PO03 lẫn kho văn phòng và kho khác thì không miễn",
			tao("PO_X2", hang=[(VT1, 2, 900, {"warehouse": KHO_VPP}), (VT2, 1, 100)]),
		)
		b("PO04 hợp đồng của khách hàng", tao("PO_X3", ban.name))
		b("PO05 hợp đồng dịch vụ: không cần thỏa thuận khung", tao("PO_DV", dv.name))
		b("PO06 hợp đồng của nhà cung cấp khác", tao("PO_X4", ncc_b.name))
		b("PO07 hợp đồng đã thanh lý", tao("PO_X5", tl.name))
		b("PO08 hợp đồng chưa ký (cảnh báo trạng thái)", tao("PO_CHUA_KY", chua_ky.name))
		b("PO09 hợp đồng hàng hóa chưa có thỏa thuận khung", tao("PO_X6", mb_trong.name))
		b("PO10 hợp đồng hàng hóa: áp giá khung", tao("PO_KHUNG", mb.name, [(VT1, 2, 900), (VT2, 3, 2000)]))
		b(
			"PO11 mặt hàng không có trong thỏa thuận khung",
			tao("PO_X7", mb.name, [(VT1, 2, 900), (VT3, 1, 5)]),
		)
		b(
			"PO12 không chọn hợp đồng: tự lấy từ thỏa thuận khung của dòng",
			tao("PO_TU_LAY", None, [(VT1, 4, 1000, {"blanket_order": bo})]),
		)
		b(
			"PO13 hai dòng hai thỏa thuận khung",
			tao(
				"PO_X8",
				mb.name,
				[(VT1, 1, 1000, {"blanket_order": bo}), (VT3, 1, 300, {"blanket_order": bo2})],
			),
		)
		b(
			"PO14 thỏa thuận khung đã hết hạn",
			tao("PO_X9", dv.name, [(VT1, 1, 1000, {"blanket_order": het_han})]),
		)
		b(
			"PO15 thỏa thuận khung của hợp đồng khác với hợp đồng trên đơn",
			tao("PO_X10", dv.name, [(VT1, 1, 1000, {"blanket_order": bo})]),
		)

		def sua_gia():
			ten = next(n for n, a in self.bi_danh.items() if a == "<PO_KHUNG>")
			d = frappe.get_doc(PO, ten)
			d.items[0].rate = 1234
			d.items[0].discount_percentage = 10
			d.save()
			return self.xem_dong(d)

		b("PO16 sửa giá trên đơn theo khung: bị kéo về giá khung", sua_gia)

		def khoa_gia():
			# Hợp đồng đổi sang loại không phải hàng hóa: bước "áp giá khung" không chạy nữa,
			# nên giá lệch khung phải bị bước "khóa giá khung" chặn.
			frappe.db.set_value("Contract", mb.name, "contract_category", DV_MUA)
			try:
				return self.xem_dong(
					self.don(PO, "PO_X11", NCC_A, [(VT1, 1, 1500, {"blanket_order": bo})], mb.name)
				)
			finally:
				frappe.db.set_value("Contract", mb.name, "contract_category", MB_MUA)

		b("PO17 khóa giá khung", khoa_gia)

		def chung_tu_cu():
			d = self.don(PO, "PO_CU", NCC_A, [(VT1, 2, 900, {"warehouse": KHO_VPP})])
			frappe.db.set_value(PO, d.name, "creation", "2026-10-20 08:00:00")
			d = frappe.get_doc(PO, d.name)
			d.items[0].warehouse = self.kho
			d.set_warehouse = None
			d.save()
			return self.xem_dong(d)

		b("PO18 đơn tạo trước ngày hiệu lực: không bắt buộc hợp đồng", chung_tu_cu)

		def duyet_va_khung():
			khung = {"blanket_order": bo}
			d = self.don(
				PO, "PO_DUYET", NCC_A, [(VT1, 85, 1000, khung), (VT2, 10, 2000, khung)], mb.name, duyet=True
			)
			return [
				self.xem_dong(d),
				frappe.get_all(
					"Blanket Order Item",
					filters={"parent": bo},
					fields=["item_code", "ordered_qty"],
					order_by="idx",
				),
			]

		b("PO19 duyệt đơn theo khung: cộng số lượng đã đặt", duyet_va_khung)

	def kb_don_ban(self):
		b = self.buoc
		SO = "Sales Order"
		dv = self.hop_dong_hieu_luc("B_HD_DV", DV_BAN, KH_A, "Customer")
		mua = self.hop_dong_hieu_luc("B_HD_MUA", DV_MUA, NCC_A)
		mb = self.hop_dong_hieu_luc("B_HD_MB", MB_BAN, KH_A, "Customer")
		bo = self.khung("B_BO", mb.name, loai="Selling", doi_tac=KH_A).name
		self.b_dv, self.b_mb, self.b_bo = dv, mb, bo

		def tao(bi_danh, hop_dong=None, hang=((VT1, 2, 900),), **kw):
			return lambda: self.xem_dong(self.don(SO, bi_danh, KH_A, list(hang), hop_dong, **kw))

		b("SO01 không có hợp đồng", tao("SO_X1"))
		b("SO02 hợp đồng của nhà cung cấp", tao("SO_X2", mua.name))
		b("SO03 hợp đồng dịch vụ bán ra", tao("SO_DV", dv.name))
		b("SO04 hợp đồng hàng hóa: áp giá khung", tao("SO_KHUNG", mb.name, [(VT1, 2, 900), (VT2, 1, 2500)]))
		b("SO05 mặt hàng ngoài thỏa thuận khung", tao("SO_X3", mb.name, [(VT3, 1, 5)]))
		b(
			"SO06 hợp đồng của khách hàng khác",
			lambda: self.xem_dong(self.don(SO, "SO_X4", KH_B, [(VT1, 1, 1)], dv.name)),
		)
		b("SO07 đơn trả hàng không bắt buộc", tao("SO_X5", None, is_return=1))

	def kb_ke_thua(self):
		b = self.buoc
		from erpnext.buying.doctype.purchase_order.purchase_order import (
			make_purchase_invoice,
			make_purchase_receipt,
		)
		from erpnext.selling.doctype.sales_order.sales_order import make_delivery_note, make_sales_invoice

		ngay = str(self.bay_gio.date())
		po_dv = self.don("Purchase Order", "KT_PO_DV", NCC_A, [(VT1, 5, 100)], self.dv.name, duyet=True)
		po_mb = self.don("Purchase Order", "KT_PO_MB", NCC_A, [(VT2, 5, 2000)], self.mb.name, duyet=True)
		po_vpp = self.don(
			"Purchase Order", "KT_PO_VPP", NCC_A, [(VT1, 5, 100, {"warehouse": KHO_VPP})], duyet=True
		)
		so_dv = self.don("Sales Order", "KT_SO_DV", KH_A, [(VT1, 5, 100)], self.b_dv.name, duyet=True)
		so_mb = self.don("Sales Order", "KT_SO_MB", KH_A, [(VT2, 5, 2000)], self.b_mb.name, duyet=True)
		khac = self.hop_dong_hieu_luc("KT_HD_KHAC", DV_MUA, NCC_A)
		khac_ban = self.hop_dong_hieu_luc("KT_HD_KHAC_BAN", DV_BAN, KH_A, "Customer")
		ncc_b = self.hop_dong_hieu_luc("KT_HD_NCC_B", DV_MUA, NCC_B)
		kh_b = self.hop_dong_hieu_luc("KT_HD_KH_B", DV_BAN, KH_B, "Customer")
		ban_chua_ky = self.hop_dong("KT_HD_BAN_CHUA_KY", DV_BAN, KH_A, "Customer")

		def tu_don(ham, nguon, bi_danh, sua=None):
			def _chay():
				d = ham(nguon)
				if sua:
					sua(d)
				d.insert()
				self.dat_ten(d.name, bi_danh)
				return d.contract

			return _chay

		def truc_tiep(doctype, bi_danh, doi_tac, hop_dong=None, kho=None, **kw):
			mua = doctype.startswith("Purchase")

			def _chay():
				d = frappe.get_doc(
					{
						"doctype": doctype,
						"supplier" if mua else "customer": doi_tac,
						"company": self.cong_ty,
						"posting_date": ngay,
						"contract": hop_dong,
						"items": [
							{
								"item_code": DV1 if "Invoice" in doctype else VT1,
								"qty": 1,
								"rate": 1000,
								"warehouse": kho or self.kho,
							}
						],
						**kw,
					}
				)
				d.insert()
				self.dat_ten(d.name, bi_danh)
				return d.contract

			return _chay

		def gop(ham, nguon_1, nguon_2, bi_danh):
			def _chay():
				d = ham(nguon_1)
				d = ham(nguon_2, d)
				d.insert()
				self.dat_ten(d.name, bi_danh)
				return d.contract

			return _chay

		def dat(hd):
			return lambda d: d.update({"contract": hd})

		PR, PI, DN, SI = "Purchase Receipt", "Purchase Invoice", "Delivery Note", "Sales Invoice"
		b("PR01 từ đơn mua: lấy hợp đồng của đơn", tu_don(make_purchase_receipt, po_dv.name, "PR_1"))
		b(
			"PR02 từ đơn mua nhưng chọn hợp đồng khác",
			tu_don(make_purchase_receipt, po_dv.name, "PR_X1", dat(khac.name)),
		)
		b("PR03 gộp hai đơn mua khác hợp đồng", gop(make_purchase_receipt, po_dv.name, po_mb.name, "PR_X2"))
		b("PR04 từ đơn mua được miễn: cũng miễn", tu_don(make_purchase_receipt, po_vpp.name, "PR_VPP"))
		b("PR05 nhập trực tiếp không hợp đồng", truc_tiep(PR, "PR_X3", NCC_A))
		b("PR06 nhập trực tiếp vào kho văn phòng", truc_tiep(PR, "PR_VPP_TT", NCC_A, kho=KHO_VPP))
		b("PR07 nhập trực tiếp có hợp đồng", truc_tiep(PR, "PR_TT", NCC_A, khac.name))
		b("PR08 hợp đồng của nhà cung cấp khác", truc_tiep(PR, "PR_X4", NCC_A, ncc_b.name))
		b("PR09 phiếu trả hàng không bắt buộc", truc_tiep(PR, "PR_X5", NCC_A, is_return=1))

		b("PI01 từ đơn mua: lấy hợp đồng của đơn", tu_don(make_purchase_invoice, po_dv.name, "PI_1"))
		b(
			"PI02 từ đơn mua nhưng chọn hợp đồng khác",
			tu_don(make_purchase_invoice, po_dv.name, "PI_X1", dat(khac.name)),
		)
		b("PI03 hóa đơn trực tiếp không hợp đồng", truc_tiep(PI, "PI_X2", NCC_A))
		b("PI04 hóa đơn trực tiếp có hợp đồng", truc_tiep(PI, "PI_TT", NCC_A, khac.name))
		b("PI05 hợp đồng của nhà cung cấp khác", truc_tiep(PI, "PI_X3", NCC_A, ncc_b.name))

		b("DN01 từ đơn bán: lấy hợp đồng của đơn", tu_don(make_delivery_note, so_dv.name, "DN_1"))
		b(
			"DN02 từ đơn bán nhưng chọn hợp đồng khác",
			tu_don(make_delivery_note, so_dv.name, "DN_X1", dat(khac_ban.name)),
		)
		b("DN03 gộp hai đơn bán khác hợp đồng", gop(make_delivery_note, so_dv.name, so_mb.name, "DN_X2"))
		b("DN04 xuất trực tiếp không hợp đồng", truc_tiep(DN, "DN_X3", KH_A))
		b("DN05 xuất trực tiếp có hợp đồng", truc_tiep(DN, "DN_TT", KH_A, khac_ban.name))
		b("DN06 hợp đồng của khách hàng khác", truc_tiep(DN, "DN_X4", KH_A, kh_b.name))

		b("SI01 từ đơn bán: lấy hợp đồng của đơn", tu_don(make_sales_invoice, so_dv.name, "SI_1"))
		b("SI02 hóa đơn trực tiếp không hợp đồng", truc_tiep(SI, "SI_X1", KH_A))
		b("SI03 hóa đơn trực tiếp có hợp đồng", truc_tiep(SI, "SI_TT", KH_A, khac_ban.name))
		b("SI04 hợp đồng của khách hàng khác", truc_tiep(SI, "SI_X2", KH_A, kh_b.name))
		b("SI05 hợp đồng chưa ký (cảnh báo trạng thái)", truc_tiep(SI, "SI_CHUA_KY", KH_A, ban_chua_ky.name))

	def kb_tai_chinh(self):
		b = self.buoc
		from erpnext.accounts.doctype.payment_entry.payment_entry import get_payment_entry

		ngay = str(self.bay_gio.date())
		mua = self.hop_dong_hieu_luc("TC_HD_MUA", DV_MUA, NCC_A, contract_value=10000000)
		ban = self.hop_dong_hieu_luc("TC_HD_BAN", DV_BAN, KH_A, "Customer", contract_value=5000000)
		so_lieu = lambda hd: self.xem_hop_dong(hd.name)  # noqa: E731

		def hoa_don(doctype, bi_danh, doi_tac, hd, tien):
			mua_vao = doctype == "Purchase Invoice"
			d = frappe.get_doc(
				{
					"doctype": doctype,
					"supplier" if mua_vao else "customer": doi_tac,
					"company": self.cong_ty,
					"posting_date": ngay,
					"set_posting_time": 1,
					"contract": hd.name,
					"items": [{"item_code": DV1, "qty": 1, "rate": tien}],
				}
			)
			d.insert()
			self.dat_ten(d.name, bi_danh)
			d.submit()
			return d

		def thanh_toan(hoa_don_doc, bi_danh, tien):
			pe = get_payment_entry(hoa_don_doc.doctype, hoa_don_doc.name, party_amount=tien)
			if pe.payment_type == "Pay":
				pe.paid_from = self.tien_mat
			else:
				pe.paid_to = self.tien_mat
			pe.reference_no = bi_danh
			pe.reference_date = ngay
			pe.insert()
			self.dat_ten(pe.name, bi_danh)
			pe.submit()
			return pe

		tam = {}
		b(
			"TC01 duyệt hóa đơn mua",
			lambda: (
				tam.update(pi=hoa_don("Purchase Invoice", "TC_PI_1", NCC_A, mua, 3000000)),
				so_lieu(mua),
			)[1],
		)
		b(
			"TC02 duyệt hóa đơn mua thứ hai",
			lambda: (
				tam.update(pi2=hoa_don("Purchase Invoice", "TC_PI_2", NCC_A, mua, 1500000)),
				so_lieu(mua),
			)[1],
		)
		b(
			"TC03 thanh toán một phần",
			lambda: (tam.update(pe=thanh_toan(tam["pi"], "TC_PE_1", 1000000)), so_lieu(mua))[1],
		)
		b("TC04 hủy thanh toán", lambda: (tam["pe"].cancel(), so_lieu(mua))[1])
		b("TC05 hủy hóa đơn mua thứ hai", lambda: (tam["pi2"].cancel(), so_lieu(mua))[1])
		b(
			"TC06 duyệt hóa đơn bán",
			lambda: (tam.update(si=hoa_don("Sales Invoice", "TC_SI_1", KH_A, ban, 2000000)), so_lieu(ban))[1],
		)
		b(
			"TC07 thu tiền hóa đơn bán",
			lambda: (tam.update(pe2=thanh_toan(tam["si"], "TC_PE_2", 2000000)), so_lieu(ban))[1],
		)

		def hang_dem():
			frappe.db.set_value(
				"Contract",
				mua.name,
				{"billed_amount": 1, "paid_amount": 1, "outstanding_amount": 1, "remaining_value": 1},
			)
			self.viec_theo_lich("tinh_lai_hang_dem")
			return [so_lieu(mua), so_lieu(ban)]

		b("TC08 tính lại hằng đêm", hang_dem)

	def kb_nhac_viec(self):
		b = self.buoc
		hom_nay = self.bay_gio.date()
		het = lambda so_ngay: str(add_days(hom_nay, so_ngay))  # noqa: E731
		self.hop_dong_hieu_luc("N_30", DV_MUA, NCC_A, end_date=het(30), contract_manager=self.nhan_vien)
		self.hop_dong_hieu_luc("N_7", DV_BAN, KH_A, "Customer", end_date=het(7))
		self.hop_dong_hieu_luc("N_0", THUE_NHA, NCC_B, end_date=het(0), start_date="2026-01-05")
		self.hop_dong_hieu_luc("N_60", THUE_NHA, NCC_B, end_date=het(60), start_date="2026-01-05")
		self.hop_dong_hieu_luc("N_T7", DV_MUA, NCC_A, end_date=het(5))  # hết hạn thứ Bảy 12/12
		self.hop_dong_hieu_luc("N_T3", DV_MUA, NCC_A, end_date=het(1))  # hết hạn thứ Ba 08/12
		self.hop_dong("N_CHUA_KY", DV_MUA, NCC_A, end_date=het(7))
		frappe.set_user(U_MUA)
		try:
			self.hop_dong_hieu_luc("N_CHU_SO_HUU", DV_MUA, NCC_A, end_date=het(7))
		finally:
			frappe.set_user("Administrator")

		b("NHAC01 nhắc hết hạn ngày thứ Hai", lambda: self.viec_theo_lich("nhac_het_han"))
		b("NHAC02 chạy lại trong ngày: không nhắc lần hai", lambda: self.viec_theo_lich("nhac_het_han"))

		def ngay_le():
			ds = frappe.get_doc(
				{
					"doctype": "Holiday List",
					"holiday_list_name": "_HD Lịch nghỉ",
					"from_date": "2026-01-01",
					"to_date": "2026-12-31",
					"holidays": [{"holiday_date": het(1), "description": "Nghỉ lễ"}],
				}
			).insert()
			frappe.db.set_single_value("Global Defaults", "default_company", self.cong_ty)
			frappe.db.set_value("Company", self.cong_ty, "default_holiday_list", ds.name)
			return self.viec_theo_lich("nhac_het_han")

		b("NHAC03 mai là ngày lễ: nhắc gộp vào hôm nay", ngay_le)

		def doi_ngay(ngay, ham):
			def _chay():
				cu = self.bay_gio
				self.bay_gio = ngay
				try:
					return ham()
				finally:
					self.bay_gio = cu

			return _chay

		thu_sau = datetime.datetime(2026, 12, 11, 9, 0, 0)
		thu_bay = datetime.datetime(2026, 12, 12, 9, 0, 0)
		b(
			"NHAC04 thứ Sáu: nhắc gộp cả thứ Bảy, Chủ nhật",
			doi_ngay(thu_sau, lambda: self.viec_theo_lich("nhac_het_han")),
		)
		b("NHAC05 thứ Bảy: không chạy", doi_ngay(thu_bay, lambda: self.viec_theo_lich("nhac_het_han")))

		# --- cảnh báo 80% / 100% khối lượng thỏa thuận khung (đơn PO_DUYET đã đặt 85/100 VT1)
		b("NHAC06 cảnh báo thỏa thuận khung 80%", lambda: self.viec_theo_lich("canh_bao_khung"))
		b("NHAC07 cảnh báo 80% không lặp", lambda: self.viec_theo_lich("canh_bao_khung"))

		def dat_het():
			khung = {"blanket_order": self.bo}
			self.don(
				"Purchase Order",
				"N_PO_HET",
				NCC_A,
				[(VT1, 15, 1000, khung), (VT2, 40, 2000, khung)],
				self.mb.name,
				duyet=True,
			)
			return self.viec_theo_lich("canh_bao_khung")

		b("NHAC08 cảnh báo thỏa thuận khung 100%", dat_het)

		# --- nhắc kỳ thanh toán của hợp đồng định kỳ
		dinh_ky = {"is_recurring": 1, "amount_type": "Cố định", "recurring_amount": 12000000}
		self.hop_dong_hieu_luc(
			"N_THANG", THUE_NHA, NCC_B, start_date="2026-01-05", billing_frequency="Hàng tháng",
			due_day=12, payment_reminder_days=5, contract_manager=self.nhan_vien, **dinh_ky,
		)  # fmt: skip
		self.hop_dong_hieu_luc(
			"N_QUY", THUE_NHA, NCC_B, start_date="2026-03-01", billing_frequency="Hàng quý",
			due_day=31, payment_reminder_days=24, contract_manager=self.nhan_vien, **dinh_ky,
		)  # fmt: skip
		self.hop_dong_hieu_luc(
			"N_BIEN_DONG", THUE_NHA, NCC_B, start_date="2026-01-05", billing_frequency="Hàng tháng",
			due_day=12, contract_manager=self.nhan_vien, is_recurring=1, amount_type="Biến động",
		)  # fmt: skip
		self.hop_dong_hieu_luc(
			"N_KHONG_NGUOI_NHAN", THUE_NHA, NCC_B, start_date="2026-01-05", billing_frequency="Hàng tháng",
			due_day=12, **dinh_ky,
		)  # fmt: skip
		b("NHAC09 nhắc kỳ thanh toán", lambda: self.viec_theo_lich("nhac_ky_thanh_toan"))
		b("NHAC10 nhắc kỳ thanh toán không lặp", lambda: self.viec_theo_lich("nhac_ky_thanh_toan"))

	def kb_bao_cao(self):
		b = self.buoc
		from frappe.desk.query_report import run

		def bao_cao(ten, cot_hop_dong, **filters):
			def _chay():
				kq = run(ten, filters=filters)
				dong = [
					r for r in kq["result"] if isinstance(r, dict) and r.get(cot_hop_dong) in self.bi_danh
				]
				# Các dòng cùng mốc `modified` ra theo thứ tự không xác định ngay trên site gốc:
				# xếp lại theo ngày rồi theo nội dung để so được.
				dong = sorted(
					(self.chuan(r) for r in dong),
					key=lambda r: (
						str(r.get("date") or ""),
						json.dumps(r, ensure_ascii=False, sort_keys=True),
					),
				)
				return {
					"cot": [[c.get("fieldname"), c.get("label"), c.get("fieldtype")] for c in kq["columns"]],
					"dong": dong,
				}

			return _chay

		lich = "Lịch hết hạn và thanh toán hợp đồng"
		b("BC01 lịch hết hạn và thanh toán 90 ngày", bao_cao(lich, "contract", days=90, hide_hr=1))
		b("BC02 lịch hết hạn và thanh toán 10 ngày", bao_cao(lich, "contract", days=10, hide_hr=1))
		b("BC03 tiến độ hợp đồng khung", bao_cao("Tiến độ hợp đồng khung", "contract"))
		b(
			"BC04 tiến độ hợp đồng khung loại Selling",
			bao_cao("Tiến độ hợp đồng khung", "contract", blanket_order_type="Selling"),
		)

	def chay(self):
		self.nen()
		self.kb_hop_dong()
		self.kb_quyen()
		self.kb_thoa_thuan_khung()
		self.kb_don_mua()
		self.kb_don_ban()
		self.kb_ke_thua()
		self.kb_tai_chinh()
		self.kb_nhac_viec()
		self.kb_bao_cao()
		return self.ket_qua


def chay() -> dict:
	"""Chạy toàn bộ kịch bản trong giao dịch hiện tại. BÊN GỌI tự rollback."""
	kb = KichBan()
	if not kb.cong_ty or not frappe.db.exists("Contract Category", MB_MUA):
		frappe.throw('Site cần công ty viết tắt "M" và 10 Loại hợp đồng mặc định để chạy kịch bản.')
	cu = frappe.flags.in_test
	frappe.flags.in_test = True
	# Bật quy định bắt buộc hợp đồng, vốn tắt trong bộ test (`chung_tu._tu_ngay_hieu_luc`).
	frappe.flags.bat_buoc_hop_dong = True
	try:
		with (
			patch("frappe.utils.data.now_datetime", side_effect=kb.dong_ho),
			patch("frappe.sendmail", side_effect=kb._ghi_thu),
		):
			return kb.chay()
	finally:
		frappe.flags.in_test = cu
		frappe.flags.bat_buoc_hop_dong = False
		frappe.set_user("Administrator")
