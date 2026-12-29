# Copyright (c) 2026, Công ty TNHH Miyano Việt Nam

"""Nhận hóa đơn đầu vào từ email: file XML đính kèm thư (hoặc nằm trong file ZIP) → bản ghi Incoming EInvoice
đã kiểm tra.

Chức năng chỉ kiểm tra và lưu hóa đơn. Không ghi sổ, không tạo hay sửa hóa đơn mua.

Thư do Email Account của Frappe kéo về. Hook `File.after_insert` thấy file XML, ZIP của hộp thư đã chọn thì
xếp việc nền; việc nền chạy sau khi thư đã ghi xong nên thấy đủ file PDF đi cùng.
"""

import hashlib
import os
import re

import frappe
from frappe import _
from frappe.utils import (
	add_days,
	cint,
	escape_html,
	get_datetime,
	get_url_to_form,
	getdate,
	now_datetime,
	today,
)

from miyano_erp.miyano_einvoice.dau_vao import doc_xml, tep_nen
from miyano_erp.miyano_einvoice.dau_vao.kiem_tra import (
	CAN_XEM,
	DOCTYPE,
	HOP_LE,
	MA_CAN_BAO,
	SAI,
	bang_tieng_viet,
	chuan_mst,
	kiem_tra,
	la_ban_goc,
	mst_cong_ty,
)
from miyano_erp.miyano_einvoice.fast_settings import SETTINGS_DOCTYPE, get_notify_recipients

NHAN = "miyano_erp.miyano_einvoice.dau_vao.nhan"

# Hóa đơn đã Hợp lệ mà chưa có hóa đơn mua vẫn được kiểm lại trong thời hạn này: hóa đơn mua nhập sau
# có thể ghi sai số tiền.
NGAY_CHO_HOA_DON_MUA = 90

_GIONG_HOA_DON = re.compile(r"h[oóòỏõọ][aáàảãạ]\s*đơn|hoa\s*don|invoice|hđđt", re.IGNORECASE)
_DUOI_HOA_DON = (".pdf", ".zip", ".rar", ".7z", ".xml")
_DUOI_DOC_DUOC = (".xml", ".zip")


def cai_dat():
	doc = frappe.get_cached_doc(SETTINGS_DOCTYPE)
	return frappe._dict(
		bat=bool(cint(doc.get("read_incoming_invoices")) and doc.get("incoming_email_account")),
		hop_thu=doc.get("incoming_email_account"),
		tra_ma=bool(cint(doc.get("lookup_xml_by_code"))),
	)


# --- Nhận từ email -------------------------------------------------------------------------------


def khi_them_tep(doc, method=None):
	"""Hook `File.after_insert`. Chạy với MỌI file của hệ thống: thoát sớm, và không bao giờ làm hỏng
	việc lưu file."""
	if doc.attached_to_doctype != "Communication" or not _doc_duoc(doc.file_name):
		return
	try:
		cd = cai_dat()
		if not cd.bat or not _la_thu_cua_hop(doc.attached_to_name, cd.hop_thu):
			return
		frappe.enqueue(f"{NHAN}.doc_tep", queue="default", enqueue_after_commit=True, tep=doc.name)
	except Exception:
		frappe.log_error(title="Hóa đơn đầu vào: không xếp được việc đọc file")


def doc_tep(tep):
	"""Việc nền: đọc một file XML hoặc ZIP của thư, tạo bản ghi, báo ngay nếu hóa đơn có lỗi."""
	moi = nhan_tep(tep)
	gui_canh_bao(moi + kiem_tra_lai_ban_goc(moi))


def nhan_tep(tep):
	"""Tạo bản ghi cho các hóa đơn trong một file XML hoặc ZIP. Trả tên các bản ghi MỚI."""
	tep = frappe.get_doc("File", tep)
	cac_xml, cac_pdf = _mo_tep(tep)
	cua_ta = mst_cong_ty()
	moi = []
	for ten_xml, noi_dung in cac_xml:
		for hd in doc_xml.doc(noi_dung):
			# Hóa đơn bán của chính công ty gửi vào hộp thư: không phải đầu vào.
			if chuan_mst(hd.mst_ban) in cua_ta:
				continue
			if ten := _tao(hd, tep, ten_xml, noi_dung, _pdf_cua(ten_xml, cac_pdf)):
				moi.append(ten)
	return moi


def _mo_tep(tep):
	"""(các XML, các PDF) của một file đính kèm, mỗi phần tử là (tên file, nội dung)."""
	noi_dung = _noi_dung(tep)
	if not tep.file_name.lower().endswith(".zip"):
		return [(tep.file_name, noi_dung)], []
	cac_tep = tep_nen.doc_zip(noi_dung)
	cac_xml = [t for t in cac_tep if t[0].lower().endswith(".xml")]
	# Có nơi gửi cùng một hóa đơn hai bản, bản "_view.xml" chỉ để xem. Bản đọc sau bị coi là trùng, nên bản có
	# chữ ký số phải đứng trước.
	cac_xml.sort(key=lambda t: not any(hd.ky_so_nguoi_ban for hd in doc_xml.doc(t[1])))
	return cac_xml, [t for t in cac_tep if t[0].lower().endswith(".pdf")]


def _pdf_cua(ten_xml, cac_pdf):
	"""PDF đi với một XML trong cùng file ZIP: file duy nhất, hoặc file cùng tên khi ZIP có nhiều hóa đơn."""
	if len(cac_pdf) <= 1:
		return cac_pdf
	goc = os.path.splitext(ten_xml)[0].lower()
	return [t for t in cac_pdf if os.path.splitext(t[0])[0].lower() == goc]


def _tao(hd, tep, ten_xml, noi_dung, cac_pdf):
	khoa = _khoa(hd)
	if frappe.db.exists(DOCTYPE, {"content_key": khoa}):
		return None

	doc = frappe.new_doc(DOCTYPE)
	doc.update(
		{
			"content_key": khoa,
			"invoice_form": hd.mau_so,
			"invoice_serial": hd.ky_hieu,
			"invoice_no": hd.so,
			"invoice_date": hd.ngay,
			"invoice_type": hd.loai,
			"tax_authority_code": hd.ma_cqt,
			"has_seller_signature": cint(hd.ky_so_nguoi_ban),
			"relation_type": hd.quan_he,
			"related_invoice": hd.hoa_don_goc,
			"seller_name": hd.ten_ban,
			"seller_tax_id": hd.mst_ban,
			"seller_address": hd.dia_chi_ban,
			"buyer_name": hd.ten_mua,
			"buyer_tax_id": hd.mst_mua,
			"buyer_address": hd.dia_chi_mua,
			"currency": hd.tien_te if frappe.db.exists("Currency", hd.tien_te) else None,
			"net_total": hd.tien_hang,
			"tax_total": hd.tien_thue,
			"grand_total": hd.tong_tien,
			"communication": tep.attached_to_name if tep.attached_to_doctype == "Communication" else None,
		}
	)
	_ap_ket_qua(doc, kiem_tra(hd))
	doc.flags.ignore_permissions = True

	# Một hóa đơn hay về bằng hai thư (thư gốc và thư chuyển tiếp) và hai worker đọc cùng lúc.
	frappe.db.savepoint("nhan_hoa_don")
	try:
		doc.insert()
	except (frappe.DuplicateEntryError, frappe.UniqueValidationError):
		frappe.db.rollback(save_point="nhan_hoa_don")
		return None

	_dinh_kem(doc.name, ten_xml, noi_dung)
	cac_pdf = cac_pdf + [(t.file_name, _noi_dung(t)) for t in _tep_cua_thu(doc.communication, (".pdf",))]
	for ten_pdf, noi_dung_pdf in cac_pdf:
		# PDF chỉ để xem. Frappe từ chối PDF hỏng hoặc có mã JavaScript: không vì thế mà mất hóa đơn.
		frappe.db.savepoint("dinh_kem_pdf")
		try:
			_dinh_kem(doc.name, ten_pdf, noi_dung_pdf)
		except Exception:
			frappe.db.rollback(save_point="dinh_kem_pdf")
			frappe.log_error(title=f"Hóa đơn đầu vào: không đính kèm được PDF vào {doc.name}")
	return doc.name


def _khoa(hd):
	"""Nhận ra cùng một hóa đơn gửi lại. Khác số tiền hoặc mã số thuế là bản khác, phải lưu để báo Sai."""
	phan = (
		chuan_mst(hd.mst_ban),
		hd.mau_so,
		hd.ky_hieu,
		hd.so,
		chuan_mst(hd.mst_mua),
		"" if hd.tong_tien is None else f"{hd.tong_tien:.2f}",
	)
	return hashlib.sha256("|".join(phan).encode()).hexdigest()


def _ap_ket_qua(doc, kq):
	doc.status = kq.trang_thai
	doc.company = kq.cong_ty
	doc.supplier = kq.nha_cung_cap
	doc.purchase_invoice = kq.hoa_don_mua
	doc.set("findings", [dict(p) for p in kq.phat_hien])


# --- Kiểm tra lại --------------------------------------------------------------------------------


def kiem_tra_lai_ban_ghi(ten, mo_lai=False):
	"""Đọc lại file XML đã lưu và kiểm tra với dữ liệu ERP hiện tại. Trả trạng thái mới.

	Không ghi gì khi kết quả không đổi, để dấu thời gian và lịch sử của bản ghi còn nghĩa.
	`mo_lai`: bỏ dấu "Đã xử lý" vì có thông tin mới mà lúc xử lý chưa biết.
	"""
	doc = frappe.get_doc(DOCTYPE, ten)
	hd = _hoa_don_da_luu(doc)
	if not hd:
		frappe.throw(
			_("The XML file of {0} is no longer attached, so it cannot be checked again.").format(ten)
		)

	truoc, loi_truoc = _anh_chup(doc), _loi_can_bao(doc.findings)
	# Bản ghi nhận trước khi có hai ô địa chỉ.
	doc.seller_address, doc.buyer_address = hd.dia_chi_ban, hd.dia_chi_mua
	if mo_lai:
		doc.processed = 0
	_ap_ket_qua(doc, kiem_tra(hd, ban_ghi=ten))
	# Thêm loại lỗi chưa từng báo thì phải báo nữa, dù hóa đơn đã có email trước đó.
	if {p.code for p in _loi_can_bao(doc.findings)} - {p.code for p in loi_truoc}:
		doc.alerted = 0
	if _anh_chup(doc) != truoc:
		doc.flags.ignore_permissions = True
		doc.save()
	return doc.status


def _anh_chup(doc):
	return (
		doc.status,
		doc.company or None,
		doc.supplier or None,
		doc.purchase_invoice or None,
		doc.seller_address or None,
		doc.buyer_address or None,
		cint(doc.processed),
		[(p.level, p.code, p.message) for p in doc.findings],
	)


def _hoa_don_da_luu(doc):
	for tep in _tep_dinh_kem(DOCTYPE, doc.name, (".xml",)):
		for hd in doc_xml.doc(_noi_dung(tep)):
			if _khoa(hd) == doc.content_key:
				return hd


def kiem_tra_lai_ban_goc(cac_ten):
	"""Hóa đơn thay thế, điều chỉnh vừa về: kiểm tra lại các hóa đơn gốc đã nhận. Trả tên các bản gốc.

	Bản gốc bị thay thế mà "Đã xử lý" thì được mở lại: kế toán có thể đã nhập nó vào sổ. Bị điều chỉnh thì
	không mở lại: bản gốc vẫn còn giá trị.
	"""
	thay_the, dieu_chinh = [], []
	for ten in cac_ten:
		moi = frappe.db.get_value(
			DOCTYPE, ten, ["seller_tax_id", "relation_type", "related_invoice"], as_dict=True
		)
		if not moi.relation_type or not moi.related_invoice:
			continue
		cung_nguoi_ban = frappe.get_all(
			DOCTYPE,
			filters={"name": ["!=", ten], "seller_tax_id": moi.seller_tax_id},
			fields=["name", "invoice_serial", "invoice_no"],
		)
		nhom = thay_the if moi.relation_type == doc_xml.THAY_THE else dieu_chinh
		nhom += [
			c.name
			for c in cung_nguoi_ban
			if la_ban_goc(moi.related_invoice, c.invoice_serial, c.invoice_no) and c.name not in nhom
		]
	dieu_chinh = [ten for ten in dieu_chinh if ten not in thay_the]
	_kiem_tra_lai_nhieu(thay_the, mo_lai=True)
	_kiem_tra_lai_nhieu(dieu_chinh)
	return thay_the + dieu_chinh


@frappe.whitelist(methods=["POST"])
def kiem_tra_lai(name: str):
	"""Nút "Kiểm tra lại" trên form."""
	frappe.has_permission(DOCTYPE, "write", doc=name, throw=True)
	return kiem_tra_lai_ban_ghi(name)


# --- Việc 07:30 mỗi sáng ------------------------------------------------------------------------


def viec_buoi_sang():
	if not cai_dat().bat:
		return
	kiem_tra_lai_chua_xu_ly()
	bao_thu_khong_co_xml()


def kiem_tra_lai_chua_xu_ly():
	cac_ten = frappe.get_all(
		DOCTYPE, filters={"processed": 0, "status": ["in", [SAI, CAN_XEM]]}, pluck="name", order_by="creation"
	)
	cac_ten += frappe.get_all(
		DOCTYPE,
		filters={
			"processed": 0,
			"status": HOP_LE,
			"purchase_invoice": ["is", "not set"],
			"creation": [">", add_days(now_datetime(), -NGAY_CHO_HOA_DON_MUA)],
		},
		pluck="name",
		order_by="creation",
	)
	_kiem_tra_lai_nhieu(cac_ten)
	gui_canh_bao(cac_ten)


def _kiem_tra_lai_nhieu(cac_ten, mo_lai=False):
	for ten in cac_ten:
		frappe.db.savepoint("kiem_tra_lai")
		try:
			kiem_tra_lai_ban_ghi(ten, mo_lai)
		except Exception:
			# Một hóa đơn hỏng không được chặn các hóa đơn còn lại.
			frappe.db.rollback(save_point="kiem_tra_lai")
			frappe.log_error(title=f"Hóa đơn đầu vào: không kiểm tra lại được {ten}")


@bang_tieng_viet
def bao_thu_khong_co_xml(ngay=None):
	"""Email liệt kê thư vào hộp hóa đơn trong ngày mà không đọc được hóa đơn XML nào. Mặc định: hôm qua.

	Tính theo ngày ERP nhận thư, để thư về trễ không bị sót. Thư gửi từ trước đó hơn một tuần thì bỏ
	qua: đó là thư cũ ERP lấy về khi mới nối hộp thư.
	"""
	hop_thu = cai_dat().hop_thu
	if not hop_thu:
		return []
	ngay = getdate(ngay) if ngay else getdate(add_days(today(), -1))
	cac_thu = frappe.get_all(
		"Communication",
		filters=[
			["email_account", "=", hop_thu],
			["communication_medium", "=", "Email"],
			["sent_or_received", "=", "Received"],
			["creation", ">=", get_datetime(ngay)],
			["creation", "<", get_datetime(add_days(ngay, 1))],
			["communication_date", ">=", get_datetime(add_days(ngay, -7))],
			["sender", "!=", frappe.db.get_value("Email Account", hop_thu, "email_id") or ""],
		],
		fields=["name", "subject", "sender", "communication_date"],
		order_by="communication_date",
	)
	thieu = [t for t in cac_thu if not _co_hoa_don_xml(t.name)]
	if not thieu:
		return []

	giong = [t for t in thieu if _giong_hoa_don(t)]
	khac = [t for t in thieu if t not in giong]
	phan = []
	if giong:
		phan.append(f"<p><b>{_('Emails that look like invoices — download and check by hand:')}</b></p>")
		phan.append(_bang_thu(giong))
	if khac:
		phan.append(f"<p>{_('Other emails:')}</p>")
		phan.append(_bang_thu(khac))
	_gui(
		_("[Incoming invoices] {0} emails without a readable XML invoice on {1}").format(
			len(thieu), frappe.utils.formatdate(ngay, "dd/MM/yyyy")
		),
		"".join(phan),
	)
	return [t.name for t in thieu]


def _co_hoa_don_xml(thu):
	return any(
		doc_xml.doc(noi_dung)
		for tep in _tep_cua_thu(thu, _DUOI_DOC_DUOC)
		for _ten, noi_dung in _mo_tep(tep)[0]
	)


def _giong_hoa_don(thu):
	return bool(_GIONG_HOA_DON.search(thu.subject or "") or _tep_cua_thu(thu.name, _DUOI_HOA_DON))


def _bang_thu(cac_thu):
	dong = "".join(_dong_thu(t) for t in cac_thu)
	return f'<table border="1" cellpadding="4" style="border-collapse:collapse">{dong}</table>'


def _dong_thu(thu):
	luc = frappe.utils.format_datetime(thu.communication_date, "dd/MM HH:mm")
	lien_ket = get_url_to_form("Communication", thu.name)
	chu_de = escape_html(thu.subject or thu.name)
	return (
		f"<tr><td>{luc}</td><td>{escape_html(thu.sender or '')}</td>"
		f'<td><a href="{lien_ket}">{chu_de}</a></td></tr>'
	)


# --- Đọc thư cũ ----------------------------------------------------------------------------------


@frappe.whitelist(methods=["POST"])
def doc_thu_cu(so_ngay: int | str = 90):
	"""Nút "Đọc hóa đơn từ thư cũ": đọc các thư ĐÃ có trên ERP, nhận trong `so_ngay` ngày gần đây."""
	frappe.has_permission(SETTINGS_DOCTYPE, "write", throw=True)
	if not cai_dat().hop_thu:
		frappe.throw(_("Choose the invoice mailbox first."))
	so_ngay = cint(so_ngay)
	if not 1 <= so_ngay <= 730:
		frappe.throw(_("The number of days must be between 1 and 730."))
	frappe.enqueue(f"{NHAN}.chay_thu_cu", queue="long", timeout=3600, so_ngay=so_ngay)


def chay_thu_cu(so_ngay):
	"""Việc nền của `doc_thu_cu`. Cảnh báo gộp vào MỘT email thay vì mỗi hóa đơn một email.

	Kiểm tra lại cả các hóa đơn đã nhận mà chưa xử lý, kể cả bản Hợp lệ đã có hóa đơn mua (việc 07:30 bỏ qua
	loại này): dùng khi vừa khai thêm tên, địa chỉ trong Cài đặt hoặc vừa có quy tắc kiểm tra mới.
	"""
	da_co = frappe.get_all(DOCTYPE, filters={"processed": 0}, pluck="name", order_by="creation")
	cac_tep = frappe.db.sql(
		"""
		select f.name
		from `tabFile` f
		join `tabCommunication` c on f.attached_to_doctype = 'Communication' and f.attached_to_name = c.name
		where c.email_account = %s and c.sent_or_received = 'Received'
			and c.communication_date >= %s
			and (lower(f.file_name) like '%%.xml' or lower(f.file_name) like '%%.zip')
		order by c.communication_date, f.name
		""",
		(cai_dat().hop_thu, add_days(today(), -cint(so_ngay))),
		pluck=True,
	)
	moi = []
	for tep in cac_tep:
		frappe.db.savepoint("thu_cu")
		try:
			moi += nhan_tep(tep)
		except Exception:
			frappe.db.rollback(save_point="thu_cu")
			frappe.log_error(title=f"Hóa đơn đầu vào: không đọc được file {tep}")
	cac_goc = kiem_tra_lai_ban_goc(moi)
	_kiem_tra_lai_nhieu([ten for ten in da_co if ten not in cac_goc])
	gui_canh_bao(moi + cac_goc + da_co)
	return moi


# --- Cảnh báo ------------------------------------------------------------------------------------


@bang_tieng_viet
def gui_canh_bao(cac_ten):
	"""Gửi một email cho các hóa đơn có lỗi chưa báo trong danh sách: mức Sai, và các mã ở `MA_CAN_BAO`.

	Mỗi hóa đơn chỉ báo một lần, trừ khi kiểm tra lại thấy thêm loại lỗi mới.
	"""
	if not cac_ten:
		return
	cac_hd = frappe.get_all(
		DOCTYPE,
		filters={"name": ["in", cac_ten], "status": ["in", [SAI, CAN_XEM]], "alerted": 0, "processed": 0},
		fields=["name", "invoice_no", "seller_name", "grand_total", "currency"],
		order_by="creation",
	)
	co_loi, muc = [], []
	for hd in cac_hd:
		loi = _loi_can_bao(
			frappe.get_all(
				"Incoming EInvoice Finding",
				filters={"parent": hd.name, "parenttype": DOCTYPE},
				fields=["level", "code", "message"],
				order_by="idx",
			)
		)
		if not loi:
			continue
		co_loi.append(hd)
		tien = frappe.utils.fmt_money(hd.grand_total, precision=0 if hd.currency == "VND" else 2)
		muc.append(
			f'<li><a href="{get_url_to_form(DOCTYPE, hd.name)}"><b>{escape_html(hd.invoice_no)}</b></a>'
			f" — {escape_html(hd.seller_name or '')} — {tien} {escape_html(hd.currency or '')}"
			f"<ul>{''.join(f'<li>{escape_html(p.level)}: {escape_html(p.message)}</li>' for p in loi)}</ul></li>"
		)
	if not co_loi:
		return
	if len(co_loi) == 1:
		tieu_de = _("[Incoming invoices] Invoice {0} from {1} has errors").format(
			co_loi[0].invoice_no, co_loi[0].seller_name
		)
	else:
		tieu_de = _("[Incoming invoices] {0} invoices with errors").format(len(co_loi))
	if _gui(tieu_de, f"<ul>{''.join(muc)}</ul>"):
		for hd in co_loi:
			frappe.db.set_value(DOCTYPE, hd.name, "alerted", 1, update_modified=False)


def _loi_can_bao(phat_hien):
	return [p for p in phat_hien if p.level == SAI or p.code in MA_CAN_BAO]


def _gui(tieu_de, noi_dung):
	"""Gửi cho người nhận cảnh báo trong Cài đặt. Trả False nếu không gửi được, để lần sau báo lại."""
	nguoi_nhan = get_notify_recipients()
	if not nguoi_nhan:
		frappe.log_error(
			title="Hóa đơn đầu vào: chưa có người nhận cảnh báo", message=f"{tieu_de}\n\n{noi_dung}"
		)
		return False
	try:
		frappe.sendmail(recipients=nguoi_nhan, subject=tieu_de, message=noi_dung)
	except Exception:
		frappe.log_error(title="Hóa đơn đầu vào: không gửi được cảnh báo")
		return False
	return True


# --- File ----------------------------------------------------------------------------------------


def _doc_duoc(ten_tep):
	return (ten_tep or "").lower().endswith(_DUOI_DOC_DUOC)


def _la_thu_cua_hop(thu, hop_thu):
	return bool(
		frappe.db.exists(
			"Communication", {"name": thu, "email_account": hop_thu, "sent_or_received": "Received"}
		)
	)


def _tep_cua_thu(thu, duoi):
	return _tep_dinh_kem("Communication", thu, duoi) if thu else []


def _tep_dinh_kem(doctype, name, duoi):
	return [
		frappe.get_doc("File", t.name)
		for t in frappe.get_all(
			"File",
			filters={"attached_to_doctype": doctype, "attached_to_name": name},
			fields=["name", "file_name"],
			order_by="creation, name",
		)
		if (t.file_name or "").lower().endswith(duoi)
	]


def _noi_dung(tep):
	"""Nội dung dạng byte. Không dùng `File.get_content`: nó giải mã sang chữ, làm hỏng khai báo mã hoá
	ở đầu file XML. Trả rỗng khi file không còn trên đĩa."""
	duong_dan = tep.get_full_path()
	if not os.path.isfile(duong_dan):
		return b""
	# nosemgrep: frappe-semgrep-rules.rules.security.frappe-security-file-traversal -- đường dẫn lấy từ bản ghi File qua `get_full_path`, không nhận từ người dùng
	with open(duong_dan, "rb") as f:
		return f.read()


def _dinh_kem(ten, ten_tep, noi_dung):
	"""Gắn file vào bản ghi để kế toán xem được mà không cần quyền đọc thư. Frappe nhận ra nội dung
	trùng nên không ghi thêm file trên đĩa."""
	if not noi_dung:
		return
	tep = frappe.get_doc(
		{
			"doctype": "File",
			"file_name": ten_tep,
			"attached_to_doctype": DOCTYPE,
			"attached_to_name": ten,
			"is_private": 1,
			"content": noi_dung,
		}
	)
	tep.flags.ignore_permissions = True
	tep.save()
