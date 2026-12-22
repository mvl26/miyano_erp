# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam
# ruff: noqa: RUF005, RUF046 — thân hàm chuyển cơ học từ script gốc, giữ nguyên tên biến

"""Bảng theo dõi chứng từ Mua hàng - Bán hàng — chuyển nguyên từ Script Report cùng tên của site
chính. Mỗi dòng là một đơn mua hàng (và các đơn bán nó phục vụ) hoặc một đơn bán chưa gắn đơn
mua, kèm chuỗi chứng từ hai phía, công nợ và cảnh báo.

Khác script gốc đúng một chỗ: cột "Nguồn đơn" của đơn bán (`custom_nguon_don`, trường của cổng
khách hàng) được đọc khi site có trường đó; site không có thì coi như để trống ("Nội bộ").
"""

import frappe
from frappe import _


def cot_nguon_don() -> str:
	return "custom_nguon_don" if frappe.get_meta("Sales Order").has_field("custom_nguon_don") else "null"


def execute(filters=None):
	f = filters or {}
	today = frappe.utils.getdate(frappe.utils.today())
	p = {
		"fd": f.get("from_date") or "2000-01-01",
		"td": f.get("to_date") or "2099-12-31",
		"supplier": f.get("supplier"),
		"customer": f.get("customer"),
	}
	view = f.get("view") or "Tất cả"
	lang = str(frappe.db.get_value("User", frappe.session.user, "language") or "vi")
	# Không phải tiếng Việt thì dùng nhánh tiếng Anh; chữ tiếng Anh qua _() để dịch tiếp (tiếng Nhật).
	en = not lang.startswith("vi")
	VIEWS = {
		"All": "Tất cả",
		"Not completed": "Chưa hoàn tất",
		"With alerts": "Có cảnh báo",
		"Payable outstanding": "Còn nợ NCC",
		"Receivable outstanding": "Còn phải thu",
		"Purchase order without sale order": "Đơn mua chưa gắn đơn bán",
	}
	view = VIEWS.get(view, view)
	TR = [
		["Đơn mua hàng còn nháp", _("Purchase order still draft")],
		["Đơn mua hàng treo ", _("Purchase order open") + " "],
		[" ngày chưa nhập kho", " " + _("days without receipt")],
		[
			"Phiếu nhập còn nháp dù đã có HĐ mua",
			_("Purchase receipt still draft though purchase invoice exists"),
		],
		["Đã nhập kho, chưa có HĐ mua", _("Received, no purchase invoice yet")],
		["Quá hạn trả NCC", _("Supplier payment overdue")],
		["Lệch đơn mua hàng/HĐ mua ", _("Purchase order vs purchase invoice differs by") + " "],
		["Đơn bán hàng còn nháp", _("Sale order still draft")],
		["Đã giao, chưa xuất HĐ bán", _("Delivered, no sales invoice yet")],
		["Quá hạn thu", _("Customer payment overdue")],
	]
	CL = {
		"Ngày": _("Date"),
		"NCC": _("Supplier"),
		"Khách": _("Customer"),
		"Giá mua": _("Purchase Amount"),
		"Giá bán": _("Sales Amount"),
		"Đơn mua hàng": _("Purchase Order"),
		"Nhập kho": _("Purchase Receipt"),
		"HĐ mua": _("Purchase Invoice"),
		"ĐN thanh toán": _("Payment Request"),
		"Trả tiền": _("Supplier Payment"),
		"Nợ NCC": _("Payable"),
		"Hạn trả": _("Payment Due"),
		"Nguồn đơn": _("Order Source"),
		"Phiếu giao": _("Delivery Note"),
		"HĐ bán": _("Sales Invoice"),
		"HĐĐT": _("E-Invoice"),
		"Thu tiền": _("Customer Payment"),
		"Còn phải thu": _("Receivable"),
		"Hạn thu": _("Collection Due"),
		"Cảnh báo": _("Alerts"),
		"Số dòng": _("Rows"),
		"Dòng có cảnh báo": _("Rows with alerts"),
		"Tổng giá trị đơn mua hàng (chưa VAT)": _("Total purchase order value (excl. VAT)"),
		"Tổng giá trị đơn mua hàng (gồm VAT)": _("Total purchase order value (incl. VAT)"),
		"Còn nợ NCC": _("Payable to suppliers"),
		"Phải thu quá hạn": _("Overdue receivable"),
	}

	def q(sql, params):
		return frappe.db.sql(sql, params, as_dict=True)

	def add(d, k, v):
		if not k or not v:
			return
		lst = d.get(k)
		if lst is None:
			lst = []
			d[k] = lst
		if v not in lst:
			lst.append(v)

	def index(rows):
		d = {}
		for r in rows:
			d[r.name] = r
		return d

	def cell(names, info, empty):
		out = []
		for n in names:
			i = info.get(n)
			if i:
				out.append(n + "~" + i.st)
		if not out:
			return empty
		return ",".join(out)

	def gather(keys, m):
		out = []
		for k in keys:
			for v in m.get(k, []):
				if v not in out:
					out.append(v)
		return out

	def money(x):
		s = str(int(round(x)))
		out = ""
		while len(s) > 3:
			out = "." + s[-3:] + out
			s = s[:-3]
		return s + out

	mr_i = index(
		q("select name, if(docstatus=1,'s','d') st from `tabMaterial Request` where docstatus<2", {})
	)
	pr_i = index(
		q("select name, if(docstatus=1,'s','d') st from `tabPurchase Receipt` where docstatus<2", {})
	)
	pi_i = index(
		q(
			"select name, if(docstatus=1,'s','d') st, docstatus, grand_total, outstanding_amount, due_date from `tabPurchase Invoice` where docstatus<2",
			{},
		)
	)
	so_i = index(
		q(
			"select name, customer, customer_name, transaction_date, grand_total, docstatus, if(docstatus=1,'s','d') st, status, "
			+ cot_nguon_don()
			+ " src from `tabSales Order` where docstatus<2",
			{},
		)
	)
	dn_i = index(q("select name, if(docstatus=1,'s','d') st from `tabDelivery Note` where docstatus<2", {}))
	si_i = index(
		q(
			"select name, if(docstatus=1,'s','d') st, docstatus, grand_total, outstanding_amount, due_date from `tabSales Invoice` where docstatus<2",
			{},
		)
	)

	prq_i = {}
	ref_prq = {}
	for r in q(
		"select name, if(docstatus=1,'s','d') st, reference_name from `tabPayment Request` where docstatus<2 and payment_request_type='Outward'",
		{},
	):
		prq_i[r.name] = r
		add(ref_prq, r.reference_name, r.name)
	pe_i = {}
	ref_pe = {}
	for r in q(
		"select distinct r.parent name, if(pe.docstatus=1,'s','d') st, r.reference_name from `tabPayment Entry Reference` r join `tabPayment Entry` pe on pe.name=r.parent where pe.docstatus<2",
		{},
	):
		pe_i[r.name] = r
		add(ref_pe, r.reference_name, r.name)
	fei_i = {}
	ref_fei = {}
	for r in q(
		"select name, if(left(status,2)='08','s','d') st, sales_invoice, delivery_note from `tabFast EInvoice Document`",
		{},
	):
		fei_i[r.name] = r
		add(ref_fei, r.sales_invoice, r.name)
		add(ref_fei, r.delivery_note, r.name)

	po_so = {}
	po_mr = {}
	for r in q(
		"select distinct parent, sales_order, material_request from `tabPurchase Order Item` where docstatus<2",
		{},
	):
		add(po_so, r.parent, r.sales_order)
		add(po_mr, r.parent, r.material_request)
	mr_so = {}
	so_mr = {}
	for r in q(
		"select distinct parent, sales_order from `tabMaterial Request Item` where docstatus<2 and ifnull(sales_order,'')!=''",
		{},
	):
		add(mr_so, r.parent, r.sales_order)
		add(so_mr, r.sales_order, r.parent)
	po_pr = {}
	pr_pi = {}
	for r in q(
		"select distinct parent, purchase_order, purchase_invoice from `tabPurchase Receipt Item` where docstatus<2",
		{},
	):
		add(po_pr, r.purchase_order, r.parent)
		add(pr_pi, r.parent, r.purchase_invoice)
	po_pi = {}
	pi_po = {}
	for r in q(
		"select distinct parent, purchase_order, purchase_receipt from `tabPurchase Invoice Item` where docstatus<2",
		{},
	):
		add(po_pi, r.purchase_order, r.parent)
		add(pi_po, r.parent, r.purchase_order)
		add(pr_pi, r.purchase_receipt, r.parent)
	so_dn = {}
	for r in q(
		"select distinct parent, against_sales_order from `tabDelivery Note Item` where docstatus<2", {}
	):
		add(so_dn, r.against_sales_order, r.parent)
	so_si = {}
	dn_si = {}
	for r in q(
		"select distinct parent, sales_order, delivery_note from `tabSales Invoice Item` where docstatus<2",
		{},
	):
		add(so_si, r.sales_order, r.parent)
		add(dn_si, r.delivery_note, r.parent)

	cond = "docstatus<2 and transaction_date between %(fd)s and %(td)s"
	if p["supplier"]:
		cond = cond + " and supplier=%(supplier)s"
	pos = q(
		"select name, supplier_name, transaction_date, grand_total, net_total, docstatus, if(docstatus=1,'s','d') st, status, custom_so_theo_doi tso, custom_khong_can_so noso from `tabPurchase Order` where "
		+ cond,
		p,
	)
	po_i = index(pos)

	linked = {}
	for k in po_so:
		for s in po_so[k]:
			linked[s] = 1
	for k in po_mr:
		for s in gather(po_mr[k], mr_so):
			linked[s] = 1

	for r in q(
		"select custom_so_theo_doi s from `tabPurchase Order` where docstatus<2 and ifnull(custom_so_theo_doi,'')!=''",
		{},
	):
		linked[r.s] = 1

	specs = []
	for po in pos:
		mrs = po_mr.get(po.name, [])
		sos = list(po_so.get(po.name, []))
		if not sos:
			sos = gather(mrs, mr_so)
		if po.tso and so_i.get(po.tso):
			sos = [po.tso]
		keep = not p["customer"]
		for s in sos:
			so = so_i.get(s)
			if so and so.customer == p["customer"]:
				keep = True
		if keep:
			specs.append({"po": po, "sos": sos, "mrs": mrs, "noso": po.noso})
	if not p["supplier"]:
		for name in so_i:
			so = so_i[name]
			if name in linked:
				continue
			if str(so.transaction_date) < str(p["fd"]) or str(so.transaction_date) > str(p["td"]):
				continue
			if p["customer"] and so.customer != p["customer"]:
				continue
			specs.append({"po": None, "sos": [name], "mrs": so_mr.get(name, []), "noso": 0})

	rows = []
	for sp in specs:
		po = sp["po"]
		sos = sp["sos"]
		mrs = sp["mrs"]
		alerts = []
		row = {"supplier": "", "customer": "", "mr": cell(mrs, mr_i, "-")}
		owed = 0
		due = None
		po_done = True
		pis = []
		if po:
			prs = po_pr.get(po.name, [])
			pis = list(po_pi.get(po.name, []))
			for x in gather(prs, pr_pi):
				if x not in pis:
					pis.append(x)
			prqs = gather(pis + [po.name], ref_prq)
			pes = gather(pis + [po.name], ref_pe)
			pr_sub = 0
			pr_draft = 0
			for n in prs:
				i = pr_i.get(n)
				if i and i.st == "s":
					pr_sub = pr_sub + 1
				elif i:
					pr_draft = pr_draft + 1
			pi_sub = 0
			pi_total = 0
			single = True
			for n in pis:
				i = pi_i.get(n)
				if i and i.docstatus == 1:
					pi_sub = pi_sub + 1
					pi_total = pi_total + (i.grand_total or 0)
					if len(pi_po.get(n, [])) != 1:
						single = False
					if (i.outstanding_amount or 0) > 0:
						owed = owed + i.outstanding_amount
						if i.due_date and (due is None or i.due_date < due):
							due = i.due_date
			closed = po.status in ("Completed", "Closed")
			po_done = closed and owed == 0
			age = frappe.utils.date_diff(today, po.transaction_date)
			if po.docstatus == 0:
				alerts.append("Đơn mua hàng còn nháp")
			elif not closed and pr_sub == 0 and age > 7:
				alerts.append("Đơn mua hàng treo " + str(age) + " ngày chưa nhập kho")
			if pi_sub > 0 and pr_draft > 0:
				alerts.append("Phiếu nhập còn nháp dù đã có HĐ mua")
			if pr_sub > 0 and pi_sub == 0 and po.status != "Closed":
				alerts.append("Đã nhập kho, chưa có HĐ mua")
			if owed > 0 and due and due < today:
				alerts.append("Quá hạn trả NCC")
			if po.status == "Completed" and pi_sub > 0 and single and abs(pi_total - po.grand_total) > 1000:
				alerts.append("Lệch đơn mua hàng/HĐ mua " + money(pi_total - po.grand_total) + " đ")
			row["date"] = po.transaction_date
			row["supplier"] = po.supplier_name
			row["po_total"] = po.grand_total
			row["po_net"] = po.net_total
			row["po_sub"] = po.docstatus
			row["po"] = cell([po.name], po_i, "")
			row["pr"] = cell(prs, pr_i, "")
			row["pi"] = cell(pis, pi_i, "")
			row["prq"] = cell(prqs, prq_i, "")
			row["pe"] = cell(pes, pe_i, "")
			row["owed"] = owed
			row["pay_due"] = due
		else:
			row["po"] = ""
			for k in ("pr", "pi", "prq", "pe"):
				row[k] = "-"
		recv = 0
		rdue = None
		so_done = True
		sis = []
		if sos:
			dns = gather(sos, so_dn)
			sis = gather(sos, so_si)
			for x in gather(dns, dn_si):
				if x not in sis:
					sis.append(x)
			feis = gather(sis + dns, ref_fei)
			rcs = gather(sis + sos, ref_pe)
			so_total = 0
			custs = []
			srcs = []
			so_draft = False
			so_open = False
			for s in sos:
				so = so_i.get(s)
				if not so:
					continue
				so_total = so_total + (so.grand_total or 0)
				if so.customer_name not in custs:
					custs.append(so.customer_name)
				src = so.src or "Nội bộ"
				if src not in srcs:
					srcs.append(src)
				if so.docstatus == 0:
					so_draft = True
				if so.status not in ("Completed", "Closed"):
					so_done = False
				if so.status != "Closed":
					so_open = True
				if not po and not row.get("date"):
					row["date"] = so.transaction_date
			dn_sub = 0
			for n in dns:
				i = dn_i.get(n)
				if i and i.st == "s":
					dn_sub = dn_sub + 1
			si_sub = 0
			for n in sis:
				i = si_i.get(n)
				if i and i.docstatus == 1:
					si_sub = si_sub + 1
					if (i.outstanding_amount or 0) > 0:
						recv = recv + i.outstanding_amount
						if i.due_date and (rdue is None or i.due_date < rdue):
							rdue = i.due_date
			fei_any = len(feis) > 0
			if so_draft:
				alerts.append("Đơn bán hàng còn nháp")
			if dn_sub > 0 and si_sub == 0 and not fei_any and so_open:
				alerts.append("Đã giao, chưa xuất HĐ bán")
			if recv > 0 and rdue and rdue < today:
				alerts.append("Quá hạn thu")
			if recv > 0:
				so_done = False
			row["customer"] = ", ".join(custs)
			row["src"] = ", ".join(srcs)
			row["so_total"] = so_total
			row["so"] = cell(sos, so_i, "")
			row["dn"] = cell(dns, dn_i, "")
			row["si"] = cell(sis, si_i, "")
			row["fei"] = cell(feis, fei_i, "")
			row["rc"] = cell(rcs, pe_i, "")
			row["recv"] = recv
			row["recv_due"] = rdue
		else:
			row["so"] = ""
			row["src"] = ""
			if sp["noso"]:
				row["so"] = "-"
				row["src"] = "Mua nhập kho"
			for k in ("dn", "si", "fei", "rc"):
				row[k] = "-"
		atext = " · ".join(alerts)
		if en:
			for pr in TR:
				atext = atext.replace(pr[0], pr[1])
			row["src"] = (
				(row.get("src") or "")
				.replace("Nội bộ", _("Internal"))
				.replace("Mua nhập kho", _("Stock purchase"))
			)
		row["alert"] = atext
		row["pis"] = pis
		row["sis"] = sis
		done = po_done and so_done
		ok = True
		if view == "Chưa hoàn tất":
			ok = not done
		elif view == "Có cảnh báo":
			ok = len(alerts) > 0
		elif view == "Còn nợ NCC":
			ok = owed > 0
		elif view == "Còn phải thu":
			ok = recv > 0
		elif view == "Đơn mua chưa gắn đơn bán":
			ok = bool(po) and not sos and not sp["noso"]
		if ok:
			rows.append(row)

	rows = sorted(rows, key=lambda r: str(r.get("date") or ""), reverse=True)

	t_po = 0
	t_po_net = 0
	t_owed = 0
	t_recv = 0
	t_over = 0
	n_alert = 0
	seen = {}
	for r in rows:
		if r.get("po_sub") == 1:
			t_po = t_po + (r.get("po_total") or 0)
			t_po_net = t_po_net + (r.get("po_net") or 0)
		if r.get("alert"):
			n_alert = n_alert + 1
		for n in r["pis"]:
			i = pi_i.get(n)
			if i and i.docstatus == 1 and n not in seen:
				seen[n] = 1
				t_owed = t_owed + (i.outstanding_amount or 0)
		for n in r["sis"]:
			i = si_i.get(n)
			if i and i.docstatus == 1 and n not in seen:
				seen[n] = 1
				t_recv = t_recv + (i.outstanding_amount or 0)
				if (i.outstanding_amount or 0) > 0 and i.due_date and i.due_date < today:
					t_over = t_over + i.outstanding_amount
		r["pis"] = None
		r["sis"] = None

	summary = [
		{"value": len(rows), "label": "Số dòng", "datatype": "Int"},
		{"value": n_alert, "label": "Dòng có cảnh báo", "datatype": "Int", "indicator": "Orange"},
		{"value": t_po_net, "label": "Tổng giá trị đơn mua hàng (chưa VAT)", "datatype": "Currency"},
		{"value": t_po, "label": "Tổng giá trị đơn mua hàng (gồm VAT)", "datatype": "Currency"},
		{"value": t_owed, "label": "Còn nợ NCC", "datatype": "Currency", "indicator": "Red"},
		{"value": t_recv, "label": "Còn phải thu", "datatype": "Currency", "indicator": "Blue"},
		{"value": t_over, "label": "Phải thu quá hạn", "datatype": "Currency", "indicator": "Red"},
	]

	exporting = str(frappe.form_dict.get("cmd") or "").endswith("export_query")
	if exporting:
		draft_tag = " (nháp)"
		if en:
			draft_tag = " " + _("(draft)")
		for r in rows:
			for k in ["mr", "po", "pr", "pi", "prq", "pe", "so", "dn", "si", "fei", "rc"]:
				v = r.get(k)
				if v == "-" or not v:
					r[k] = ""
				else:
					parts = []
					for x in str(v).split(","):
						if x.endswith("~d"):
							parts.append(x[:-2] + draft_tag)
						elif x.endswith("~s"):
							parts.append(x[:-2])
						else:
							parts.append(x)
					r[k] = ", ".join(parts)

	so_label = "Đơn bán hàng"
	mr_label = "Yêu cầu mua"
	mr_width = 110
	if en:
		so_label = _("Sale order")
		mr_label = _("Material Request (Purchase)")
		mr_width = 200

	columns = [
		{"fieldname": "date", "label": "Ngày", "fieldtype": "Date", "width": 95},
		{"fieldname": "supplier", "label": "NCC", "fieldtype": "Data", "width": 200},
		{"fieldname": "customer", "label": "Khách", "fieldtype": "Data", "width": 130},
		{"fieldname": "po_total", "label": "Giá mua", "fieldtype": "Currency", "width": 150},
		{"fieldname": "so_total", "label": "Giá bán", "fieldtype": "Currency", "width": 150},
		{"fieldname": "mr", "label": mr_label, "fieldtype": "Data", "width": mr_width},
		{"fieldname": "po", "label": "Đơn mua hàng", "fieldtype": "Data", "width": 125},
		{"fieldname": "pr", "label": "Nhập kho", "fieldtype": "Data", "width": 150},
		{"fieldname": "pi", "label": "HĐ mua", "fieldtype": "Data", "width": 150},
		{"fieldname": "prq", "label": "ĐN thanh toán", "fieldtype": "Data", "width": 150},
		{"fieldname": "pe", "label": "Trả tiền", "fieldtype": "Data", "width": 150},
		{"fieldname": "owed", "label": "Nợ NCC", "fieldtype": "Currency", "width": 150},
		{"fieldname": "pay_due", "label": "Hạn trả", "fieldtype": "Date", "width": 95},
		{"fieldname": "src", "label": "Nguồn đơn", "fieldtype": "Data", "width": 95},
		{"fieldname": "so", "label": so_label, "fieldtype": "Data", "width": 125},
		{"fieldname": "dn", "label": "Phiếu giao", "fieldtype": "Data", "width": 150},
		{"fieldname": "si", "label": "HĐ bán", "fieldtype": "Data", "width": 150},
		{"fieldname": "fei", "label": "HĐĐT", "fieldtype": "Data", "width": 95},
		{"fieldname": "rc", "label": "Thu tiền", "fieldtype": "Data", "width": 150},
		{"fieldname": "recv", "label": "Còn phải thu", "fieldtype": "Currency", "width": 150},
		{"fieldname": "recv_due", "label": "Hạn thu", "fieldtype": "Date", "width": 95},
		{"fieldname": "alert", "label": "Cảnh báo", "fieldtype": "Data", "width": 320},
	]

	if en:
		for c in columns:
			c["label"] = CL.get(c["label"], c["label"])
			if c["width"] < 150:
				c["width"] = 150
		for s in summary:
			s["label"] = CL.get(s["label"], s["label"])

	# --- Doanh thu ban hang theo khach hang: bieu do + bang ten day du + the tong ---
	# Moi don ban (Sales Order da duyet) chi tinh mot lan, theo grand_total (gom VAT),
	# du don do xuat hien tren nhieu dong cua bang.
	rv_names = []
	for rv_row in rows:
		for rv_part in (rv_row.get("so") or "").split(","):
			rv_part = rv_part.strip()
			if rv_part.endswith("~s"):
				rv_name = rv_part[:-2]
				if rv_name not in rv_names:
					rv_names.append(rv_name)

	rv_by = {}
	rv_cnt = {}
	rv_total = 0
	if rv_names:
		for rv_so in frappe.get_all(
			"Sales Order",
			filters={"name": ["in", rv_names], "docstatus": 1},
			fields=["customer", "grand_total"],
		):
			rv_by[rv_so.customer] = rv_by.get(rv_so.customer, 0) + (rv_so.grand_total or 0)
			rv_cnt[rv_so.customer] = rv_cnt.get(rv_so.customer, 0) + 1
			rv_total = rv_total + (rv_so.grand_total or 0)

	rv_chart = None
	rv_msg = None
	if rv_by:
		rv_label = {}
		for rv_c in frappe.get_all(
			"Customer", filters={"name": ["in", list(rv_by.keys())]}, fields=["name", "customer_name"]
		):
			rv_label[rv_c.name] = rv_c.customer_name
		rv_sorted = sorted(rv_by.items(), key=lambda x: x[1], reverse=True)
		rv_chart = {
			"data": {
				"labels": [rv_label.get(x[0]) or x[0] for x in rv_sorted],
				"datasets": [
					{
						"name": _("Sales revenue by customer (incl. VAT)")
						if en
						else "Doanh thu bán hàng theo khách hàng (gồm VAT)",
						"values": [x[1] for x in rv_sorted],
					}
				],
			},
			"type": "bar",
			"fieldtype": "Currency",
			"height": 280,
		}
		rv_lines = []
		for x in rv_sorted:
			rv_nm = (
				(rv_label.get(x[0]) or x[0]).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
			)
			rv_pc = (x[1] * 100.0 / rv_total) if rv_total else 0
			rv_lines.append(
				"<tr><td>"
				+ rv_nm
				+ "</td><td class='text-right'>"
				+ str(rv_cnt.get(x[0], 0))
				+ "</td><td class='text-right'>"
				+ frappe.utils.fmt_money(x[1], precision=0, currency="VND")
				+ "</td><td class='text-right'>"
				+ str(round(rv_pc, 1))
				+ "%</td></tr>"
			)
		rv_head = (
			[
				_("Customer"),
				_("Sale orders"),
				_("Sales revenue (incl. VAT)"),
				_("Share", context="Percentage of total"),
			]
			if en
			else ["Khách hàng", "Số đơn bán", "Doanh thu (gồm VAT)", "Tỷ trọng"]
		)
		rv_msg = (
			"<table class='table table-bordered' style='margin:0;white-space:normal'><thead><tr><th>"
			+ rv_head[0]
			+ "</th><th class='text-right'>"
			+ rv_head[1]
			+ "</th><th class='text-right'>"
			+ rv_head[2]
			+ "</th><th class='text-right'>"
			+ rv_head[3]
			+ "</th></tr></thead><tbody>"
			+ "".join(rv_lines)
			+ "</tbody></table>"
		)

	summary.append(
		{
			"value": rv_total,
			"label": _("Sales revenue (incl. VAT)") if en else "Doanh thu bán hàng (gồm VAT)",
			"datatype": "Currency",
			"indicator": "Blue",
		}
	)

	return columns, rows, rv_msg, rv_chart, summary
