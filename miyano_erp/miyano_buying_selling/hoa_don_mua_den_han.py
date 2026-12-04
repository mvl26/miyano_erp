# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Email "hóa đơn mua đến hạn thanh toán" gửi kế toán.

Chuyển NGUYÊN logic từ hai Server Script của site gốc (hai script là một đoạn code, chỉ khác
biến `mode`):

| Hàm                    | Server Script gốc                          | Khi nào |
|------------------------|--------------------------------------------|---------|
| `gui_ngay_khi_duyet`   | Hóa đơn mua đến hạn - gửi ngay khi Submit  | Purchase Invoice `on_submit` |
| `bao_cao_dau_ngay`     | Báo cáo đầu ngày - Hóa đơn mua đến hạn     | cron `0 7 * * 1-6` |

Người nhận và lời chào viết cứng trong script gốc và được giữ đúng như thế.
"""

import frappe

NGUOI_NHAN = ["anh.dn@miyano.com.vn", "ha.ntt@miyano.com.vn"]


def gui_ngay_khi_duyet(doc, method=None):
	if (
		doc.outstanding_amount > 0
		and not doc.is_return
		and doc.due_date
		and frappe.utils.getdate(doc.due_date) <= frappe.utils.getdate()
	):
		_gui("instant", doc.name)


def bao_cao_dau_ngay():
	_gui("digest", None)


def money(v):
	return frappe.utils.fmt_money(v or 0, precision=0, currency="VND")


def dmy(d):
	return frappe.utils.formatdate(d, "dd/MM/yyyy") if d else "—"


def esc(s):
	return str(s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


PI_FIELDS = [
	"name",
	"supplier",
	"supplier_name",
	"bill_no",
	"bill_date",
	"posting_date",
	"due_date",
	"grand_total",
	"outstanding_amount",
	"payment_terms_template",
]


def _gui(mode, inv_name):
	today = frappe.utils.getdate()
	if mode == "instant":
		invs = frappe.get_all("Purchase Invoice", filters={"name": inv_name}, fields=PI_FIELDS)
	else:
		invs = frappe.get_all(
			"Purchase Invoice",
			filters={
				"docstatus": 1,
				"is_return": 0,
				"outstanding_amount": [">", 0],
				"due_date": ["<=", today],
			},
			fields=PI_FIELDS,
			order_by="due_date asc, name asc",
		)
	if not invs:
		return

	subject = ""
	html = ""
	names = [d.name for d in invs]
	items = frappe.get_all(
		"Purchase Invoice Item",
		filters={"parent": ["in", names]},
		fields=["parent", "idx", "item_code", "item_name", "uom", "qty", "rate", "amount"],
		order_by="parent asc, idx asc",
	)
	by_inv = {}
	for it in items:
		by_inv.setdefault(it.parent, []).append(it)
	suppliers = list(set([d.supplier for d in invs]))
	banks = {}
	for b in frappe.get_all(
		"Bank Account",
		filters={"party_type": "Supplier", "party": ["in", suppliers]},
		fields=["party", "bank", "bank_account_no", "account_name", "is_default"],
		order_by="is_default desc",
	):
		if b.party not in banks:
			banks[b.party] = b

	total = sum([d.outstanding_amount for d in invs])
	missing = len([d for d in invs if not d.bill_no])
	url = frappe.utils.get_url()
	now_str = frappe.utils.format_datetime(frappe.utils.now_datetime(), "HH:mm dd/MM/yyyy")

	td = '<td style="border:1px solid #ccc;padding:5px">'
	tdr = '<td style="border:1px solid #ccc;padding:5px;text-align:right">'
	th = '<th style="border:1px solid #ccc;padding:5px;background:#f2f2f2">'

	html += "<p>Kính gửi chị Đoàn Ngọc Anh và chị Nguyễn Thị Thu Hà,</p>"
	if mode == "instant":
		d0 = invs[0]
		subject = (
			"[CẦN THANH TOÁN NGAY – phát sinh trong ngày] "
			+ esc(d0.supplier_name or d0.supplier)
			+ " – "
			+ d0.name
			+ " – "
			+ money(d0.outstanding_amount)
		)
		html += (
			"<p>Lúc <b>"
			+ now_str
			+ "</b>, hóa đơn mua <b>"
			+ d0.name
			+ "</b> vừa được nộp (Submit) trên ERP và <b>đã đến hạn thanh toán ngay</b>. Số tiền cần chi: <b style='color:#c00'>"
			+ money(total)
			+ "</b>.</p>"
		)
		html += "<p>Đề nghị chị Hà <b>lập lệnh chi trên Vietcombank và thanh toán ngay trong ngày</b> cho nhà cung cấp theo hóa đơn này. Chỉ lập lệnh khi hóa đơn GTGT của NCC đã được nhập đầy đủ trên ERP. Sau khi chi, tạo <b>Payment Entry</b> liên kết hóa đơn để cập nhật công nợ.</p>"
	else:
		subject = (
			"[Báo cáo đầu ngày "
			+ dmy(today)
			+ "] "
			+ str(len(invs))
			+ " hóa đơn mua đến hạn thanh toán – tổng "
			+ money(total)
		)
		html += (
			"<p>Tính đến ngày <b>"
			+ dmy(today)
			+ "</b>, có <b>"
			+ str(len(invs))
			+ "</b> hóa đơn mua đã nộp (Submit) trên ERP và <b>đã đến hạn / quá hạn thanh toán</b>, tổng số tiền cần chi: <b style='color:#c00'>"
			+ money(total)
			+ "</b>.</p>"
		)
		html += "<p>Đề nghị chị Hà <b>lập lệnh chi trên Vietcombank</b> cho từng hóa đơn dưới đây. Chỉ lập lệnh khi hóa đơn GTGT của NCC đã được nhập đầy đủ trên ERP. Sau khi chi, tạo <b>Payment Entry</b> liên kết hóa đơn để cập nhật công nợ.</p>"
	if missing:
		html += (
			"<p style='color:#c00'><b>Lưu ý:</b> "
			+ str(missing)
			+ " hóa đơn chưa nhập Số/Ngày hóa đơn GTGT của NCC (trường Supplier Invoice No/Date). Cần bổ sung và đối chiếu HĐ GTGT trước khi lập lệnh.</p>"
		)

	html += "<p><b>A. Tổng hợp</b></p><table style='border-collapse:collapse;font-size:13px'><tr>"
	for h in [
		"STT",
		"Hóa đơn ERP",
		"Nhà cung cấp",
		"Số HĐ GTGT",
		"Hạn TT",
		"Quá hạn",
		"Số tiền cần chi",
		"TK nhận (NCC)",
	]:
		html += th + h + "</th>"
	html += "</tr>"
	i = 0
	for d in invs:
		i += 1
		od = frappe.utils.date_diff(today, d.due_date)
		b = banks.get(d.supplier)
		acc = (esc(b.bank_account_no) + " – " + esc(b.bank)) if b else "<i>Chưa khai báo</i>"
		bill = (
			(esc(d.bill_no) + " (" + dmy(d.bill_date) + ")")
			if d.bill_no
			else "<span style='color:#c00'>Chưa nhập</span>"
		)
		html += (
			"<tr>"
			+ td
			+ str(i)
			+ "</td>"
			+ td
			+ "<a href='"
			+ url
			+ "/app/purchase-invoice/"
			+ d.name
			+ "'>"
			+ d.name
			+ "</a></td>"
		)
		html += (
			td
			+ esc(d.supplier_name or d.supplier)
			+ "</td>"
			+ td
			+ bill
			+ "</td>"
			+ td
			+ dmy(d.due_date)
			+ "</td>"
		)
		html += (
			td
			+ ("Hôm nay" if od <= 0 else (str(od) + " ngày"))
			+ "</td>"
			+ tdr
			+ "<b>"
			+ money(d.outstanding_amount)
			+ "</b></td>"
			+ td
			+ acc
			+ "</td></tr>"
		)
	html += (
		"<tr>"
		+ td
		+ "</td>"
		+ td
		+ "<b>Tổng cộng</b></td>"
		+ td
		+ "</td>"
		+ td
		+ "</td>"
		+ td
		+ "</td>"
		+ td
		+ "</td>"
		+ tdr
		+ "<b>"
		+ money(total)
		+ "</b></td>"
		+ td
		+ "</td></tr></table>"
	)

	html += "<p><b>B. Chi tiết hàng hóa theo từng hóa đơn</b></p>"
	for d in invs:
		html += (
			"<p style='margin-bottom:4px'><b>"
			+ d.name
			+ " – "
			+ esc(d.supplier_name or d.supplier)
			+ "</b> | Điều khoản: "
			+ esc(d.payment_terms_template or "—")
			+ " | Tổng HĐ: "
			+ money(d.grand_total)
			+ " | Còn phải trả: <b>"
			+ money(d.outstanding_amount)
			+ "</b></p>"
		)
		html += "<table style='border-collapse:collapse;font-size:12px'><tr>"
		for h in ["STT", "Mã hàng", "Tên hàng", "ĐVT", "SL", "Đơn giá", "Thành tiền"]:
			html += th + h + "</th>"
		html += "</tr>"
		for it in by_inv.get(d.name, []):
			html += (
				"<tr>"
				+ td
				+ str(it.idx)
				+ "</td>"
				+ td
				+ esc(it.item_code)
				+ "</td>"
				+ td
				+ esc(it.item_name)
				+ "</td>"
				+ td
				+ esc(it.uom)
				+ "</td>"
			)
			html += (
				tdr
				+ frappe.utils.fmt_money(it.qty, precision=0)
				+ "</td>"
				+ tdr
				+ money(it.rate)
				+ "</td>"
				+ tdr
				+ money(it.amount)
				+ "</td></tr>"
			)
		html += "</table>"
	if mode == "instant":
		html += "<p style='color:#888'>Email tự động từ ERP Miyano, gửi ngay khi hóa đơn mua đến hạn được nộp trong ngày. Nếu chưa thanh toán, hóa đơn sẽ tiếp tục có trong báo cáo đầu ngày lúc 7:00.</p>"
	else:
		html += "<p style='color:#888'>Email tự động từ ERP Miyano, gửi lúc 7:00 sáng thứ Hai – thứ Bảy. Không có khoản đến hạn thì không gửi. Hóa đơn đến hạn phát sinh trong ngày sẽ được gửi email riêng ngay khi nộp.</p>"

	frappe.sendmail(
		recipients=list(NGUOI_NHAN),
		subject=subject,
		message=html,
		reference_doctype="Purchase Invoice",
		reference_name=invs[0].name,
	)
