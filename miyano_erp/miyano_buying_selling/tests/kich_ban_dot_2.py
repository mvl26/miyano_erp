# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Phần đợt 2 của `kich_ban.py`: giá mua (GM), đơn mua (PO), nhắc NCC (NH), chặn duyệt hóa đơn
mua thiếu chứng từ (PI). `KichBan` kế thừa lớp `DotHai` ở đây."""

import datetime
import io
from unittest.mock import patch

import frappe
from frappe.utils import add_days

HOM_NAY = datetime.datetime(2026, 12, 7, 9, 30, 0)  # thứ Hai
NCC_A, NCC_B = "MB NCC A", "MB NCC B & Co"
DV = "MB-DV-1"
SCRIPT_NHAC_NCC = "Mua hàng - Nhắc NCC chưa phản hồi PO sau 2 giờ"
SCRIPT_CHAN_PI = "Kế toán - Chặn Submit PI thiếu chứng từ"
HH1, HH2, HH3 = "MB-HH-1", "MB-HH-2", "MB-HH-3"
BANG_GIA, BANG_GIA_2 = "MB Giá mua", "MB Giá mua 2"
KHO = "Stores - M"
NGAY = str(HOM_NAY.date())
NGAY_GIAO = str(add_days(HOM_NAY.date(), 7))


def _loi(ham):
	try:
		return ham()
	except Exception as e:
		return type(e).__name__ + ": " + str(e)


def _tep(ten, tieu_de) -> bytes:
	"""Nội dung tệp đính kèm; tệp .pdf phải là PDF thật (Frappe đọc tệp PDF khi lưu)."""
	if not ten.lower().endswith(".pdf"):
		return ("kịch bản " + tieu_de).encode()
	from pypdf import PdfWriter

	w = PdfWriter()
	w.add_blank_page(width=72, height=72)
	w.add_metadata({"/Title": tieu_de})
	buf = io.BytesIO()
	w.write(buf)
	return buf.getvalue()


class DotHai:
	def buoc2(self, ten, ham):
		"""Như `buoc`, ghi thêm thông báo "chưa có giá mua" hiện cho người dùng (không ghi thư)."""
		frappe.clear_messages()
		frappe.db.savepoint("kich_ban_mb")
		try:
			kq = {"ok": ham()}
		except Exception as e:
			frappe.db.rollback(save_point="kich_ban_mb")
			kq = {"loi": type(e).__name__ + ": " + str(e)}
		kq["thong_bao"] = [
			m.get("message") for m in frappe.get_message_log() if "Chưa có giá mua" in str(m.get("message"))
		]
		frappe.clear_messages()
		self.ket_qua[ten] = self.chuan(kq)

	def chan_pi(self, bat: bool):
		"""Bật/tắt quy định chặn duyệt hóa đơn mua thiếu chứng từ cho phần kịch bản kế tiếp."""
		if self.doi_chung:
			frappe.db.set_value("Server Script", SCRIPT_CHAN_PI, "disabled", 0 if bat else 1)
			frappe.cache.delete_value("server_script_map")
		else:
			frappe.flags.chan_hoa_don_mua_thieu_chung_tu = bat

	def goi_api(self, ten, **tham_so):
		"""Gọi API bằng TÊN TRẦN như trình duyệt gọi `/api/method/<ten>`: site đối chứng chạy
		Server Script API, site cài app đi qua `override_whitelisted_methods`."""
		from frappe.handler import execute_cmd

		cu = frappe.local.form_dict
		frappe.local.form_dict = frappe._dict(tham_so)
		frappe.response.pop("message", None)
		try:
			with patch("frappe.handler.is_valid_http_method"):
				kq = execute_cmd(ten)
			return kq if kq is not None else frappe.response.get("message")
		finally:
			frappe.local.form_dict = cu
			frappe.response.pop("message", None)

	# ------------------------------------------------------------ dữ liệu nền

	def nen_dot_2(self):
		# Site chính có công ty mặc định "Miyano"; ngày nghỉ của job nhắc NCC lấy theo công ty này.
		frappe.db.set_single_value("Global Defaults", "default_company", self.cong_ty)
		nhom = frappe.db.get_value("Item Group", {"is_group": 0}, "name")
		# Tài khoản thuế tuỳ hệ thống tài khoản của site ("VAT - M", "1331 - … - M"): tên tài
		# khoản không nằm trong kết quả, chỉ thuế suất mới có.
		self.tk_thue = frappe.db.get_value(
			"Account",
			{"company": self.cong_ty, "account_type": "Tax", "is_group": 0},
			"name",
			order_by="name",
		)
		loc_thue = {"title": "MB VAT 5", "company": self.cong_ty}
		if not frappe.db.exists("Item Tax Template", loc_thue):
			frappe.get_doc(
				{
					"doctype": "Item Tax Template",
					"taxes": [{"tax_type": self.tk_thue, "tax_rate": 5}],
					**loc_thue,
				}
			).insert()
		mau_thue = frappe.db.get_value("Item Tax Template", loc_thue)
		hang = (
			(HH1, [NCC_A], {}),
			(
				HH2,
				[NCC_A, NCC_B],
				{
					"uoms": [{"uom": "Box", "conversion_factor": 12}],
					"taxes": [{"item_tax_template": mau_thue}],
				},
			),
			(HH3, [], {}),
		)
		for ma, ncc, them in hang:
			if frappe.db.exists("Item", ma):
				continue
			frappe.get_doc(
				{
					"doctype": "Item",
					"item_code": ma,
					"item_name": "Hàng " + ma,
					"item_group": nhom,
					"stock_uom": "Nos",
					"is_stock_item": 1,
					"supplier_items": [{"supplier": x} for x in ncc],
					**them,
				}
			).insert()
		for ten in (BANG_GIA, BANG_GIA_2):
			if not frappe.db.exists("Price List", ten):
				frappe.get_doc(
					{"doctype": "Price List", "price_list_name": ten, "buying": 1, "currency": "VND"}
				).insert()
		# HH1: bốn giá theo Nos — không ngày (10.000), hiệu lực từ 01/12 (11.000, giá đúng),
		# đã hết hạn 30/11 (9.000), chưa tới ngày (20.000). HH2: chỉ có giá theo đơn vị tồn kho.
		for bang_gia, ma, gia, tu, den in (
			(BANG_GIA, HH1, 10000, None, None),
			(BANG_GIA, HH1, 11000, "2026-12-01", None),
			(BANG_GIA, HH1, 9000, "2026-11-01", "2026-11-30"),
			(BANG_GIA, HH1, 20000, "2027-01-01", None),
			(BANG_GIA, HH2, 5000, None, None),
			(BANG_GIA_2, HH1, 15000, None, None),
		):
			d = frappe.get_doc(
				{
					"doctype": "Item Price",
					"item_code": ma,
					"price_list": bang_gia,
					"uom": "Nos",
					"price_list_rate": gia,
					"valid_from": tu or "2020-01-01",
					"valid_upto": den,
				}
			).insert()
			# ERPNext không cho để trống `valid_from` khi nhập: ghi thẳng đúng dữ liệu kịch bản.
			frappe.db.set_value("Item Price", d.name, "valid_from", tu)
		if not frappe.db.exists("Customer", "MB KH"):
			frappe.get_doc(
				{
					"doctype": "Customer",
					"customer_name": "MB KH",
					"customer_group": frappe.db.get_value("Customer Group", {"is_group": 0}, "name"),
					"territory": frappe.db.get_value("Territory", {"is_group": 0}, "name"),
				}
			).insert()
		if not frappe.db.exists("Payment Terms Template", "MB 30 ngày"):
			frappe.get_doc(
				{
					"doctype": "Payment Terms Template",
					"template_name": "MB 30 ngày",
					"terms": [
						{
							"invoice_portion": 100,
							"due_date_based_on": "Day(s) after invoice date",
							"credit_days": 30,
						}
					],
				}
			).insert()

	def don_ban(self):
		d = frappe.get_doc(
			{
				"doctype": "Sales Order",
				"customer": "MB KH",
				"company": self.cong_ty,
				"transaction_date": NGAY,
				"delivery_date": NGAY_GIAO,
				"items": [{"item_code": HH1, "qty": 10, "rate": 50000, "warehouse": KHO}],
			}
		).insert()
		self.bi_danh[d.name] = "<SO>"
		return d.name

	def yeu_cau(self, bi_danh, loai, dong, duyet=True):
		d = frappe.get_doc(
			{
				"doctype": "Material Request",
				"material_request_type": loai,
				"company": self.cong_ty,
				"transaction_date": NGAY,
				"schedule_date": NGAY_GIAO,
				"items": [dict(r, warehouse=KHO, schedule_date=NGAY_GIAO) for r in dong],
			}
		).insert()
		self.bi_danh[d.name] = "<" + bi_danh + ">"
		if duyet:
			d.submit()
		return d

	def don_mua(self, bi_danh, dong, ncc=NCC_A, bang_gia=BANG_GIA, thue=8, duyet=False):
		dong_thue = {
			"charge_type": "On Net Total",
			"account_head": self.tk_thue,
			"rate": thue,
			"description": "VAT",
			"category": "Total",
			"add_deduct_tax": "Add",
		}
		d = frappe.get_doc(
			{
				"doctype": "Purchase Order",
				"supplier": ncc,
				"company": self.cong_ty,
				"transaction_date": NGAY,
				"schedule_date": NGAY_GIAO,
				"currency": "VND",
				"conversion_rate": 1,
				"buying_price_list": bang_gia,
				"items": [dict(r, warehouse=KHO, schedule_date=NGAY_GIAO) for r in dong],
				"taxes": [dong_thue] if thue else [],
			}
		).insert()
		self.bi_danh[d.name] = "<" + bi_danh + ">"
		if duyet:
			d.submit()
		return d

	def dong_po(self, ten):
		cot = (
			"item_code",
			"uom",
			"qty",
			"price_list_rate",
			"rate",
			"discount_percentage",
			"amount",
			"custom_thue_suat",
			"custom_don_gia_gom_vat",
			"custom_thanh_tien_gom_vat",
		)
		return [{k: r.get(k) for k in cot} for r in frappe.get_doc("Purchase Order", ten).items]

	def tinh_trang_nhac(self, *ds):
		kq = {}
		cot = (
			"custom_ncc_da_phan_hoi",
			"custom_kenh_phan_hoi",
			"custom_thoi_gian_phan_hoi",
			"custom_da_nhac_ncc",
		)
		for ten in ds:
			gt = frappe.db.get_value("Purchase Order", ten, cot, as_dict=True)
			# Đồng hồ kịch bản nhích từng micro giây theo số lần gọi: chỉ so tới giây.
			gt.custom_thoi_gian_phan_hoi = str(gt.custom_thoi_gian_phan_hoi or "")[:19]
			gt["viec"] = frappe.get_all(
				"ToDo",
				filters={"reference_type": "Purchase Order", "reference_name": ten},
				fields=["description", "status", "priority", "allocated_to", "date"],
				order_by="creation",
			)
			for v in gt["viec"]:
				v.date = str(v.date)
			gt["chuong"] = frappe.get_all(
				"Notification Log",
				filters={"document_type": "Purchase Order", "document_name": ten},
				fields=["subject", "for_user", "type"],
				order_by="creation",
			)
			kq[self.bi_danh[ten]] = gt
		return kq

	def thu_tu(self, po, luc, chieu="Sent"):
		d = frappe.get_doc(
			{
				"doctype": "Communication",
				"communication_type": "Communication",
				"communication_medium": "Email",
				"sent_or_received": chieu,
				"subject": "PO",
				"content": "PO",
				"reference_doctype": "Purchase Order",
				"reference_name": po,
			}
		).insert(ignore_permissions=True)
		frappe.db.set_value("Communication", d.name, "communication_date", luc)

	def nhac_ncc(self):
		if self.doi_chung:
			# Script gốc dựng câu nhắc bằng `str.format`, thứ bị cấm trong Server Script ("format
			# is an unsafe attribute"): trên site chính job này lỗi ngay khi gặp đơn đầu tiên quá
			# 2 giờ, nên chưa từng nhắc được ai. Để đối chứng được PHẦN LOGIC, riêng lần chạy này
			# đổi đúng câu đó sang toán tử `%` (cùng kết quả), phần còn lại giữ nguyên văn.
			from frappe.utils.safe_exec import safe_exec

			goc = frappe.db.get_value("Server Script", SCRIPT_NHAC_NCC, "script")
			sua = goc.replace("{0} chưa phản hồi PO {1} sau", "%s chưa phản hồi PO %s sau")
			sua = sua.replace(".format(po.supplier_name, po.name)", " % (po.supplier_name, po.name)")
			assert sua != goc and ".format(" not in sua
			safe_exec(sua, script_filename=SCRIPT_NHAC_NCC)
		else:
			from miyano_erp.miyano_buying_selling import don_mua

			don_mua.nhac_ncc_chua_phan_hoi()

	def hoa_don_chung_tu(self, bi_danh, tep=None, **kw):
		"""Hóa đơn mua cho phần PI: lập nháp, đính kèm tệp (nếu có) rồi duyệt."""
		d = frappe.get_doc(
			{
				"doctype": "Purchase Invoice",
				"supplier": NCC_A,
				"company": self.cong_ty,
				"posting_date": NGAY,
				"set_posting_time": 1,
				"items": [{"item_code": DV, "qty": 1, "rate": 100000}],
				**kw,
			}
		).insert()
		self.bi_danh[d.name] = "<" + bi_danh + ">"
		if tep:
			frappe.get_doc(
				{
					"doctype": "File",
					"file_name": tep,
					"content": _tep(tep, bi_danh),
					"is_private": 1,
					"attached_to_doctype": "Purchase Invoice",
					"attached_to_name": d.name,
				}
			).insert()
		d.submit()
		return frappe.db.get_value("Purchase Invoice", d.name, "docstatus")

	# ------------------------------------------------------------ kịch bản

	def chay_dot_2(self):
		self.nen_dot_2()
		self.po = {}
		self._gia_mua(self.don_ban())
		self._don_mua()
		self._nhac_ncc()
		self._hoa_don_thieu_chung_tu()

	def _gia_mua(self, so):
		b = self.buoc2
		gia_ban = {"rate": 50000, "price_list_rate": 50000, "sales_order": so}

		def mr_tu_don_ban():
			dong = [
				dict(gia_ban, item_code=HH1, qty=2),
				{"item_code": HH2, "qty": 1, "rate": 700, "price_list_rate": 700},
			]
			d = self.yeu_cau("MR_SO", "Purchase", dong, duyet=False)
			return [[r.item_code, r.rate, r.price_list_rate] for r in d.items]

		b("GM01 yêu cầu mua sinh từ đơn bán: bỏ giá bán, dòng khác giữ giá", mr_tu_don_ban)

		def mr_loai_khac():
			d = self.yeu_cau("MR_XUAT", "Material Issue", [dict(gia_ban, item_code=HH1, qty=2)], duyet=False)
			return [[r.item_code, r.rate, r.price_list_rate] for r in d.items]

		b("GM02 yêu cầu không phải loại Mua: giữ nguyên giá", mr_loai_khac)

		def api_gia():
			def goi(ma, bang_gia=BANG_GIA, uom="Nos", **kw):
				return self.goi_api(
					"get_item_buying_rate",
					price_list=bang_gia,
					item_code=ma,
					uom=uom,
					stock_uom="Nos",
					**kw,
				)

			return {
				"đúng đơn vị, lấy giá hiệu lực mới nhất": goi(HH1, date=NGAY),
				"không truyền ngày": goi(HH1),
				"ngày trong kỳ giá cũ": goi(HH1, date="2026-11-15"),
				"ngày sang năm": goi(HH1, date="2027-02-01"),
				"theo hộp, quy từ giá đơn vị tồn kho": goi(HH2, uom="Box", conversion_factor="12", date=NGAY),
				"thiếu hệ số quy đổi": goi(HH2, uom="Box", date=NGAY),
				"mã chưa có giá": goi(HH3, date=NGAY),
				"bảng giá khác": goi(HH2, bang_gia=BANG_GIA_2, date=NGAY),
			}

		b("GM03 API get_item_buying_rate", api_gia)

	def _don_mua(self):
		b, po = self.buoc2, self.po
		mr = self.yeu_cau(
			"MR",
			"Purchase",
			[
				{"item_code": HH1, "qty": 10},
				{"item_code": HH2, "qty": 5, "uom": "Box", "conversion_factor": 12},
				{"item_code": HH3, "qty": 3},
			],
		)
		dong_mr = {r.item_code: r.name for r in mr.items}

		def tu_mr(ma, qty, **kw):
			return dict(
				item_code=ma,
				qty=qty,
				rate=1,
				material_request=mr.name,
				material_request_item=dong_mr[ma],
				**kw,
			)

		def po_moi():
			dong = [
				tu_mr(HH1, 6),
				tu_mr(HH2, 5, uom="Box", conversion_factor=12),
				tu_mr(HH3, 2),  # mới đặt 2 trên 3: dòng yêu cầu này chưa đủ
				{"item_code": HH1, "qty": 2, "rate": 7777},
			]
			po["A"] = self.don_mua("PO_A", dong).name
			return self.dong_po(po["A"])

		b("PO01 đơn mua mới từ yêu cầu mua: tra giá, tính giá gồm VAT", po_moi)

		def doi_bang_gia():
			d = frappe.get_doc("Purchase Order", po["A"])
			d.buying_price_list = BANG_GIA_2
			d.save()
			return self.dong_po(d.name)

		b("PO02 đổi bảng giá trên đơn đã lưu: tra lại mọi dòng", doi_bang_gia)

		def sua_tay():
			d = frappe.get_doc("Purchase Order", po["A"])
			for r in d.items:
				if not r.rate:
					r.rate = 1234.5
			d.save()
			return self.dong_po(d.name)

		b("PO03 nhập tay đơn giá rồi lưu: không tra lại", sua_tay)

		def po_phan_con_lai():
			po["B"] = self.don_mua("PO_B", [tu_mr(HH1, 4)], ncc=NCC_B, thue=0).name
			return self.dong_po(po["B"])

		b("PO04 đơn mua phần còn lại của dòng yêu cầu: được, không có thuế", po_phan_con_lai)
		b(
			"PO05 đơn mua vượt số lượng dòng yêu cầu: chặn trùng",
			lambda: self.don_mua("PO_C", [tu_mr(HH1, 1)]).name,
		)
		b(
			"PO06 API miyano_mr_po_status",
			lambda: {
				"co": self.goi_api("miyano_mr_po_status", mr=mr.name),
				"khong_co": _loi(lambda: self.goi_api("miyano_mr_po_status", mr="MB không có")),
			},
		)

		def duyet_po():
			frappe.get_doc("Purchase Order", po["A"]).submit()
			return self.dong_po(po["A"])

		b("PO07 duyệt đơn mua: giá gồm VAT", duyet_po)

	def _nhac_ncc(self):
		b, po = self.buoc2, self.po

		def po_nhac(bi_danh, *thu):
			d = self.don_mua(bi_danh, [{"item_code": HH1, "qty": 1, "rate": 1000}], duyet=True)
			# Thư do module khác tự gửi khi duyệt (nếu có) không thuộc kịch bản.
			frappe.db.delete(
				"Communication", {"reference_doctype": "Purchase Order", "reference_name": d.name}
			)
			for luc, chieu in thu:
				self.thu_tu(d.name, luc, chieu)
			po[bi_danh] = d.name

		def nhac_lan_1():
			po_nhac("PO_T6", ("2026-12-04 16:00:00", "Sent"))  # 90 phút thứ Sáu + 90 phút thứ Hai
			po_nhac("PO_SANG_NAY", ("2026-12-07 08:30:00", "Sent"))  # mới 60 phút
			po_nhac("PO_DA_TRA_LOI", ("2026-12-04 15:00:00", "Sent"), ("2026-12-04 16:10:00", "Received"))
			po_nhac("PO_CHUA_GUI")
			po_nhac("PO_TRUOC_TRIEN_KHAI", ("2026-11-06 09:00:00", "Sent"))
			self.nhac_ncc()
			ds = ("PO_T6", "PO_SANG_NAY", "PO_DA_TRA_LOI", "PO_CHUA_GUI", "PO_TRUOC_TRIEN_KHAI")
			return self.tinh_trang_nhac(*[po[k] for k in ds])

		b("NH01 nhắc NCC: quá 2 giờ làm việc thì nhắc, NCC trả lời email thì ghi nhận", nhac_lan_1)

		def nhac_lan_2():
			frappe.get_doc(
				{
					"doctype": "Holiday List",
					"holiday_list_name": "MB Nghỉ",
					"from_date": "2026-01-01",
					"to_date": "2026-12-31",
					"holidays": [{"holiday_date": "2026-12-04", "description": "Nghỉ"}],
				}
			).insert()
			frappe.db.set_value("Company", self.cong_ty, "default_holiday_list", "MB Nghỉ")
			po_nhac("PO_QUA_NGAY_NGHI", ("2026-12-03 16:50:00", "Sent"))  # 40 phút thứ Năm + 90 thứ Hai
			po_nhac("PO_GUI_NGAY_NGHI", ("2026-12-04 09:00:00", "Sent"))  # chỉ 90 phút thứ Hai
			self.nhac_ncc()
			return self.tinh_trang_nhac(*[po[k] for k in ("PO_T6", "PO_QUA_NGAY_NGHI", "PO_GUI_NGAY_NGHI")])

		b("NH02 ngày nghỉ không tính giờ; đơn đã nhắc không nhắc lại", nhac_lan_2)

		def tich_phan_hoi():
			d = frappe.get_doc("Purchase Order", po["PO_T6"])
			# Việc khác trên cùng đơn mua, không phải việc nhắc NCC: phải còn mở.
			frappe.get_doc(
				{
					"doctype": "ToDo",
					"allocated_to": "Administrator",
					"description": "Kiểm tra điều khoản giao hàng",
					"reference_type": "Purchase Order",
					"reference_name": d.name,
				}
			).insert(ignore_permissions=True)
			d.custom_ncc_da_phan_hoi = 1
			d.custom_kenh_phan_hoi = "Zalo"
			d.save()
			return self.tinh_trang_nhac(d.name)

		b("NH03 tích NCC đã phản hồi: ghi thời gian, đóng việc nhắc", tich_phan_hoi)

	def _hoa_don_thieu_chung_tu(self):
		b, hd = self.buoc2, self.hoa_don_chung_tu
		du = {"bill_date": "2026-12-01", "payment_terms_template": "MB 30 ngày"}
		self.chan_pi(True)
		try:
			b("PI01 thiếu hết: chặn", lambda: hd("PI_THIEU_HET"))
			b(
				"PI02 có số hóa đơn, tệp không phải pdf/xml: chặn",
				lambda: hd("PI_TEP_SAI", tep="hoa-don.txt", bill_no="0001"),
			)
			b(
				"PI03 đủ số, ngày, tệp pdf nhưng thiếu điều khoản thanh toán: chặn",
				lambda: hd("PI_THIEU_DKTT", tep="hd-0002.pdf", bill_no="0002", bill_date="2026-12-01"),
			)
			b(
				"PI04 đủ chứng từ, tệp pdf: duyệt được",
				lambda: hd("PI_DU_PDF", tep="hd-0003.pdf", bill_no="0003", **du),
			)
			b(
				"PI05 đủ chứng từ, tệp XML viết hoa: duyệt được",
				lambda: hd("PI_DU_XML", tep="HD-0004.XML", bill_no="0004", **du),
			)
		finally:
			self.chan_pi(False)
